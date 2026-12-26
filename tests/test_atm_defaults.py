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
            self.assertEqual([row[-1] for row in COMPARE(home)], ["match"] * 6)
            GENERATE["seed_native"](home)
            self.assertEqual([row[-1] for row in COMPARE(home, True)], ["match"] * 11)

    def test_reports_drift_without_rewriting(self):
        with tempfile.TemporaryDirectory() as folder:
            home = Path(folder)
            self.assertEqual([row[-1] for row in COMPARE(home)], ["missing file"] * 6)
            GENERATE["seed_outlands"](home)
            path = home / "config/ench_desc.json"
            for content, expected in (
                ('{"only_on_books":{"value":1}}', "different"),
                ('{"only_on_books":{"value":false}}', "different"),
                ('bad', "unreadable file or missing field"),
            ):
                path.write_bytes(content.encode())
                status = next(row[-1] for row in COMPARE(home) if row[1] == "only_on_books.value")
                self.assertEqual(status, expected)
                self.assertEqual(path.read_bytes(), content.encode())

    def test_source_default_matches_keep_unit_and_profile_tuning_separate(self):
        report = json.loads((ROOT / "database/atm-settings.json").read_bytes())
        rows = report["packages"]
        viewer = rows["jei_hzn"]["verified_source_defaults"]
        self.assertEqual(len(viewer), 9)
        self.assertTrue(all(row["matches"] for row in viewer))
        self.assertFalse(any(row["mod"] == "jei_hzn" for row in report["supported_mappings"]))
        energy = {row["horizon_key"]: row for row in rows["mekanism"]["verified_source_defaults"]}
        self.assertEqual(len(energy), 13)
        self.assertTrue(all(row["matches"] for row in energy.values()))
        for key, joules, fe in (
            ("basic_energy_cube_capacity_fe", 4_000_000, 1_600_000),
            ("ultimate_energy_cube_output_fe_per_tick", 256_000, 102_400),
            ("heat_generator_capacity_fe", 160_000, 64_000),
        ):
            self.assertEqual(energy[key]["atm_value"], joules)
            self.assertEqual(energy[key]["comparable_atm_value"], fe)
            self.assertEqual(energy[key]["horizon_default"], fe)

    def test_all_late_crafts_packages_are_indexed(self):
        load = lambda name: json.loads((ROOT / name).read_bytes())
        rows = load("database/atm-settings.json")["packages"]
        trial = load("tests/late-crafts.json")
        catalog = load("database/content-catalog.json")["packages"]
        self.assertIn("infinity_local_world_registrations", rows)
        for key in trial["catalog_matches"]:
            self.assertEqual(rows[key]["versions"]["late-crafts"], catalog[key]["version"])
