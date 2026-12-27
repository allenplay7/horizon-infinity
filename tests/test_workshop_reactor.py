"""Offline checks for the Workshop reactor run, plus an optional closed world."""
from copy import deepcopy
import json
import os
from pathlib import Path
import runpy
import unittest

ROOT = Path(__file__).resolve().parents[1]
CHECK = runpy.run_path(str(ROOT / "integrations/energy/check_reactor.py"))
RUN = json.loads((ROOT / "tests/workshop-reactor.json").read_bytes())


class WorkshopReactor(unittest.TestCase):
    def test_recorded_run(self):
        save = RUN["save"]
        CHECK["validate"](save)
        checkpoints = RUN["checkpoints"]
        before, done = checkpoints["started"], checkpoints["completed"]
        self.assertEqual(checkpoints["inactive"]["reason"], "not enough power")
        self.assertEqual(before["placed"], before["spent_fe"])
        self.assertEqual(before["placed"], 0)
        self.assertLess(before["builder_fe"], 500)
        self.assertEqual(before["chest_wool"] - done["chest_wool"], done["placed"])
        self.assertEqual(done["placed"] * 500, done["spent_fe"])
        self.assertEqual(save["builder"]["energySpent"], done["spent_fe"])
        samples = checkpoints["second_tap_cell_fe"]
        self.assertEqual(save["cell_fe"], samples[-1])
        self.assertTrue(all(x < y for x, y in zip(samples, samples[1:])))
        for key in ("before_restart", "after_restart"):
            lines = RUN[key]
            self.assertIn("formed 3x3x3", lines[0])
            self.assertIn("fuel 1989, waste 11", lines[0])
            self.assertIn("insertion 100%", lines[0])
            self.assertIn("active true", lines[0])
            self.assertIn("3 cells, 3 placed, scan complete", lines[1])
            self.assertIn("13223/1000000 FE, spent 1500 FE", lines[2])
            self.assertTrue(lines[4].endswith("[]"))
            self.assertTrue(lines[5].endswith(str(save["cell_fe"])))
            self.assertIn("wool-present", lines[-1])

    def test_reject_broken_job_inventory_or_energy(self):
        cases = [("builder", "energySpent", 1000), ("builder", "placed", 4),
                 ("reactor", "fuel", 2000), ("reactor", "active", 0),
                 (None, "chest_items", [{"count": 3}]), (None, "output", ["minecraft:air"] * 3),
                 (None, "dimensions", [5, 5, 5]), (None, "cell_fe", 0)]
        for section, field, value in cases:
            with self.subTest(section=section, field=field):
                data = deepcopy(RUN["save"])
                (data[section] if section else data)[field] = value
                with self.assertRaises(ValueError):
                    CHECK["validate"](data)

    @unittest.skipUnless(os.environ.get("INFINITY_REACTOR_WORLD"), "local Workshop reactor save")
    def test_saved_machine_state(self):
        actual = CHECK["snapshot"](Path(os.environ["INFINITY_REACTOR_WORLD"]))
        CHECK["validate"](actual)
        self.assertEqual(actual, RUN["save"])
