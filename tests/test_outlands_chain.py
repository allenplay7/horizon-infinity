"""Check the assisted Outlands run against both recipes and saved client observations."""
from collections import Counter
from pathlib import Path
import re
import unittest

from test_outlands_travel import EVIDENCE, TESTS, read

RUN = read(TESTS / "outlands-chain.json")
RECIPES = TESTS.parent / "mods/infinity-core/data/infinity_core/recipe"
CORE = "infinity_core:infinity_core"
RELAY = "infinity_core:relay"


def shot(tag):
    return read(Path(EVIDENCE) / f"blaze{tag}.json")


def xp(tag):
    return shot(tag)["state"]["player"]["xp"]["total"]


def inventory(tag):
    return Counter(shot(tag)["inventory"]["counts"])


def items(tag, first=300):
    return [v for v in shot(tag)["screen"]["slots"] if v["slot"] >= first and v.get("item")]


class CoreRecipes(unittest.TestCase):
    def test_one_relay_in_storage_one_to_make(self):
        stock = Counter(RUN["drive_before_order"])
        for output in (RELAY, CORE):
            recipe = read(RECIPES / (output.split(":")[1] + ".json"))
            self.assertEqual(recipe["result"]["id"], output)
            for symbol in "".join(recipe["pattern"]).replace(" ", ""):
                stock[recipe["key"][symbol]] -= 1
            self.assertGreaterEqual(min(stock.values()), 0)
            stock[output] += recipe["result"].get("count", 1)
        self.assertEqual(stock.pop(CORE), 1)
        self.assertEqual(+stock, RUN["drive_after_claim"])

    def test_rewards_account_for_death(self):
        goals = {v["id"]: v for c in read(TESTS.parent / "progression/chapters.json")["chapters"]
                 for v in c["goals"]}
        total = RUN["starting_xp"]
        for goal, _, after in RUN["rewards"]:
            if goal == "end_expedition":
                total = RUN["after_death_xp"]
            total += goals[goal]["xp"]
            self.assertEqual(total, after)
        self.assertEqual(total, RUN["restart_xp"])
        self.assertEqual(RUN["starting_goals"] + len(RUN["rewards"]), RUN["final_goals"])


@unittest.skipUnless(EVIDENCE, "requires saved solo network observations")
class CoreNetwork(unittest.TestCase):
    def test_split_planks(self):
        planks = "minecraft:oak_planks"
        self.assertEqual([s["count"] for s in items("5-split", 0) if s["item"] == planks], [4, 4])
        delta = inventory("5-craft-chest")
        delta.subtract(inventory("5-split"))
        self.assertEqual(delta, Counter({"minecraft:chest": 1, planks: -8}))

    def test_first_relay_and_saved_patterns(self):
        self.assertEqual(inventory("5-parts")[RELAY], 0)
        self.assertEqual(inventory("5-relay")[RELAY], 1)
        self.assertEqual(inventory("5-before-order")[RELAY], 0)
        patterns = ["minecraft:oak_planks", RELAY, CORE]
        self.assertEqual([re.search(r'recipe:"([^"]+)"', v["components"])[1]
                          for v in items("5-provider")], patterns)
        provider = shot("6-network")["provider"]
        self.assertEqual(re.findall(r'recipe: "([^"]+)"', provider), patterns)
        self.assertEqual(shot("5-chain-start")["provider"], provider)

    def test_reserved_stock_and_one_delivery(self):
        for tag, expected in [("5-chain-start", RUN["drive_before_order"]),
                              ("5-chain-tick", RUN["drive_after_claim"]),
                              ("5-chain-final", RUN["drive_after_claim"]),
                              ("6-network", RUN["drive_after_claim"])]:
            v = shot(tag)
            self.assertEqual(v["drive"].count('"ae2:cell"'), 1)
            amounts, keys = re.search(r'a: \[L; (.*?)\], k: \[(.*?)\]', v["drive"]).groups()
            names = re.findall(r'"([^|]+)\|[^"]*"', keys)
            self.assertEqual(len(names), len(expected))
            values = [int(n.removesuffix("L")) for n in amounts.split(", ")]
            self.assertEqual(dict(zip(names, values, strict=True)), expected)
            self.assertEqual("ae2_crafting_job" in v["cpu"], tag == "5-chain-tick")
        self.assertIn(f'output: "{CORE}|', shot("5-chain-tick")["cpu"])
        core, = [s for s in items("5-terminal-result") if s["item"] == CORE]
        self.assertIn("horizon.stored\",with:[1]", core["components"])
        self.assertEqual(xp("5-terminal-result"), 225)
        self.assertEqual(inventory("5-terminal-result")[CORE], 0)
        self.assertEqual(inventory("5-claimed")[CORE], 1)

    def test_saved_rewards(self):
        self.assertEqual(xp("3-open"), RUN["starting_xp"])
        self.assertEqual(xp("4-finish"), RUN["after_death_xp"])
        saved = {key.split(":")[1] for key, v in shot("6-rewards").items() if v["done"]} - {"root"}
        self.assertEqual(len(saved), RUN["final_goals"])
        for goal, tag, amount in RUN["rewards"]:
            self.assertIn(goal, saved)
            self.assertEqual(xp(tag), amount)

    def test_chest_withdrawal_after_restart(self):
        before, after = shot("5-finish"), shot("6-open")
        self.assertEqual(before["inventory"], after["inventory"])
        for field in ("health", "position", "food", "xp", "effects"):
            self.assertEqual(before["state"]["player"][field], after["state"]["player"][field])
        for tag in ("5-trophy", "6-chest", "6-return"):
            self.assertEqual({s["item"]: s["count"] for s in items(tag)}, RUN["trophy_chest"])
            self.assertNotIn(CORE, inventory(tag))
        self.assertEqual(inventory("6-withdraw")[CORE], 1)
        for tag in ("6-open", "6-withdraw", "6-return", "6-finish"):
            self.assertEqual(xp(tag), RUN["restart_xp"])
        self.assertFalse(shot("6-finish")["state"]["player"]["effects"])
