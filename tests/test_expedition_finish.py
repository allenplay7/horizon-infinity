"""Verify the assisted Outlands finish against quest rules and crafting recipes."""

from collections import Counter
from hashlib import sha256
import json
import os
from pathlib import Path
import runpy
import unittest
from zipfile import ZipFile


TESTS = Path(__file__).resolve().parent
ROOT = TESTS.parent


def read(path):
    return json.loads(path.read_bytes())


def shaped_ingredients(recipe):
    return Counter(recipe["key"][symbol] for row in recipe["pattern"] for symbol in row if symbol != " ")


class ExpeditionFinishTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.receipt = read(TESTS / "outlands-finish.json")
        cls.previous = read(TESTS / "outlands-accelerated.json")["assisted_pattern_and_bulk"]
        quests = runpy.run_path(str(ROOT / "tools/quests.py"))
        catalog = quests["load_catalog"]()
        cls.definitions = quests["build_advancements"](catalog)
        cls.goals = {
            quests["advancement_id"](goal): goal for goal in quests["goals"](catalog)
            if goal.get("pack", "base") in {"base", "core"} and goal.get("items")
        }

    def test_seven_awards_complete_the_saved_expedition(self):
        self.assertEqual(self.receipt["starting_milestones"], self.previous["milestones_complete"])
        xp = self.receipt["starting_xp"]
        self.assertEqual(xp, self.previous["saved_xp"])
        earlier = read(TESTS / "outlands-survival.json")["saved_criteria"]
        earlier = {identifier for identifier in earlier if identifier in self.goals}
        earlier.update(self.previous["saved_new_criteria"])
        rewards = self.receipt["rewards"]
        self.assertEqual(rewards.keys(), self.goals.keys() - earlier)
        for identifier, outcome in rewards.items():
            with self.subTest(advancement=identifier):
                goal = self.goals[identifier]
                self.assertLess(outcome["required_items_before"].keys(), set(goal["items"]))
                self.assertEqual(outcome["required_items_after"].keys(), set(goal["items"]))
                self.assertTrue(all(count > 0 for count in outcome["required_items_after"].values()))
                self.assertEqual(outcome["xp"], [xp, xp + goal["xp"]])
                xp = outcome["xp"][-1]
        restart = self.receipt["restart"]
        self.assertEqual(restart["saved_milestones"], len(self.goals))
        self.assertEqual(restart["saved_criteria"],
                         {identifier: list(self.definitions[identifier]["criteria"]) for identifier in self.goals})
        self.assertEqual(restart["xp"], [xp, xp])
        self.assertTrue(restart["inventory_slots_matched"])

    def test_crafted_parts_match_the_observed_material_ledger(self):
        work = self.receipt["nexus_crafting"]
        carried = Counter(work["materials"])
        for step in work["steps"]:
            with self.subTest(output=step["output"]):
                required = Counter({item: count * step["crafted"]
                                    for item, count in step["ingredients_per_craft"].items()})
                self.assertLessEqual(required, carried)
                carried.subtract(required)
                carried[step["output"]] += step["crafted"]
                if "carried_after" in step:
                    self.assertEqual(dict(+carried), step["carried_after"])
        self.assertEqual(+carried, Counter({"infinity_core:relay": 2}))
        relay_xp = self.receipt["rewards"]["infinity_expedition_core:resonance_relay"]["xp"][-1]
        self.assertEqual(work["relay_xp_after_each"], [relay_xp, relay_xp])
        self.assertEqual(self.receipt["enchanting_table"], {"books_crafted": 2, "books_left": 1})
        inscriber = self.receipt["inscriber"]
        self.assertEqual(inscriber["ticks_per_second"][-1], 20)
        self.assertEqual(inscriber["outputs"], {
            "ae2:printed_engineering_processor": 2,
            "ae2:printed_silicon": 2,
            "ae2:engineering_processor": 2,
        })

    def test_core_and_relays_match_the_locked_archive(self):
        pin = read(ROOT / "pack/content.lock.json")["infinity_core"]
        self.assertEqual(self.receipt["recipe_sources"]["infinity_core"], pin["sha256"])
        archive = ROOT / "dist" / pin["file"]
        self.assertEqual(sha256(archive.read_bytes()).hexdigest(), pin["sha256"])
        core_craft = self.receipt["core_craft"]
        relay_craft = self.receipt["nexus_crafting"]["steps"][-1]
        with ZipFile(archive) as package:
            for name, expected in (
                ("relay", relay_craft["ingredients_per_craft"]),
                ("infinity_core", core_craft["ingredients_before"]),
            ):
                data = json.loads(package.read(f"data/infinity_core/recipe/{name}.json"))
                self.assertEqual(data["result"]["id"], f"infinity_core:{name}")
                self.assertEqual(data["result"].get("count", 1), 1)
                self.assertEqual(shaped_ingredients(data), Counter(expected))
        self.assertEqual(core_craft["ingredient_remainders"], {})
        self.assertEqual(core_craft["core_count"], [1, 1])

    def test_nexus_recipe_extract_matches_the_cached_pin(self):
        pin = read(ROOT / "pack/miner-inventory.json")["infinity_nexus_core"]
        self.assertEqual(self.receipt["recipe_sources"]["infinity_nexus_core"], pin["sha256"])
        archive = Path(os.getenv("INFINITY_CACHE", ROOT / ".cache")) / pin["file"]
        if not archive.is_file():
            self.skipTest("The locked patched Nexus archive is absent from the local cache")
        self.assertEqual(sha256(archive.read_bytes()).hexdigest(), pin["sha256"])
        with ZipFile(archive) as package:
            for step in self.receipt["nexus_crafting"]["steps"]:
                namespace, name = step["output"].split(":")
                if namespace != "infinity_nexus_core":
                    continue
                data = json.loads(package.read(f"data/{namespace}/recipe/components/{name}.json"))
                self.assertEqual(data["result"]["id"], step["output"])
                self.assertEqual(data["result"].get("count", 1), 1)
                self.assertEqual(shaped_ingredients(data), Counter(step["ingredients_per_craft"]))


if __name__ == "__main__":
    unittest.main()
