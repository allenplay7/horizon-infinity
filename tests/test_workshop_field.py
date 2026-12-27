"""Regression checks for the paired Inferium and wheat run."""
from copy import deepcopy
import json
from pathlib import Path
import runpy
import unittest

ROOT = Path(__file__).resolve().parents[1]
FIELD = runpy.run_path(str(ROOT / "integrations/agriculture/check_field.py"))
RUN = json.loads((ROOT / "tests/workshop-field.json").read_bytes())


class WorkshopField(unittest.TestCase):
    def test_default_ticks_and_both_crops(self):
        self.assertEqual(RUN["random_tick_speed"], 3)
        result = FIELD["summarize"](RUN["start"], RUN["samples"])
        self.assertEqual(result, RUN["summary"])
        for crop in ("inferium", "wheat"):
            first = result[crop]["intervals"]["1"]
            half = result[crop]["intervals"]["18"]
            self.assertGreaterEqual(result[crop]["ripe"], 18)
            self.assertLess(first[1], half[0])

    def test_seed_recipe_and_replant(self):
        crop = RUN["harvest"]
        self.assertEqual(crop["essence"], crop["plants"])
        slots = {row["slot"]: (row["item"], row["count"]) for row in crop["table"]}
        seed = "mysticalagriculture:inferium_seeds"
        self.assertEqual(slots[4], (seed, crop["plants"]))
        for slot in range(100, 109):
            ingredient = "minecraft:wheat_seeds" if slot == 104 else "mysticalagriculture:inferium_essence"
            self.assertEqual(slots[slot], (ingredient, 1))
        self.assertEqual(slots[200], (seed, 1))
        self.assertEqual(crop["remaining"], slots[4][1] + slots[200][1] - 1)
        self.assertEqual(crop["planted"], "mysticalagriculture:inferium_crop[age=0]")
        self.assertEqual(crop["remaining"], crop["after_restart"])
        self.assertRegex(crop["rejoined"], r"^mysticalagriculture:inferium_crop\[age=[0-7]\]$")

    def test_bad_samples(self):
        for field, replacement in [("tick", RUN["start"]), ("inferium", "1" * 35),
                                   ("wheat", "8" * 36), ("inferium", "0" * 36)]:
            with self.subTest(field=field, replacement=replacement):
                records = deepcopy(RUN["samples"])
                records[-1][field] = replacement
                with self.assertRaises(ValueError):
                    FIELD["summarize"](RUN["start"], records)

    def test_checked_layout(self):
        ground = {"minecraft:farmland": 80, "minecraft:water": 1}
        plots = [[4, 220, 4, "minecraft:sea_lantern"]]
        for name, rows in FIELD["ROWS"].items():
            for z in rows:
                for x in range(9):
                    plots.append([x, 220, z, FIELD["CROPS"][name] + f"[age={x % 8}]"])
        row = FIELD["sample"](100, list(reversed(plots)), ground)
        self.assertEqual(row["inferium"], "012345670" * 4)
        self.assertEqual(row["wheat"], row["inferium"])
        for broken in (plots[:-1], plots + plots[:1], plots[:1] + plots[2:] + plots[2:3]):
            with self.assertRaises(ValueError):
                FIELD["sample"](100, broken, ground)
        with self.assertRaises(ValueError):
            FIELD["sample"](100, plots, {"minecraft:farmland": 81})
        plots[-1][-1] = "mysticalagriculture:inferium_crop[age=0]"
        with self.assertRaises(ValueError):
            FIELD["sample"](100, plots, ground)
