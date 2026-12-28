"""Check concurrent Vein Miner requests and the initial misrouted ore drops."""

from collections import Counter
import json
import re
from typing import NamedTuple
import unittest

from test_workshop_core_pair import CAPTURES, TESTS, block_data, capture, cell_stock
from test_workshop_ore_baseline import (
    AIR, DIAMOND, PICK, block_drops_enabled, ground_items, inventory_counts, ore_views, pickup_enabled, players,
    xp_totals,
)


PAIR = json.loads((TESTS / "workshop-mining-pair.json").read_bytes())
RUNS = PAIR["runs"]
ORE_XP = json.loads((TESTS / "workshop-ore-xp.json").read_bytes())
EMERALD = "minecraft:emerald"
DIAMOND_TARGET = "minecraft:deepslate_diamond_ore"
EMERALD_TARGET = "minecraft:deepslate_emerald_ore"
DEBUG = re.compile(r"\[veinminer\] Shapeless: (\d+)/(\d+) blocks, tool damage (\d+)->(\d+), "
                   r".*?, items (\d+) in stacks .*?, xp (\d+)$")
BREAKS = re.compile(r"Shapeless broke (\d+) of (\d+) planned blocks")


class Award(NamedTuple):
    broken: int
    planned: int
    damage_before: int
    damage_after: int
    items: int
    xp: int


def sample(stage):
    return capture("duo-" + stage)


def barrier_intervals(outcomes):
    """Return the start skew and intersection of two monotonic control-call intervals, in ns."""
    first, second = outcomes
    for start, end, _ in (first, second):
        if type(start) is not int or type(end) is not int or end <= start:
            raise ValueError("Invalid paired mining-control interval")
    return abs(first[0] - second[0]), min(first[1], second[1]) - max(first[0], second[0])


def debug_awards(before, after):
    """Return the new Vein Miner debug records for each guest, in capture order."""
    def recorded(guest):
        rows = Counter()
        for line in guest["server"]["chat"]:
            if "[veinminer] Shapeless:" in line:
                match = DEBUG.search(line)
                if match is None:
                    raise ValueError("Unrecognized Shapeless mining debug record")
                rows[Award(*map(int, match.groups()))] += 1
        return rows

    return tuple(tuple((recorded(new) - recorded(old)).elements())
                 for old, new in zip(players(before), players(after), strict=True))


def assert_pair_run(test, before, after, expected, *, ore_input, drive):
    """Check an adjacent or shared vein from both clients against one receipt row.

    `expected` contains wear, xp_gain, debug and inventory_gain in guest order.
    Optional timing_ns pins the measured interval intersection and start skew.
    Optional target_ores, enchantments, ground_items, orb_values and block_drops describe variations.
    """
    blocks = sum(ore_input.values())
    outcomes = after["outcomes"]
    skew, overlap = barrier_intervals(outcomes)
    test.assertGreater(overlap, 0)
    if "timing_ns" in expected:
        test.assertEqual([skew, overlap], expected["timing_ns"])
    test.assertEqual(block_drops_enabled(before), expected.get("block_drops", True))
    test.assertEqual(before["keys"], [["Backquote"], ["Backquote"]])
    test.assertEqual([Counter(view) for view in ore_views(before)], [Counter(ore_input)] * 2)
    test.assertEqual(ore_views(after), ((AIR,) * blocks,) * 2)
    for frame in (before, after):
        test.assertEqual(cell_stock(block_data(frame["drive"])), drive)
        for guest in players(frame):
            test.assertEqual(guest["state"]["gamemode"], "survival")
            test.assertTrue(guest["server"]["joined"])
    awards = debug_awards(before, after)
    earned = tuple(new - old for old, new in zip(xp_totals(before), xp_totals(after), strict=True))
    test.assertEqual(list(earned), expected["xp_gain"])
    enchants = expected.get("enchantments", [{}, {}])
    target = [entry["block"] for entry in before["target"]]
    if "target_ores" in expected:
        test.assertEqual([entry["block"] for entry in target], expected["target_ores"])
    for i, (guest_before, guest_after) in enumerate(zip(players(before), players(after), strict=True)):
        with test.subTest(guest=i):
            mine = outcomes[i][2]
            test.assertTrue(mine["ok"])
            test.assertGreater(mine["ticks"], 0)
            test.assertEqual((mine["pos"], mine["block_before"], mine["block"]),
                             (target[i]["pos"], target[i]["block"], AIR))
            inv_before, inv_after = (guest["inventory"] for guest in (guest_before, guest_after))
            old_pick, new_pick = (inv["held"] for inv in (inv_before, inv_after))
            wear_before, wear_after = (pick.get("damage", 0) for pick in (old_pick, new_pick))
            test.assertEqual(wear_after - wear_before, expected["wear"][i])
            for pick in (old_pick, new_pick):
                test.assertEqual(pick["item"], PICK)
                actual = json.loads(pick.get("components", "{}")).get("minecraft:enchantments", {})
                test.assertEqual(actual, enchants[i])
            result = expected["inventory_gain"][i]
            test.assertEqual(inv_after["counts"], Counter(inv_before["counts"]) + Counter(result))
            test.assertEqual(mine["picked_up"], result)
            if expected["debug"][i] is None:
                test.assertEqual(awards[i], ())
            else:
                award, = awards[i]
                test.assertEqual([award.broken, award.planned, award.items, award.xp], expected["debug"][i])
                test.assertEqual((award.damage_before, award.damage_after, award.xp), (wear_before, wear_after, earned[i]))
    logged = [tuple(map(int, match.groups())) for line in after["log"] if (match := BREAKS.search(line))]
    test.assertCountEqual(logged, [(award.broken, award.planned) for rows in awards for award in rows])
    ground = expected.get("ground_items", {})
    test.assertEqual([ground_items(guest) for guest in players(before)], [{}, {}])
    test.assertEqual([ground_items(guest) for guest in players(after)], [ground, ground])
    if not ground:
        test.assertEqual([(mine["drops"], mine["items_left_on_ground"]) for _, _, mine in outcomes], [({}, 0)] * 2)
    test.assertEqual([[orb["value"] for orb in view["entities"]] for view in after["orbs"]],
                     [expected.get("orb_values", [])] * 2)


class MiningPairReceiptTests(unittest.TestCase):
    def test_initial_xp_continues_the_ore_trial(self):
        self.assertEqual(PAIR["initial_xp"], ORE_XP["saved_xp"])

    def test_drop_totals_and_only_first_adjacent_misattribution(self):
        self.assertEqual(RUNS["adjacent"]["inventory_gain"], [{DIAMOND: 6, EMERALD: 6}, {}])
        self.assertEqual(RUNS["adjacent"]["misrouted"], {EMERALD: 6})
        self.assertEqual(RUNS["second"]["inventory_gain"], [{DIAMOND: 6}, {EMERALD: 6}])
        self.assertEqual(RUNS["shared"]["inventory_gain"], [{DIAMOND: 12}, {}])
        self.assertEqual(RUNS["silk"]["xp_gain"][0], 0)
        for name, row in RUNS.items():
            with self.subTest(name=name):
                self.assertEqual(sum(row["wear"]), sum(PAIR["fixtures"][row["fixture"]].values()))
                self.assertEqual(sum(sum(gain.values()) for gain in row["inventory_gain"]), sum(row["wear"]))
                self.assertEqual(row["xp_gain"], [debug[3] if debug else 0 for debug in row["debug"]])


@unittest.skipUnless(CAPTURES, "requires private paired Workshop mining snapshots")
class MiningPairFixtureTests(unittest.TestCase):
    def test_concurrent_ore_baselines_account_for_both_guests(self):
        initial = sample("initial")
        self.assertEqual(xp_totals(initial), tuple(PAIR["initial_xp"]))
        self.assertEqual(cell_stock(block_data(initial["drive"])), PAIR["drive"])
        self.assertEqual(ore_views(initial), ((AIR,) * 12,) * 2)
        self.assertEqual([ground_items(guest) for guest in players(initial)], [{}, {}])
        self.assertEqual([pickup_enabled(line) for line in initial["settings"]], [True, True])
        current_xp = xp_totals(initial)
        for name, expected in RUNS.items():
            with self.subTest(run=name):
                before, after = (sample(f"{name}-{stage}") for stage in ("before", "after"))
                self.assertEqual(xp_totals(before), current_xp)
                fixture = expected["fixture"]
                targets = [DIAMOND_TARGET, DIAMOND_TARGET if fixture == "shared" else EMERALD_TARGET]
                assert_pair_run(self, before, after, expected | {"target_ores": targets},
                                ore_input=PAIR["fixtures"][fixture], drive=PAIR["drive"])
                current_xp = xp_totals(after)
