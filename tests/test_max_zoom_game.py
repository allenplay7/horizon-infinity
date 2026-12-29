"""Compare the two launchers, solo controls and the dedicated reconnect with the exact Max locks."""
import json
from pathlib import Path
import runpy
import unittest


CAT = runpy.run_path(str(Path(__file__).resolve().parents[1] / "tools/max_catalog.py"))
TAB = CAT["TAB"]
RESULTS = json.loads(Path(__file__).with_name("max-zoom.json").read_bytes())


class TestZoomGame(unittest.TestCase):
    def test_zoom_import_and_reopen_evidence(self):
        evidence = RESULTS
        meta = TAB["metadata"]("zoom")
        self.assertEqual(evidence["sha256"], meta["sha256"])
        self.assertEqual(evidence["version"], meta["version"])
        self.assertEqual(evidence["checked_public_snapshot"], CAT["snapshot_for"]("zoom"))
        self.assertFalse(evidence["published"])
        self.assertEqual(evidence["public_files"] + sum(evidence["gaps"].values()), 119)
        self.assertEqual(set(evidence["editions"]), {p["id"] for p, _ in TAB["EDITIONS"]["editions"]()})
        for name, cli in evidence["fresh_cli"].items():
            self.assertEqual(cli["public_downloads"], 0 if name == "cached" else evidence["public_files"])
            self.assertEqual((cli["verified"], cli["enabled"], cli["selection_checks"]), (119, 86, 2))
        upgraded = evidence["upgrade"]
        self.assertEqual(upgraded["previous"], TAB["metadata"]("inscriber")["version"])
        self.assertEqual(upgraded["changed"], ["zoom"])
        self.assertEqual((upgraded["archives"], upgraded["instances"], upgraded["verified"]), (2, 1, 119))
        self.assertTrue(upgraded["selected"] and upgraded["all_overrides_match"])
        self.assertTrue(evidence["window"]["home_populated_after_reopen"])
        self.assertFalse(upgraded["trust_changes"])
        self.assertEqual((upgraded["held"], upgraded["disabled"]), (0, 33))
        client = evidence["client"]
        self.assertEqual((client["mods_saved"], client["native_reused"]), (119, 33))
        for name, size in (("defaults", 1), ("compact", .5), ("reopen", .5)):
            view = client["checks"][name]
            self.assertEqual(view["size"], size)
            self.assertEqual(view["fov"], [1, .25, .16, 1])
            self.assertEqual(view["jade_toggle_checks"], 5)
            self.assertTrue(view["returned_inventory"])
            self.assertEqual(len(view["screenshots"]), 8)
            self.assertGreater(view["minimum_title_pixels"], 25)
            self.assertGreater(view["minimum_provider_pixels"], 25)

    def test_rechecked_launcher_uses_same_private_max_and_all_mods(self):
        evidence = RESULTS
        result = evidence["launcher_recheck"]
        self.assertEqual(result["tag"], "launcher@0.2.157")
        self.assertNotEqual(result["launcher_sha256"], evidence["launcher_sha256"])
        self.assertNotEqual(result["second_check_snapshot"], evidence["checked_public_snapshot"])
        self.assertEqual(result["fresh_cli"], evidence["fresh_cli"])
        self.assertEqual(result["public_matches"], evidence["public_files"])
        self.assertTrue(result["home_after_restart"])
        self.assertFalse(result["owner_play"])
        fresh = result["fresh_window"]
        for key in ("instances", "selected", "enabled", "verified", "disabled", "signatures", "selectors",
                    "originals", "all_overrides_match", "trust_changes", "old_pack_unchanged"):
            self.assertEqual(fresh[key], evidence["upgrade"][key], key)
        self.assertEqual(fresh["held"], 33)
        self.assertIsNone(fresh["pin"])

    def test_dedicated_sessions_kept_real_production_outputs(self):
        produced = json.loads(Path(__file__).with_name("max-inscriber-cycles.json").read_bytes())
        session = RESULTS["dedicated"]
        self.assertEqual(RESULTS["launcher_recheck"]["tag"], "launcher@" + session["launcher"])
        self.assertEqual(produced["pack_sha256"], TAB["metadata"]("inscriber")["sha256"])
        pins = TAB["pins"]("zoom")
        self.assertEqual(produced["jei_sha256"], pins["jei_hzn"]["sha256"])
        self.assertEqual(produced["ae2_sha256"], pins["ae2_horizon"]["sha256"])
        self.assertEqual(session["inventory"], produced["resaved"])
        self.assertEqual((session["client"], session["server"], session["guests"]), (119, 104, 1))
        self.assertEqual(session["original_worlds_unchanged"], 2)
        self.assertTrue(session["server_matches_previous"])
        self.assertEqual(session["clean_saves"], 2)
        expected_views = {"r-engineering_processor": 1, "r-calculation_processor_press": 1,
                          "u-silicon_press": 2, "r-sky_dust": 1, "r-fluix_dust": 1}
        for name in ("first", "reload"):
            check = session["checks"][name]
            self.assertEqual(check["decode_errors"], 0)
            self.assertEqual(check["jei_matches"], expected_views)
            self.assertTrue(check["jade_visible_during_zoom"])
            self.assertGreater(check["restored_jade_provider_pixels"], 25)
            self.assertEqual(check["fov"], RESULTS["client"]["checks"]["reopen"]["fov"])
            self.assertEqual(len(check["screenshots"]), 12)
            self.assertTrue(expected_views.keys() <= check["screenshots"].keys())
