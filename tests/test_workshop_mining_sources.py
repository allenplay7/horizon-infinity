"""Cross-check the Workshop mining sources, archive receipts and offline switching rehearsal."""

from hashlib import sha256
import json
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import patch

from test_workshop_core_pair import CAPTURES, ROOT, TESTS


PREP = runpy.run_path(str(ROOT / "tools/prepare-workshop-mining.py"))
PINS = PREP["PINS"]
TRIAL = json.loads((TESTS / "workshop-cpu-collector.json").read_bytes())


class MiningSources(unittest.TestCase):
    def test_trial_uses_the_exact_archives_from_multiplayer(self):
        for key, name in zip(PREP["MINING"]["KEYS"], ("ae2", "veinminer", "autopickup"), strict=True):
            pin = PINS[key]
            self.assertEqual((pin["version"], pin["sha256"]), (TRIAL[name]["version"], TRIAL[name]["sha256"]))
            self.assertRegex(pin["source_sha256"], r"^[a-f0-9]{64}$")
            area, changes = PREP["PATCHES"][key]
            for change in changes:
                self.assertTrue((ROOT / "integrations" / area / (change + ".patch")).is_file())

    def test_source_hash_covers_names_content_and_line_endings(self):
        digest = PREP["source_digest"]
        entries = [("a", b"bc"), ("d", b"e\n")]
        self.assertEqual(digest(entries), digest(reversed(entries)))
        self.assertNotEqual(digest(entries), digest([("ab", b"c"), entries[1]]))
        self.assertNotEqual(digest(entries), digest([entries[0], ("d", b"e\r\n")]))

    def test_partial_or_unverified_output_is_not_published(self):
        stage = PREP["stage"]
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            data = root / "stock"
            data.write_bytes(b"unknown")
            output = root / "trial"
            with self.assertRaisesRegex(ValueError, "Registry AE2"):
                stage(output, data, archives=(data,) * 3)
            self.assertFalse(output.exists())
            with patch.dict(stage.__globals__, prepare=lambda k, p, f: f.mkdir()):
                stage(output, data, repos=(root, root))
            for name in ("veinminer", "autopickup"):
                self.assertEqual((output / (name + "-LICENSE")).read_bytes(),
                                 (ROOT / "integrations" / name / "LICENSE").read_bytes())
            with self.assertRaisesRegex(ValueError, "unused"):
                stage(output, data, archives=(data,) * 3)


@unittest.skipUnless(CAPTURES, "requires the private Workshop mining trial")
class MiningArchiveTests(unittest.TestCase):
    def test_packaged_sources_match_the_reviewed_trees(self):
        archive_names = ("ae2-v11.hmod", "vein2.hmod", "pickup2.hmod")
        for key, name in zip(PREP["MINING"]["KEYS"], archive_names, strict=True):
            data = PREP["package"](key, CAPTURES.parent / name, None)
            self.assertEqual(sha256(data).hexdigest(), PINS[key]["sha256"])

    def test_both_initial_versions_survived_repeated_switches(self):
        directory = CAPTURES.parent / "seed-trial"
        run = json.loads((directory / "mining-rehearsal.json").read_bytes())
        self.assertTrue(run["restored"])
        self.assertEqual(run["tracked"], 209)
        steps = run["rounds"]
        self.assertEqual(len(steps), 12)
        controls = json.loads((ROOT / "pack/outlands-controls.json").read_bytes())
        for offset, original in [(0, PINS["ae2_horizon"]["original"]), (6, controls["sha256"])]:
            group = steps[offset:offset + 5]
            self.assertEqual([step["label"] for step in group], ["enable", "ordinary", "repeat", "restore", "restore twice"])
            self.assertEqual([step["files"] for step in group], [7, 0, 0, 7, 0])
            self.assertEqual([step["ae2"] for step in group], [TRIAL["ae2"]["sha256"]] * 3 + [original] * 2)
        lock = json.loads((directory / "mining-lock-rehearsal.json").read_bytes())
        self.assertEqual((lock["manifests"], lock["restored"]), (119, True))
        status = json.loads((directory / "mining-check-rehearsal.json").read_bytes())
        self.assertEqual((status["verified_rollbacks"], status["restored"]), (3, True))
        check = json.loads((directory / "mining-source-check.json").read_bytes())
        self.assertEqual(check["original"], {k: pin["sha256"] for k, pin in PINS.items()})
        self.assertNotEqual(check["other_autopickup"], PINS["autopickup"]["sha256"])
        self.assertTrue(check["other_rejected"])
