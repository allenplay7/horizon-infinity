"""Check matching and mismatched Compact Blocks releases in disposable worlds."""

from pathlib import Path
import re
import unittest

from test_outlands_travel import EVIDENCE, TESTS, read


RUN = read(TESTS / "compression-pair.json")
LOCK = read(TESTS / "compression-update.json")
MATERIALS = read(TESTS.parent / "pack" / "compression.json")["materials"]
SAMPLES = [f"compact_blocks:{prefix}{m}" for m in MATERIALS
           for prefix in ("compact_", "double_compact_", "triple_compact_")]
EDITIONS = {"workshop": "workshop-core-pair", "outlands": "compact-roles"}


class VersionMatrix(unittest.TestCase):
    def test_host_order_and_guest_outcomes(self):
        old, new = (LOCK[key]["version"] for key in ("compared_with", RUN["mod"]))
        self.assertNotEqual(old, new)
        self.assertEqual(RUN["versions"], [old, new])
        self.assertEqual(len(set(SAMPLES)), 51)
        for edition in EDITIONS:
            with self.subTest(edition=edition):
                record = RUN[edition]
                self.assertEqual(record["host_versions"], [old, new, old])
                self.assertEqual(record["joined_guest_versions"], record["host_versions"])
                self.assertEqual(record["rejected_guest_versions"], [new, old, None])
                self.assertEqual(record["placed_blocks_seen"], [len(SAMPLES)] * 3)
                self.assertEqual(record["after_rollback"]["placed_blocks"], len(SAMPLES))
                self.assertEqual(record["after_rollback"]["player_items"],
                                 {"compact_blocks:triple_compact_tuff": 3, "compact_blocks:double_compact_tuff": 5})

    def test_package_counts_and_prior_workshop_stock(self):
        self.assertEqual(RUN["outlands"]["packages"], {
            "client": LOCK["client"], "server": LOCK["server"], "world_zips": LOCK["zips"]
        })
        workshop = RUN["workshop"]
        known = read(TESTS / "workshop-core-pair.json")
        self.assertEqual(workshop["after_rollback"]["ae2_stored_chests"],
                         known["cpu"]["recovery"]["storage_after_finish"]["chest"])
        for role in ("client", "server"):
            self.assertEqual(workshop["packages"][role], known["repair"][role + "_packages"])
        self.assertEqual(workshop["packages"]["world_zips"], known["repair"]["world_zips"])


@unittest.skipUnless(EVIDENCE, "requires private mixed-version samples")
class VersionFixtures(unittest.TestCase):
    def capture(self, edition, key):
        return read(Path(EVIDENCE) / EDITIONS[edition] / f"mix-{key}.json")

    def test_both_directions_refused_before_play(self):
        attempts = [("legacy", "west", "east"), ("candidate", "east", "west")]
        for edition in EDITIONS:
            record = RUN[edition]
            for i, (stage, accepted, refused) in enumerate(attempts):
                with self.subTest(edition=edition, stage=stage):
                    trial = self.capture(edition, stage)
                    self.assertIn("1 of a max of 2 players online", trial["list"])
                    a, b = (trial["clients"][key] for key in (accepted, refused))
                    self.assertEqual((a["screen"], a["joined"], a["loaded"]), ("playing", True, True))
                    self.assertEqual(a["blocks"], SAMPLES)
                    self.assertFalse(b["joined"] or b["loaded"])
                    self.assertNotIn("inventory", b)
                    self.assertEqual(b["screen"], "title")
                    error = self.capture(edition, stage + "-fail")["error"]
                    versions = re.search(r"compact_blocks \(server ([\d.]+), yours ([\d.]+)\)", error)
                    self.assertIsNotNone(versions)
                    self.assertEqual(versions.groups(),
                                     (record["host_versions"][i], record["rejected_guest_versions"][i]))

    def test_placements_stored_items_and_rollback(self):
        for edition in EDITIONS:
            with self.subTest(edition=edition):
                self.check_rollback(edition)

    def check_rollback(self, edition):
        placements = self.capture(edition, "stripe")
        self.assertEqual([item for _, item, _ in placements], SAMPLES)
        self.assertEqual(len({tuple(pos) for pos, _, _ in placements}), len(SAMPLES))
        for _, _, result in placements:
            self.assertIn("Changed the block", result)
        back, disk = self.capture(edition, "back"), self.capture(edition, "disk")
        self.assertEqual(back["blocks"], SAMPLES)
        self.assertEqual(disk["placed"], SAMPLES)
        items = RUN[edition]["after_rollback"]["player_items"]
        self.assertCountEqual([(s["id"], s["count"]) for s in disk["stacks"]], items.items())
        for inv, tier in ((back["inventory"], "triple"), (self.capture(edition, "east-stock"), "double")):
            key = f"compact_blocks:{tier}_compact_tuff"
            self.assertEqual(inv["counts"][key], items[key])
        if edition == "workshop":
            self.assertNotIn("ae2_crafting_job", back["cpu"])
            self.assertIn('a: [L; 53L], k: ["minecraft:chest|0|0|"]', back["drive"])


if __name__ == "__main__":
    unittest.main()
