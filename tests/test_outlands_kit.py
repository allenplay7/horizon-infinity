"""Verify the solo Survival Storage Kit and its observed material transitions."""

from collections import Counter
from pathlib import Path
import runpy
import unittest

from test_outlands_travel import EVIDENCE, TESTS, read


RECEIPT = read(TESTS / "outlands-kit.json")
PRIOR = read(TESTS / "outlands-logic.json")
MILESTONE = RECEIPT["milestone"]
OVERWORLD = RECEIPT["overworld"]
NETHER = RECEIPT["nether"]
IRON = "minecraft:iron_ingot"
DUST = "minecraft:glowstone_dust"
PICK = "minecraft:stone_pickaxe"
NETHERRACK = "minecraft:netherrack"


def outlands_advancements():
    quests = runpy.run_path(str(TESTS.parent / "tools/quests.py"))
    catalog = quests["load_catalog"]()
    ids = {quests["advancement_id"](goal) for goal in quests["goals"](catalog)
           if goal.get("items") and goal.get("pack", "base") in ("base", "core")}
    definitions = quests["build_advancements"](catalog)
    return {key: definitions[key] for key in ids}


def stock(sample):
    return Counter(sample["inventory"]["counts"])


def recipe_delta(recipes):
    changes = Counter()
    for recipe in recipes:
        changes.subtract(recipe["ingredients"])
        changes[recipe["product"]] += recipe["count"]
    return changes


def same_saved_player(test, before, after):
    test.assertEqual(before["inventory"], after["inventory"])
    for key in ("position", "xp"):
        test.assertEqual(before["state"]["player"][key], after["state"]["player"][key])
    for state in (before["state"], after["state"]):
        test.assertEqual((state["gamemode"], state["dimension"]), ("survival", "minecraft:overworld"))


class OutlandsKitTests(unittest.TestCase):
    def test_milestone_matches_the_expedition_advancement(self):
        advancements = outlands_advancements()
        self.assertEqual(MILESTONE["total"], len(advancements))
        definition = advancements[MILESTONE["id"]]
        criterion = definition["criteria"][MILESTONE["criterion"]]
        self.assertEqual(criterion["trigger"], "minecraft:inventory_changed")
        self.assertEqual([row["items"] for row in criterion["conditions"]["items"]], MILESTONE["required_items"])
        self.assertEqual(definition["rewards"]["experience"], MILESTONE["reward_xp"])
        self.assertEqual(MILESTONE["xp"][1] - MILESTONE["xp"][0], MILESTONE["reward_xp"])

    def test_collected_stock_covers_the_preceding_shortfall(self):
        self.assertEqual({key: RECEIPT[key] for key in ("pack", "minecraft", "nightly", "versions")},
                         {key: PRIOR[key] for key in ("pack", "minecraft", "nightly", "versions")})
        mined = OVERWORLD["vein_miner"]
        smelted = OVERWORLD["furnace_iron_output"]
        self.assertLessEqual(smelted, mined["iron"]["picked_up"])
        harvested = Counter({IRON: smelted, mined["redstone"]["item"]: mined["redstone"]["picked_up"],
                             DUST: NETHER["glowstone"]["hand_mined_dust"]})
        kit = PRIOR["storage_kit"]
        self.assertLessEqual(Counter(kit["shortfall"]), harvested)
        stock_after = Counter(PRIOR["chest"]["tracked_stock"]) + harvested
        stock_after.update(recipe_delta(kit["remaining_recipes"]))
        self.assertTrue(all(stock_after[item] == 1 for item in MILESTONE["required_items"]))
        self.assertEqual({item: stock_after[item] for item in RECEIPT["carried_spares"]}, RECEIPT["carried_spares"])


@unittest.skipUnless(EVIDENCE, "requires the offline Journey 7 captures")
class OutlandsKitFixtureTests(unittest.TestCase):
    @staticmethod
    def capture(label, journey=7):
        return read(Path(EVIDENCE) / f"journey{journey}-{label}.json")

    def test_player_and_chest_continue_from_journey_six(self):
        same_saved_player(self, self.capture("finish", journey=6), self.capture("open"))
        before, after = self.capture("safe", journey=6), self.capture("safe")
        self.assertEqual(before["container"], after["container"])
        self.assertEqual([slot for slot in before["slots"] if 300 <= slot["slot"] < 327],
                         [slot for slot in after["slots"] if 300 <= slot["slot"] < 327])

    def test_vein_miner_pick_wear_and_furnace_output(self):
        for label, expected in OVERWORLD["vein_miner"].items():
            with self.subTest(ore=label):
                sample = self.capture(label)
                reply = sample["reply"]
                self.assertTrue(reply["ok"])
                self.assertEqual((reply["pos"], reply["block"]), (expected["start"], "minecraft:air"))
                self.assertEqual(reply["block_before"].split("[")[0], f"minecraft:{label}_ore")
                before, after = sample["before"], sample["after"]
                item, count = expected["item"], expected["picked_up"]
                self.assertEqual(reply["picked_up"], {item: count})
                self.assertEqual(Counter(after["counts"]) - Counter(before["counts"]), {item: count})
                self.assertEqual(before["held"]["item"], "minecraft:diamond_pickaxe")
                self.assertEqual(after["held"]["damage"] - before["held"]["damage"], expected["pick_wear"])
        output, = [slot for slot in self.capture("furnace")["slots"] if slot["slot"] == 302]
        smelted = OVERWORLD["furnace_iron_output"]
        self.assertEqual((output["item"], output["count"]), (IRON, smelted))
        self.assertEqual(stock(self.capture("materials"))[IRON], smelted)

    def test_nether_tunnel_glowstone_and_return(self):
        for label, expected in zip(("north", "west", "west2"), NETHER["stone_pick_tunnel"], strict=True):
            with self.subTest(activation=label):
                sample = self.capture(label)
                reply = sample["reply"]
                self.assertTrue(reply["ok"])
                self.assertEqual((reply["pos"], reply["block_before"], reply["block"]),
                                 (expected["start"], NETHERRACK, "minecraft:air"))
                before, after = sample["before"], sample["after"]
                self.assertEqual(before["held"]["item"], PICK)
                self.assertEqual(reply["picked_up"][NETHERRACK], expected["netherrack"])
                self.assertEqual(Counter(after["counts"]) - Counter(before["counts"]),
                                 {NETHERRACK: expected["netherrack"]})
                durability = [before["held"]["durability_left"], (after["held"] or {}).get("durability_left", 0)]
                self.assertEqual(durability, expected["durability"])
                self.assertEqual(before["counts"][PICK] - after["counts"][PICK], int(after["held"] is None))

        bare_hand = self.capture("west-hand")
        self.assertIsNone(bare_hand["before"]["held"])
        glow = self.capture("glow")
        self.assertIsNone(glow["before"]["held"])
        block, = [result for result in glow["blocks"] if result["block_before"] == "minecraft:glowstone"]
        self.assertTrue(block["ok"])
        self.assertEqual((block["pos"], block["block"]), (NETHER["glowstone"]["position"], "minecraft:air"))
        dust = NETHER["glowstone"]["hand_mined_dust"]
        self.assertEqual(block["picked_up"], {DUST: dust})
        self.assertEqual(Counter(glow["after"]["counts"]) - Counter(glow["before"]["counts"]), {DUST: dust})

        shaft, landing = self.capture("shaft"), self.capture("landing")
        self.assertIsNone(shaft["after"]["held"])
        self.assertIsNone(landing["before"]["held"])
        fall, = [event for event in landing["events"]["events"] if event["event"] == "hurt"]
        expected_exit = NETHER["shaft_exit"]
        self.assertEqual((fall["cause"], fall["amount"], fall["health"]),
                         (expected_exit["cause"], expected_exit["damage"], expected_exit["remaining_health"]))
        trip, home = (self.capture(label) for label in ("trip", "home"))
        self.assertEqual(stock(trip)[DUST], 0)
        self.assertEqual(stock(home)[DUST], dust)
        for sample, dimension in ((trip, "overworld"), (glow, "the_nether"), (home, "overworld")):
            self.assertEqual((sample["state"]["gamemode"], sample["state"]["dimension"]),
                             ("survival", f"minecraft:{dimension}"))

    def test_actual_recipe_deltas_and_completed_kit_survive_restart(self):
        recipes = PRIOR["storage_kit"]["remaining_recipes"]
        materials, drive, prekit, kit, finish = (self.capture(label) for label in
                                                ("materials", "drive", "prekit", "kit", "finish"))
        for before, after, crafted in ((materials, drive, recipes[:2]), (prekit, kit, recipes[2:])):
            observed = stock(after)
            observed.subtract(stock(before))
            self.assertEqual(observed, recipe_delta(crafted))
        counts = stock(kit)
        self.assertTrue(all(counts[item] == 1 for item in MILESTONE["required_items"]))
        self.assertEqual({item: counts[item] for item in RECEIPT["carried_spares"]}, RECEIPT["carried_spares"])
        self.assertEqual([sample["state"]["player"]["xp"]["total"] for sample in (prekit, kit)], MILESTONE["xp"])
        self.assertEqual(kit["inventory"], finish["inventory"])
        self.assertEqual(kit["state"]["player"]["xp"], finish["state"]["player"]["xp"])
        same_saved_player(self, finish, self.capture("open", journey=8))

        goals = self.capture("goals")
        definitions = outlands_advancements()
        completed = {key for key, goal in goals.items() if goal["done"] and key in definitions}
        self.assertEqual(len(completed), MILESTONE["completed"][1])
        award = goals[MILESTONE["id"]]
        self.assertTrue(award["done"])
        self.assertEqual(set(award["criteria"]), {MILESTONE["criterion"]})


if __name__ == "__main__":
    unittest.main()
