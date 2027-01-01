from hashlib import sha256
import json
import re
import shutil
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
import tomllib
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import stage_atlas
from functional_drawer_models import ASSETS, DATA, DRAWER_IDS, NAMESPACE, VERSION


WORLD_DATA = f"data/{stage_atlas.MOD_ID}/datapacks/atlas_fixture/pack.mcmeta"


class StageAtlasTests(unittest.TestCase):
    def setUp(self):
        temporary = self.enterContext(TemporaryDirectory())
        self.work = Path(temporary)
        self.baseline = self.work / "original.hmod"
        self.pack = self.work / "max.hpack"
        self.output = self.work / "project"
        self.manifest = f"""id = "{stage_atlas.MOD_ID}"
version = "{stage_atlas.BASE_VERSION}"
side = "both"
capabilities = ["registries"]

[[jar]]
id = "fixture"
take = ["data/fixture/worldgen/feature/example.json"]

[wasm]
sha512 = "obsolete"
"""

    def write_pack(self, entries, storage=None, mekanism=None, ae2=None):
        with ZipFile(self.baseline, "w") as archive:
            for name, content in entries.items():
                archive.writestr(name, content)
        manifest = f"""id = "{stage_atlas.PACK_ID}"
version = "{stage_atlas.MAX_VERSION}"
[[mods]]
id = "{stage_atlas.MOD_ID}"
version = "{stage_atlas.BASE_VERSION}"
sha256 = "{stage_atlas.sha256(self.baseline)}"
"""
        for key, version, path in ((NAMESPACE, VERSION, storage), ("mekanism", "0.4.1", mekanism),
                                   ("ae2_horizon", "0.8.7-preview.13.3", ae2)):
            if path is None:
                continue
            manifest += f"""
[[mods]]
id = "{key}"
version = "{version}"
sha256 = "{stage_atlas.sha256(path)}"
"""
        with ZipFile(self.pack, "w") as archive:
            archive.writestr("horizon-modpack.toml", manifest)
        return patch.object(stage_atlas, "MAX_SHA256", stage_atlas.sha256(self.pack))

    def test_stage_preserves_payload_and_replaces_only_build_sources(self):
        local_data = b'{"pack":{"pack_format":1}}\n'
        with self.write_pack({
            stage_atlas.MANIFEST: self.manifest,
            WORLD_DATA: local_data,
            "src/lib.rs": b"parent source",
            "mod.wasm": b"old compiled binary",
            "uses.json": b"old generated hooks",
        }):
            self.assertEqual(stage_atlas.stage(self.pack, self.baseline, self.output), 1)
        expected_paths = {*stage_atlas.SOURCE_FILES, WORLD_DATA, stage_atlas.MANIFEST, "src/quests.rs"}
        self.assertEqual(
            {path.relative_to(self.output).as_posix() for path in self.output.rglob("*") if path.is_file()},
            expected_paths,
        )
        self.assertEqual((self.output / WORLD_DATA).read_bytes(), local_data)
        lock = tomllib.loads((self.output / "Cargo.lock").read_text("utf-8"))
        atlas, = (row for row in lock["package"] if row["name"] == "infinity-expedition-atlas")
        self.assertEqual(atlas["version"], stage_atlas.LEGACY_VERSION)
        world = (self.output / "src/world.rs").read_bytes()
        self.assertNotIn(b"ClientResources", world)
        self.assertEqual(world.count(b"\n"), world.count(b"\r\n"))
        self.assertFalse((self.output / stage_atlas.DRAWER_PACK).exists())
        self.assertEqual((self.output / "src/quests.rs").read_bytes(), stage_atlas.render())
        expected = tomllib.loads(self.manifest)
        del expected["wasm"]
        cargo = tomllib.loads((self.output / "Cargo.toml").read_text("utf-8"))
        self.assertEqual(cargo["package"]["version"], stage_atlas.LEGACY_VERSION)
        expected["version"] = stage_atlas.LEGACY_VERSION
        self.assertEqual(tomllib.loads((self.output / stage_atlas.MANIFEST).read_text("utf-8")), expected)

    def write_storage(self):
        storage = self.work / "storage.hmod"
        with ZipFile(storage, "w") as archive:
            archive.writestr("horizon-mod.toml", f'id = "{NAMESPACE}"\nversion = "{VERSION}"\n')
            archive.writestr(f"{DATA}/creative_tab/functional_storage.json", json.dumps({
                "items": [f"{NAMESPACE}:{item}" for item in sorted(DRAWER_IDS)]
            }))
            for item in sorted(DRAWER_IDS):
                archive.writestr(f"{DATA}/block/{item}.json", "{}")
                archive.writestr(f"{ASSETS}/models/block/{item}.json", "{}")
                archive.writestr(f"{ASSETS}/models/item/{item}.json", json.dumps({
                    "parent": f"{NAMESPACE}:block/{item}"
                }))
        return storage

    def test_drawers_are_nested_and_client_only(self):
        storage = self.write_storage()
        with self.write_pack({stage_atlas.MANIFEST: self.manifest}, storage), (
            self.assertRaisesRegex(ValueError, "pinned Functional Storage")
        ):
            stage_atlas.stage(self.pack, self.baseline, self.output, storage=self.baseline)
        self.assertFalse(self.output.exists())
        with self.write_pack({stage_atlas.MANIFEST: self.manifest}, storage):
            stage_atlas.stage(self.pack, self.baseline, self.output, storage=storage)

        draw = self.output / stage_atlas.DRAWER_PACK
        models = draw / ASSETS / "items"
        self.assertEqual({path.stem for path in models.glob("*.json")}, DRAWER_IDS)
        self.assertEqual((models / "oak_1.json").read_bytes(),
                         b'{"model":{"model":"functionalstorage:item/oak_1","type":"minecraft:model"}}')
        self.assertFalse((self.output / ASSETS).exists())
        self.assertEqual(json.loads((draw / "pack.mcmeta").read_bytes())["pack"]["min_format"], [104, 0])
        world = (self.output / "src/world.rs").read_bytes()
        self.assertIn(b"PackType::ClientResources {\n", world)
        self.assertIn(b"!= PackType::ServerData {\r\n", world)
        manifest = tomllib.loads((self.output / stage_atlas.MANIFEST).read_text("utf-8"))
        self.assertEqual(manifest["version"], "0.1.10")
        self.assertNotIn("namespaces", manifest)

    def test_mekanism_adds_only_loot_and_version_changes(self):
        storage = self.write_storage()
        mekanism = self.work / "mekanism.hmod"
        mekanism.write_bytes(b"pinned Mekanism fixture")
        current = self.work / "drawers"
        powah = f"{stage_atlas.POWAH_LOOT_PACK}/pack.mcmeta"
        table = "data/mekanism/loot_table/blocks/osmium_ore.json"
        generate = SimpleNamespace(declarations=lambda _: {table: b'{"pools":[]}', "pack.mcmeta": b"unused"})
        entries = {stage_atlas.MANIFEST: self.manifest, powah: b"original Powah metadata"}
        with self.write_pack(entries, storage, mekanism), patch.dict(sys.modules, {"mekanism_drops": generate}):
            stage_atlas.stage(self.pack, self.baseline, current, storage=storage)
            stage_atlas.stage(self.pack, self.baseline, self.output, storage=storage, mekanism=mekanism)

        new_table = f"{stage_atlas.POWAH_LOOT_PACK}/{table}"
        old_paths = {p.relative_to(current).as_posix() for p in current.rglob("*") if p.is_file()}
        new_paths = {p.relative_to(self.output).as_posix() for p in self.output.rglob("*") if p.is_file()}
        self.assertEqual(new_paths - old_paths, {new_table})
        self.assertEqual((self.output / new_table).read_bytes(), b'{"pools":[]}')
        for path in old_paths:
            before = (current / path).read_bytes()
            after = (self.output / path).read_bytes()
            if path in {"Cargo.toml", "Cargo.lock", stage_atlas.MANIFEST}:
                before = before.replace(b'version = "0.1.10"', b'version = "0.1.11"')
            self.assertEqual(before, after, path)

    def test_mekanism_requires_drawers_and_exact_pin(self):
        storage = self.write_storage()
        mekanism = self.work / "mekanism.hmod"
        mekanism.write_bytes(b"pinned Mekanism fixture")
        with self.assertRaisesRegex(ValueError, "--mekanism requires --drawers"):
            stage_atlas.stage(self.pack, self.baseline, self.output, mekanism=mekanism)
        with self.write_pack({stage_atlas.MANIFEST: self.manifest}, storage, mekanism):
            mekanism.write_bytes(b"different Mekanism bytes")
            with patch.dict(sys.modules, {"mekanism_drops": SimpleNamespace(declarations=None)}):
                with self.assertRaisesRegex(ValueError, "pinned Mekanism"):
                    stage_atlas.stage(self.pack, self.baseline, self.output, storage=storage, mekanism=mekanism)
        self.assertFalse(self.output.exists())

    def test_ae2_adds_loot_to_the_existing_server_pack(self):
        storage = self.write_storage()
        mekanism = self.work / "mekanism.hmod"
        mekanism.write_bytes(b"pinned Mekanism fixture")
        ae2 = self.work / "ae2.hmod"
        ae2.write_bytes(b"pinned AE2 fixture")
        previous = self.work / "mekanism-build"
        root = stage_atlas.POWAH_LOOT_PACK
        mek_table = "data/mekanism/loot_table/blocks/osmium_ore.json"
        ae_table = "data/ae2/loot_table/blocks/drive.json"
        modules = {
            "mekanism_drops": SimpleNamespace(declarations=lambda _: {mek_table: b"ore drop"}),
            "ae2_drops": SimpleNamespace(declarations=lambda _: {ae_table: b"self drop", "pack.mcmeta": b"ignored"}),
        }
        entries = {stage_atlas.MANIFEST: self.manifest, f"{root}/pack.mcmeta": b"original Powah metadata"}
        with self.write_pack(entries, storage, mekanism, ae2), patch.dict(sys.modules, modules):
            stage_atlas.stage(self.pack, self.baseline, previous, storage=storage, mekanism=mekanism)
            stage_atlas.stage(self.pack, self.baseline, self.output, storage=storage, mekanism=mekanism, ae2=ae2)

        old = {p.relative_to(previous).as_posix() for p in previous.rglob("*") if p.is_file()}
        new = {p.relative_to(self.output).as_posix() for p in self.output.rglob("*") if p.is_file()}
        self.assertEqual(new, old | {f"{root}/{ae_table}"})
        self.assertEqual((self.output / root / ae_table).read_bytes(), b"self drop")
        for path in old:
            before = (previous / path).read_bytes()
            if path in {"Cargo.toml", "Cargo.lock"}:
                newline = b"\r\n" if path == "Cargo.toml" else b"\n"
                package = b'name = "infinity-expedition-atlas"' + newline
                before = before.replace(package + b'version = "0.1.11"', package + b'version = "0.1.12"')
            elif path == stage_atlas.MANIFEST:
                before = before.replace(b'version = "0.1.11"\n', b'version = "0.1.12"\n', 1)
            self.assertEqual(before, (self.output / path).read_bytes(), path)

    def test_ae2_requires_both_inputs_and_the_exact_pin(self):
        storage = self.write_storage()
        mekanism = self.work / "mekanism.hmod"
        mekanism.write_bytes(b"pinned Mekanism fixture")
        ae2 = self.work / "ae2.hmod"
        ae2.write_bytes(b"pinned AE2 fixture")
        for flags in ({}, {"storage": storage}, {"mekanism": mekanism}):
            with self.assertRaisesRegex(ValueError, "--ae2 requires --mekanism and --drawers"):
                stage_atlas.stage(self.pack, self.baseline, self.output, ae2=ae2, **flags)
        entries = {stage_atlas.MANIFEST: self.manifest,
                   f"{stage_atlas.POWAH_LOOT_PACK}/pack.mcmeta": b"original Powah metadata"}
        modules = {"mekanism_drops": SimpleNamespace(declarations=lambda _: {}),
                   "ae2_drops": SimpleNamespace(declarations=None)}
        with self.write_pack(entries, storage, mekanism, ae2), patch.dict(sys.modules, modules):
            ae2.write_bytes(b"different AE2 bytes")
            with self.assertRaisesRegex(ValueError, "pinned AE2"):
                stage_atlas.stage(self.pack, self.baseline, self.output, storage=storage, mekanism=mekanism, ae2=ae2)
        self.assertFalse(self.output.exists())

    def test_trail_adds_only_opt_in_rust_and_versions(self):
        storage = self.write_storage()
        mekanism = self.work / "mekanism.hmod"
        mekanism.write_bytes(b"pinned Mekanism fixture")
        ae2 = self.work / "ae2.hmod"
        ae2.write_bytes(b"pinned AE2 fixture")
        flags = {"storage": storage, "mekanism": mekanism, "ae2": ae2}
        for missing in flags:
            with self.subTest(missing=missing), self.assertRaisesRegex(ValueError, "--trail requires"):
                stage_atlas.stage(self.pack, self.baseline, self.output, trail=True,
                                  **{key: value for key, value in flags.items() if key != missing})

        source = self.work / "source"
        shutil.copytree(stage_atlas.SOURCE, source)
        main_source = source / "src/lib.rs"
        main_source.write_bytes(b'mod trail;\n')
        module = source / stage_atlas.TRAIL_SOURCE
        module.write_bytes(b'pub fn show() {}\n')
        previous = self.work / "old"
        reproduced = self.work / "reproduced"
        ritual_output = self.work / "ritual"
        with self.assertRaisesRegex(ValueError, "--ritual requires --trail"):
            stage_atlas.stage(self.pack, self.baseline, ritual_output, ritual=True, **flags)
        self.assertFalse(ritual_output.exists())
        entries = {stage_atlas.MANIFEST: self.manifest,
                   f"{stage_atlas.POWAH_LOOT_PACK}/pack.mcmeta": b"original Powah metadata"}
        modules = {key: SimpleNamespace(declarations=lambda _: {}) for key in ("mekanism_drops", "ae2_drops")}
        with (
            self.write_pack(entries, storage, mekanism, ae2),
            patch.dict(sys.modules, modules),
            patch.object(stage_atlas, "SOURCE", source),
            patch.object(stage_atlas, "render", side_effect=lambda trail=False: b"trail quests" if trail else b"quests"),
        ):
            stage_atlas.stage(self.pack, self.baseline, previous, **flags)
            with self.assertRaisesRegex(ValueError, "paired Trail source markers"):
                stage_atlas.stage(self.pack, self.baseline, self.output, trail=True, **flags)
            self.assertFalse(self.output.exists())
            main_source.write_bytes(
                b'mod trail;\n    // ATLAS_TRAIL_BEGIN\nfn badge() {}\n    // ATLAS_TRAIL_END\n'
            )
            stage_atlas.stage(self.pack, self.baseline, reproduced, **flags)
            stage_atlas.stage(self.pack, self.baseline, self.output, trail=True, **flags)
            with self.assertRaisesRegex(ValueError, "paired Ritual source markers"):
                stage_atlas.stage(self.pack, self.baseline, ritual_output, trail=True, ritual=True, **flags)
            self.assertFalse(ritual_output.exists())
            with main_source.open("ab") as handle:
                handle.write(b"// ATLAS_RITUAL_BEGIN\nmod ritual;\n// ATLAS_RITUAL_END\n")
            with_ritual_markers = self.work / "trail-reproduced"
            stage_atlas.stage(self.pack, self.baseline, with_ritual_markers, trail=True, **flags)
            stage_atlas.stage(self.pack, self.baseline, ritual_output, trail=True, ritual=True, **flags)

        def tree(folder):
            return {p.relative_to(folder).as_posix(): p.read_bytes() for p in folder.rglob("*") if p.is_file()}

        before = tree(previous)
        self.assertEqual(tree(reproduced), before)
        after = tree(self.output)
        self.assertEqual(after.pop(stage_atlas.TRAIL_SOURCE), module.read_bytes())
        self.assertEqual(after.pop("src/lib.rs"), before.pop("src/lib.rs") + b"fn badge() {}\r\n")
        self.assertEqual(after["src/quests.rs"], b"trail quests")
        self.assertEqual(before["src/quests.rs"], b"quests")
        before["src/quests.rs"] = b"trail quests"
        for path in (stage_atlas.MANIFEST, "Cargo.toml", "Cargo.lock"):
            before[path] = before[path].replace(b'version = "0.1.12"', b'version = "0.1.13"', 1)
        self.assertEqual(after, before)
        trail = tree(self.output)
        self.assertEqual(tree(with_ritual_markers), trail)
        ritual = tree(ritual_output)
        self.assertEqual(sha256(ritual.pop(stage_atlas.RITUAL_SOURCE)).hexdigest(),
                         "715495dee3cc573bd6d8daef0659e4e1c4c1cc6882937308ba5b88b51c83794b")
        trail["src/lib.rs"] += b"mod ritual;\r\n"
        for path in (stage_atlas.MANIFEST, "Cargo.toml", "Cargo.lock"):
            trail[path] = trail[path].replace(b'version = "0.1.13"', b'version = "0.1.15"', 1)
        self.assertEqual(ritual, trail)

    def test_coop_is_opt_in_and_historical_game_sources_stay_exact(self):
        with self.assertRaisesRegex(ValueError, "--coop requires --ritual"):
            stage_atlas.stage(self.pack, self.baseline, self.output, coop=True)
        # The .38 package and the independently staged .39 build must both be reproducible.
        expected = {
            "0.1.15": ("7d0a3088a2819daff461f5a2868399ad9f076140422fdec061f8e156950ffed1",
                       "715495dee3cc573bd6d8daef0659e4e1c4c1cc6882937308ba5b88b51c83794b"),
            "0.1.16": ("90936ac5b07962e61f94b134ccedd5ec5e1b40a7c3e7f52ca75b50758b4e9591",
                       "64dd8115b269e2d1a2172b09fa6bcc9c6faac96c8641b4364f77012811ff5fa1"),
        }
        cargo = tomllib.loads((stage_atlas.SOURCE / "Cargo.toml").read_text(encoding="utf-8"))
        for version, hashes in expected.items():
            for name, digest in zip(("src/lib.rs", stage_atlas.RITUAL_SOURCE), hashes):
                with self.subTest(version=version, name=name):
                    data = stage_atlas.source_bytes(
                        name, cargo["package"]["version"], version, drawers=True, trail=True, ritual=True,
                    )
                    self.assertEqual(sha256(data).hexdigest(), digest)
                    self.assertNotIn(b"ATLAS_COOP_", data)

    def test_ritual_board_matches_the_browser_block_positions(self):
        source = (stage_atlas.SOURCE / stage_atlas.RITUAL_SOURCE).read_text(encoding="utf-8")
        browser = (stage_atlas.SOURCE.parent / "atlas-foliot.js").read_text(encoding="utf-8")
        game_board = re.findall(r'"([GCWBTDH.]{9})"', source)
        browser_board = re.findall(r"'([GCWBTDH.]{9})'", browser)
        self.assertEqual(game_board, browser_board)
        self.assertEqual(len(game_board), 9)
        board = "".join(game_board)
        self.assertEqual({token: board.count(token) for token in "GCWBTDH"},
                         {"G": 1, "C": 4, "W": 24, "B": 1, "T": 1, "D": 1, "H": 1})
        self.assertEqual(board[40], "G")
        quests = stage_atlas.render(trail=True).decode("utf-8")
        self.assertIn('id: "manual:arcane_network"', quests)
        self.assertIn('quest == "manual:arcane_network"', source)

    def test_crusher_uses_the_same_four_ingots_on_both_maps(self):
        source = (stage_atlas.SOURCE / stage_atlas.RITUAL_SOURCE).read_text(encoding="utf-8")
        browser = (stage_atlas.SOURCE.parent / "atlas-foliot.js").read_text(encoding="utf-8")
        expected = {"B": "iron", "T": "gold", "D": "copper", "H": "silver"}
        self.assertEqual(dict(re.findall(r'''\(b'([BTDH])', "[A-Z][a-z]", "Bowl \+ (\w+) ingot"''', source)), expected)
        self.assertEqual(dict(re.findall(r'''([BTDH]):\['[a-z_]+','(\w+) Ingot'\]''', browser)), {k: v.title() for k, v in expected.items()})
        self.assertIn("Page::JanitorDiagram, Page::CrusherDiagram, Page::CrusherGuide", source)

    def test_stage_rejects_different_parent_or_baseline(self):
        pin = self.write_pack({stage_atlas.MANIFEST: self.manifest})
        with self.assertRaisesRegex(ValueError, "pack archive"):
            stage_atlas.stage(self.pack, self.baseline, self.output)

        with ZipFile(self.baseline, "a") as archive:
            archive.writestr("data/fixture/new.json", "{}")
        with pin, self.assertRaisesRegex(ValueError, "pinned"):
            stage_atlas.stage(self.pack, self.baseline, self.output)
        self.assertFalse(self.output.exists())

    def test_stage_preserves_existing_destination(self):
        self.output.mkdir()
        sentinel = self.output / "existing.txt"
        sentinel.write_bytes(b"existing")
        with self.write_pack({stage_atlas.MANIFEST: self.manifest}):
            with self.assertRaises(FileExistsError):
                stage_atlas.stage(self.pack, self.baseline, self.output)
        self.assertEqual(sentinel.read_bytes(), b"existing")

    def test_failed_stage_leaves_no_output(self):
        with self.write_pack({stage_atlas.MANIFEST: self.manifest, "data/../outside": b"payload"}):
            with self.assertRaisesRegex(ValueError, "Unsafe"):
                stage_atlas.stage(self.pack, self.baseline, self.output)
        self.assertFalse(self.output.exists())
        self.assertFalse(list(self.work.glob(".atlas-stage-*")))


if __name__ == "__main__":
    unittest.main()
