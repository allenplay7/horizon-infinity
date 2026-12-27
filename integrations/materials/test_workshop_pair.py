"""Check the two-guest results and, when supplied, the closed Windows world."""
import json
import os
from pathlib import Path
import unittest

from check_workshop_pair import RECORD, check

RUN = json.loads(RECORD.read_bytes())


class WorkshopPair(unittest.TestCase):
    def test_only_one_winner_per_withdrawal(self):
        evidence = RUN["enders"]
        self.assertEqual(evidence["initial_count"], 37)
        self.assertEqual(evidence["shared_count_at_restart"], 37)
        self.assertEqual(evidence["mirror_counts_after_each"], [0, 0])
        for phase, order in [("before_restart", RUN["players"]), ("after_restart", RUN["players"][::-1])]:
            data = evidence[phase]
            self.assertEqual(data["join_order"], order)
            self.assertEqual(data["errors"], 0)
            self.assertEqual([r[0] for r in data["rounds"]], list(range(1, 9)))
            for _, a, b in data["rounds"]:
                self.assertIn((a, b), [(0, 37), (37, 0)])

    def test_private_slots_and_reopens(self):
        data = RUN["lootr"]
        self.assertEqual(data["claim_markers"], 2)
        self.assertEqual(data["scores_after_reopens"], [1, 1])
        first = data["first"]
        self.assertEqual(list(map(len, first)), [8, 11])
        amber, violet = map(dict, first)
        self.assertEqual(amber.pop("300"), ["minecraft:golden_horse_armor", 1])
        amber["0"] = first[0]["300"]
        self.assertEqual(data["after_armor"], [amber, violet])
        for i, (bag, src, dst) in enumerate(((amber, "305", "1"), (violet, "310", "0"))):
            bag[dst] = bag.pop(src)
            self.assertEqual(bag[dst], ["farmersdelight:tomato_seeds", i + 2])
        self.assertEqual(data["after_seeds"], [amber, violet])
        self.assertEqual(data["after_restart"], [amber, violet])

    def test_disconnect_control(self):
        linked, vanilla, closed = RUN["cursor"]
        self.assertEqual([linked["menu"], vanilla["menu"]], ["enderstorage:ender_chest", "minecraft:chest"])
        for observation in (linked, vanilla):
            self.assertEqual(observation["ground"], 37)
            self.assertNotEqual(observation["leaving"], observation["collector"])
        self.assertTrue(closed["closed_before_leaving"])
        self.assertEqual((closed["ground"], closed["kept_after_reconnect"]), (0, 37))

    @unittest.skipUnless(os.environ.get("INFINITY_PAIR_WORLD"), "local Workshop pair world")
    def test_both_persisted_claims(self):
        check(Path(os.environ["INFINITY_PAIR_WORLD"]), RUN)
