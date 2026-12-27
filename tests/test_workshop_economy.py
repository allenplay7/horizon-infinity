"""Verify the active Workshop recipe model and its packaged silver repair."""
import hashlib
from io import BytesIO
import json
import os
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
TOOL = runpy.run_path(str(ROOT / "tools/check-workshop-economy.py"))
SILVER = runpy.run_path(str(ROOT / "tools/workshop-silver.py"))
PIN = json.loads((ROOT / "pack/workshop-silver.json").read_bytes())
REPORT = json.loads((ROOT / "tests/workshop-economy.json").read_bytes())
CACHE = Path(os.getenv("INFINITY_CACHE", ROOT / ".cache"))
REGIONS = CACHE / "regions_unexplored.hmod"
ORES = CACHE / "vastores-0.4.1.hmod"


def parsed(name, inputs, pattern=None):
    row = {"type": "crafting_shapeless", "ingredients": inputs, "result": name}
    if pattern:
        row = {"type": "crafting_shaped", "key": inputs, "pattern": pattern, "result": name}
    result, status = TOOL["E"]["parse_recipe"](name, "fixture", row, set())
    assert status == "active"
    return result


class WorkshopEconomyTests(unittest.TestCase):
    def test_concrete_overlap_matching_and_mirroring(self):
        tags = {"c:metal": {"m:a", "m:b"}}
        mixed = parsed("m:1", ["#c:metal", "m:a"])
        same = parsed("m:2", {"X": "m:a", "Y": "m:b"}, ["YX"])
        vertical = parsed("m:3", {"A": "m:a", "B": "m:b"}, ["A", "B"])
        horizontal = parsed("m:4", {"A": "#c:metal", "B": "m:b"}, ["AB"])
        incompatible = parsed("m:5", ["m:b", "m:b"])
        pairs = TOOL["shared_inputs"]([mixed, same, vertical, horizontal, incompatible], tags)
        self.assertEqual({tuple(p["recipes"]) for p in pairs},
                         {("m:1", "m:2"), ("m:1", "m:3"), ("m:1", "m:4"), ("m:2", "m:4"), ("m:4", "m:5")})
        self.assertEqual(pairs[0]["items"], {"m:a": 1, "m:b": 1})
        self.assertFalse(TOOL["shared_inputs"]([mixed, same], {}))

    def test_saved_order_wins_before_conditions(self):
        path = "data/m/recipe/part.json"
        with tempfile.TemporaryDirectory() as tmp:
            world = Path(tmp)
            packs = world / "datapacks"
            packs.mkdir()
            pins = {}
            for name in ("first.zip", "last.zip"):
                row = {"type": "crafting_shapeless", "ingredients": ["m:a"], "result": "m:b"}
                if name == "first.zip":
                    row["neoforge:conditions"] = [{"type": "neoforge:mod_loaded", "modid": "absent"}]
                with ZipFile(packs / name, "w") as archive:
                    archive.writestr("pack.mcmeta", "{}")
                    archive.writestr(path, json.dumps(row))
                pins[name] = hashlib.sha256((packs / name).read_bytes()).hexdigest()
            saved = ["vanilla", "file/last.zip", "file/first.zip"]
            with patch.dict(TOOL["WORLD"], world_packs=lambda _: saved):
                ordered = TOOL["ordered_zips"](world, pins)
                docs, replaced = TOOL["layer_world"]([], ordered)
                self.assertEqual(replaced, {"first.zip": 1})
                self.assertEqual(TOOL["analyze"](docs, set(), {})["recipes_checked"], 0)
                saved.pop()
                with self.assertRaisesRegex(ValueError, "every Workshop"):
                    TOOL["ordered_zips"](world, pins)

    def test_unmodeled_layers_do_not_get_a_clean_report(self):
        tag = "data/c/tags/item/gems/ruby.json"
        with self.assertRaisesRegex(ValueError, "replacement"):
            TOOL["layer_world"]([("test", tag, {"replace": True, "values": []})], [])
        with self.assertRaisesRegex(ValueError, "condition"):
            TOOL["analyze"]([("test", tag, {"conditions": ["custom"]})], set(), {})
        with self.assertRaisesRegex(ValueError, "Ambiguous"):
            path = "data/m/recipe/part.json"
            TOOL["layer_world"]([("a", path, {}), ("b", path, {"result": "other"})], [])

    @unittest.skipUnless(REGIONS.is_file() and ORES.is_file(), "needs the two pinned archive inputs")
    def test_seven_changes_preserve_all_other_recipe_properties(self):
        generate = runpy.run_path(str(ROOT / "integrations/recipes/resolve-regions.py"))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / PIN["file"]
            generate["write"](REGIONS, path)
            before = path.read_bytes()
        SILVER["verify_inputs"](ORES.read_bytes())
        after = SILVER["payload"](before)
        self.assertEqual(hashlib.sha256(after).hexdigest(), PIN["sha256"])
        with ZipFile(BytesIO(before)) as old, ZipFile(BytesIO(after)) as new:
            self.assertEqual(set(new.namelist()) - set(old.namelist()), set(SILVER["recipes"]()))
            for path in generate["CHANGES"]:
                self.assertEqual(new.read(path), old.read(path))
        with self.assertRaises(ValueError):
            SILVER["payload"](after)

    @unittest.skipUnless(all(os.getenv(k) for k in ("INFINITY_WORKSHOP_INSTANCE", "INFINITY_ECONOMY_JAR",
                                                   "INFINITY_ECONOMY_TAGS")), "needs stopped Workshop and vanilla inputs")
    def test_stopped_workshop_report(self):
        client, vanilla, tags = (Path(os.environ[k]) for k in (
            "INFINITY_WORKSHOP_INSTANCE", "INFINITY_ECONOMY_JAR", "INFINITY_ECONOMY_TAGS"))
        self.assertEqual(TOOL["audit"](client, vanilla, tags), REPORT)

    def test_report_matches_world_revision(self):
        self.assertEqual(REPORT["world_packs"][PIN["file"]], PIN["sha256"])
        self.assertEqual(REPORT["filters"]["swap_rules"], 260)
        self.assertFalse(REPORT["filters"]["skipped_rules"])
        self.assertFalse(REPORT["conversion_check"]["positive_gain_circuits"])
        self.assertFalse(REPORT["exact_input_conflicts"])
        self.assertEqual(len(REPORT["shared_inputs"]), 14)
