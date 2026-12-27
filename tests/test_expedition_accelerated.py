"""Check the assisted Expedition receipt against the saved progression contracts."""

import json
from pathlib import Path
import runpy
import unittest


TESTS = Path(__file__).resolve().parent


class AcceleratedExpeditionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.receipt = json.loads((TESTS / "outlands-accelerated.json").read_bytes())
        cls.survival = json.loads((TESTS / "outlands-survival.json").read_bytes())
        cls.kit = json.loads((TESTS.parent / "progression/storage-kit.json").read_bytes())
        quests = runpy.run_path(str(TESTS.parent / "tools/quests.py"))
        catalog = quests["load_catalog"]()
        cls.definitions = quests["build_advancements"](catalog)
        cls.goals = {
            quests["advancement_id"](goal): goal
            for goal in quests["goals"](catalog)
            if goal.get("items")
        }

    def test_assisted_rewards_follow_the_survival_checkpoint(self):
        checkpoint, storage, later = (self.receipt[key] for key in
                                      ("survival_checkpoint", "assisted_storage", "assisted_pattern_and_bulk"))
        self.assertEqual(checkpoint["milestones_complete"], len(self.survival["rewards"]))
        self.assertEqual(checkpoint["xp"][-1], storage["copied_checkpoint_xp"])
        self.assertGreater(checkpoint["nether_quartz"][-1], checkpoint["nether_quartz"][0])
        rewards = storage["rewards"] | later["rewards"]
        self.assertEqual(rewards.keys(), later["saved_new_criteria"].keys())
        self.assertTrue(rewards.keys().isdisjoint(self.survival["rewards"]))
        self.assertEqual(storage["milestones_complete"],
                         checkpoint["milestones_complete"] + len(storage["rewards"]))
        self.assertEqual(later["milestones_complete"], checkpoint["milestones_complete"] + len(rewards))
        for key, outcome in rewards.items():
            with self.subTest(advancement=key):
                goal = self.goals[key]
                required = dict.fromkeys(goal["items"], 1)
                self.assertEqual(outcome["required_items_after"], required)
                self.assertLess(outcome["required_items_before"].items(), required.items())
                before, after = outcome["xp"]
                self.assertEqual(after - before, goal["xp"])
                self.assertEqual(later["saved_new_criteria"][key], list(self.definitions[key]["criteria"]))
        storage_xp = next(iter(storage["rewards"].values()))["xp"][-1]
        pattern = later["rewards"]["infinity_expedition:pattern_workshop"]
        bulk = later["rewards"]["infinity_expedition:bulk_grid"]
        self.assertEqual(pattern["xp"], [storage_xp, bulk["xp"][0]])
        self.assertEqual(bulk["xp"][-1], later["saved_xp"])

    def test_assisted_storage_recovers_the_materials_it_deposited(self):
        storage = self.receipt["assisted_storage"]
        self.assertEqual(storage["assistance"]["ticks_per_second"][-1], 20)
        self.assertTrue(storage["assistance"]["random_tick_speed_increased_and_restored"])
        harvest = storage["certus_harvest"]
        self.assertEqual(sum(harvest["mature_cluster_drops"]), harvest["certus_crystals"])
        self.assertEqual(harvest["certus_blocks_kept"], storage["extra_items_after_kit"]["ae2:quartz_block"])
        self.assertEqual(storage["observed_recipe_spares"], self.kit["spares"])
        journey = storage["storage_round_trip"]
        deposited = journey["removed_from_player_by_deposit"]
        self.assertEqual(deposited, journey["saved_in_cell"])
        self.assertEqual(deposited, journey["returned_to_player_after_reopen"])
        self.assertEqual(deposited, {item: self.kit["spares"][item] for item in deposited})
        xp = storage["rewards"]["infinity_expedition:storage_kit"]["xp"][-1]
        self.assertEqual(journey["xp_before_save_and_after_retrieval"], [xp, xp])

    def test_bulk_grid_uses_the_assisted_components_and_installs_the_cell(self):
        later = self.receipt["assisted_pattern_and_bulk"]
        processors = later["calculation_processors"]
        self.assertEqual(processors["printed"], processors["assembled"])
        self.assertEqual(processors["assembled"], sum(
            processors[key] for key in ("used_in_two_crafting_units", "used_in_four_4k_components",
                                        "used_in_one_16k_component")))
        first, last = later["1k_components_left_after_pattern_and_bulk"]
        self.assertEqual(first, later["1k_components_supplied"] - 1)
        self.assertEqual(last, first - 12)
        occupied = later["saved_cells"]["ae2:item_storage_cell_1k"]
        self.assertGreaterEqual(occupied["items"], occupied["types"])
        self.assertEqual(later["saved_cells"]["ae2:item_storage_cell_16k"], {"types": 0, "items": 0})
        self.assertEqual(later["stock_ae2_failure"]["hook_budget_ms"], 100)
        self.assertTrue(later["stock_ae2_failure"]["wasm_stopped"])


if __name__ == "__main__":
    unittest.main()
