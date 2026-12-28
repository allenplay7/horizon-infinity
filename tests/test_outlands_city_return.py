"""Compare the seed-1 Ancient City in the assisted campaign with the earlier exploration run."""

import os
from pathlib import Path
import unittest

from test_outlands_exploration import ECHO_SHARD, TESTS, read, slots


REPORT = read(TESTS / "outlands-city-return.json")
ORIGINAL = read(TESTS / "outlands-exploration.json")["ancient_city"]
LOCATION = os.getenv("INFINITY_OUTLANDS_EXPLORATION_DIR")


class ReturnTripTests(unittest.TestCase):
    def test_both_runs_gave_the_same_shards_and_preserved_other_stacks(self):
        self.assertEqual(len(REPORT["chests"]), ORIGINAL["chests_opened"])
        self.assertEqual(len({tuple(row[:3]) for row in REPORT["chests"]}), 8)
        for row, old in zip(REPORT["chests"], ORIGINAL["chests"], strict=True):
            self.assertEqual(row[3], sum(amount for _, amount in old["echo_shard_slots"]))
            self.assertEqual(row[4], old["occupied_slots_after"])
        self.assertEqual(sum(row[4] for row in REPORT["chests"]), 89)
        self.assertEqual(sum(row[3] for row in REPORT["chests"]), REPORT["shards"])
        needed = read(TESTS / "outlands-finish.json")["core_craft"]["ingredients_before"][ECHO_SHARD]
        self.assertEqual(REPORT["shards"] - needed, 1)
        self.assertEqual(REPORT["xp"], [275, 275])
        self.assertEqual(REPORT["rewards"], 15)


@unittest.skipUnless(LOCATION, "requires local Outlands exploration captures")
class ReturnTripCaptures(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = Path(LOCATION)
        cls.disk = read(cls.folder / "blaze7-disk.json")

    def test_all_eight_chests_and_three_reopens(self):
        previous = read(self.folder / "explore1-city-loot.json")
        carried = 0
        checked = 0
        for i, (first, saved, row) in enumerate(zip(previous, self.disk["chests"], REPORT["chests"], strict=True)):
            with self.subTest(chest=i):
                trial = read(self.folder / f"blaze7-loot{i}.json")
                self.assertEqual(first["chest"], row[:3])
                self.assertEqual(trial["chest"], row[:3])
                self.assertEqual([saved[key] for key in "xyz"], row[:3])
                self.assertEqual((trial["gamemode"], trial["health"], trial["xp"]), ("survival", 20, 275))
                self.assertEqual(slots(trial["loot"]), slots(first["loot"]))
                keep = [item for item in trial["loot"] if item["item"] != ECHO_SHARD]
                self.assertEqual(trial["remaining"], keep)
                self.assertEqual(slots(saved["Items"], saved=True), slots(keep))
                self.assertEqual(len(keep), row[4])
                self.assertEqual(trial["before"], carried)
                carried += row[3]
                self.assertEqual(trial["after"], carried)
                if row[3]:
                    check = read(self.folder / f"blaze7-reopen{i}.json")
                    self.assertEqual(check["chest"], trial["chest"])
                    self.assertEqual((check["loot"], check["remaining"]), (keep, keep))
                    self.assertEqual((check["before"], check["after"]), (REPORT["shards"], REPORT["shards"]))
                    checked += 1
        self.assertEqual(checked, 3)

    def test_saved_rewards_inventory_and_workshop(self):
        start, base, finish = (read(self.folder / f"blaze7-{tag}.json") for tag in ("open", "base", "finish"))
        self.assertEqual(start["inventory"], read(self.folder / "blaze6-finish.json")["inventory"])
        self.assertNotIn(ECHO_SHARD, start["inventory"]["counts"])
        self.assertEqual(finish["inventory"]["counts"], start["inventory"]["counts"] | {ECHO_SHARD: REPORT["shards"]})
        for name in ("drive", "provider", "trophy"):
            self.assertEqual(base[name], finish[name])
        saved = self.disk["player"]
        self.assertEqual(saved["Pos"], REPORT["camp"])
        self.assertEqual((saved["Health"], saved["playerGameType"], self.disk["effects"]), (20, 0, []))
        self.assertEqual([start["state"]["player"]["xp"]["total"], saved["XpTotal"]], REPORT["xp"])
        self.assertEqual(self.disk["old"], self.disk["new"])
        self.assertEqual(len(self.disk["new"]), REPORT["rewards"])
        gained = {"Slot": 5, "count": REPORT["shards"], "id": ECHO_SHARD}
        self.assertCountEqual(saved["Inventory"], self.disk["before_inventory"] + [gained])
        self.assertEqual(slots(self.disk["trophy"]["Items"], saved=True), {
            0: ("infinity_core:infinity_core", 1), 1: ("minecraft:shulker_shell", 1), 2: ("minecraft:dragon_breath", 1),
        })
        cell = self.disk["drive"]["Items"][0]["components"]["minecraft:custom_data"]["ae2:cell"]
        self.assertEqual(cell, {"a": [64], "k": ["minecraft:oak_planks|0|0|"]})
        self.assertEqual(slots(self.disk["provider"]["Items"], saved=True),
                         {i: ("ae2:crafting_pattern", 1) for i in range(3)})
