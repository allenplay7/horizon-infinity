"""Check that the public site and optional editions use the same release pins."""

from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
import tomllib
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from public_release import ALTERNATIVES, harvest_packages, load, matches_evidence, select


def generate(tool, *args):
    return subprocess.run(
        [sys.executable, "-B", str(ROOT / "tools" / tool), *args],
        capture_output=True, text=True, cwd=ROOT, encoding="utf8",
    )


class PublicReleaseTests(unittest.TestCase):
    def test_edition_lock_matches_each_manifest(self):
        for edition in load("pack/public-release.json")["editions"]:
            release = select(edition)
            with self.subTest(edition=edition):
                with ZipFile(ROOT / release["artifact"]) as archive:
                    manifest = tomllib.loads(archive.read("horizon-modpack.toml").decode())
                self.assertEqual(manifest["version"], release["version"])
                self.assertEqual(manifest["game"], release["game"])
                self.assertEqual(
                    {mod["id"]: mod["sha256"] for mod in manifest["mods"]},
                    {mod_id: pin["sha256"] for mod_id, pin in release["pins"].items()},
                )

    def test_generators_default_to_active_and_separate_harvest(self):
        release = select()
        readme = (ROOT / "README.md").read_bytes()
        harvest = harvest_packages()
        self.assertTrue(set(harvest).isdisjoint(release["pins"]))
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            dashboard = folder / "index.html"
            result = generate("generate-lists.py", "--output-dir", directory)
            self.assertEqual(result.returncode, 0, result.stderr)
            result = generate("generate-dashboard.py", "--output", str(dashboard))
            self.assertEqual(result.returncode, 0, result.stderr)
            table = (folder / "included.md").read_text(encoding="utf8")
            html = dashboard.read_text(encoding="utf8")
            self.assertIn(f"This experimental archive pins {len(release['pins'])} registry packages", table)
            self.assertIn(f"Experimental archive · {release['name']} · {len(release['pins'])} mods", html)
            for mod_id, pin in harvest.items():
                with self.subTest(package=mod_id):
                    self.assertIn(f"<{pin['source']}>", table.split("## Optional Harvest trial")[1])
                    self.assertIn(f'href="{pin["source"]}"', html.split("Optional Harvest trial packages")[1])
        self.assertEqual((ROOT / "README.md").read_bytes(), readme)

    def test_current_install_profiles_and_older_evidence_are_scoped_in_both_views(self):
        profiles = (
            ("Outlands RC4", "tests/registry-rc4.json", 49, 36),
            ("Outlands RC2", "tests/registry-listed.json", 54, 40),
            ("Full Outlands", "tests/outlands-core.json", 70, 55),
            ("Workshop with Outlands", "tests/workshop-full.json", 119, 104),
        )
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            dashboard = folder / "index.html"
            for tool, option, path in (("generate-lists.py", "--output-dir", folder),
                                       ("generate-dashboard.py", "--output", dashboard)):
                result = generate(tool, option, str(path))
                self.assertEqual(result.returncode, 0, result.stderr)
            table = (folder / "included.md").read_text(encoding="utf8")
            available = (folder / "available.md").read_text(encoding="utf8")
            html = dashboard.read_text(encoding="utf8")
        for name, receipt, client, server in profiles:
            with self.subTest(profile=name):
                self.assertRegex(table, rf"\[{name}\]\(.*?\) \| {client} \| {server} \|")
                self.assertRegex(html, rf"{name}</a> · {client} client / {server} server archives")
                self.assertIn(receipt, table)
                self.assertIn(receipt, html)
        for text in (available, html):
            self.assertIn("Earlier build check.", text)
            self.assertIn("Workshop checked recipe transfer to an AE2 crafting terminal.", text)
            self.assertIn("Patched Workshop checked personal milestones", text)
            self.assertIn("Full Outlands checked disk storage, full-disk Importer handling and restart", text)
        self.assertNotIn("113 guest packages", html)
        self.assertNotIn("Nine Lootr achievements failed validation", html)

    def test_alternative_filter_marks_the_matching_ports_only(self):
        with tempfile.TemporaryDirectory() as directory:
            page = Path(directory) / "index.html"
            result = generate("generate-dashboard.py", "--output", str(page))
            self.assertEqual(result.returncode, 0, result.stderr)
            html = page.read_text(encoding="utf8")
        self.assertIn("<option>Functional alternatives</option>", html)
        entries = re.findall(r"<tr [^>]*>.*?</tr>", html)
        snapshot = load("database/compatibility.json")
        for row, entry in zip(snapshot, entries, strict=True):
            self.assertIn(f'#{row["projectID"]}</small>', entry)
            expected = set(row["ports"]) & ALTERNATIVES.get(row["slug"], set())
            self.assertIn(f'data-alternative="{int(bool(expected))}"', entry)
            self.assertEqual(entry.count("<em>Functional alternative</em>"), len(expected))
            for port in expected:
                self.assertRegex(entry, re.escape(port) + r" · [^<]*</(?:span|strong)>"
                                 r"<small>[^<]*</small><small><em>Functional alternative</em>")

    def test_inactive_edition_can_only_write_to_separate_outputs(self):
        metadata = load("pack/public-release.json")
        for edition in set(metadata["editions"]) - {metadata["active"]}:
            for tool in ("generate-lists.py", "generate-dashboard.py", "discover-ports.py"):
                with self.subTest(edition=edition, tool=tool):
                    result = generate(tool, "--edition", edition)
                    self.assertEqual(result.returncode, 2, result.stderr)
                    self.assertIn("requires a separate", result.stderr)

    def test_discovery_keeps_only_evidence_that_matches_selected_pin(self):
        older = {"sha256": "older", "kind": "wasm"}
        current = {"sha256": "current", "kind": "wasm"}
        rule = {"tested": "example", "tested_sha256": "older"}
        versions = {"example": {"versions": [older, current]}}
        self.assertTrue(matches_evidence(rule, {"example"}, versions, {"example": older}, {}))
        self.assertFalse(matches_evidence(rule, {"example"}, versions, {"example": current}, {"example": older}))
        self.assertTrue(matches_evidence(rule, {"example"}, versions, {}, {"example": older}))
        self.assertFalse(matches_evidence(rule, {"example"}, {"example": {"versions": [current]}}, {}, {"example": older}))

    def test_preview_contains_frontier_and_all_e2_pins(self):
        frontier = select("experimental.3")
        baseline = select("experimental.2")
        self.assertEqual(len(frontier["pins"]), 43)
        self.assertNotIn("cratedelight", frontier["pins"])
        self.assertTrue(set(baseline["pins"]) <= set(frontier["pins"]))
        self.assertEqual(frontier["pins"]["papillon_combat"]["version"], "1.1.0")


if __name__ == "__main__":
    unittest.main()
