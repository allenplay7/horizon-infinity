"""Recorded stock Windows launcher walkthrough for the private Panels pack."""
import json
from pathlib import Path
import runpy
import unittest


ROOT = Path(__file__).resolve().parents[1]
TRIAL = runpy.run_path(str(ROOT / "tools/max_registry_trial.py"))
PROOF = json.loads(Path(__file__).with_name("max-window154.json").read_bytes())


class MaxStockWindowTest(unittest.TestCase):
    def test_stock_window_import_matches_the_panels_lock(self):
        panels = TRIAL["TRIAL"]["panels"]
        self.assertEqual((PROOF["version"], PROOF["pack_sha256"]), (panels["version"], panels["sha256"]))
        launcher = PROOF["launcher"]
        self.assertEqual((launcher["version"], launcher["window_driver"]), ("0.2.154", "Windows UI Automation"))
        self.assertTrue(launcher["stock"])
        self.assertRegex(launcher["executable_sha256"], r"^[0-9a-f]{64}$")
        imported = PROOF["import"]
        self.assertEqual((imported["catalog_editions"], imported["action"], imported["exit_code"]),
                         (1, "Import as an instance", 0))
        for key in ("home_visible", "installed_mods_populated", "selected_automatically", "unique_instance",
                    "overrides_match", "existing_qa_pack_unchanged"):
            self.assertTrue(imported[key], key)
        pins = TRIAL["panel_pins"]()
        native = sum(row["kind"] == "native-mod" for row in pins.values())
        self.assertEqual((imported["verified_archives"], imported["enabled"], imported["native_held"]),
                         (len(pins), len(pins) - native, native))
        self.assertEqual((imported["verified_signatures"], imported["original_jars"],
                          imported["registration_selectors"]), (11, 4, 98))

    def test_reopen_and_pin_are_distinct_from_import(self):
        imported, pin, reopen = PROOF["import"], PROOF["pin"], PROOF["reopen"]
        self.assertEqual(imported["channel"], "nightly")
        self.assertIsNone(imported["version_pin"])
        self.assertEqual(pin["version_pin"], TRIAL["TAB"]["metadata"]("apiary")["base"])
        self.assertEqual(pin["method"], "stock CLI instance version")
        self.assertTrue(pin["selection_confirmed"])
        self.assertEqual((reopen["catalog_editions"], reopen["details_exit_code"], reopen["home_exit_code"]),
                         (3, 0, 0))
        self.assertTrue(reopen["details_opened"] and reopen["home_confirmed"])
        for record in (imported, reopen):
            self.assertRegex(record["catalog_sha256"], r"^[0-9a-f]{64}$")
        self.assertNotEqual(imported["catalog_sha256"], reopen["catalog_sha256"])

    def test_scope_excludes_privacy_native_build_and_gameplay_claims(self):
        scope = PROOF["scope"]
        for key in ("isolated_qa", "fresh_max_import", "private_cached_catalog"):
            self.assertTrue(scope[key], key)
        for key in ("fresh_privacy_onboarding_tested", "player_instance_used", "native_trust_changed",
                    "native_build_run", "game_launched"):
            self.assertFalse(scope[key], key)


if __name__ == "__main__":
    unittest.main()
