"""Offline tests for the optional Outlands compression recipes and staging."""

from copy import deepcopy
from dataclasses import dataclass
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile


TOOL = Path(__file__).resolve().parents[1] / "tools" / "outlands-compression.py"
MODULE = runpy.run_path(str(TOOL))
GLOBALS = MODULE["preflight"].__globals__
RECIPES = MODULE["RECIPES"]
OVERLAY = MODULE["OVERLAY"]
MOD = MODULE["MOD"]
VAST = MODULE["VAST"]
PEERS = [
    (f"compact_blocks:{prefix}compact_{material}", f"vastcompressed:{material}_{tier}")
    for material in RECIPES["MATERIALS"]
    for tier, prefix in enumerate(("", "double_", "triple_"), 1)
]


@dataclass(frozen=True)
class Archive:
    id: str
    path: Path
    recipes: tuple


def shaped(source, output):
    return {"type": "minecraft:crafting_shaped", "key": {"#": source},
            "pattern": ["###"] * 3, "result": {"id": output}}


def unpack(source, output):
    return {"type": "minecraft:crafting_shapeless", "ingredients": [source],
            "result": {"id": output, "count": 9}}


def write_source(path, key):
    with ZipFile(path, "w") as archive:
        previous = {}
        for compact, vast in PEERS:
            item = vast if key == VAST else compact
            name = item.split(":", 1)[1]
            if key == VAST:
                material = name.rsplit("_", 1)[0]
                forward, reverse = "compress/" + name, "decompress/" + name
            else:
                material = name.split("compact_", 1)[1]
                forward, reverse = name, name + "_unpack"
            ingredient = previous.get(material, f"minecraft:{material}")
            archive.writestr(f"data/{key}/recipe/{forward}.json", json.dumps(shaped(ingredient, item)))
            archive.writestr(f"data/{key}/recipe/{reverse}.json", json.dumps(unpack(item, ingredient)))
            previous[material] = item


def inspect_fixture(path, key):
    with ZipFile(path) as archive:
        recipes = tuple((None, None, name) for name in archive.namelist())
    return Archive(key, path, recipes)


class CompressionGameplayTests(unittest.TestCase):
    def test_gameplay_record_matches_review(self):
        record = json.loads((TOOL.parents[1] / "tests/outlands-compression.json").read_bytes())
        self.assertEqual(record["pins"], MODULE["LOCK"]["inputs"])
        self.assertEqual(record["overlay"], MODULE["LOCK"]["overlay"])
        guest = record["guest"]
        self.assertEqual(guest["tierOrder"], [1, 2, 3])
        self.assertEqual(guest["recoveredPerTier"], {m: [9] * 3 for m in RECIPES["MATERIALS"]})
        chest = guest["chestRestart"]
        self.assertEqual(chest["saved"], chest["reopened"])
        self.assertEqual(chest["afterWithdrawal"], 0)
        self.assertEqual(chest["saved"] * 81, chest["plainTuff"])
        self.assertEqual(sum(record["solo"]["recoveredGravel"]), record["solo"]["gravel"])


class OutlandsCompressionTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.cache = self.root / "cache"
        self.cache.mkdir()
        self.paths = {key: self.cache / f"{key}-test.hmod" for key in (MOD, VAST)}
        self.inputs = {}
        catalog = {}
        for key, path in self.paths.items():
            write_source(path, key)
            pin = {"version": "test", "file": path.name, "sha256": sha256(path.read_bytes()).hexdigest()}
            self.inputs[key] = pin
            catalog[key] = pin | {
                "url": f"https://github.com/horizon-rust/horizon-mods/releases/download/test/{path.name}",
                "size": path.stat().st_size,
            }
        self.enterContext(patch.dict(RECIPES["prepare"].__globals__, {"inspect": inspect_fixture}))
        self.enterContext(patch.dict(RECIPES, {"CATALOG": catalog}))
        self.enterContext(patch("subprocess.run", side_effect=AssertionError("Unexpected network access")))
        self.lock = deepcopy(MODULE["LOCK"])
        self.lock["inputs"] = deepcopy(self.inputs)
        self.enterContext(patch.dict(GLOBALS, {"LOCK": self.lock}))
        self.enterContext(patch.dict(RECIPES["EXPAND"], {
            "base_packages": lambda profile: profile,
            "verify_side": self.check_side,
        }))
        self.checked_profiles = []

    def check_side(self, profile, incoming):
        self.checked_profiles.append(profile)
        self.assertEqual(len(incoming), 1)
        self.assertEqual(incoming[0].id, MOD)
        self.assertEqual(len(incoming[0].recipes), 85)

    def profile(self, server=False):
        profile = self.root / ("server" if server else "client")
        mods = profile / "horizon-mods"
        mods.mkdir(parents=True)
        (mods / self.paths[VAST].name).write_bytes(self.paths[VAST].read_bytes())
        flags = profile / "horizon-mods.txt"
        flags.write_bytes(b"mod.other:true\nmod.vastcompressed:true")
        parent = profile if server else profile / "saves"
        packs = parent / "InfinityOutlandsPlus" / "datapacks"
        packs.mkdir(parents=True)
        return profile, mods / self.paths[MOD].name, packs / OVERLAY, flags

    def test_actual_converter_has_51_each_way_and_keeps_workshop_valor(self):
        payload, incoming = RECIPES["prepare"](*self.paths.values(), with_valor=False)
        self.assertEqual(len(incoming.recipes), 85)
        with ZipFile(BytesIO(payload)) as archive:
            self.assertEqual(len(archive.namelist()), 103)
            self.assertNotIn(RECIPES["VALOR_PATH"], archive.namelist())
            results = {}
            for name in archive.namelist():
                if name == "pack.mcmeta":
                    continue
                recipe = json.loads(archive.read(name))
                self.assertEqual(recipe["type"], "minecraft:stonecutting")
                self.assertEqual(recipe["result"]["count"], 1)
                results[recipe["ingredient"]] = recipe["result"]["id"]
            expected = dict(PEERS) | {right: left for left, right in PEERS}
            self.assertEqual(results, expected)
            for material in RECIPES["MATERIALS"]:
                name = f"data/compact_blocks/recipe/compact_{material}.json"
                self.assertEqual(json.loads(archive.read(name))["ingredient"], f"vastcompressed:{material}_1")
        workshop, _ = RECIPES["prepare"](*self.paths.values())
        with ZipFile(BytesIO(workshop)) as archive:
            self.assertEqual(len(archive.namelist()), 104)
            self.assertEqual(json.loads(archive.read(RECIPES["VALOR_PATH"])), RECIPES["VALOR"])

    def test_preflight_uses_reviewed_overlay_and_rejects_pin_or_hash_drift(self):
        payload, _ = MODULE["preflight"](self.cache)
        self.assertEqual(sha256(payload).hexdigest(), MODULE["LOCK"]["overlay"]["sha256"])
        self.lock["inputs"][MOD]["sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "pin differs from catalog"):
            MODULE["preflight"](self.cache)
        self.lock["inputs"][MOD] = self.inputs[MOD]
        self.lock["overlay"]["sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "ZIP differs from review"):
            MODULE["preflight"](self.cache)

    def test_stages_at_correct_client_and_server_paths_once(self):
        payload = MODULE["preflight"](self.cache)
        for server in (False, True):
            with self.subTest(server=server):
                profile, mod, datapack, flags = self.profile(server)
                prior = flags.read_bytes()
                MODULE["stage"](profile, payload, server=server)
                self.assertEqual(self.checked_profiles[-1], profile)
                self.assertEqual(mod.read_bytes(), self.paths[MOD].read_bytes())
                self.assertEqual(datapack.read_bytes(), payload[0])
                self.assertEqual(flags.read_bytes(), prior + b"\nmod.compact_blocks:true\n")
                with self.assertRaisesRegex(ValueError, "no Compact Blocks flag"):
                    MODULE["stage"](profile, payload, server=server)
                self.assertEqual(flags.read_bytes(), prior + b"\nmod.compact_blocks:true\n")

    def test_server_destination_with_parent_directory(self):
        profile, mod, datapack, flags = self.profile(server=True)
        target = self.cache / ".." / profile.name
        MODULE["stage"](target, MODULE["preflight"](self.cache), server=True)
        self.assertTrue(mod.is_file())
        self.assertTrue(datapack.is_file())

    def test_rejects_tampered_payload_installed_dependency_and_compact_source(self):
        payload = MODULE["preflight"](self.cache)
        profile, mod, datapack, flags = self.profile()
        prior = flags.read_bytes()
        with self.assertRaisesRegex(ValueError, "ZIP differs from review"):
            MODULE["stage"](profile, (payload[0] + b"tampered", payload[1]))
        installed = mod.with_name(self.paths[VAST].name)
        installed.write_bytes(b"tampered")
        with self.assertRaisesRegex(ValueError, "Unexpected installed VastCompressed"):
            MODULE["stage"](profile, payload)
        installed.write_bytes(self.paths[VAST].read_bytes())
        self.paths[MOD].write_bytes(b"tampered after preflight")
        with self.assertRaisesRegex(ValueError, "archive changed after preflight"):
            MODULE["stage"](profile, payload)
        self.assertFalse(mod.exists())
        self.assertFalse(datapack.exists())
        self.assertEqual(flags.read_bytes(), prior)

    def test_refuses_existing_world_and_does_not_overwrite_overlay(self):
        payload = MODULE["preflight"](self.cache)
        profile, mod, datapack, flags = self.profile()
        prior = flags.read_bytes()
        level = datapack.parent.parent / "level.dat"
        level.write_bytes(b"existing world")
        with self.assertRaisesRegex(ValueError, "fresh, local Outlands world"):
            MODULE["stage"](profile, payload)
        self.assertEqual(level.read_bytes(), b"existing world")
        level.unlink()
        datapack.write_bytes(b"existing datapack")
        with self.assertRaisesRegex(ValueError, "Already installed"):
            MODULE["stage"](profile, payload)
        self.assertEqual(datapack.read_bytes(), b"existing datapack")
        self.assertFalse(mod.exists())
        self.assertEqual(flags.read_bytes(), prior)

    def test_rolls_back_after_partial_flag_write(self):
        payload = MODULE["preflight"](self.cache)
        profile, mod, datapack, flags = self.profile()
        prior = flags.read_bytes()
        real_open = Path.open

        def failing_open(path, mode="r", *args, **kwargs):
            if path == flags and mode == "ab":
                with real_open(path, mode) as stream:
                    stream.write(b"\nmod.compact")
                raise OSError("Injected append failure")
            return real_open(path, mode, *args, **kwargs)

        with patch.object(Path, "open", failing_open):
            with self.assertRaisesRegex(OSError, "Injected append failure"):
                MODULE["stage"](profile, payload)
        self.assertFalse(mod.exists())
        self.assertFalse(datapack.exists())
        self.assertEqual(flags.read_bytes(), prior)
        self.assertEqual(mod.with_name(self.paths[VAST].name).read_bytes(), self.paths[VAST].read_bytes())
