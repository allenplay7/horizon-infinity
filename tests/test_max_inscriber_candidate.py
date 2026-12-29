import json
from pathlib import Path
import runpy
import unittest


ROOT = Path(__file__).resolve().parents[1]
TRIAL = runpy.run_path(str(ROOT / "tools/max_registry_trial.py"))
CATALOG = runpy.run_path(str(ROOT / "tools/max_catalog.py"))
UPGRADE = runpy.run_path(str(ROOT / "tools/max_upgrade.py"))
TAB = TRIAL["TAB"]
REVIEWED = json.loads((ROOT / "registry/max-inscriber-trial.json").read_bytes())


class TestInscriberCandidate(unittest.TestCase):
    def test_target_adds_only_the_reviewed_jei_pin(self):
        previous = TRIAL["panel_pins"]()
        pins, meta = UPGRADE["target_lock"]("inscriber")
        self.assertEqual(pins, TAB["pins"]("inscriber"))
        self.assertEqual(pins.keys(), previous.keys())
        self.assertEqual(len(pins), 119)
        self.assertEqual({key for key in pins if pins[key] != previous[key]}, {"jei_hzn"})
        self.assertEqual(pins["jei_hzn"], {
            "kind": "native-mod", "version": "0.10.16", "sha256": REVIEWED["jei"]["sha256"],
        })
        self.assertEqual((meta["version"], meta["sha256"]),
                         (REVIEWED["version"], REVIEWED["sha256"]))
        inherited = TAB["metadata"]("panels") | {"version": meta["version"], "sha256": meta["sha256"]}
        self.assertEqual(meta, inherited)
        self.assertIn("inscriber", CATALOG["TARGETS"])
        self.assertEqual(CATALOG["snapshot_for"]("inscriber"), CATALOG["snapshot_for"]("panels"))

    def test_native_receipt_requires_new_jei_source(self):
        pins = TRIAL["inscriber_pins"]()
        digests = TAB["native_sources"]("inscriber")
        baseline = TAB["native_sources"]("apiary") | TRIAL["TRIAL"]["changed_native_sources"]
        self.assertEqual(digests.keys(), baseline.keys())
        self.assertEqual({key for key in digests if digests[key] != baseline[key]}, {"jei_hzn"})
        self.assertEqual(digests["jei_hzn"], REVIEWED["jei"]["source_sha256"])
        receipt = {
            "horizon": TAB["metadata"]("inscriber")["sdk"],
            "target": "client", "external_source": False, "left_out": [],
            "mods": [{"id": key, "version": pins[key]["version"], "sha256": digest}
                     for key, digest in digests.items()],
        }
        self.assertEqual(TRIAL["check_engine"](receipt, inscriber=True), 33)
        next(row for row in receipt["mods"] if row["id"] == "jei_hzn")["sha256"] = baseline["jei_hzn"]
        with self.assertRaisesRegex(ValueError, "Native receipt differs"):
            TRIAL["check_engine"](receipt, inscriber=True)

    def test_pack_generation_rejects_other_generations_and_wrong_parent(self):
        with self.assertRaisesRegex(ValueError, "Choose one generation"):
            TRIAL["build"](b"", panels=True, inscriber=True)
        with self.assertRaisesRegex(ValueError, "exact Apiary pack"):
            TRIAL["build"](b"", inscriber=True)

    def test_fresh_cached_and_mixed_stock_imports(self):
        proof = json.loads((ROOT / "tests/max-inscriber-import.json").read_bytes())
        window = json.loads((ROOT / "tests/max-window154.json").read_bytes())
        self.assertEqual(proof["pack_sha256"], REVIEWED["sha256"])
        self.assertEqual(proof["version"], REVIEWED["version"])
        self.assertTrue(proof["private"])
        self.assertEqual(proof["stock_sha256"], window["launcher"]["executable_sha256"])
        self.assertEqual(proof["prior_catalog_sha256"], window["reopen"]["catalog_sha256"])
        self.assertEqual(proof["official_snapshot"], CATALOG["snapshot_for"]("inscriber"))
        for mode, public in (("cached", 0), ("mixed", 93)):
            with self.subTest(mode=mode):
                row = proof["fresh"][mode]
                self.assertEqual((row["public_archives"], row["cached_archives"]), (public, 119 - public))
                self.assertEqual((row["signature_verdicts"], row["archives"]), (11, 119))
                self.assertEqual((row["enabled"], row["native_held"]), (86, 33))
                self.assertEqual((row["originals"], row["definitions"], row["art_files"]), (4, 98, 15))
                self.assertEqual(row["selection_checks"], 2)
                self.assertEqual(row["editions"], ["horizon_infinity", "horizon_infinity_max",
                                                   "horizon_infinity_plus"])

    def test_stock_upgrade_keeps_one_selected_instance_and_native_switches(self):
        rows = json.loads((ROOT / "tests/max-inscriber-import.json").read_bytes())["upgrade"]
        self.assertEqual([r["phase"] for r in rows], ["panels", "upgrade", "reimport"])
        self.assertEqual([r["pack_archives"] for r in rows], [1, 2, 2])
        # A zero count is transaction history. All native projects stayed disabled.
        self.assertEqual([r["held_at_import"] for r in rows], [33, 0, 0])
        for row in rows:
            self.assertEqual((row["max_instances"], row["max_homes"]), (1, 1))
            self.assertEqual(row["pinned"], TAB["metadata"]("inscriber")["base"])
            self.assertTrue(row["selected"] and row["jei_matches"])
            self.assertFalse(row["native_permission_changed"] or row["stale_jei_copy"])
            self.assertEqual((row["verified"], row["enabled"], row["native_enabled"]), (119, 86, 0))


if __name__ == "__main__":
    unittest.main()
