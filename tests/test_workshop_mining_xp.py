"""Separate emitted bottle XP from adjacent vein awards and half-block furnace payouts."""

import json
import re
import unittest

from test_workshop_core_pair import CAPTURES, TESTS, capture
from test_workshop_furnace_ore import RESULT, gains
from test_workshop_furnace_xp import xp
from test_workshop_mining_pair import EMERALD, PAIR, assert_pair_run
from test_workshop_ore_baseline import AIR, DIAMOND, inventory_counts, ore_views, players, xp_totals


REPORT = json.loads((TESTS / "workshop-mining-xp.json").read_bytes())
BOTTLE, SLAB = REPORT["bottle"], REPORT["slab"]
ITEM = "minecraft:experience_bottle"


def sample(tag):
    return capture("furn-ore-suite-" + tag)


class MiningXPReport(unittest.TestCase):
    def test_two_bottles_twelve_ores_and_four_furnace_extractions(self):
        self.assertEqual(REPORT["start"], RESULT["finish"])
        self.assertEqual(REPORT["pilot"], [0, 8])
        self.assertEqual(BOTTLE["collected"], [0, BOTTLE["value"] * BOTTLE["count"]])
        self.assertTrue(3 <= sum(BOTTLE["collected"]) <= 11)
        self.assertTrue(all(18 <= n <= 42 for n in BOTTLE["mined"]))
        self.assertEqual(SLAB["standing"][1], 220.5)
        self.assertEqual(SLAB["payouts"], [[0, 4]] * 4)
        self.assertEqual([end - start for start, end in SLAB["bounds"]], [1, 2, 2, 1])
        rows = [REPORT["start"], REPORT["pilot"], BOTTLE["mined"], BOTTLE["collected"], *SLAB["payouts"]]
        self.assertEqual(list(map(sum, zip(*rows, strict=True))), REPORT["finish"])


@unittest.skipUnless(CAPTURES, "requires dedicated Workshop captures")
class MiningXPCaptures(unittest.TestCase):
    def test_bottle_projectiles_and_first_pickup(self):
        for prefix, amount in (("suite-bottle", 8), ("bottle", BOTTLE["value"])):
            with self.subTest(prefix=prefix):
                throw, impact = (sample(prefix + suffix) for suffix in ("-throw", "-impact"))
                self.assertEqual((throw["projectile"], throw["orbs_nbt"]), ("", ""))
                self.assertEqual(players(throw)[1]["inventory"]["held"]["item"], ITEM)
                self.assertEqual(inventory_counts(throw)[1][ITEM], 1)
                self.assertEqual(inventory_counts(impact)[1][ITEM], 0)
                self.assertEqual(gains(throw, impact), [0, 0])
                trace = impact["projectiles"]
                self.assertEqual(len(trace), BOTTLE["steps"] + 1)
                self.assertEqual(trace[-1], "")
                ids = []
                for state in trace[:-1]:
                    self.assertEqual(state.count(ITEM), 1)
                    ids.append(re.search(r"UUID: (\[I;[^\]]+\])", state)[1])
                self.assertEqual(len(set(ids)), 1)
                orb = impact["orbs_nbt"]
                self.assertEqual(orb.count("UUID:"), 1)
                self.assertEqual(re.findall(r"Value: (\d+)s", orb), [str(amount)])
                self.assertEqual(re.findall(r"Count: (\d+)", orb), [str(BOTTLE["count"])])
        pilot = sample("pilot")
        self.assertEqual(gains(sample("suite-bottle-impact"), pilot), REPORT["pilot"])
        self.assertEqual(pilot["remaining"], "")
        self.assertEqual(ore_views(pilot), ore_views(sample("bottle-throw")))
        self.assertEqual(xp_totals(pilot), xp_totals(sample("bottle-throw")))

    def test_existing_orb_keeps_identity_and_value_during_both_breaks(self):
        impact, before, after, settled = (sample("bottle-" + stage)
                                          for stage in ("impact", "before", "after", "settled"))
        self.assertEqual(impact["orbs_nbt"], before["original"])
        self.assertEqual(before["original"], after["recheck"])
        self.assertEqual(gains(impact, before), [0, 0])
        expected = dict(inventory_gain=[{DIAMOND: 6}, {EMERALD: 6}], wear=[6, 6],
                        debug=[[6, 6, 6, n] for n in BOTTLE["mined"]], xp_gain=BOTTLE["mined"],
                        orb_values=[BOTTLE["value"]])
        assert_pair_run(self, before, after, expected, ore_input=PAIR["fixtures"]["adjacent"], drive=PAIR["drive"])
        self.assertEqual(gains(after, settled), BOTTLE["collected"])
        self.assertEqual(settled["remaining"], "")
        self.assertEqual(inventory_counts(after), inventory_counts(settled))

    def test_saved_pair_and_furnace_continuity(self):
        initial, slab, final = map(sample, ("initial", "slab", "final"))
        self.assertEqual(list(xp_totals(initial)), REPORT["start"])
        self.assertEqual(xp_totals(initial), xp_totals(sample("suite-bottle-throw")))
        self.assertEqual(slab["slab"], ["minecraft:stone_slab[type=bottom,waterlogged=false]"] * 2)
        previous = list(xp_totals(sample("bottle-settled")))
        self.assertEqual(list(xp_totals(slab)), previous)
        for i in range(1, len(SLAB["bounds"]) + 1):
            self.assertEqual(xp(capture(f"furn-suite-slab{i}-before")), previous)
            previous = xp(capture(f"furn-suite-slab{i}-after"))
        self.assertEqual(previous, REPORT["finish"])
        self.assertEqual(list(xp_totals(final)), REPORT["finish"])
        self.assertEqual(ore_views(final), ((AIR,) * 12,) * 2)
        self.assertIn("20.0 per second", final["rate"])
        self.assertEqual(initial["drive"], final["drive"])
        for a, b in zip(players(initial), players(final), strict=True):
            self.assertEqual(a["inventory"], b["inventory"])
            for field in ("health", "position"):
                self.assertEqual(a["state"]["player"][field], b["state"]["player"][field])
        self.assertEqual(sample("disk"), capture("furn-ore-disk"))
