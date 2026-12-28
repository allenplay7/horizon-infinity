"""Exercise the offline Max repairs on small local synthetic archives."""
from io import BytesIO
import json
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
import tomllib
import unittest
from unittest.mock import patch
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
TOOL = runpy.run_path(str(ROOT / "tools/max_content.py"))
STAGE = TOOL["stage"]
GLOBALS = STAGE.__globals__


def source_bytes(key):
    data = BytesIO()
    with ZipFile(data, "w") as z:
        z.writestr("horizon-mod.toml", f'id = "{key}"\nversion = "1.0.0"\n')
        z.writestr("LICENSE", b"example")
        if key in TOOL["POOLS"]:
            for n in range(TOOL["POOLS"][key]):
                pool = {"elements": [{"weight": 1000, "element": {"location": "test:one"}},
                                     {"weight": 2, "element": {"location": "test:two"}}]}
                z.writestr(f"data/{key}/worldgen/template_pool/sample/{n}.json", json.dumps(pool))
        if key == "repurposed_structures":
            for variant in ("warped", "crimson"):
                block = f"minecraft:{variant}_fungus"
                pred = {"type": "minecraft:would_survive", "state": {"Name": block}}
                path = f"data/{key}/worldgen/placed_feature/huge_{variant}_fungus.json"
                z.writestr(path, json.dumps({"feature": block, "placement": [{"predicate": pred}]}))
        if key == "regions_unexplored":
            for path, (doc, _) in TOOL["NOISE"]["NOISES"].items():
                z.writestr(path, json.dumps(doc))
            for path, doc in TOOL["RECIPES"]["CHANGES"].items():
                z.writestr(path, json.dumps({"result": doc["result"]}))
        if key == "cratedelight":
            for provider, rows in TOOL["OPTIONAL"].items():
                for recipe in rows:
                    z.writestr(f"data/cratedelight/recipe/{recipe}.json",
                               json.dumps({"ingredients": [provider + ":item"]}))
            z.writestr("data/cratedelight/recipe/apple_crate.json", b"{}")
    return data.getvalue()


class MaxContentTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.source, self.target = root / "original", root / "new"
        self.mods = self.source / "horizon-mods"
        self.mods.mkdir(parents=True)
        self.files = {}
        for key in TOOL["TARGETS"] | {"extra", "inventory_hud_next", "infinity_workshop"}:
            self.files[key] = source_bytes(key)
            (self.mods / f"{key}.hmod").write_bytes(self.files[key])
        self.flags = self.source / "horizon-mods.txt"
        self.flags.write_text("".join(f"mod.{k}:true\n" for k in sorted(self.files)), encoding="utf8")
        (self.source / "saves").mkdir()
        (self.source / "saves/level.dat").write_bytes(b"private")
        pins = {key: TOOL["digest"](self.files[key]) for key in TOOL["TARGETS"]}
        replacement = patch.dict(GLOBALS, locked_pins=lambda: pins)
        replacement.start()
        self.addCleanup(replacement.stop)

    def test_local_edits_keep_all_mods_and_leave_source_and_saves_alone(self):
        result = STAGE(self.source, self.target)
        self.assertEqual(result, STAGE(self.source, self.target, check=True))
        self.assertEqual(set(result["mods"]), set(self.files))
        self.assertFalse((self.target / "saves").exists())
        self.assertEqual((self.source / "saves/level.dat").read_bytes(), b"private")
        for key, data in self.files.items():
            self.assertEqual((self.mods / f"{key}.hmod").read_bytes(), data)
            output = self.target / "horizon-mods" / f"{key}.hmod"
            self.assertFalse(output.samefile(self.mods / output.name))
            if key not in TOOL["TARGETS"]:
                self.assertEqual(output.read_bytes(), data)
            with ZipFile(output) as z:
                self.assertEqual(z.read("LICENSE"), b"example")
                meta = tomllib.loads(z.read("horizon-mod.toml").decode())
                self.assertEqual(meta["id"], key)
                if key in TOOL["TARGETS"]:
                    self.assertIn("+max.", meta["version"])
        self.assertEqual(len(result["mods"]["cratedelight"]["omitted"]), 8)
        with ZipFile(self.target / "horizon-mods/cratedelight.hmod") as z:
            self.assertEqual(z.read("data/cratedelight/recipe/apple_crate.json"), b"{}")
        with ZipFile(self.target / "horizon-mods/regions_unexplored.hmod") as z:
            model = TOOL["MODEL"]
            self.assertEqual(json.loads(z.read(model["CRYSTALITE"])), model["CRYSTAL_MODEL"])
            for path, (_, expected) in TOOL["NOISE"]["NOISES"].items():
                self.assertEqual(json.loads(z.read(path)), expected)
            for path, expected in TOOL["RECIPES"]["CHANGES"].items():
                self.assertEqual(json.loads(z.read(path)), expected)
        settings = self.target / "horizon-mods/.horizon-mod-data/inventory_hud_next"
        self.assertEqual(json.loads((settings / "inv_offset_y").read_bytes()), -84)

    def test_overlap_is_split_without_changing_relative_pool_weights(self):
        result = STAGE(self.source, self.target)
        for key, count in TOOL["POOLS"].items():
            repaired = [name for name in result["mods"][key]["replaced"] if "/template_pool/" in name]
            self.assertEqual(len(repaired), count)
            with ZipFile(self.target / "horizon-mods" / (key + ".hmod")) as z:
                for name in repaired:
                    rows = json.loads(z.read(name))["elements"]
                    self.assertTrue(all(1 <= item["weight"] <= 150 for item in rows))
                    for location, expected in (("test:one", 1000), ("test:two", 2)):
                        self.assertEqual(sum(r["weight"] for r in rows
                                             if r["element"]["location"] == location), expected)

    def test_fungus_predicates_reference_the_same_species(self):
        STAGE(self.source, self.target)
        with ZipFile(self.target / "horizon-mods/repurposed_structures.hmod") as archive:
            for species in ("warped", "crimson"):
                path = f"data/repurposed_structures/worldgen/placed_feature/huge_{species}_fungus.json"
                doc = json.loads(archive.read(path))
                self.assertEqual(doc["feature"], f"minecraft:{species}_fungus")
                self.assertEqual(doc["placement"][0]["predicate"]["state"], {"id": doc["feature"]})

    def test_native_providers_keep_every_crate_exchange(self):
        STAGE(self.source, self.target, edition="workshop")
        self.assertEqual((self.target / "horizon-mods/cratedelight.hmod").read_bytes(),
                         self.files["cratedelight"])
        STAGE(self.source, self.target, edition="workshop", check=True)

    def test_each_food_provider_is_checked_separately(self):
        for providers, count in [({"farmersdelight"}, 6), ({"expandeddelight"}, 2)]:
            with self.subTest(providers=providers):
                _, details = TOOL["repaired"]("cratedelight", self.files["cratedelight"], providers)
                self.assertEqual(len(details["omitted"]), count)

    def test_unreviewed_file_fails_before_publication(self):
        file = self.mods / "regions_unexplored.hmod"
        file.write_bytes(file.read_bytes() + b"modified")
        with self.assertRaisesRegex(ValueError, "exact published"):
            STAGE(self.source, self.target)
        self.assertFalse(self.target.exists())

    def test_refuses_overlap_and_existing_destination(self):
        with self.assertRaisesRegex(ValueError, "separate profile"):
            STAGE(self.source, self.source / "client")
        self.target.mkdir()
        with self.assertRaisesRegex(ValueError, "existing destination"):
            STAGE(self.source, self.target)

    def test_receipt_and_untouched_mod_tampering_are_detected(self):
        STAGE(self.source, self.target)
        proof = self.target / TOOL["RECEIPT"]
        original = proof.read_bytes()
        proof.write_bytes(b"{}")
        with self.assertRaisesRegex(ValueError, "receipt mismatch"):
            STAGE(self.source, self.target, check=True)
        proof.write_bytes(original)
        extra = self.target / "horizon-mods/extra.hmod"
        extra.write_bytes(extra.read_bytes() + b"modified")
        with self.assertRaisesRegex(ValueError, "mismatch for extra"):
            STAGE(self.source, self.target, check=True)

    def test_disabled_required_archive_refused(self):
        self.flags.write_text(self.flags.read_text().replace("cratedelight:true", "cratedelight:false"))
        with self.assertRaisesRegex(ValueError, "Missing enabled"):
            STAGE(self.source, self.target)
