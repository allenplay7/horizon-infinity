import json
from pathlib import Path
import runpy
import unittest

ROOT = Path(__file__).resolve().parents[1]


def read(name):
    return json.loads((ROOT / "tests" / name).read_bytes())


class BatchEvidence(unittest.TestCase):
    def test_automation(self):
        earlier = read("harvest-registry.json")
        later = read("automation-registry.json")
        probe = runpy.run_path(str(ROOT / "tools/probe-content.py"))
        self.assertEqual(probe["compare_reports"](earlier, later), [])
        self.assertEqual(later["lost_on_restart"], [])
        for key in ("rftoolsbase", "rftoolsbuilder"):
            self.assertEqual(later["results"][key]["status"], "registered")
        self.assertEqual(len([key for key, row in earlier["results"].items()
                              if key.startswith("world:") and row["status"] == "located"]), 5)

    def test_retained_outputs(self):
        for file in ("harvest-machines.json", "harvest-reopened.json"):
            snapshot = read(file)
            for key in ("copper", "iron", "gold"):
                self.assertIn(f"minecraft:{key}_ingot", snapshot[key])
            self.assertIn("energy: 32000", snapshot["touching"])
            self.assertIn("fallos_energia: 10", snapshot["via_cable"])

    def test_regions(self):
        results = read("regions-economy.json")
        self.assertEqual(len(results["before"]), 2)
        self.assertFalse(results["after"] or results["positive_conversion_cycles"])
        fix = runpy.run_path(str(ROOT / "integrations/recipes/resolve-regions.py"))
        observed = {r["output"]:r["yield"] for r in results["live"]["verified_grid_outputs"]}
        for row in fix["CHANGES"].values():
            self.assertEqual(row["result"]["count"], observed[row["result"]["id"]])
        self.assertEqual(len(observed), 4)

    def test_endurance(self):
        report = read("endurance-60m.json")
        rows = report["samples"]
        self.assertEqual(len(rows), 121)
        self.assertAlmostEqual(rows[-1]["second"] - rows[0]["second"], 3600, delta=1)
        self.assertEqual({row["chunks"] for row in rows}, {172})
        self.assertEqual(report["players"], 2)
