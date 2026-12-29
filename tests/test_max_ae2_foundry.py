"""Regression checks for a two-job AE2 return through one Iron Furnace."""
from copy import deepcopy
import json
from pathlib import Path
import runpy
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
M = runpy.run_path(str(ROOT / "tools/max_ae2_foundry.py"))
REPORT = json.loads((ROOT / "tests/max-ae2-foundry.json").read_bytes())


class FoundryReturn(unittest.TestCase):
    def test_observations(self):
        self.assertTrue(M["check_report"](REPORT))

    def test_delayed_duplicate_or_unfinished_request(self):
        for phase, field, value in (
            ("waiting", "pending", [1, 0]),
            ("delivered", "chests", [2, 0]),
            ("confirmed", "chests", [1, 2]),
            ("confirmed", "pending", [0, 1]),
            ("confirmed", "furnace", 1),
        ):
            trial = deepcopy(REPORT)
            trial["stages"][phase][field] = value
            with self.assertRaises(ValueError):
                M["check_report"](trial)

    def test_wrong_restart_sequence(self):
        trial = deepcopy(REPORT)
        trial["ticks"]["restarted"] = trial["ticks"]["waiting"]
        with self.assertRaisesRegex(ValueError, "tick sequence"):
            M["check_report"](trial)

    def test_wrong_pack(self):
        trial = deepcopy(REPORT)
        trial["pack"]["version"] = "0.1.0-experimental.119.8.18"
        with self.assertRaisesRegex(ValueError, "trial pack"):
            M["check_report"](trial)

    def test_leftovers_in_the_saved_drive(self):
        blocks = {
            (4, 200, 2): {"id": "ironfurnaces:iron_furnace"},
            (6, 200, 2): {"id": "ae2:drive", "Items": [
                {"Slot": 0, "count": 1, "id": "ae2:item_storage_cell_1k",
                 "components": {"minecraft:custom_data": {"ae2:cell": {"a": [1]}}}},
            ]},
        }
        with patch.dict(M["CHUNKS"], block_entities=lambda _: blocks):
            with self.assertRaisesRegex(ValueError, "Storage inputs"):
                M["snapshot"](b"chunk", False)
