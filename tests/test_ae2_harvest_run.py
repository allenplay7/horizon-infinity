"""Verify the live Outlands AE2 harvest trials from isolated captures."""

from collections import Counter
from itertools import product
import json
from pathlib import Path
import runpy
import unittest

from test_outlands_travel import EVIDENCE, TESTS, live_state, read
from test_pattern_bulk import GOODS, PLAN


RECEIPT = read(TESTS / "ae2-harvest.json")
TOOLS = RECEIPT["tools"]
BLOCKS = RECEIPT["blocks"]
ORIGINAL_STOCK = GOODS + Counter(PLAN["remaining_spares"]) + Counter(dict.fromkeys(TOOLS, 1))


def counts(snapshot):
    return Counter(snapshot["inventory"]["counts"])


def pickaxes(snapshot):
    return {item: (count, components) for item, count, components in live_state(snapshot)["inventory"].values()
            if item in TOOLS}


class Ae2HarvestRunTests(unittest.TestCase):
    def test_receipt_matches_reviewed_blocks_and_build(self):
        repair = runpy.run_path(str(TESTS.parent / "tools/ae2-harvest.py"))
        self.assertEqual(RECEIPT["infinity_core"]["sha256"], repair["SHA256"])
        self.assertEqual(RECEIPT["ae2"], PLAN["recipe_sources"]["ae2"])
        self.assertCountEqual(BLOCKS, repair["BLOCKS"])
        self.assertEqual(len(TOOLS), 3)

    def test_completed_losses_exclude_timeouts_and_repaired_trials_account_for_all_pickups(self):
        comparisons = RECEIPT["comparisons"]
        for phase in ("registry", "world_datapack_tag"):
            self.assertEqual(comparisons[phase]["breaks"], len(TOOLS) * (len(BLOCKS) - 1))
            self.assertEqual(comparisons[phase]["completed_without_pickup"], comparisons[phase]["breaks"])
            self.assertEqual(comparisons[phase]["cube_reply_timeouts"], 1)
        fixed = comparisons["core_archive_tag"]
        self.assertEqual(fixed["breaks"], len(TOOLS) * len(BLOCKS))
        self.assertEqual((fixed["completed_without_pickup"], fixed["cube_reply_timeouts"]), (0, 0))
        self.assertEqual(RECEIPT["reopen"]["pickups"], dict.fromkeys(BLOCKS, len(TOOLS)))
        self.assertEqual(RECEIPT["reopen"]["damage_each_pickaxe"], len(BLOCKS))
        loaded = RECEIPT["loaded_charger"]
        self.assertEqual(Counter(loaded["pickups"]) - Counter(loaded["inserted"]), Counter({"ae2:charger": 1}))
        self.assertEqual(loaded["damage_before_after"], [len(BLOCKS), len(BLOCKS) + 1])


@unittest.skipUnless(EVIDENCE, "requires the offline AE2 harvest trial captures")
class Ae2HarvestRunFixtureTests(unittest.TestCase):
    @staticmethod
    def read_capture(name):
        return read(Path(EVIDENCE) / f"{name}.json")

    def assert_pickaxe(self, held, tool, damage):
        self.assertEqual((held["item"], held["count"], held["damage"]), (tool, 1, damage))
        self.assertEqual(held["max_damage"], TOOLS[tool])
        self.assertEqual(held["durability_left"], TOOLS[tool] - damage)
        self.assertEqual(json.loads(held["components"]), {"minecraft:damage": damage})

    def assert_break(self, reply, block, picked_up):
        self.assertTrue(reply["ok"])
        self.assertEqual(reply["block_before"].partition("[")[0], block)
        self.assertEqual(reply["block"], "minecraft:air")
        self.assertEqual(reply["picked_up"], picked_up)
        self.assertEqual((reply["drops"], reply["on_ground"], reply["items_left_on_ground"]), ({}, [], 0))

    def test_earlier_accelerator_loss(self):
        expected = RECEIPT["earlier_loss"]
        action, reply = self.read_capture("journey4-wrong-tool")
        self.assertEqual(action, ["break", *expected["position"]])
        self.assertEqual(reply["pos"], expected["position"])
        self.assert_break(reply, expected["block"], {})
        self.assert_pickaxe(reply["held"], expected["tool"], expected["damage_after"])

    def test_tools_and_exact_inventory_after_each_stock_tag_and_repaired_trial(self):
        cases = {
            "registry": ("tool-stock", "tool-stock2", "tool-stock3"),
            "world_datapack_tag": ("tool-tag",),
            "core_archive_tag": ("tool-core",),
        }
        for phase, files in cases.items():
            fixed = phase == "core_archive_tag"
            observed = RECEIPT["comparisons"][phase]
            damage = dict.fromkeys(TOOLS, observed["starting_tool_damage"])
            stock = ORIGINAL_STOCK.copy()
            done, losses, timeouts = [], 0, 0
            for name in files:
                for trial in self.read_capture(name):
                    reply = trial["result"]
                    with self.subTest(phase=phase, completed=len(done), timed_out="error" in reply):
                        self.assertEqual(trial["before"], stock)
                        if "error" in reply:
                            self.assertEqual(reply["kind"], "connection")
                            self.assertIn("timed out", reply["error"])
                            self.assertEqual(trial["after"], stock)
                            timeouts += 1
                            continue
                        target = reply["block_before"].partition("[")[0]
                        tool = reply["held"]["item"]
                        damage[tool] += 1
                        self.assert_pickaxe(reply["held"], tool, damage[tool])
                        self.assert_break(reply, target, {target: 1} if fixed else {})
                        stock.update({target: 1} if fixed else {})
                        self.assertEqual(trial["after"], stock)
                        done.append((target, tool))
                        losses += not reply["picked_up"]
            targets = BLOCKS if fixed else BLOCKS[:-1]
            self.assertCountEqual(done, product(targets, TOOLS))
            self.assertEqual((len(done), losses, timeouts),
                             (observed["breaks"], observed["completed_without_pickup"], observed["cube_reply_timeouts"]))
            expected = Counter(RECEIPT["reopen"]["pickups"]) if fixed else Counter()
            self.assertEqual(stock - ORIGINAL_STOCK, expected)

    def test_reopen_keeps_all_twelve_pickups_tools_and_xp(self):
        close, reopen = (self.read_capture(name) for name in ("tool3-close", "tool4-open"))
        outcome = RECEIPT["reopen"]
        self.assertEqual(close["inventory"], reopen["inventory"])
        for sample in (close, reopen):
            state = sample["state"]
            self.assertEqual((state["gamemode"], state["dimension"]), ("survival", "minecraft:overworld"))
            xp = state["player"]["xp"]
            self.assertEqual((xp["total"], xp["level"]), (outcome["total_xp"], outcome["level"]))
            self.assertEqual(counts(sample), ORIGINAL_STOCK + Counter(outcome["pickups"]))
            self.assertEqual(pickaxes(sample), dict.fromkeys(TOOLS, (1, {"minecraft:damage": outcome["damage_each_pickaxe"]})))
        self.assertEqual(close["state"]["player"]["xp"], reopen["state"]["player"]["xp"])
        self.assertLess(reopen["state"]["ticks"], close["state"]["ticks"])

    def test_loaded_charger_returns_itself_and_the_inserted_certus(self):
        loaded, reply, returned = (self.read_capture(name) for name in
                                   ("tool4-loaded", "tool4-loaded-break", "tool4-return"))
        check = RECEIPT["loaded_charger"]
        start_damage, finish_damage = check["damage_before_after"]
        tool = check["tool"]
        self.assert_pickaxe(loaded["state"]["held"], tool, start_damage)
        self.assert_break(reply, "ae2:charger", check["pickups"])
        self.assert_pickaxe(reply["held"], tool, finish_damage)
        self.assertEqual(loaded["state"]["looking_at"]["block"]["pos"], reply["pos"])
        self.assertEqual(counts(loaded), ORIGINAL_STOCK + Counter(RECEIPT["reopen"]["pickups"]))
        self.assertTrue(Counter(check["inserted"]).keys().isdisjoint(counts(loaded)))
        self.assertEqual(counts(returned), counts(loaded) + Counter(check["pickups"]))
        self.assertEqual(pickaxes(returned), pickaxes(loaded) | {tool: (1, {"minecraft:damage": finish_damage})})
        self.assertEqual(live_state(loaded)["xp"], live_state(returned)["xp"])


if __name__ == "__main__":
    unittest.main()
