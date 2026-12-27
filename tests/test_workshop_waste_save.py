"""Check saved waste accounting and optionally inspect the closed Workshop world."""
from copy import deepcopy
import json
import os
import re
from pathlib import Path
import runpy
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
CHECK = runpy.run_path(str(ROOT / "integrations/energy/check_waste.py"))
FIXTURE = {
    "reactor": {"active": 0, "insertion": 100, "fuel": 29_975, "waste": 25, "wasteeject": "Automatic"},
    "access_items": [{"Slot": 1, "id": "bigreactors:cyanite_ingot", "count": 2}],
    "cell_fe": 100_000,
}


class WorkshopWasteSave(unittest.TestCase):
    def test_live_ejection_sequence(self):
        record = json.loads((ROOT / "tests/workshop-waste.json").read_bytes())
        self.assertEqual(record["fuel_input_mb"], CHECK["INITIAL_FUEL"])
        samples = {}
        previous = -1
        for row in record["readings"]:
            self.assertGreater(row["tick"], previous)
            previous = row["tick"]
            self.assertIn("formed 5x5x5, 27 fuel rods, 9 control rods", row["reactor"])
            fuel, waste = map(int, re.search(r"fuel (\d+), waste (\d+)", row["reactor"]).groups())
            stack = re.search(r"out bigreactors:cyanite_ingot x(\d+)", row["port"])
            count = int(stack[1]) if stack else 0
            energy = int(row["cell"].rsplit(": ", 1)[1])
            self.assertEqual(fuel + waste + count * 1000, 32000)
            samples[row["label"]] = fuel, waste, count, energy
        self.assertGreaterEqual(samples["manual_held"][1], 1000)
        self.assertEqual(samples["manual_held"][2], 0)
        self.assertEqual(samples["occupied"], samples["still_occupied"])
        self.assertEqual(samples["occupied"][1] - samples["unblocked"][1], 1000)
        self.assertEqual(samples["unblocked"][2], 1)
        self.assertGreater(samples["stopped"][3], samples["generating"][3])
        self.assertEqual(samples["stopped"], samples["rejoined"])
        save = record["save"]
        CHECK["validate"](save)
        self.assertEqual(samples["stopped"], (save["reactor"]["fuel"], save["reactor"]["waste"],
                                              save["access_items"][0]["count"], save["cell_fe"]))
        rows = {row["label"]: row for row in record["readings"]}
        self.assertIn("waste ejection manual", rows["manual_held"]["reactor"])
        for label in ("occupied", "still_occupied"):
            self.assertIn("waste ejection automatic", rows[label]["reactor"])
            self.assertIn("out minecraft:cobblestone x1", rows[label]["port"])

    def test_saved_roof_is_in_the_next_section(self):
        # The reactor spans the Y=224 section boundary. The cell starts at X=16.
        columns = {}
        entities = {}
        for cx, sy in ((0, 13), (0, 14), (1, 13)):
            columns.setdefault((cx, 0), {})[sy] = {"block_states": ["minecraft:air"] * 4096}

        def put(x, y, z, item):
            blocks = columns[x // 16, 0][y // 16]["block_states"]
            blocks[(y % 16) * 256 + z * 16 + x % 16] = item

        for x in range(11, 16):
            for z in range(2, 7):
                for y in range(220, 225):
                    put(x, y, z, CHECK["CASING"])
        for x in (12, 13, 14):
            for z in (3, 4, 5):
                for y in (221, 222, 223):
                    put(x, y, z, CHECK["FUEL_ROD"])
                put(x, 224, z, CHECK["CONTROL_ROD"])
        for pos, name in CHECK["PARTS"].items():
            put(*pos, name)
            entities[pos] = {"id": name}
        entities[13, 221, 2].update(FIXTURE["reactor"])
        entities[11, 221, 4]["Items"] = FIXTURE["access_items"]
        entities[16, 221, 4]["energy"] = FIXTURE["cell_fe"]

        snapshot = CHECK["snapshot"]
        with patch.dict(snapshot.__globals__, chunks=lambda *_: [(key, key) for key in columns],
                        decode=lambda key: (*key, columns[key]), block_entities=lambda _: entities):
            self.assertEqual(snapshot("."), FIXTURE)
            put(13, 224, 4, CHECK["CASING"])
            with self.assertRaisesRegex(ValueError, "Unexpected reactor block"):
                snapshot(".")
            del columns[0, 0][14]
            with self.assertRaisesRegex(ValueError, "Missing fixture section"):
                snapshot(".")

    def test_valid_fixture(self):
        CHECK["validate"](FIXTURE)

    def test_reject_altered_fixture(self):
        cases = (
            ("reactor", "insertion", 0),
            ("reactor", "wasteeject", "Manual"),
            ("reactor", "fuel", 29_974),
            ("reactor", "waste", 24),
            ("output", "Slot", 0),
            ("output", "id", "minecraft:iron_ingot"),
            ("output", "count", 1),
            ("output", "count", 3),
            (None, "access_items", []),
            (None, "cell_fe", 0),
        )
        for section, field, value in cases:
            with self.subTest(section=section, field=field, value=value):
                state = deepcopy(FIXTURE)
                sections = {None: state, "reactor": state["reactor"], "output": state["access_items"][0]}
                sections[section][field] = value
                with self.assertRaises(ValueError):
                    CHECK["validate"](state)

    def test_rejects_conserved_but_unejected_whole_ingot(self):
        state = deepcopy(FIXTURE)
        state["reactor"]["fuel"] -= 1_000
        state["reactor"]["waste"] += 1_000
        with self.assertRaisesRegex(ValueError, "remaining waste"):
            CHECK["validate"](state)

    @unittest.skipUnless(os.environ.get("INFINITY_WASTE_WORLD"), "local Workshop waste save")
    def test_closed_world(self):
        state = CHECK["snapshot"](Path(os.environ["INFINITY_WASTE_WORLD"]))
        CHECK["validate"](state)
        self.assertEqual(state, json.loads((ROOT / "tests/workshop-waste.json").read_bytes())["save"])
