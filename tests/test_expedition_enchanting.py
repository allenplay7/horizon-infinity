"""Check the solo Survival enchanting and item recovery captures offline."""

from collections import Counter
import json
import os
from pathlib import Path
import runpy
import unittest

from test_outlands_travel import TESTS, live_state, read


RECEIPT = read(TESTS / "outlands-enchanting.json")
EVIDENCE = os.getenv("INFINITY_OUTLANDS_EXPLORATION_DIR")
TABLE, LAPIS, BOOK = RECEIPT["milestone"]["required_items"]
ENCHANTED_BOOK = "minecraft:enchanted_book"


def count(sample, item):
    return sample["inventory"]["counts"].get(item, 0)


def xp(sample):
    return sample["state"]["player"]["xp"]


class ExpeditionEnchantingTests(unittest.TestCase):
    def test_enchanters_bench_is_the_sixth_survival_milestone(self):
        survival = read(TESTS / "outlands-survival.json")
        checkpoint = read(TESTS / "outlands-accelerated.json")["survival_checkpoint"]
        milestone = RECEIPT["milestone"]
        self.assertEqual(milestone["starting_xp"], checkpoint["xp"][-1])
        quests = runpy.run_path(str(TESTS.parent / "tools/quests.py"))
        catalog = quests["load_catalog"]()
        goals = {quests["advancement_id"](goal): goal for goal in quests["goals"](catalog)
                 if goal.get("pack", "base") in {"base", "core"} and goal.get("items")}
        existing = goals.keys() & survival["saved_criteria"].keys()
        self.assertNotIn(milestone["id"], existing)
        self.assertEqual(milestone["complete"], [len(existing), len(existing) + 1])
        self.assertEqual(milestone["total"], len(goals))
        goal = goals[milestone["id"]]
        self.assertEqual(milestone["required_items"], goal["items"])
        self.assertEqual(milestone["reward_xp"], goal["xp"])
        self.assertEqual(set(quests["build_advancements"](catalog)[milestone["id"]]["criteria"]),
                         {milestone["criterion"]})
        before, after = milestone["craft_xp"]
        self.assertEqual(after - before, milestone["reward_xp"])

    def test_enchant_spends_levels_and_lapis_then_anvil_spends_one_level(self):
        enchant, anvil, recovery = (RECEIPT[key] for key in ("enchant", "anvil", "recovery"))
        offer = enchant["selected_offer"]
        self.assertEqual(enchant["displayed_levels"][offer - 1], 4)
        self.assertEqual(enchant["levels"][0] - enchant["levels"][1], offer)
        self.assertEqual(enchant["lapis"][0] - enchant["lapis"][1], offer)
        self.assertEqual(anvil["levels"][0], enchant["levels"][1])
        self.assertEqual(anvil["levels"][0] - anvil["levels"][1], anvil["level_cost"])
        self.assertEqual(recovery["sword_damage_after_pickup"] - anvil["output_damage"], 1)


@unittest.skipUnless(EVIDENCE, "requires the offline Survival enchanting captures")
class ExpeditionEnchantingFixtureTests(unittest.TestCase):
    @staticmethod
    def capture(label):
        return read(Path(EVIDENCE) / f"{label}.json")

    def test_table_craft_awards_exactly_twelve_points(self):
        milestone, craft = RECEIPT["milestone"], RECEIPT["craft"]
        baseline = self.capture("camp17-finish")
        books, before, after = (self.capture(f"journey1-{phase}") for phase in ("books", "ingredients", "bench"))
        self.assertEqual(xp(baseline)["total"], milestone["starting_xp"])
        self.assertEqual([xp(sample)["total"] for sample in (before, after)], milestone["craft_xp"])
        self.assertEqual([count(sample, BOOK) for sample in (books, before)], [craft["book_supply"]] * 2)
        initial, final = (Counter(sample["inventory"]["counts"]) for sample in (before, after))
        self.assertEqual(final, initial - Counter(craft["materials_used"]) + Counter({TABLE: 1}))
        self.assertEqual(count(before, TABLE), 0)
        self.assertTrue(all(count(after, item) > 0 for item in milestone["required_items"]))
        block = after["state"]["looking_at"]["block"]
        self.assertEqual((block["block"], block["pos"]), ("minecraft:crafting_table", craft["crafting_table"]))
        for sample in (baseline, books, before, after):
            self.assertEqual(sample["state"]["gamemode"], "survival")

    def test_real_enchantment_and_anvil_result_and_costs(self):
        enchant, anvil = RECEIPT["enchant"], RECEIPT["anvil"]
        offers, menu = (self.capture(f"journey2-{phase}") for phase in ("offers", "anvil"))
        before, enchanted, sword = (self.capture(f"journey2-{phase}") for phase in ("open", "enchanted", "sword"))
        self.assertEqual(offers["station"], "Enchanting")
        self.assertEqual(offers["info"]["bookcases"], enchant["bookshelves"])
        self.assertEqual(offers["info"]["costs"], enchant["displayed_levels"])
        chosen = enchant["selected_offer"] - 1
        self.assertEqual(offers["info"]["clues"][chosen], f'{enchant["enchantment"]} {enchant["rank"]}')
        offer_slots = {row["slot"]: row["stack"] for row in offers["slots"]}
        self.assertEqual((offer_slots[600]["item"], offer_slots[600]["count"]), (BOOK, 1))
        self.assertEqual((offer_slots[601]["item"], offer_slots[601]["count"]), (LAPIS, enchant["lapis"][0]))
        self.assertEqual([offers["level"], xp(enchanted)["level"]], enchant["levels"])
        for item, name in ((BOOK, "books"), (LAPIS, "lapis")):
            self.assertEqual([count(sample, item) for sample in (before, enchanted)], enchant[name])
        stored = {enchant["enchantment"]: enchant["rank"]}
        book, = [stack for stack in live_state(enchanted)["inventory"].values() if stack[0] == ENCHANTED_BOOK]
        self.assertEqual(book, (ENCHANTED_BOOK, 1, {"minecraft:stored_enchantments": stored}))
        gaze = enchanted["state"]["looking_at"]["block"]
        self.assertEqual((gaze["block"], gaze["pos"]), (TABLE, enchant["table"]))

        self.assertEqual(menu["station"], "Anvil")
        self.assertEqual(menu["info"]["anvil_cost"], anvil["level_cost"])
        self.assertEqual([menu["level"], xp(sword)["level"]], anvil["levels"])
        slots = {row["slot"]: row["stack"] for row in menu["slots"]}
        self.assertEqual((slots[600]["item"], slots[600]["enchantments"]), (anvil["input"], []))
        self.assertEqual(slots[601]["stored_enchantments"], [[enchant["enchantment"], enchant["rank"]]])
        self.assertEqual(slots[650]["enchantments"], slots[601]["stored_enchantments"])
        self.assertEqual(slots[650]["repair_cost"], anvil["sword_repair_cost"])
        self.assertEqual(slots[650]["damage"], anvil["output_damage"])
        output, = [stack for stack in live_state(sword)["inventory"].values() if stack[0] == anvil["input"]]
        self.assertEqual(output, (anvil["input"], 1, {"minecraft:enchantments": stored,
                                                     "minecraft:repair_cost": anvil["sword_repair_cost"]}))
        self.assertEqual(count(sword, ENCHANTED_BOOK), 0)
        gaze = sword["state"]["looking_at"]["block"]
        self.assertEqual((gaze["block"], gaze["pos"]), (anvil["block"], anvil["position"]))
        self.assertEqual([xp(sample)["total"] for sample in (before, enchanted, sword)],
                         [RECEIPT["milestone"]["craft_xp"][-1]] * 3)

    def test_respawn_recovers_every_stack_and_both_reopens_preserve_inventory(self):
        result = RECEIPT["recovery"]
        sword, death, pickup = (self.capture(f"journey2-{phase}") for phase in ("sword", "fall", "recovery"))
        self.assertEqual(death["state"]["screen"], "dead")
        self.assertEqual(death["state"]["player"]["health"], 0)
        self.assertEqual(live_state(death)["inventory"], {})
        self.assertEqual(death["state"]["player"]["block_pos"], result["death_position"])
        self.assertEqual(pickup["state"]["player"]["block_pos"], result["recovery_position"])
        self.assertGreater(pickup["state"]["ticks"], death["state"]["ticks"])
        self.assertEqual(pickup["state"]["screen"], "playing")
        self.assertEqual([xp(pickup)["total"], xp(pickup)["level"]],
                         [result["total_xp_after_pickup"], result["level_after_pickup"]])

        before = live_state(sword)["inventory"]
        recovered = live_state(pickup)["inventory"]
        self.assertEqual(len(recovered), result["recovered_stacks"])
        self.assertEqual(sum(stack[1] for stack in recovered.values()), result["recovered_items"])
        expected = Counter()
        for item, amount, components in before.values():
            if item == RECEIPT["anvil"]["input"]:
                components = components | {"minecraft:damage": result["sword_damage_after_pickup"]}
            expected[(item, amount, json.dumps(components, sort_keys=True))] += 1
        self.assertEqual(expected, Counter((item, amount, json.dumps(components, sort_keys=True))
                                           for item, amount, components in recovered.values()))

        finish = self.capture("journey2-finish")
        bread_slot, = [slot for slot, stack in recovered.items() if stack[0] == "minecraft:bread"]
        bread, amount, components = recovered[bread_slot]
        self.assertEqual(live_state(finish)["inventory"], recovered | {
            bread_slot: (bread, amount - result["bread_spent_before_save"], components),
        })
        self.assertEqual(xp(finish), xp(pickup))
        restarts = (("journey1-finish", "journey2-open"), ("journey2-finish", "journey3-open"))
        for (last_label, reopen_label), checkpoint in zip(restarts, RECEIPT["restarts"], strict=True):
            last, reopen = self.capture(last_label), self.capture(reopen_label)
            self.assertEqual(last["inventory"], reopen["inventory"])
            self.assertEqual(xp(last), xp(reopen))
            self.assertEqual(last["state"]["player"]["position"], reopen["state"]["player"]["position"])
            self.assertEqual(reopen["state"]["player"]["block_pos"], checkpoint["block_position"])
            self.assertEqual([xp(reopen)["total"], xp(reopen)["level"]], [checkpoint["total_xp"], checkpoint["level"]])
            self.assertLess(reopen["state"]["ticks"], last["state"]["ticks"])


if __name__ == "__main__":
    unittest.main()
