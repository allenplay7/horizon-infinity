"""Check the generated Workshop configuration reader and seed index."""
import json
from pathlib import Path
import runpy
import subprocess
import sys
import unittest


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "tools/generate-workshop-config-index.py"
GEN = runpy.run_path(str(SCRIPT))


class WorkshopConfigurationIndexTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.index = GEN["configuration_index"]()
        cls.rows = cls.index["packages"]

    def test_all_locked_versions_have_a_row(self):
        for mod, pins in GEN["ATM"]["locked_packages"]().items():
            self.assertTrue(set(pins.values()) <= self.rows[mod].keys())
        for pack in GEN["load"]("pack/world-packs.json"):
            self.assertIn(f"datapack:{pack}", self.rows)
        self.assertEqual(self.index["summary"]["version_rows"],
                         sum(len(versions) for versions in self.rows.values()))

    def test_expansion_and_frontier_papillon_versions_are_separate(self):
        first = self.rows["papillon_combat"]["1.0.0"]
        second = self.rows["papillon_combat"]["1.1.0"]
        self.assertEqual(first["layers"], ["expanded"])
        self.assertEqual(second["layers"], ["frontier"])
        self.assertTrue(first["readers"][0]["catalog_defaults"]["body"])
        self.assertTrue(second["readers"][0]["reader_defaults"]["body"])

    def test_source_defaults_and_seeds_are_distinct(self):
        book, = self.rows["ench_desc"].values()
        self.assertFalse(book["readers"][0]["catalog_defaults"]["only_on_books"])
        seed = next(seed for seed in book["seeds"] if seed["profile"] == "outlands")
        self.assertEqual(seed["overrides"], {"only_on_books": True})
        self.assertEqual(seed["policy"], "seed-if-missing")
        mekanism, = self.rows["mekanism"].values()
        self.assertEqual(mekanism["readers"][0]["defaults"]["heatGeneration"], 200)
        self.assertEqual(mekanism["seeds"][0]["overrides"]["heatGeneration"], 800)
        self.assertNotIn("tank_capacity_mb", mekanism["readers"][0]["defaults"])

    def test_data_and_fixed_rows_do_not_advertise_editable_configs(self):
        for package, status in (("powah", "fixed-reviewed"), ("datapack:explorify", "data-defined")):
            row, = self.rows[package].values()
            self.assertEqual(row["status"], status)
            self.assertFalse(row["readers"])
            self.assertFalse(row["seeds"])

    def test_optional_client_settings_come_from_active_lock_without_seeds(self):
        extras = GEN["load"]("pack/client-extras.json")["packages"]
        for mod, pin in extras.items():
            with self.subTest(mod=mod):
                row = self.rows[mod][pin["version"]]
                self.assertIn("optional-client-extra", row["layers"])
                self.assertEqual(row["seeds"], [])
                self.assertEqual(row["readers"][0]["scope"], "client")
                self.assertEqual(row["readers"][0]["available"], pin["settings"]["available"])
        particles = self.rows["particlerain"]["0.1.0"]["readers"][0]
        self.assertTrue(particles["defaults_are_sample"])
        self.assertIn("particlerain-options.json", particles["config_files"])

    def test_local_templates_and_material_variant_are_data_only(self):
        for slug in ("illager-warship", "hellish-trials"):
            with self.subTest(slug=slug):
                row, = self.rows[f"datapack:{slug}"].values()
                self.assertEqual(row["layers"], ["local-atm-adapter"])
                self.assertEqual(row["status"], "data-defined")
                self.assertIn("templates", row["local_generation"]["payload"])
                self.assertFalse(row["readers"])
        self.assertEqual(set(self.rows["infinity_materials"]), {"0.1.0", "0.1.1-atm8.8"})
        variant = self.rows["infinity_materials"]["0.1.1-atm8.8"]
        self.assertEqual(variant["status"], "data-defined")
        self.assertEqual(variant["local_generation"]["replaces_version"], "0.1.0")
        capstone, = self.rows["infinity_workshop_capstone"].values()
        self.assertEqual(capstone["local_variant"]["changed_manifest_dependency"],
                         {"infinity_materials": "=0.1.1-atm8.8"})
        self.assertFalse(capstone["seeds"])

    def test_in_world_controls_have_no_profile_seed(self):
        for mod in ("functionalstorage", "librarian_filter", "xnet"):
            row, = self.rows[mod].values()
            self.assertEqual(row["readers"][0]["kind"], "in-world controls")
            self.assertIsNone(row["readers"][0]["file"])
            self.assertFalse(row["seeds"])

    def test_generated_documents_are_current_and_portable(self):
        subprocess.run([sys.executable, str(SCRIPT), "--check"], check=True, capture_output=True)
        encoded = GEN["DATABASE"].read_text(encoding="utf-8")
        self.assertNotIn(str(ROOT.parent), encoded)
        self.assertEqual(json.loads(encoded), self.index)


if __name__ == "__main__":
    unittest.main()
