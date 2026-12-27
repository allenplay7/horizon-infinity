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


class ViewerPairTrials(unittest.TestCase):
    def setUp(self):
        self.record = json.loads(Path(__file__).with_name("jei-pair.json").read_bytes())

    def test_full_index_on_both_guests_after_each_join_and_reload(self):
        data = self.record
        pin = Path(__file__).resolve().parents[1] / "pack/jei-batches.json"
        self.assertEqual(data["viewer"], json.loads(pin.read_bytes())["sha256"])
        self.assertEqual((data["recipes"], data["reply_bytes"]), (5588, 8695998))
        self.assertEqual(len(data["guests"]), 2)
        reads = 0
        for guest in data["guests"]:
            self.assertEqual(guest["completed"], len(guest["host_ms"]))
            self.assertLess(guest["peak_slice_ms"], 100)
            self.assertTrue(all(0 < ms < 100 for ms in guest["host_ms"]))
            reads += guest["completed"]
        self.assertEqual(reads, data["joins"] + 2 * data["reloads"])
        self.assertEqual(len(data["reload_lag_ms"]), data["reloads"])

    def test_reload_and_closed_grids_preserve_both_inventories(self):
        data = self.record
        start = data["start"]
        self.assertEqual(start, [9, 18])
        self.assertEqual(data["filled_after_first_reload"], [9, 9])
        self.assertEqual(data["filled_before_stop"], [0, 9])
        self.assertEqual(data["after_craft_and_cancel"],
                         [{"vastcompressed:cobblestone_1": 1}, {"minecraft:cobblestone": 18}])
        self.assertEqual(data["after_server_restart"], data["after_craft_and_cancel"])
        self.assertEqual(data["unpacked"], start)
        self.assertEqual(len(data["closed_table"]), 5)
        for trial in data["closed_table"]:
            self.assertEqual(trial, {"filled": [9, 9], "closed": start, "rejoined": start})
        self.assertEqual(data["closed_inventory"], {"grid": 9, "cursor": 18, "closed": start, "rejoined": start})
        self.assertEqual(data["final"], start)

    def test_recorded_open_menu_failures_account_for_drops_and_owner_changes(self):
        # A record of exposure on this nightly, never a pass criterion for a new server.
        data = self.record
        total = sum(data["start"])
        both = data["open_disconnect"]
        self.assertEqual(both["filled"], [9, 9])
        self.assertEqual(sum(both["rejoined"]) + both["floor"], total)
        self.assertEqual(sum(both["after_pickup"]), total)
        self.assertNotEqual(both["after_pickup"], data["start"])
        cases = data["one_guest_leaves"]
        self.assertEqual(set(cases), {"manual", "cursor", "small"})
        for trial in cases.values():
            self.assertEqual(sum(trial["before"]), total)
            self.assertEqual(sum(trial["rejoined"]), total)
            self.assertEqual(trial["dropped"], 9)
            self.assertEqual(abs(trial["before"][0] - trial["rejoined"][0]), trial["dropped"])
