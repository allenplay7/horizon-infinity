"""Replay checks on the saved workshop records without redistributing the mod archives."""
from collections import Counter
import json
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class SpiritHallTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = json.loads((ROOT / "tests/max-spirit-hall.json").read_bytes())

    def test_workshop_kept_its_mod_list_inventory_and_rewards(self):
        run = self.report
        lock = json.loads((ROOT / "registry/max-occultism-art-trial.json").read_bytes())
        self.assertEqual((run["sha256"], run["version"]), (lock["sha256"], lock["version"]))
        self.assertEqual((run["saved_mods"], run["native"], run["native_exclusions"]), (119, 33, []))
        self.assertTrue(run["kit_retained"])
        self.assertEqual((run["advancements"], run["claims"]), (22, 100))
        self.assertEqual([p["xp"] for p in run["player"]], [199, 200, 200, 200])
        self.assertEqual([p["phase"] for p in run["player"]], ["craft", "craft", "reopen", "reopen"])

    def test_smelted_materials_and_silver_equipment(self):
        run = self.report
        rows = run["smelted"]
        self.assertEqual(len(rows), 4)
        for index, metal in enumerate(("copper", "iron", "gold")):
            row = rows[index]
            self.assertEqual(row["source"], f"occultism:{metal}_dust")
            self.assertEqual(row["recipe"], f"infinity_occultism_dusts:{metal}_ingot_from_occultism_dust")
            self.assertEqual(row["result"], f"minecraft:{metal}_ingot")
            self.assertEqual(row["count"], 1)
            self.assertEqual(run["after_reload"]["silver"][row["result"]], 1)
            self.assertEqual(run["after_reload"]["dusts"][row["source"]], 1)
        silver = rows[3]
        self.assertEqual((silver["source"], silver["result"], silver["count"]),
                         ("occultism:raw_silver", "occultism:silver_ingot", 2))
        self.assertEqual(run["after_reload"]["silver"]["occultism:silver_sword"], 1)

    def test_ritual_cards_match_actual_grid_outputs(self):
        run = self.report
        recipes = json.loads((ROOT / "progression/atlas-recipes.json").read_bytes())["arcane_network"]
        expected = Counter(r["result"] for r in recipes)
        expected["occultism:sacrificial_bowl"] += 4
        expected["occultism:silver_sword"] += 1
        self.assertEqual(Counter(run["crafted"]), expected)
        supplies = run["after_reload"]["binding"]
        self.assertEqual(supplies, {"occultism:book_of_binding_bound_foliot": 1, "occultism:brush": 1,
                                    "occultism:chalk_white_impure": 1, "occultism:dictionary_of_spirits": 1,
                                    "occultism:golden_sacrificial_bowl": 1, "occultism:sacrificial_bowl": 4})
