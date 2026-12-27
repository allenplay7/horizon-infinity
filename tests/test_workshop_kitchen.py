"""Compare Workshop kitchen checkpoints and, when supplied, the stopped server save."""
import json
import os
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "integrations/materials"))
from horizon_chunks import block_entities, chunks, decode


RECORD = json.loads((ROOT / "tests/workshop-kitchen.json").read_bytes())
WORLD = os.getenv("INFINITY_KITCHEN_WORLD")
RICE = "expandeddelight:cinnamon_rice"
DRINKS = (
    "expandeddelight:apple_juice", "expandeddelight:glow_berry_juice",
    "expandeddelight:sweet_berry_juice", "farmersdelight:melon_juice",
)
MEALS = (
    "ends_delight:ender_congee", "oceansdelight:braised_sea_pickle",
    "nethersdelight:strider_moss_stew", "oceansdelight:guardian_soup",
    "nethersdelight:magma_gelatin", "ends_delight:chorus_fruit_wine",
)


class KitchenTests(unittest.TestCase):
    def test_cold_control_and_mid_batch_restart(self):
        cold = [0, [0, "farmersdelight:rice", 2], [1, "expandeddelight:ground_cinnamon", 2],
                [2, "minecraft:sugar", 2], [7, "minecraft:bowl", 1]]
        for label in ("start", "prep-return", "200", "201", "402", "wait-return",
                      "plate", "final", "served-return"):
            self.assertEqual(RECORD[label][0], cold, label)
        for i in range(1, 6):
            self.assertEqual(RECORD["start"][i][0], 85)
            self.assertEqual(RECORD["prep-return"][i], [87, *RECORD["start"][i][1:]])

    def test_bowls(self):
        self.assertEqual(RECORD["200"][1], [0, [0, "farmersdelight:rice", 1],
                         [1, "expandeddelight:ground_cinnamon", 1], [2, "minecraft:sugar", 1],
                         [6, RICE, 1]])
        self.assertEqual(RECORD["402"][1], [0, [6, RICE, 2]])
        self.assertEqual(RECORD["plate"][1], [0, [6, RICE, 1], [8, RICE, 1]])
        self.assertEqual(RECORD["final"][1], [0, [8, RICE, 2]])

    def test_bottles(self):
        fruits = ("apple", "glow_berries", "sweet_berries", "melon_slice")
        for i, (fruit, drink) in enumerate(zip(fruits, DRINKS), 2):
            inputs = [[0, "minecraft:" + fruit, 2], [1, "minecraft:sugar", 2],
                      [2, "minecraft:glass_bottle", 1]]
            self.assertEqual(RECORD["start"][i], [85, *inputs])
            self.assertEqual(RECORD["200"][i], [200, *inputs])
            self.assertEqual(RECORD["201"][i], [0, [0, "minecraft:" + fruit, 1],
                             [1, "minecraft:sugar", 1], [4, drink, 1]])
            self.assertEqual(RECORD["402"][i], [0, [3, drink, 1], [4, drink, 1]])
            self.assertEqual(RECORD["plate"][i], [0, [4, drink, 2]])
            self.assertEqual(RECORD["final"][i], RECORD["plate"][i])

    def test_restart_before_and_after_serving(self):
        self.assertEqual(RECORD["402"], RECORD["wait-return"])
        self.assertEqual(RECORD["final"], RECORD["served-return"])
        self.assertEqual(RECORD["special"], [[0, [8, meal, 1]] for meal in MEALS])
        self.assertEqual(RECORD["special"], RECORD["special-return"])

    @unittest.skipUnless(WORLD, "Set INFINITY_KITCHEN_WORLD to the closed kitchen test world")
    def test_saved_kitchen(self):
        raw = next((data for key, data in chunks(Path(WORLD), "minecraft:overworld")
                    if key == (22, 18)), None)
        self.assertIsNotNone(raw)
        entities = block_entities(raw)
        blocks = decode(raw)[2][13]["block_states"]
        positions = [(365, 299), (365, 300)] + [(363, z) for z in range(299, 303)]
        positions.extend((361, z) for z in range(298, 304))
        saved = []
        for x, z in positions:
            entry = entities[x, 212, z]
            appliance = "farmersdelight:juicer" if x == 363 else "farmersdelight:cooking_pot"
            index = 4 * 256 + (z % 16) * 16 + x % 16
            self.assertEqual(blocks[index], "expandeddelight:juicer" if x == 363 else appliance)
            self.assertEqual(entry["id"], appliance)
            if x != 363:
                self.assertEqual(blocks[index - 256], "farmersdelight:stove")
                self.assertEqual(entry["CookTimeTotal"], 0 if (x, z) == positions[0] else 200)
            progress = entry["juicer.progress" if x == 363 else "CookTime"]
            stacks = sorted([s["Slot"], s["id"], s["count"]] for s in entry["Items"])
            saved.append([progress, *stacks])
        self.assertEqual(saved, RECORD["served-return"] + RECORD["special-return"])
