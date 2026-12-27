"""Check the recorded workload, full recipe reads and guest inventory conservation."""
import json
from pathlib import Path
import unittest


class ViewerTrials(unittest.TestCase):
    receipt = 'jei-settle.json'
    initial = 'cobblestone_supplied'

    def setUp(self):
        self.report = json.loads(Path(__file__).with_name(self.receipt).read_bytes())

    def test_one_complete_read_per_session_or_reload(self):
        expected = [(1, "solo fresh"), (2, "solo reopen"), (2, "dedicated join"), (2, "reload")]
        expected += [(2, f"rejoin {i}") for i in range(1, 6)] + [(2, "reload 2")]
        expected += [(i, "solo reopen") for i in range(3, 8)]
        rows = self.report["trials"]
        self.assertEqual([(r["launch"], r["event"]) for r in rows], expected)
        for row in rows:
            self.assertEqual((row["recipes"], row["bytes"]), (5588, 8695998))
            self.assertGreaterEqual(row["slices"] * 256, row["recipes"])
            for key in ("host_ms", "snapshot_ms", "longest_ms"):
                self.assertGreaterEqual(row[key], 0)
                self.assertLess(row[key], 100)

    def test_guest_transfer_survived_reload_and_rejoins(self):
        counts = self.report["transfer"]
        self.assertEqual(counts["compressed"], {"vastcompressed:cobblestone_1": 1})
        for key in (self.initial, "grid_slots_filled", "recovered_after_reload",
                    "returned_when_grid_closed"):
            self.assertEqual(counts[key], 9)
        self.assertEqual(counts["rejoin_counts"], [9] * 5)


class ViewerLogoutTrials(ViewerTrials):
    receipt = "jei-logout.json"
    initial = "cobblestone_retained"

    def test_installer_matches_exercised_build(self):
        root = Path(__file__).resolve().parents[1]
        pin = json.loads((root / "pack/jei-batches.json").read_bytes())
        self.assertEqual(self.report["version"], pin["version"])
        self.assertEqual(self.report["sha256"], pin["sha256"])
        self.assertTrue(pin["horizon"].startswith(self.report["nightly"]))
