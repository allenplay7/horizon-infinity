"""The two pack priorities must be checked on a real save as well as at import."""
import json
from pathlib import Path
import runpy
import unittest

ROOT = Path(__file__).resolve().parents[1]
TAB = runpy.run_path(str(ROOT / "tools/max_tab.py"))
CHECKS = runpy.run_path(str(ROOT / "tools/max_registered.py"))
REFS = runpy.run_path(str(ROOT / "tools/max_references.py"))
RESULT = json.loads((ROOT / "tests/max-orchard.json").read_bytes())


class Orchard(unittest.TestCase):
    def test_changing_the_pack_priority_kept_all_other_mod_archives(self):
        pins = TAB["pins"]("orchard")
        earlier = TAB["pins"]("garden")
        self.assertEqual(pins.keys(), earlier.keys())
        self.assertEqual(len(pins), 119)
        self.assertEqual({k for k in pins if earlier[k] != pins[k]}, {REFS["PROVIDER"]})
        self.assertEqual(pins[REFS["PROVIDER"]]["sha256"], REFS["ORCHARD_PROVIDER"])
        self.assertEqual(TAB["native_sources"]("orchard"), TAB["native_sources"]("garden"))
        self.assertEqual(TAB["metadata"]("orchard")["overlay_sha256"], TAB["LOCK"]["juicer"]["overlay_sha256"])

    def test_fresh_install_and_selection(self):
        self.assertEqual(RESULT["install"]["sha256"], TAB["LOCK"]["orchard"]["sha256"])
        self.assertEqual(RESULT["ui"]["sha256"], RESULT["install"]["sha256"])
        self.assertEqual(set(RESULT["ui"]["theme_flags"]), {"glass", "blocky"})
        self.assertFalse(RESULT["public_listing"])
        for check in RESULT["ui"]["theme_flags"].values():
            self.assertEqual((check["public_downloads"], check["verified"]), (93, 119))
            self.assertTrue(check["record_at_100"] and check["home_selected"] and check["selected_in_stock_cli"])
            self.assertEqual((check["enabled"], check["held_native"]), (86, 33))
        self.assertEqual(RESULT["compiled"], 33)
        self.assertEqual(RESULT["excluded"], [])
        self.assertEqual(RESULT["exact_save_ids"], 119)
        self.assertTrue(RESULT["reopened"])

    def test_require_both_server_packs(self):
        lo = "mod/" + REFS["PROVIDER"] + ":" + REFS["GEM_ROOT"].rstrip("/")
        hi = REFS["ORCHARD_POWAH_PACK_ID"]
        log = ("[Server thread/INFO]: Done (4s)!\n"
               "[Server thread/INFO]: System chat: There are 3 data pack(s) enabled: "
               f"[{lo} (built-in)], [vanilla (built-in)], [{hi} (built-in)]\n"
               "[Server thread/INFO]: Saving worlds\n")
        check = CHECKS["enabled_gem_pack"]
        self.assertEqual(check(log, require_ore_loot=True), lo)
        for invalid in (hi + "_copy", "another:" + hi, hi.upper()):
            with self.assertRaisesRegex(ValueError, "Powah"):
                check(log.replace(hi, invalid), require_ore_loot=True)

    def test_saved_drops_from_real_mining(self):
        self.assertTrue(RESULT["powah_chests"]["verified"])
        rows = RESULT["powah_survival"]
        self.assertEqual(len(rows), 12)
        totals = RESULT["saved_inventory"]
        self.assertEqual(totals["powah:uraninite_raw"], 14)
        for variant in ("", "deepslate_"):
            for suffix, count in (("_poor", 1), ("", 2), ("_dense", 4)):
                key = f"powah:{variant}uraninite_ore{suffix}"
                by_tool = {r["tool"]: r["received"] for r in rows if r["ore"] == key}
                self.assertEqual(by_tool, {"ordinary": {"powah:uraninite_raw": count}, "silk_touch": {key: 1}})
                self.assertEqual(totals[key], 1)
