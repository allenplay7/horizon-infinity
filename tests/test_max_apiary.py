"""Apiary advances the World Registrations pin without changing Orchard."""
import json
from pathlib import Path
import runpy
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
TAB = runpy.run_path(str(ROOT / "tools/max_tab.py"))
MODULES = runpy.run_path(str(ROOT / "tools/max_modules.py"))
WORLD = "infinity_local_world_registrations"


class Apiary(unittest.TestCase):
    def test_only_world_registrations_changes(self):
        orchard, apiary = (TAB["pins"](target) for target in ("orchard", "apiary"))
        self.assertEqual(orchard.keys(), apiary.keys())
        self.assertEqual(len(apiary), 119)
        self.assertEqual({k for k in apiary if apiary[k] != orchard[k]}, {WORLD})
        self.assertEqual(orchard[WORLD]["version"], "0.1.6")
        self.assertEqual(apiary[WORLD], {
            "kind": "mod",
            "version": "0.1.7",
            "sha256": "7b461a7023b0e48bae3f65daffe122567b05f859f45e1a3f1b34ca052325f167",
        })
        self.assertEqual(TAB["native_sources"]("apiary"), TAB["native_sources"]("orchard"))

    def test_package_metadata_keeps_orchard_assets(self):
        orchard, apiary = (TAB["metadata"](target) for target in ("orchard", "apiary"))
        self.assertEqual(
            {key for key in apiary if orchard[key] != apiary[key]},
            {"version", "sha256", "replace"},
        )
        self.assertEqual(apiary["version"], "0.1.0-experimental.119.8.18")
        self.assertEqual(
            apiary["sha256"], "10205de9ce93ee904e0e5bf233516c8eb54fe8176c9ec550709a4de1c9e4b375"
        )
        self.assertIn("apiary", TAB["ORE_LOOT_TARGETS"])
        self.assertIn("apiary", TAB["STOCK_TARGETS"])

    def test_different_donor_is_rejected(self):
        changes = TAB["LOCK"]["apiary"]["replace"]
        with patch.dict(changes, {"powah": TAB["pins"]("orchard")["powah"]}):
            with self.assertRaisesRegex(ValueError, "only the Apiary World Registrations"):
                TAB["pins"]("apiary")

    def test_module_export_requires_reviewed_world_module(self):
        with self.assertRaisesRegex(ValueError, "apiary require and accept --world-module"):
            MODULES["verify"](target="apiary")

    def test_launcher_install_and_play_receipts_match_the_release(self):
        report = json.loads((ROOT / "tests/max-apiary.json").read_bytes())
        pack = TAB["metadata"]("apiary")
        cli = report["cli"]
        self.assertTrue(cli["ok"])
        self.assertEqual((cli["version"], cli["sha256"]), (pack["version"], pack["sha256"]))
        self.assertEqual(cli["instance"], "pack:horizon_infinity_max")
        self.assertEqual(cli["selection_checks"], 2)
        self.assertCountEqual(cli["discovered_editions"], (
            "horizon_infinity", "horizon_infinity_plus", "horizon_infinity_max",
        ))
        self.assertCountEqual([p["theme"] for p in report["gui"]], ("blocky", "glass"))
        for profile in report["gui"]:
            self.assertTrue(profile["record_at_100"])
            self.assertTrue(profile["sidebar_handler"])
            self.assertTrue(profile["selected_in_stock_cli"])
            self.assertTrue(profile["exact_screen_flags_and_options"])
            self.assertEqual((profile["originals"], profile["overrides"]), (4, 10))
            self.assertEqual(profile["public_downloads"], cli["public_downloads"])
            self.assertEqual(profile["signatures_verified"], cli["public_signatures_verified"])
            self.assertEqual((profile["verified"], profile["enabled"], profile["held"]),
                             (cli["verified"], cli["enabled"], report["native_awaiting_review"]))
        native = len(TAB["native_sources"]("apiary"))
        self.assertEqual((cli["verified"], cli["enabled"], report["native_awaiting_review"]),
                         (119, 119 - native, native))
        active, server = report["activated"], report["dedicated"]
        self.assertEqual((active["enabled"], active["compiled"], active["excluded"]), (119, native, []))
        self.assertEqual(server["registrations"], {**cli["registrations"], "bound": 98})
        self.assertEqual((server["mods"], server["archives"], server["wasm"]), (104, 71, 16))
        self.assertTrue(server["saved"] and report["server_reopened"])
        self.assertEqual(set(report["solo"]), {"play", "again"})
        for visit in report["solo"].values():
            self.assertEqual((visit["saved_versions"], visit["wasm"], visit["exit_code"]), (119, 31, 0))
            self.assertTrue(visit["inventory_unchanged"])
            self.assertEqual(len(visit["jade"]), 2)
            for state in visit["jade"].values():
                self.assertGreater(state["title_pixels"], 0)
                self.assertGreater(state["mod_name_pixels"], 0)

    def test_two_guest_nests_are_in_the_verified_tree_plots(self):
        report = json.loads((ROOT / "tests/max-apiary.json").read_bytes())
        trees = json.loads((ROOT / "tests/max-bee-trees.json").read_bytes())
        self.assertEqual(trees["world_registrations"]["candidate_sha256"], TAB["pins"]("apiary")[WORLD]["sha256"])
        phase = trees["phases"]["reopen"]
        self.assertEqual(phase["warnings_to"], report["remaining_feature_warnings"])
        visits = report["nest_visits"]
        self.assertCountEqual([v["tree"] for v in visits], ("azalea", "cherry"))
        for visit in visits:
            self.assertEqual(visit["block"], "minecraft:bee_nest")
            self.assertIn(visit["pos"], [
                nest["at"] for row in phase["plots"]
                if row["tree"] == f"repurposed_structures:{visit['tree']}_bees_05"
                for nest in row["nests"]
            ])
