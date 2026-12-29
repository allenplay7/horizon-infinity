"""Confirm the public donor pins and the stricter world-pack checks for Max 119.8.15."""
import json
from pathlib import Path
import runpy
import unittest

ROOT = Path(__file__).resolve().parents[1]
TAB = runpy.run_path(str(ROOT / "tools/max_tab.py"))
TERRAIN = runpy.run_path(str(ROOT / "tools/max_terrain.py"))
REFS = runpy.run_path(str(ROOT / "tools/max_references.py"))
REPORT = json.loads((ROOT / "database/max-registry.json").read_bytes())


class Garden(unittest.TestCase):
    def test_same_set_and_viewers_with_three_archive_changes(self):
        previous = TAB["pins"]("juicer")
        current = TAB["pins"]("garden")
        self.assertEqual(current.keys(), previous.keys())
        self.assertEqual(len(current), 119)
        self.assertEqual({k for k in current if previous[k] != current[k]},
                         {"powah", "regions_unexplored", REFS["PROVIDER"]})
        self.assertEqual(current[REFS["PROVIDER"]]["sha256"], REFS["GARDEN_PROVIDER"])
        for key in ("powah", "regions_unexplored"):
            self.assertEqual(current[key], TAB["pins"]("registered")[key])
        last = TAB["native_sources"]("juicer")
        latest = TAB["native_sources"]("garden")
        self.assertEqual(len(latest), 33)
        self.assertEqual(latest, last | {"powah": TAB["native_sources"]("registered")["powah"]})
        self.assertEqual(TAB["metadata"]("juicer")["overlay_sha256"], TAB["metadata"]("garden")["overlay_sha256"])

    def test_two_more_registry_matches_keep_local_gaps_visible(self):
        info = REPORT["garden"]
        self.assertEqual(info["matched"], REPORT["juicer"]["matched"] + 2)
        self.assertEqual(info["matched"], 93)
        self.assertFalse(info["listed"])
        invalid = {k for k, p in TAB["pins"]("garden").items() if not TAB["registry_version"](p["version"])}
        self.assertEqual(len(invalid), 7)

    def test_a_successful_import_cannot_clear_a_gameplay_failure(self):
        evidence = json.loads((ROOT / "tests/max-garden.json").read_bytes())
        self.assertEqual(evidence["ui"]["sha256"], TAB["LOCK"]["garden"]["sha256"])
        self.assertEqual(evidence["candidate"], TAB["LOCK"]["garden"]["version"])
        self.assertEqual(set(evidence["ui"]["theme_flags"]), {"glass", "blocky"})
        for stage in evidence["ui"]["theme_flags"].values():
            self.assertTrue(stage["record_at_100"] and stage["home_selected"] and stage["selected_in_stock_cli"])
            self.assertEqual((stage["verified"], stage["held_native"]), (119, 33))
        self.assertTrue(evidence["withheld"])
        self.assertEqual((evidence["powah_matches"], evidence["powah_attempts"]), (0, 12))
        self.assertEqual(evidence["warning_delta"]["after"], 78)
        self.assertEqual(evidence["hyacinths"], {"eligible": 18, "blocked": 0})
        self.assertEqual(sum(r["identical_common"] for r in evidence["ore_parity"].values()), 501)

    def test_two_world_noises_must_match_legacy_sources_and_prior_cache(self):
        shield = "regions_unexplored:shield"
        weighted = "regions_unexplored:weighted"
        old = {shield: {"firstOctave": -5, "amplitudes": [1, 1, 1]},
               weighted: {"firstOctave": 0, "amplitudes": [1]}}
        fixed = {shield: {"base_amplitude": 0.9381732587751008, "base_octave": -5, "octave_count": 3},
                 weighted: {"base_amplitude": 0.955388882960065, "base_octave": 0}}
        check = TERRAIN["check_pack_noises"]
        check(old, {}, fixed)
        with self.assertRaisesRegex(ValueError, "Missing Regions"):
            check(old, {}, {weighted: fixed[weighted]})
        with self.assertRaisesRegex(ValueError, "base noise cache"):
            check(old, {weighted: fixed[weighted]}, fixed)
        for field in ("base_octave", "octave_count", "base_amplitude"):
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "noise conversion mismatch"):
                check(old, {}, fixed | {shield: fixed[shield] | {field: 42}})
