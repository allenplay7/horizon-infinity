"""Regress the isolated plant-plot evidence without reading a game save."""
from copy import deepcopy
import json
from pathlib import Path
import runpy
import unittest

ROOT = Path(__file__).resolve().parents[1]
TOOL = runpy.run_path(str(ROOT / "tools/max_patch_plots.py"))
REPORT = json.loads((ROOT / "tests/max-patch-plots.json").read_bytes())


class PlantPlotEvidenceTests(unittest.TestCase):
    def check(self, report):
        return TOOL["check_report"](report)

    def test_observed_three_phase_result(self):
        self.assertEqual(self.check(REPORT), {
            "verified": True, "positive_plots": 8, "empty_controls": 4,
            "supported_sand_retries": 3, "references_resolved": 8,
        })

    def test_retries_must_restore_sand(self):
        report = deepcopy(REPORT)
        rows = report["phases"]["repeat"]["beds"]
        rows[1]["soils"] = {"air": 289}
        with self.assertRaisesRegex(ValueError, "wrong substrate"):
            self.check(report)

    def test_rejects_growth_in_both_control_kinds(self):
        for index in (8, 9):
            with self.subTest(index=index):
                report = deepcopy(REPORT)
                observe = report["phases"]["reopen"]["beds"][index]
                observe.update(plants={"large_fern": 1}, heights={"2": 1})
                with self.assertRaisesRegex(ValueError, "control plot grew"):
                    self.check(report)

    def test_rejects_unpaired_fern_and_cactus_flower(self):
        for index, changes, error in (
            (6, {"heights": {"1": 59}}, "wrong column heights"),
            (2, {"plants": {"cactus": 7, "cactus_flower": 1}}, "wrong species"),
        ):
            with self.subTest(index=index):
                report = deepcopy(REPORT)
                report["phases"]["reopen"]["beds"][index].update(changes)
                with self.assertRaisesRegex(ValueError, error):
                    self.check(report)

    def test_stage_and_repeat_cannot_change_other_beds(self):
        report = deepcopy(REPORT)
        row = report["phases"]["stage"]["beds"][0]
        row.update(plants={"brown_mushroom": 30}, heights={"1": 30})
        with self.assertRaisesRegex(ValueError, "just the three sand plots"):
            self.check(report)

    def test_reopen_requires_same_observations(self):
        report = deepcopy(REPORT)
        row = report["phases"]["reopen"]["beds"][0]
        row.update(plants={"brown_mushroom": 30}, heights={"1": 30})
        with self.assertRaisesRegex(ValueError, "changed after reopen"):
            self.check(report)

    def test_warns_on_changed_pair_even_with_same_counts(self):
        report = deepcopy(REPORT)
        report["phases"]["repeat"]["removed"][0][1] = "minecraft:patch_taiga_grass"
        with self.assertRaisesRegex(ValueError, "wrong warning delta"):
            self.check(report)
