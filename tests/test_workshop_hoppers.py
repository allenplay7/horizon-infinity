"""Check dual-hopper verification and optionally inspect a closed Workshop save."""
from copy import deepcopy
import json
import os
from pathlib import Path
import runpy
import unittest


ROOT = Path(__file__).resolve().parents[1]
CHECK = runpy.run_path(str(ROOT / "integrations/automation/check_hoppers.py"))
FREQUENCIES = CHECK["FREQUENCIES"]
OVERWORLD, NETHER = CHECK["DIMENSIONS"]
NUGGET = "minecraft:gold_nugget"
EXPECTED = [[2, 5, 7], [11, 13, 17], [19, 23, 29], [31, 37, 41]]


def stack(count, slot=0):
    return {"Slot": slot, "id": NUGGET, "count": count}


def fixture():
    state = {"dimensions": {OVERWORLD: {}, NETHER: {}}, "store": {}}
    for index, (frequency, (overworld, nether, shared)) in enumerate(zip(FREQUENCIES, EXPECTED)):
        state["store"][frequency] = [stack(shared, 1)]
        for side, (dimension, output) in enumerate(((OVERWORLD, overworld), (NETHER, nether))):
            state["dimensions"][dimension][frequency] = {
                "input": {}, "feed": {}, "drain": {}, "output": {"Items": [stack(output)]},
                "chest": {"Items": [stack(shared, 1)], "frequency": frequency,
                          "uid": 2 * index + side + 1},
            }
    return state


def encoded_stack(count):
    item = NUGGET.encode()
    return (b"\x0a\x08\x00\x02id" + len(item).to_bytes(2, "big") + item
            + b"\x03\x00\x05count" + count.to_bytes(4, "big") + b"\x00").hex()


class WorkshopDualHopperSave(unittest.TestCase):
    def test_recorded_hopper_transfers(self):
        record = json.loads(CHECK["RECORD"].read_bytes())
        pin = json.loads((ROOT / "pack/workshop-dimstorage.json").read_bytes())
        self.assertEqual(record["previous_source"], pin["menus"])
        self.assertEqual(record["source"], pin["source"])
        self.assertEqual(record["previous_outputs"], [[1, 1], [1, 0], [1, 0], [1, 0]])
        self.assertEqual(len(record["first_tick"]), 4)
        for row in record["first_tick"]:
            self.assertIn(row, ([1, 0], [0, 1]))
        self.assertEqual(record["fresh"], [[1, 0]] * 4)
        requests = record["guest_checks"]["together"] + record["guest_checks"]["staggered"]
        self.assertEqual(len(requests), 24)
        for row in requests:
            self.assertIn(row, ([16, 0], [0, 16]))
        checkpoints = record["counts"]
        stages = {
            "empty": (0, 0), "one_ready": (0, 1), "first_drained": (1, 0),
            "seven_ready": (1, 7), "seven_drained": (8, 0),
            "both_ready": (8, 13), "both_drained": (21, 0), "moving": (32, 0)
        }
        for stage, (output, shared) in stages.items():
            rows = checkpoints[stage]
            self.assertEqual(len(rows), 4)
            for west, east, channel in rows:
                self.assertEqual((west + east, channel), (output, shared), stage)
        self.assertEqual(record["final"], checkpoints["parked"])
        self.assertEqual(len(record["final"]), 4)
        for i, (west, east, channel) in enumerate(record["final"]):
            self.assertEqual((west + east, channel), (32, i + 1))
            self.assertGreater(min(west, east), 0)
        self.assertEqual(sum(map(sum, record["final"])), 138)
        self.assertEqual(record["restart"], record["final"])

    def test_completed_fixture(self):
        CHECK["validate"](fixture(), EXPECTED)

    def test_persisted_changes_fail(self):
        prefix = ("dimensions", NETHER, FREQUENCIES[0])
        cases = (
            (prefix + ("input", "Items"), [stack(1)], "0 gold nuggets.*input"),
            (prefix + ("feed", "Items"), [stack(1)], "0 gold nuggets.*feed"),
            (prefix + ("drain", "Items"), [stack(1)], "0 gold nuggets.*drain"),
            (prefix + ("output", "Items"), [stack(6)], "5 gold nuggets.*output"),
            (prefix + ("chest", "Items"), [stack(7, 2)], "Mirror differs"),
            (prefix + ("chest", "frequency"), FREQUENCIES[1], "Wrong chest frequency"),
            (prefix + ("chest", "uid"), 8, "eight distinct"),
            (("store", FREQUENCIES[0]), [stack(8, 1)], "7 gold nuggets in backing store"),
            (("store", FREQUENCIES[0]), [], "7 gold nuggets in backing store"),
            (("store", FREQUENCIES[0]), [stack(3), stack(4)], "Invalid item stack"),
        )
        for path, value, error in cases:
            with self.subTest(path=path, value=value):
                state = fixture()
                parent = state
                for key in path[:-1]:
                    parent = parent[key]
                parent[path[-1]] = value
                with self.assertRaisesRegex(ValueError, error):
                    CHECK["validate"](state, EXPECTED)

    def test_store_parser_selects_fixture_frequencies(self):
        encoded = encoded_stack(7)
        header = "# dimstorage 1\nf public,4274\ni 1 hex:00\nf public,4280\n"
        parse = CHECK["parse_store"]
        self.assertEqual(parse(header + f"i 1 hex:{encoded}\nf public,4281\n"),
                         {"public,4280": [stack(7, 1)], "public,4281": []})
        for suffix in ("i 1 hex:0a\n", "i 1 hex:0000\n", "f public,4280\n"):
            with self.subTest(suffix=suffix), self.assertRaises(ValueError):
                parse(header + suffix)

    @unittest.skipUnless(os.environ.get("INFINITY_HOPPER_WORLD"), "local Workshop dual-hopper save")
    def test_closed_world(self):
        expected = json.loads(CHECK["RECORD"].read_bytes())["final"]
        CHECK["validate"](CHECK["snapshot"](Path(os.environ["INFINITY_HOPPER_WORLD"])), expected)
