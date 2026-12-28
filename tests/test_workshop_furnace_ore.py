"""Reconcile mining rewards with the separate furnace and ground XP on AutoPickup .4."""

import json
import unittest

from test_workshop_core_pair import CAPTURES, TESTS, block_data, capture, cell_stock
from test_workshop_furnace_xp import BATCHES, GOLD, OUTPUT, RECIPE, tick_bounds
from test_workshop_mining_owners import SILK, orb_state
from test_workshop_mining_pair import EMERALD, PAIR, assert_pair_run, barrier_intervals, debug_awards
from test_workshop_ore_baseline import AIR, DIAMOND, ORE, ground_items, inventory_counts, ore_views, players, xp_totals

RESULT = json.loads((TESTS / "workshop-furnace-ore.json").read_bytes())


def sample(name):
    return capture("furn-ore-" + name)


def gains(before, after):
    return [b - a for a, b in zip(xp_totals(before), xp_totals(after), strict=True)]


class FurnaceMiningTests(unittest.TestCase):
    def test_payouts_match_mining_plus_independent_sources(self):
        running = BATCHES["fixed"]["finish"].copy()
        self.assertEqual(RESULT["start"], running)
        self.assertTrue(any(trial["ticks"][1] - trial["ticks"][0] == 1 for trial in RESULT["combined"].values()))
        for trial in RESULT["combined"].values():
            self.assertGreater(trial["ticks"][1], trial["ticks"][0])
            self.assertIn(trial["mined"], range(9, 22))
            self.assertEqual(trial["gain"], [trial["mined"], 4])
            running = [a + b for a, b in zip(running, trial["gain"], strict=True)]
        for name in ("ordinary", "tagged"):
            row = RESULT[name]
            if name == "ordinary":
                self.assertIn(row["mined"][0], range(18, 43))
            else:
                self.assertEqual(row["mined"][0], 0)
                self.assertEqual(row["ambient"], [62, 62])
            self.assertIn(row["mined"][1], range(18, 43))
            self.assertEqual(row["gain"], [a + b for a, b in zip(row["mined"], row["ground_gain"], strict=True)])
            self.assertEqual(sum(row["ground_gain"]), 62 if name == "tagged" else 0)
            self.assertTrue(all(n >= 0 for n in row["ground_gain"]))
            running = [a + b for a, b in zip(running, row["gain"], strict=True)]
        self.assertEqual(RESULT["early_pickup"], [0, 62])
        running = [a + b for a, b in zip(running, RESULT["early_pickup"], strict=True)]
        self.assertEqual(running, RESULT["finish"])


@unittest.skipUnless(CAPTURES, "requires dedicated Workshop captures")
class FurnaceMiningCaptures(unittest.TestCase):
    def assert_clean(self, frame):
        self.assertEqual(cell_stock(block_data(frame["drive"])), PAIR["drive"])
        for player, orbs in zip(players(frame), frame["orbs"], strict=True):
            self.assertEqual(player["state"]["gamemode"], "survival")
            self.assertEqual(player["server"]["decode_errors"], 0)
            self.assertFalse(ground_items(player))
            self.assertFalse(orbs["entities"])

    def test_furnace_and_ore_both_paid(self):
        for tag, row in RESULT["combined"].items():
            with self.subTest(case=tag):
                before, after = sample(tag + "-before"), sample(tag + "-after")
                self.assert_clean(before)
                self.assert_clean(after)
                self.assertEqual(tick_bounds(after), row["ticks"])
                self.assertEqual(gains(before, after), row["gain"])
                self.assertTrue(all(action[2]["ok"] for action in after["events"]))
                self.assertEqual(before["keys"], ["Backquote"])
                self.assertEqual(before["aim"]["block"]["state"], ORE)
                # The furnace at 409,220,299 stays in the sixth cell until cleanup.
                tail = ("minecraft:furnace",) + (AIR,) * 6
                self.assertEqual(ore_views(before), ((ORE, AIR, ORE, AIR, ORE) + tail,) * 2)
                self.assertEqual(ore_views(after), ((AIR,) * 5 + tail,) * 2)
                full, empty = (block_data(frame["furnace"]) for frame in (before, after))
                self.assertEqual((full["Items"], full["RecipesUsed"]), ([OUTPUT], {RECIPE: 4}))
                self.assertEqual((empty["Items"], empty["RecipesUsed"]), ([], {}))
                self.assertEqual([dict(b - a) for a, b in zip(inventory_counts(before), inventory_counts(after), strict=True)],
                                 [{DIAMOND: 3}, {GOLD: 4}])
                (award,), east = debug_awards(before, after)
                self.assertFalse(east)
                self.assertEqual((award.broken, award.planned, award.items, award.xp), (3, 3, 3, row["mined"]))
                self.assertEqual(award.damage_after - award.damage_before, 3)

    def test_adjacent_veins_and_resident_orb(self):
        for tag in ("ordinary", "tagged"):
            row = RESULT[tag]
            before, after, settled = (sample(tag + "-" + state) for state in ("before", "after", "settled"))
            self.assert_clean(settled)
            self.assertGreater(barrier_intervals(after["outcomes"])[1], 0)
            self.assertEqual(gains(before, settled), row["gain"])
            self.assertEqual([award.xp for (award,) in debug_awards(before, after)], row["mined"])
            if tag == "ordinary":
                expected = dict(inventory_gain=[{DIAMOND: 6}, {EMERALD: 6}], wear=[6, 6],
                                debug=[[6, 6, 6, n] for n in row["mined"]], xp_gain=row["gain"])
                assert_pair_run(self, before, after, expected, ore_input=PAIR["fixtures"]["adjacent"], drive=PAIR["drive"])
            else:
                first, second = orb_state(before["original"]), orb_state(after["recheck"])
                self.assertEqual(first, second)
                self.assertEqual(first[1:], (31, 2))
                self.assertEqual(settled["remaining"], "No entity was found")
                self.assertEqual([dict(b - a) for a, b in zip(inventory_counts(before), inventory_counts(settled), strict=True)],
                                 [SILK, {EMERALD: 6}])
                self.assertEqual(ore_views(after), ((AIR,) * 12,) * 2)

    def test_early_orb_pickup_preceded_the_measured_run(self):
        pilot = sample("pilot")
        self.assert_clean(pilot)
        self.assertEqual(gains(sample("cross2-after"), pilot), RESULT["early_pickup"])
        self.assertEqual(pilot["remaining"], "No entity was found")
        before = sample("tagged-before")
        self.assertEqual(ore_views(pilot), ore_views(before))
        self.assertEqual(xp_totals(pilot), xp_totals(before))
        self.assertEqual(inventory_counts(pilot), inventory_counts(before))
        self.assertEqual(gains(before, sample("tagged-after")), RESULT["tagged"]["mined"])
        self.assertEqual(gains(sample("tagged-after"), sample("tagged-settled")), RESULT["tagged"]["ground_gain"])

    def test_stopped_world_and_avatars(self):
        final = sample("final")
        self.assert_clean(final)
        self.assertEqual(list(xp_totals(final)), RESULT["finish"])
        previous = RESULT["start"]
        for tag in ("ordinary", "cross1", "cross2", "tagged"):
            if tag == "tagged":
                previous = list(xp_totals(sample("pilot")))
            self.assertEqual(list(xp_totals(sample(tag + "-before"))), previous)
            end = "-settled" if tag in ("ordinary", "tagged") else "-after"
            previous = list(xp_totals(sample(tag + end)))
        self.assertEqual(previous, RESULT["finish"])
        self.assertEqual(ore_views(final), ((AIR,) * 12,) * 2)
        for old, new in zip(players(capture("furn-on-initial")), players(final), strict=True):
            self.assertEqual(new["inventory"], old["inventory"])
            for key in ("position", "health"):
                self.assertEqual(new["state"]["player"][key], old["player"][key])
        self.assertEqual(sample("disk"), capture("ore-final-disk"))
