"""Workshop overflow accounting across one ordinary close and a client-only disconnect."""
from collections import Counter
import json
import os
from pathlib import Path
import re
import unittest

from test_outlands_overflow import catch_contents, client_slots, filled_slots, slot_counts, total

ROOT = Path(__file__).resolve().parents[1]
REPORT = json.loads((ROOT / "tests/workshop-overflow.json").read_bytes())
FIXTURE = os.getenv("INFINITY_OUTLANDS_CPU_DIR")
SETUP = REPORT["setup"]
CHECKPOINTS = REPORT["checkpoints"]
CONTAINERS = REPORT["containers"]
SPARE = REPORT["one_spare_disconnect"]
MARKERS = {SETUP["cursor_item"]: SETUP["stack_size"], SETUP["grid_item"]: SETUP["stack_size"]}


def capture(name, series="catch"):
    return json.loads((Path(FIXTURE) / "cpu-cancel" / f"{series}-{name}.json").read_bytes())


def stack(row):
    return row["item"].removeprefix("minecraft:"), row["count"]


def ground_counts(sample):
    counts = Counter()
    for entity in sample["items"]:
        item, count = stack(entity["item"])
        counts[item] += count
    return counts


def tick(sample):
    return int(re.search(r"The game time is (\d+) tick\(s\)", sample["tick"])[1])


class WorkshopOverflowTests(unittest.TestCase):
    def test_recorded_workshop_build(self):
        target = json.loads((ROOT / "pack/workshop.json").read_bytes())["target"]
        terminal = json.loads((ROOT / "pack/workshop-terminal.json").read_bytes())
        self.assertEqual((REPORT["game"], REPORT["horizon"]), (target["game"], target["horizon"]))
        self.assertEqual(REPORT["ae2"], terminal["ae2"]["version"])

    def test_recorded_overflow_drains_once(self):
        self.assertEqual(REPORT["normal_close"]["free_slots"], 1)
        self.assertEqual(REPORT["abrupt_disconnect"]["free_slots"], 0)
        self.assertIs(REPORT["abrupt_disconnect"]["client_process_stopped"], True)
        self.assertIs(REPORT["abrupt_disconnect"]["host_kept_running"], True)
        self.assertEqual(CHECKPOINTS["one-spill"]["ground"], {"sandstone": 64})
        self.assertEqual(CHECKPOINTS["abrupt"]["ground"], MARKERS)
        self.assertEqual((CHECKPOINTS["locked"]["guests"], CHECKPOINTS["abrupt"]["guests"]), (2, 1))
        self.assertEqual(CHECKPOINTS["held"]["elapsed_ticks"] - CHECKPOINTS["partial"]["elapsed_ticks"], 97)
        self.assertEqual(CHECKPOINTS["held"]["containers"], CHECKPOINTS["reopened"]["containers"])
        for phase in ("held", "draining", "complete"):
            groups = CONTAINERS[phase]
            self.assertEqual((len(groups["hoppers"]), len(groups["barrels"])), (SETUP["catch_lanes"],) * 2)
            self.assertEqual(total(groups["hoppers"] + groups["barrels"]), MARKERS)
        self.assertEqual(sum(total(CONTAINERS["held"]["hoppers"]).values()), 125)
        self.assertEqual(sum(total(CONTAINERS["held"]["barrels"]).values()), 3)
        self.assertEqual(total(CONTAINERS["draining"]["hoppers"]), {"sandstone": 28})
        self.assertFalse(total(CONTAINERS["complete"]["hoppers"]))
        self.assertEqual(REPORT["rejoined"]["inventory"], {SETUP["filler"]: 36 * 64})

    def test_one_spare_slot_distinguishes_close_from_disconnect(self):
        self.assertEqual(SPARE["free_slots"], REPORT["normal_close"]["free_slots"])
        self.assertIs(SPARE["client_process_stopped"], True)
        self.assertIs(SPARE["host_restarted"], False)
        self.assertEqual(SPARE["checkpoints"]["abrupt"]["ground"], MARKERS)
        self.assertEqual(sum(total(SPARE["draining"]["hoppers"]).values()), 117)
        self.assertEqual(sum(total(SPARE["draining"]["barrels"]).values()), 11)
        self.assertEqual(total(SPARE["draining"]["hoppers"] + SPARE["draining"]["barrels"]), MARKERS)
        self.assertEqual(SPARE["rejoined_inventory"], {SETUP["filler"]: 35 * 64})


@unittest.skipUnless(FIXTURE, "requires private Workshop overflow captures")
class WorkshopOverflowFixtureTests(unittest.TestCase):
    def test_physical_slots_before_close_and_abrupt_disconnect(self):
        initial, restored = (capture(name) for name in ("initial-full", "restored-full"))
        for inventory in (initial, restored):
            self.assertEqual(filled_slots(inventory), SETUP["inventory_slots"])
        self.assertEqual(slot_counts(initial), slot_counts(restored))
        for phase, start, case in (
            ("one-held", initial, REPORT["normal_close"]),
            ("full-held", restored, REPORT["abrupt_disconnect"]),
        ):
            with self.subTest(phase=phase):
                self.check_open_inventory(capture(phase), start, case)
        closed = capture("one-closed")
        self.assertIsNone(closed["inventory"]["carried"])
        self.assertEqual(closed["screen"]["screen"], "playing")
        self.assertEqual(stack(client_slots(closed)[REPORT["normal_close"]["returned_to_slot"]]),
                         (SETUP["cursor_item"], 64))
        self.assertEqual(slot_counts(closed), slot_counts(capture("one-held")) + Counter({"cobblestone": 64}))

    def check_open_inventory(self, sample, start, case):
        self.assertEqual(filled_slots(sample), SETUP["inventory_slots"] - case["free_slots"])
        self.assertEqual(sample["screen"]["craft_size"], SETUP["craft_grid_size"])
        before = client_slots(start)
        self.assertEqual(stack(before[case["cursor_from_slot"]]), (SETUP["cursor_item"], 64))
        self.assertEqual(stack(before[case["grid_from_slot"]]), (SETUP["grid_item"], 64))
        self.assertEqual(stack(sample["inventory"]["carried"]), (SETUP["cursor_item"], 64))
        self.assertEqual(sample["inventory"]["carried"], sample["screen"]["carried"])
        grid, = [row for row in sample["screen"]["slots"] if row["slot"] == SETUP["grid_slot"]]
        self.assertEqual(stack(grid), (SETUP["grid_item"], 64))
        for slot in case["operator_filled_slots"]:
            self.assertEqual(stack(client_slots(sample)[slot]), (SETUP["filler"], 64))

    def check_hopper_views(self, checkpoints, groups, origin, series="catch"):
        baseline = tick(capture(origin, series))
        observer = capture("before-E")
        for phase, expected in checkpoints.items():
            with self.subTest(phase=phase):
                sample = capture(phase, series)
                self.assertEqual(tick(sample) - baseline, expected["elapsed_ticks"])
                players = re.match(r"There are (\d+) of a max of \d+ players online", sample["players"])
                self.assertEqual(int(players[1]), expected["guests"])
                self.assertEqual(ground_counts(sample), expected["ground"])
                self.assertEqual(catch_contents(sample["catch"]), groups[expected["containers"]])
                self.assertEqual(sample["observer"]["inventory"], observer["inventory"])
                self.assertEqual(sample["observer"]["state"]["player"]["xp"], observer["state"]["player"]["xp"])

    def test_locked_hoppers_survive_restart_then_drain(self):
        self.check_hopper_views(CHECKPOINTS, CONTAINERS, "one-spill")
        for name, stage in (("restart-disk", "held"), ("final-disk", "complete")):
            self.assertEqual(catch_contents(capture(name)), CONTAINERS[stage])

    def test_one_spare_slot_still_spills_both_on_process_exit(self):
        initial, held, joined = (capture(name, "spare") for name in ("initial", "held", "rejoined"))
        self.assertEqual(filled_slots(initial), SETUP["inventory_slots"])
        self.check_open_inventory(held, initial, SPARE)
        self.check_hopper_views(SPARE["checkpoints"], CONTAINERS | {"spare-draining": SPARE["draining"]},
                               "start", "spare")
        self.assertEqual(catch_contents(capture("final-disk", "spare")), CONTAINERS["complete"])
        self.check_rejoined_inventory(joined, held, SPARE["rejoined_inventory"])

    def test_departing_guest_retains_full_slots_and_empty_transient_slots(self):
        before = capture("full-held")
        for phase in ("rejoined", "rejoined-grid"):
            with self.subTest(phase=phase):
                self.check_rejoined_inventory(capture(phase), before, REPORT["rejoined"]["inventory"])
        grid = capture("rejoined-grid")["screen"]
        self.assertIsNone(grid["carried"])
        self.assertEqual([row["item"] for row in grid["slots"] if 100 <= row["slot"] <= 103], [None] * 4)

    def check_rejoined_inventory(self, sample, before, counts):
        baseline_xp = capture("before-W")["state"]["player"]["xp"]
        self.assertIsNone(sample["inventory"]["carried"])
        self.assertEqual(sample["state"]["gamemode"], SETUP["gamemode"])
        self.assertEqual(client_slots(sample), client_slots(before))
        for section in ("armor", "offhand"):
            self.assertEqual(sample["inventory"][section], before["inventory"][section])
        self.assertEqual(sample["state"]["player"]["xp"], baseline_xp)
        self.assertEqual(baseline_xp["total"], REPORT["rejoined"]["xp"])
        self.assertEqual(slot_counts(sample), counts)

    def test_both_guest_inventories_and_xp_match_after_cleanup(self):
        for guest in ("W", "E"):
            with self.subTest(guest=guest):
                before, after = (capture(f"{phase}-{guest}") for phase in ("before", "after"))
                self.assertEqual(client_slots(before), client_slots(after))
                for section in ("armor", "offhand"):
                    self.assertEqual(before["inventory"][section], after["inventory"][section])
                self.assertEqual(len(client_slots(after)) + len(after["inventory"]["armor"]) + 1,
                                 REPORT["cleanup"]["slots_checked_per_guest"])
                self.assertEqual(before["state"]["player"]["xp"], after["state"]["player"]["xp"])
                self.assertIsNone(after["inventory"]["carried"])


if __name__ == "__main__":
    unittest.main()
