"""Guard generated defaults against drift from the pinned ATM10 overrides."""
import json
from pathlib import Path
import runpy
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
GENERATE = runpy.run_path(str(ROOT / "tools/generate-configs.py"))
COMPARE = runpy.run_path(str(ROOT / "tools/check-atm-defaults.py"))["compare"]


class AtmDefaults(unittest.TestCase):
    def test_public_and_workshop_defaults(self):
        with tempfile.TemporaryDirectory() as folder:
            home = Path(folder)
            GENERATE["seed_outlands"](home)
            GENERATE["apply"](home, expanded=True)
            self.assertEqual([row[-1] for row in COMPARE(home)], ["match"] * 3)
            GENERATE["seed_native"](home)
            self.assertEqual([row[-1] for row in COMPARE(home, True)], ["match"] * 8)

    def test_reports_drift_without_rewriting(self):
        with tempfile.TemporaryDirectory() as folder:
            home = Path(folder)
            self.assertEqual([row[-1] for row in COMPARE(home)], ["missing file"] * 3)
            GENERATE["seed_outlands"](home)
            path = home / "config/ench_desc.json"
            for content, expected in (
                ('{"only_on_books":{"value":1}}', "different"),
                ('{"only_on_books":{"value":false}}', "different"),
                ('bad', "unreadable file or missing field"),
            ):
                path.write_bytes(content.encode())
                status = next(row[-1] for row in COMPARE(home) if row[0] == "ench_desc.json")
                self.assertEqual(status, expected)
                self.assertEqual(path.read_bytes(), content.encode())

    def test_all_late_crafts_packages_are_indexed(self):
        load = lambda name: json.loads((ROOT / name).read_bytes())
        rows = load("database/atm-settings.json")["packages"]
        trial = load("tests/late-crafts.json")
        catalog = load("database/content-catalog.json")["packages"]
        self.assertIn("infinity_local_world_registrations", rows)
        for key in trial["catalog_matches"]:
            self.assertEqual(rows[key]["versions"]["late-crafts"], catalog[key]["version"])
