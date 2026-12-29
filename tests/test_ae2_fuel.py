import json
from pathlib import Path
import runpy
import unittest


ROOT = Path(__file__).resolve().parents[1]
TRIAL = runpy.run_path(str(ROOT / "tools/max_registry_trial.py"))
REPORT = json.loads((ROOT / "tests/max-ae2-fuel.json").read_bytes())


class FuelTests(unittest.TestCase):
    def test_compatible_upgrade(self):
        lock = TRIAL["ae2_fuel_lock"]()
        self.assertEqual((REPORT["version"], REPORT["sha256"]), (lock["version"], lock["sha256"]))
        self.assertEqual(REPORT["ae2"], lock["ae2"]["version"])
        self.assertEqual((REPORT["unchanged_pins"], REPORT["saved_mods"]), (111, 119))
        cli = REPORT["stock_launcher"]
        self.assertEqual((cli["verified"], cli["reimported"], cli["native_held"]), (119, 119, 33))
        self.assertEqual(len(set(cli["editions"])), 3)
        previous = json.loads((ROOT / "tests/max-trail-guide.json").read_bytes())
        for k in ["level_after_restart", "sword", "personal_claims"]:
            self.assertEqual(REPORT[k], previous[k])
        self.assertEqual(REPORT["milestones"], previous["checkpoints"][-1]["milestones"])

    def test_complete_fuel_matrix(self):
        expected = {"ae2:" + Path(k).stem for k in TRIAL["AE2_FUEL_MEMBERS"]}
        self.assertEqual(len(expected), 17)
        positive = {"minecraft:coal", "minecraft:barrel", "minecraft:stick", "minecraft:oak_planks"}
        rows = REPORT["fuel"]
        self.assertCountEqual([row["item"] for row in rows], expected | positive | {"minecraft:diamond"})
        self.assertEqual({row["item"] for row in rows if row["accepted"]}, positive)
        self.assertTrue(all(row["returned"] and row["count"] > 0 for row in rows))
        samples = {"ae2:1k_crafting_storage", "ae2:charged_staff", "minecraft:diamond", "minecraft:coal", "minecraft:stick"}
        repeat = REPORT["after_restart"]
        self.assertCountEqual([row["item"] for row in repeat], samples)
        self.assertCountEqual(repeat, [row for row in rows if row["item"] in samples])
        first = next(row for row in repeat if row["item"] == "ae2:1k_crafting_storage")
        self.assertEqual(first["count"], 2)
