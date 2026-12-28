"""Synthetic offline regressions for the Max smithing receipt verifier."""
from copy import deepcopy
import json
import os
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
import unittest

TOOL = runpy.run_path(str(Path(__file__).resolve().parents[1] / "tools/max_smithing.py"))
ITEMS = TOOL["ITEMS"]
HEADER = "inputs=3 kinds=40 station_slots=4 candidates=36 first_candidates=[4, 5, 6, 7, 8, 9]\n"


def put(screen, slot, item=None, **metadata):
    row = next(row for row in screen["slots"] if row["slot"] == slot)
    row.clear()
    row.update(slot=slot, item=item)
    if item is not None:
        row.update(count=1, **metadata)


def fixture(missing=None):
    ids = [*sorted(TOOL["PLAYER_SLOTS"]), *TOOL["STATION_SLOTS"]]
    screen = {"screen": "station", "station": "Smithing", "container": None, "carried": None,
              "slots": [{"slot": slot, "item": None} for slot in ids]}
    for slot, item in enumerate(ITEMS):
        if slot != missing:
            put(screen, slot, item)
    put(screen, 16, "minecraft:bread", components='{"minecraft:custom_name":"Fixture"}')
    return screen


def failure(index):
    return HEADER + f"input {index}: no distinct inventory stack met the required count\n"


def successful_clicks():
    return HEADER + "".join(
        f"input {index}: click=true item={item} required=1 source=1->0 station=0->1 landed=true\n"
        for index, item in enumerate(ITEMS)
    )


class SmithingTests(unittest.TestCase):
    def test_both_missing_inputs_match_same_untouched_menu(self):
        for case, index in (("missing-second", 1), ("missing-third", 2)):
            with self.subTest(case=case):
                screen = fixture(index)
                self.assertTrue(TOOL["check"](screen, {"screen": deepcopy(screen)}, failure(index), case)["verified"])

    def test_rejects_wrong_missing_index_early_click_or_unlogged_movement(self):
        before = fixture(2)
        with self.assertRaisesRegex(ValueError, "Wrong missing input index"):
            TOOL["check"](before, before, failure(1), "missing-third")
        with self.assertRaisesRegex(ValueError, "clicked a slot"):
            TOOL["check"](before, before, failure(2) + "input 0: click=true\n", "missing-third")
        after = deepcopy(before)
        put(after, 0)
        put(after, 600, ITEMS[0])
        with self.assertRaisesRegex(ValueError, "slots changed"):
            TOOL["check"](before, after, failure(2), "missing-third")
        after = deepcopy(before)
        put(after, 16, "minecraft:bread")
        with self.assertRaisesRegex(ValueError, "slots changed"):
            TOOL["check"](before, after, failure(2), "missing-third")

    def test_rejects_empty_wrong_or_prepopulated_station_and_carried_stack(self):
        before = fixture(2)
        with self.assertRaisesRegex(ValueError, "open controller Smithing"):
            TOOL["check"]({**before, "station": "Anvil"}, before, failure(2), "missing-third")
        with self.assertRaisesRegex(ValueError, "all 36 player slots"):
            TOOL["check"]({**before, "slots": []}, before, failure(2), "missing-third")
        with self.assertRaisesRegex(ValueError, "carried stack"):
            TOOL["check"](before, {**before, "carried": {"item": ITEMS[0], "count": 1}}, failure(2), "missing-third")
        with self.assertRaisesRegex(ValueError, "container changed"):
            TOOL["check"](before, {**before, "container": [1, 2, 3]}, failure(2), "missing-third")
        prefilled = deepcopy(before)
        put(prefilled, 600, ITEMS[0])
        with self.assertRaisesRegex(ValueError, "not empty before"):
            TOOL["check"](prefilled, prefilled, failure(2), "missing-third")

    def test_positive_checks_input_order_output_and_retained_other_inventory(self):
        before = fixture()
        put(before, 1, ITEMS[1], damage=8)
        after = deepcopy(before)
        for index, item in enumerate(ITEMS):
            put(after, index)
            put(after, 600 + index, item, **({"damage": 8} if index == 1 else {}))
        put(after, 650, TOOL["RESULT"])
        trace = successful_clicks()
        self.assertTrue(TOOL["check"](before, after, trace, "complete")["verified"])
        with self.assertRaisesRegex(ValueError, "Wrong ingredient index"):
            TOOL["check"](before, after, trace.replace("input 1:", "input 0:"), "complete")
        put(after, 16, "minecraft:apple")
        with self.assertRaisesRegex(ValueError, "Unrelated player inventory changed"):
            TOOL["check"](before, after, trace, "complete")

    def test_saved_multiplayer_transfers(self):
        folder = Path(__file__).resolve().parent
        trial = json.loads((folder / "max-smithing.json").read_bytes())
        lock = json.loads((folder.parent / "registry/max-tab.json").read_bytes())["preflight"]
        self.assertEqual(trial["sha256"], lock["sha256"])
        scenario = trial["scenario"]
        self.assertEqual(scenario["jei"], lock["replace"]["jei_hzn"]["version"])

        def recorded(occupied):
            # The saved summary omits the empty controller slots.
            rows = {row["slot"]: row for row in occupied}
            self.assertEqual(len(occupied), len(rows))
            ids = sorted(TOOL["PLAYER_SLOTS"] | set(TOOL["STATION_SLOTS"]))
            self.assertTrue(rows.keys() <= set(ids))
            return {"screen": "station", "station": "Smithing", "container": None, "carried": None,
                    "slots": [rows.get(slot, {"slot": slot, "item": None}) for slot in ids]}

        cases = scenario["smithing"]
        self.assertCountEqual([case["case"] for case in cases], list(TOOL["CASES"]))
        for row in cases:
            result = TOOL["check"](recorded(row["prior"]), recorded(row["after"]),
                                   "\n".join(row["trace"]), row["case"])
            self.assertTrue(result["verified"])
        self.assertEqual(scenario["saved"]["inventory"][TOOL["RESULT"]], 1)

    def test_rejects_mislabeled_screen(self):
        before = fixture(1)
        after = dict(before, screen="container")
        with self.assertRaisesRegex(ValueError, "Smithing menu"):
            TOOL["check"](before, after, failure(1), "missing-second")

    def test_trace_must_be_fresh_and_precede_after_snapshot(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            before, after, trace = (root / name for name in ("before.json", "after.json", "transfer-station.txt"))
            for path in (before, after):
                path.write_text(json.dumps(fixture(2)), encoding="utf-8")
            trace.write_text(failure(2), encoding="utf-8")
            for path, seconds in ((before, 1_750_000_010), (after, 1_750_000_030), (trace, 1_750_000_020)):
                os.utime(path, (seconds, seconds))
            self.assertTrue(TOOL["verify"](before, after, trace, "missing-third")["verified"])
            for time in (1_750_000_000, 1_750_000_010, 1_750_000_040):
                with self.subTest(time=time):
                    os.utime(trace, (time, time))
                    with self.assertRaisesRegex(ValueError, "stale or outside"):
                        TOOL["verify"](before, after, trace, "missing-third")


if __name__ == "__main__":
    unittest.main()
