"""Test the portable Orchard bee-tree evidence checker."""
from copy import deepcopy
import json
from pathlib import Path
import runpy
import unittest

ROOT = Path(__file__).resolve().parents[1]
TOOL = runpy.run_path(str(ROOT / "tools/max_bee_trees.py"))
REPORT = json.loads((ROOT / "tests/max-bee-trees.json").read_bytes())


class BeeTreeEvidenceTests(unittest.TestCase):
    def check(self, report):
        return TOOL["check_report"](report)

    def test_recorded_candidate(self):
        self.assertEqual(self.check(REPORT), {
            "verified": True, "plots": 18, "nests_retained": 8, "references_resolved": 2,
        })

    def test_occupancy_may_change_on_reload(self):
        report = deepcopy(REPORT)
        report["phases"]["reopen"]["plots"][1]["nests"][0]["bees"] = 2
        self.assertTrue(self.check(report)["verified"])

    def test_bad_plot_conditions(self):
        cases = [
            (0, "after_soil", "grass_block", "wrong soil"),
            (0, "counts", {"oak_log": 6, "azalea_leaves": 11}, "wrong leaves"),
            (8, "base", "oak_log", "stone control"),
            (9, "counts", {"cherry_log": 22, "azalea_leaves": 355}, "wrong leaves"),
            (17, "after_soil", "dirt", "stone control"),
        ]
        for row, field, value, message in cases:
            with self.subTest(row=row, field=field):
                report = deepcopy(REPORT)
                report["phases"]["reopen"]["plots"][row][field] = value
                with self.assertRaisesRegex(ValueError, message):
                    self.check(report)

    def test_nest_positions_and_counts(self):
        for field, value, message in [
            ("at", [63, 202, 49], "nest positions changed"),
            ("bees", -1, "invalid bee occupancy"),
        ]:
            with self.subTest(field=field):
                report = deepcopy(REPORT)
                report["phases"]["reopen"]["plots"][1]["nests"][0][field] = value
                with self.assertRaisesRegex(ValueError, message):
                    self.check(report)

    def test_warning_delta_cannot_hide_a_different_removal(self):
        report = deepcopy(REPORT)
        removed = report["phases"]["reopen"]["removed"]
        removed[0][1] = "repurposed_structures:pile_cobblestone"
        with self.assertRaisesRegex(ValueError, "warning changes"):
            self.check(report)

    def test_requires_all_plots(self):
        report = deepcopy(REPORT)
        report["phases"]["reopen"]["plots"].pop()
        with self.assertRaisesRegex(ValueError, "missing tree plots"):
            self.check(report)

    def test_never_treats_candidate_as_verified_release(self):
        report = deepcopy(REPORT)
        report["kind"] = "verified release"
        with self.assertRaisesRegex(ValueError, "trial status"):
            self.check(report)
