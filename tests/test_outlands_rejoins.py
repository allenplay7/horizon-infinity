"""Check the two-guest full Outlands reconnect evidence against the pinned build."""

import json
import os
from pathlib import Path
import unittest


TESTS = Path(__file__).resolve().parent
ROOT = TESTS.parent
MEASURES = ("host_ms", "snapshot_ms", "slices", "longest_ms")


def read(path):
    return json.loads(path.read_bytes())


class OutlandsRejoinEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.evidence = read(TESTS / "outlands-rejoins.json")

    def test_edition_and_patched_pins_match(self):
        edition = read(TESTS / "outlands-core.json")
        self.assertEqual(self.evidence["archives"],
                         {key: edition["archives"][key] for key in ("client", "server", "world_zips")})
        self.assertEqual(self.evidence["game"], edition["minecraft"])
        pins = {
            "jei": read(ROOT / "pack/jei-batches.json"),
            "ae2": read(ROOT / "pack/workshop-terminal.json")["ae2"],
            "waila": read(ROOT / "pack/waila-replies.json"),
        }
        self.assertEqual(self.evidence["horizon"], pins["waila"]["horizon"])
        for name, pin in pins.items():
            with self.subTest(mod=name):
                self.assertEqual(self.evidence["pins"][name],
                                 {key: pin[key] for key in ("version", "sha256")})

    def test_every_rejoin_has_a_reply_an_index_and_unchanged_inventories(self):
        evidence = self.evidence
        environment = evidence["environment"]
        self.assertEqual((environment["platform"], environment["bind"]), ("Windows", "127.0.0.1"))
        self.assertFalse(environment["online_mode"])
        self.assertTrue(environment["allowlist_enabled"])
        self.assertEqual(environment["guests"], 2)
        counts = evidence["counts"]
        paired_rounds = evidence["paired_rounds"]
        self.assertEqual(paired_rounds, [2, 30])
        checks = environment["guests"] * sum(paired_rounds)
        self.assertEqual(counts["initial_logins"], environment["guests"])
        self.assertEqual(counts["server_logins"], counts["initial_logins"] + checks)
        for name in ("verified_rejoins", "correct_waila_replies", "completed_jei_indexes"):
            self.assertEqual(counts[name], checks)
        self.assertEqual((counts["stopped_mod_groups"], counts["wasm_traps"]), (0, 0))
        self.assertEqual(evidence["startup"], {"ticks_behind": 42, "warning_before_first_login": True})

        inventory = evidence["inventory"]
        self.assertEqual(inventory["oak_planks_by_guest_before"], [316, 0])
        self.assertEqual(inventory["oak_planks_by_guest_after"], inventory["oak_planks_by_guest_before"])
        self.assertTrue(inventory["second_guest_inventory_empty"])
        self.assertTrue(inventory["per_guest_counts_unchanged"])

    def test_timing_arrays_cover_all_guest_checks(self):
        evidence = self.evidence
        targets = evidence["waila_targets"]
        self.assertEqual(targets, {"chest": "emerald", "barrel": "diamond"})
        index = evidence["jei_index"]
        self.assertEqual(index, {"recipes": 5588, "bytes": 8_695_998})
        timings = evidence["timings_by_target"]
        self.assertEqual(timings.keys(), targets.keys())
        for target, result in timings.items():
            with self.subTest(target=target):
                self.assertEqual(set(result), set(MEASURES))
                for values in result.values():
                    self.assertEqual(len(values), sum(evidence["paired_rounds"]))
                    self.assertTrue(all(type(value) is int and value >= 0 for value in values))
                self.assertTrue(all(count * 256 >= index["recipes"] for count in result["slices"]))
        for measure, minimum, maximum in (
            ("host_ms", 35, 45), ("snapshot_ms", 0, 1),
            ("slices", 22, 23), ("longest_ms", 3, 4),
        ):
            values = [value for timing in timings.values() for value in timing[measure]]
            self.assertEqual((min(values), max(values)), (minimum, maximum))

    def test_matches_optional_local_jei_reports(self):
        location = os.getenv("INFINITY_OUTLANDS_CPU_DIR")
        if not location:
            self.skipTest("Set INFINITY_OUTLANDS_CPU_DIR to compare the local JEI reports")
        reports = [read(Path(location) / name)["rounds"] for name in ("stress1.json", "stress2.json")]
        self.assertEqual([len(report) for report in reports], self.evidence["paired_rounds"])
        rounds = [round_record for report in reports for round_record in report]
        for target, timing in self.evidence["timings_by_target"].items():
            with self.subTest(target=target):
                expected = [
                    self.evidence["jei_index"] | {measure: timing[measure][i] for measure in MEASURES}
                    for i in range(len(rounds))
                ]
                self.assertEqual([entry[target] for entry in rounds], expected)


if __name__ == "__main__":
    unittest.main()
