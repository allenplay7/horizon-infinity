"""Verify scoped functional alternatives in the checked-in ATM10 tracker."""
import json
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


def read(path):
    return json.loads((ROOT / path).read_bytes())


class TrackerMatchTests(unittest.TestCase):
    def setUp(self):
        self.rows = {row["slug"]: row for row in read("database/compatibility.json")}
        self.additional = read("configs/additional-matches.json")

    def test_discovery_snapshot_keeps_bounded_alternatives(self):
        base = read("configs/mapping.json")
        registry = read("database/horizon-ports.json")
        originals = {row["slug"]: row["projectID"] for row in read("database/atm10-original.json")["files"]}
        self.assertEqual(read("database/missing-mods.json"), [
            row for row in self.rows.values() if row["status"] == "Missing"
        ])
        expected = {
            "ae2-jei-integration": ["ae2_horizon"],
            "allthecompressed": ["compact_blocks", "vastcompressed"],
            "applied-energistics-2-wireless-terminals": ["ae2_horizon"],
            "crafting-on-a-stick": ["craftingpad", "portable_crafting"],
            "ftb-chunks-forge": ["chunkmap"],
        }
        for slug, ports in expected.items():
            with self.subTest(slug=slug):
                rule = self.additional.get(slug) or base[slug]
                row = self.rows[slug]
                self.assertLessEqual(set(ports), registry.keys())
                self.assertEqual(rule["ports"], ports)
                self.assertEqual(row["ports"], ports)
                self.assertEqual(row["projectID"], originals[slug])
                self.assertEqual(row["note"], rule["note"])
                self.assertEqual(row["status"], "Experimental")
                if slug in self.additional:
                    self.assertEqual(rule["alternatives"], ports)

    def test_chunk_map_note_reports_what_visitors_could_do(self):
        note = self.rows["ftb-chunks-forge"]["note"]
        self.assertIn("take items from a chest", note)
        self.assertIn("place or break blocks in a claimed chunk", note)
