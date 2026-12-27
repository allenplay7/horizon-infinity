"""Verify the assisted bulk-crafting run against its recipe ledger."""

from collections import Counter
import json
import os
from pathlib import Path
import re
import runpy
import unittest

from test_outlands_travel import TESTS, live_state, read
from test_pattern_bulk import GOODS, PLAN, STEPS, batches


RECEIPT = read(TESTS / "outlands-bulk-run.json")
EVIDENCE = os.getenv("INFINITY_OUTLANDS_EXPLORATION_DIR")
CERTUS = "ae2:certus_quartz_crystal"
QUARTZ = "minecraft:quartz"
KIT_AND_SPARES = GOODS + Counter(PLAN["remaining_spares"])
BATCHES_BY_PRODUCT = {next(iter(step["yield"])): step for step in STEPS}


def stock(sample):
    return Counter(sample["inventory"]["counts"])


def screen_stock(sample, slot_min=300):
    counts = Counter()
    for row in sample["screen"].get("slots", ()):
        if row["slot"] >= slot_min and row["item"] is not None:
            counts[row["item"]] += row["count"]
    return counts


def xp(sample):
    return sample["state"]["player"]["xp"]["total"]


class BulkRunTests(unittest.TestCase):
    def test_saved_route_uses_the_ledger_and_accounts_for_original_materials(self):
        self.assertEqual(RECEIPT["ledger"], "progression/pattern-bulk.json")
        versions = read(TESTS / "outlands-enchanting.json")
        for key in ("ae2", "jei"):
            self.assertEqual(RECEIPT["versions"][key], versions[key])
        self.assertEqual(RECEIPT["versions"]["ae2"], PLAN["recipe_sources"]["ae2"])
        original = RECEIPT["original_stock"]
        self.assertEqual(original["certus_carried"], original["certus_reserved"] + PLAN["materials"][CERTUS])
        self.assertEqual(original["certus_used"], PLAN["materials"][CERTUS])
        self.assertEqual(original["oak_logs"], PLAN["materials_from_raw"]["minecraft:oak_log"])
        self.assertEqual(original["nether_quartz"], PLAN["materials"][QUARTZ])
        self.assertEqual(RECEIPT["assistance"]["coal_for_furnace"], PLAN["materials"]["minecraft:coal"])

    def test_two_milestone_rewards_follow_the_inventory_goals(self):
        quests = runpy.run_path(str(TESTS.parent / "tools/quests.py"))
        goals = {goal["id"]: goal for goal in quests["goals"](quests["load_catalog"]())}
        rewards = RECEIPT["milestone_xp"]
        self.assertEqual(rewards.keys(), PLAN["milestones"].keys())
        self.assertEqual(len(GOODS), 5)
        for goal_id, items in PLAN["milestones"].items():
            goal = goals[goal_id]
            before, after = rewards[goal_id]
            self.assertEqual(items, dict.fromkeys(goal["items"], 1))
            self.assertEqual(after - before, goal["xp"])
        self.assertEqual(rewards["pattern_workshop"][1], rewards["bulk_grid"][0])


@unittest.skipUnless(EVIDENCE, "requires the isolated Survival bulk-run captures")
class BulkRunFixtureTests(unittest.TestCase):
    @staticmethod
    def capture(label):
        return read(Path(EVIDENCE) / f"{label}.json")

    def test_original_stock_and_prepared_inputs_match_the_ledger(self):
        original = RECEIPT["original_stock"]
        growth, opened, reserved = (self.capture(label) for label in ("growth2-finish", "bulk-open", "bulk-reserve"))
        self.assertEqual(growth["inventory"], opened["inventory"])
        self.assertEqual(live_state(growth), live_state(opened))
        self.assertEqual(xp(opened), original["starting_xp"])
        self.assertEqual(stock(opened)[CERTUS], original["certus_carried"])
        self.assertEqual(stock(reserved)[CERTUS], original["certus_used"])
        self.assertEqual(screen_stock(reserved)[CERTUS], original["certus_reserved"])
        self.assertEqual(reserved["screen"]["container"], original["barrel_position"])
        self.assertEqual(stock(reserved)["minecraft:oak_log"], original["oak_logs"])
        self.assertEqual(stock(reserved)[QUARTZ], original["nether_quartz"])
        spares, tables = (stock(self.capture(label)) for label in ("bulk-spares", "bulk-tables"))
        self.assertEqual(spares - tables, Counter({"minecraft:oak_log": original["oak_logs"]}))
        self.assertEqual(tables - spares, batches(STEPS[0], "yield"))

        granted = ["minecraft:" + name for name in ("iron_ingot", "copper_ingot", "gold_ingot",
                                                     "glass", "glowstone_dust", "redstone")]
        prepared = self.capture("bulk-remaining-inputs")
        for item in granted:
            expected = 0 if item == "minecraft:gold_ingot" else PLAN["materials"][item]
            self.assertEqual(stock(prepared)[item], expected)
        self.assertEqual(stock(self.capture("bulk-calc-done"))["minecraft:gold_ingot"],
                         PLAN["materials"]["minecraft:gold_ingot"])
        self.assertEqual(stock(prepared)[QUARTZ], original["nether_quartz"])
        carry_over = Counter(PLAN["carry_over"])
        after_water = stock(self.capture("bulk-fluix"))
        cut_to_dust = batches(BATCHES_BY_PRODUCT["ae2:fluix_dust"], "ingredients")
        expected = after_water - cut_to_dust + carry_over
        self.assertEqual({item: spares[item] for item in carry_over},
                         {item: expected[item] for item in carry_over})

    def test_processing_outputs_match_every_planned_batch(self):
        operations = {
            "bulk-calc-done": "ae2:printed_calculation_processor",
            "bulk-logic-done": "ae2:printed_logic_processor",
            "bulk-silicon-done": "ae2:printed_silicon",
            "bulk-printed-logic-done": "ae2:logic_processor",
            "bulk-processors": "ae2:calculation_processor",
        }
        presses = []
        for label, item in operations.items():
            with self.subTest(output=item):
                step = BATCHES_BY_PRODUCT[item]
                visible = screen_stock(self.capture(label))
                self.assertEqual(visible[item], batches(step, "yield")[item])
                press = step["slots"]["top"]
                if press.endswith("_press"):
                    self.assertEqual(visible[press], 1)
                    presses.append(press)
        self.assertCountEqual(presses, RECEIPT["original_stock"]["presses"])

        feed = self.capture("bulk-furnace")
        self.assertEqual(screen_stock(feed)["ae2:certus_quartz_dust"],
                         batches(BATCHES_BY_PRODUCT["ae2:silicon"], "ingredients")["ae2:certus_quartz_dust"])
        charged, prepared, fluix = (self.capture(label) for label in
                                    ("bulk-charged", "bulk-remaining-inputs", "bulk-fluix"))
        charge = batches(BATCHES_BY_PRODUCT["ae2:charged_certus_quartz_crystal"], "yield")
        self.assertEqual(stock(charged) & charge, charge)
        self.assertEqual(stock(fluix)["ae2:fluix_crystal"],
                         batches(BATCHES_BY_PRODUCT["ae2:fluix_crystal"], "yield")["ae2:fluix_crystal"])
        self.assertEqual(stock(prepared)[QUARTZ] - stock(fluix)[QUARTZ],
                         batches(BATCHES_BY_PRODUCT["ae2:fluix_crystal"], "ingredients")[QUARTZ])
        self.assertEqual(stock(prepared)["minecraft:redstone"] - stock(fluix)["minecraft:redstone"],
                         batches(BATCHES_BY_PRODUCT["ae2:fluix_crystal"], "ingredients")["minecraft:redstone"])

    def test_crafting_transitions_create_thirteen_new_components_and_keep_both_kits(self):
        transitions = (
            ("bulk-calc-start", "bulk-step11", "ae2:quartz_glass"),
            ("bulk-step11", "bulk-step12", "ae2:fluix_glass_cable"),
            ("bulk-step12", "bulk-step17", "ae2:cell_component_1k"),
            ("bulk-step17", "bulk-step13", "ae2:formation_core"),
            ("bulk-step13", "bulk-step14", "ae2:annihilation_core"),
            ("bulk-step14", "bulk-step15", "ae2:pattern_provider"),
            ("bulk-step15", "bulk-step16", "ae2:molecular_assembler"),
            ("bulk-processors", "bulk-step18", "ae2:crafting_unit"),
            ("bulk-step18", "bulk-step19", "ae2:1k_crafting_storage"),
            ("bulk-step19", "bulk-step20", "ae2:cell_component_4k"),
            ("bulk-step20", "bulk-step21", "ae2:4k_crafting_storage"),
            ("bulk-step21", "bulk-step22", "ae2:cell_component_16k"),
            ("bulk-step22", "bulk-step23", "ae2:item_storage_cell_16k"),
        )
        for before, after, item in transitions:
            with self.subTest(output=item):
                first, second = (self.capture(label) for label in (before, after))
                left, right = stock(first), stock(second)
                if before == "bulk-processors":
                    left += screen_stock(first)
                step = BATCHES_BY_PRODUCT[item]
                self.assertEqual(left - right, batches(step, "ingredients"))
                self.assertEqual(right - left, batches(step, "yield"))

        for goal, prefix in (("pattern_workshop", "pattern"), ("bulk_grid", "bulk")):
            before = self.capture(f"bulk-before-{prefix}")
            after = self.capture("bulk-pattern" if prefix == "pattern" else "bulk-complete")
            required = Counter(PLAN["milestones"][goal])
            self.assertFalse(required <= stock(before))
            self.assertLessEqual(required, stock(after))
            self.assertEqual([xp(before), xp(after)], RECEIPT["milestone_xp"][goal])
        self.assertEqual(stock(self.capture("bulk-complete")), KIT_AND_SPARES)

    def test_restart_and_barrel_round_trip_keep_the_kits_xp_and_power(self):
        saved, opened, stored, recovered = (self.capture(label) for label in
                                            ("bulk1-finish", "bulk2-open", "bulk-barrel", "bulk2-finish"))
        self.assertEqual(saved["inventory"], opened["inventory"])
        self.assertEqual(live_state(saved), live_state(opened))
        self.assertLess(opened["state"]["ticks"], saved["state"]["ticks"])
        self.assertEqual(stock(opened), KIT_AND_SPARES)
        self.assertEqual(stock(stored), Counter(PLAN["remaining_spares"]))
        self.assertEqual(stored["screen"]["container"], RECEIPT["original_stock"]["barrel_position"])
        before = screen_stock(self.capture("bulk-reserve"))
        self.assertEqual(screen_stock(stored), before + GOODS)
        self.assertEqual(stock(recovered), KIT_AND_SPARES)
        contents = [Counter((item, count, json.dumps(components, sort_keys=True))
                            for item, count, components in live_state(sample)["inventory"].values())
                    for sample in (opened, recovered)]
        self.assertEqual(contents[0], contents[1])
        self.assertEqual([xp(sample) for sample in (saved, opened, stored, recovered)],
                         [RECEIPT["milestone_xp"]["bulk_grid"][-1]] * 4)

        power = RECEIPT["power"]
        x, y, z = power["cell_position"]
        reading, = self.capture("bulk-power")[str((x, y, z))]
        disk = self.capture("bulk2-cell")
        self.assertEqual(disk["id"], "ae2:energy_cell")
        self.assertEqual([disk[axis] for axis in "xyz"], [x, y, z])
        self.assertEqual(int(re.search(r"\benergy: (\d+)", reading)[1]), disk["energy"])
        self.assertEqual(disk["energy"], power["remaining_ae"] * 1000)


if __name__ == "__main__":
    unittest.main()
