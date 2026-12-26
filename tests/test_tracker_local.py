"""Verify the Warship local-adapter evidence and tracker output."""
import json
from pathlib import Path
import re
import runpy
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
LOCAL = runpy.run_path(str(ROOT / "tools/tracker_local.py"))
WARSHIP = "illager-warship"


def load(filename):
    return json.loads((ROOT / filename).read_bytes())


class LocalAdapterTests(unittest.TestCase):
    def setUp(self):
        self.original = next(row for row in load("database/atm10-original.json")["files"]
                             if row["slug"] == WARSHIP)
        self.rule = load("configs/mapping.json")[WARSHIP]
        self.row = next(row for row in load("database/compatibility.json") if row["slug"] == WARSHIP)

    def test_local_trials_match_both_publishers_and_the_server_trial(self):
        report = load("tests/structures.json")
        self.assertEqual(len(report["world_zips"]), 13)
        self.assertEqual(report["dedicated"]["rejoin_dimension"], "minecraft:the_nether")
        for slug, script, archive in [
                ("illager-warship", "stage-warship.py", "illager-warship-local.zip"),
                ("hellish-trials", "build-nether-trials-local.py", "nether-trials-local.zip")]:
            with self.subTest(slug=slug):
                rule = load("configs/mapping.json")[slug]
                row = next(r for r in load("database/compatibility.json") if r["slug"] == slug)
                original = next(r for r in load("database/atm10-original.json")["files"] if r["slug"] == slug)
                source = runpy.run_path(str(ROOT / "tools" / script))["SOURCE"]
                self.assertEqual((source["project"], source["file"]), (original["projectID"], original["fileID"]))
                self.assertEqual(LOCAL["reviewed_local_adapter"](original, rule), row["local_adapter"])
                self.assertTrue((ROOT / row["local_adapter"]["guide"]).is_file())
                self.assertEqual((row["status"], row["ports"]), ("Partial", []))
                self.assertRegex(report["world_zips"][archive], r"^[0-9a-f]{64}$")

    def test_evidence_is_scoped_to_pinned_java_project_and_file(self):
        find = LOCAL["reviewed_local_adapter"]
        self.assertEqual(find(self.original, self.rule), self.row["local_adapter"])
        for key in ("projectID", "fileID"):
            with self.subTest(key=key):
                self.assertIsNone(find({**self.original, key: self.original[key] + 1}, self.rule))

    def test_adapter_is_partial_and_does_not_count_as_a_registry_port(self):
        self.assertEqual(self.row["status"], "Partial")
        self.assertEqual(self.row["ports"], [])
        self.assertNotIn(self.row["projectID"], {row["projectID"] for row in load("database/missing-mods.json")})
        available = (ROOT / "docs/ports/available.md").read_text(encoding="utf-8")
        self.assertIn("Illager Warship local data adapter", available)
        self.assertIn("local only", available)
        self.assertNotIn("Illager Warship", (ROOT / "docs/ports/included.md").read_text(encoding="utf-8"))

    def test_dashboard_regenerates_local_adapter_as_unbundled(self):
        with tempfile.TemporaryDirectory() as scratch:
            output = Path(scratch) / "dashboard.html"
            subprocess.run([sys.executable, str(ROOT / "tools/generate-dashboard.py"),
                            "--output", str(output)], check=True, capture_output=True)
            page = output.read_text(encoding="utf-8")
        row, = (entry for entry in re.findall(r"<tr [^>]*>.*?</tr>", page) if "#1091632" in entry)
        self.assertIn('data-status="Partial"', row)
        self.assertIn('data-included="0"', row)
        self.assertIn("Local only", row)
        self.assertIn("docs/warship.md", row)


if __name__ == "__main__":
    unittest.main()
