"""The public registry and a complete private import must remain distinguishable."""
from contextlib import redirect_stdout, redirect_stderr
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
WATCH = runpy.run_path(str(ROOT / "tools/watch-max.py"))
TAB = WATCH["TAB"]
KEY = TAB["PACK_ID"]


def fixture(target="atlas-resources"):
    pins = TAB["pins"](target)
    meta = TAB["metadata"](target)
    projects = []
    for key, pin in (pins | {KEY: meta | {"kind": "modpack"}}).items():
        release = dict(version=pin["version"], game="26.4.1",
                       file=dict(sha256=pin["sha256"], url=f"https://example.org/releases/{key}"))
        if key == KEY:
            release["requires"] = [dict(id=k, version=p["version"], sha256=p["sha256"]) for k, p in pins.items()]
        projects.append(dict(id=key, kind=pin["kind"], versions=[release]))
    return dict(schema=1, projects=projects, revoked=[])


def inventory(index, target="atlas-resources"):
    report = WATCH["compare"](index, target)
    return report | WATCH["publication"](index, target, report, "a" * 64)


class MaxWatcher(unittest.TestCase):
    def invoke(self, *args):
        with patch("sys.argv", ["watch-max.py", *map(str, args)]), redirect_stdout(StringIO()), redirect_stderr(StringIO()):
            return WATCH["main"]()

    def test_default_watch_compares_current_and_retains_history(self):
        data = json.dumps(fixture()).encode()
        with TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "database").mkdir()
            # Keep tool discovery rooted in the checkout and redirect only the output.
            destination = root / "database/max-registry.json"
            original = Path.write_text

            def capture(path, *args, **kwargs):
                self.assertEqual(path, ROOT / "database/max-registry.json")
                return original(destination, *args, **kwargs)

            with patch.dict(WATCH["VERIFY"], download=lambda url, size: data), patch.object(Path, "write_text", capture):
                self.assertEqual(self.invoke(), 0)
            result = json.loads(destination.read_bytes())
            self.assertEqual(result["candidate"], TAB["metadata"]("registered")["version"])
            self.assertIn("apiary", result)
            live = result["current"]
            self.assertTrue(live["public_ready"])
            self.assertEqual(live["candidate"], TAB["metadata"]("atlas-resources")["version"])
            self.assertEqual(live["index_sha256"], sha256(data).hexdigest())
            self.assertEqual(len(live["files"]), 119)

    def test_recent_targets_compare_their_own_versions(self):
        for target in TAB["TRIAL_TARGETS"]:
            with self.subTest(target=target):
                result = inventory(fixture(target), target)
                self.assertTrue(result["public_ready"])
                self.assertEqual(result["matched"], 119)
                self.assertFalse(result["invalid_registry_versions"])
                self.assertEqual(result["editions"][-1]["count"], 119)

    def test_newer_first_listing_does_not_replace_a_reviewed_archive(self):
        index = fixture()
        project = next(p for p in index["projects"] if p["id"] == "jade_horizon")
        project["versions"].insert(0, dict(version="1.2.3", game="26.5"))
        report = inventory(index)
        self.assertTrue(report["public_ready"])
        jade = next(row for row in report["files"] if row["id"] == "jade_horizon")
        self.assertEqual((jade["required"], jade["current"], jade["reason"]), ("0.1.4", "1.2.3", None))

    def test_missing_jei_and_wrong_pack_stay_blocked_even_if_other_files_match(self):
        index = fixture()
        projects = {p["id"]: p for p in index["projects"]}
        projects["jei_hzn"]["versions"][0]["version"] = "0.10.12"
        projects[KEY]["versions"][0]["version"] = "0.1.0-rc.1"
        result = inventory(index)
        self.assertEqual(result["gaps"]["jei_hzn"]["required"], "0.10.16")
        self.assertEqual(result["matched"], 118)
        self.assertFalse(result["public_ready"])
        self.assertEqual(result["pack_problem"], "version")
        projects["jei_hzn"]["versions"][0]["version"] = "0.10.16"
        self.assertEqual(inventory(index)["matched"], 119)
        self.assertFalse(inventory(index)["public_ready"])

    def test_require_public_rejects_local_catalog_and_mismatched_digest(self):
        with TemporaryDirectory() as directory:
            source, report = Path(directory) / "local.json", Path(directory) / "report.json"
            index = fixture()
            index["projects"][0]["versions"][0]["file"]["url"] = "file:///test.hmod"
            source.write_text(json.dumps(index), "utf8")
            digest = sha256(source.read_bytes()).hexdigest()
            args = ("--index", source, "--output", report)
            for flags in [[], ["--index-sha256", "e"*64], ["--index-sha256", digest]]:
                with self.assertRaises(SystemExit):
                    self.invoke(*args, "--require-public", *flags)
            self.assertFalse(report.exists())
            self.assertEqual(self.invoke(*args, "--require-listed"), 0)
            self.assertNotIn("public_ready", json.loads(report.read_bytes()))

    def test_signed_project_needs_signature_and_pack_needs_remote_url(self):
        index = fixture()
        index["projects"][0]["key"] = "publisher"
        with self.assertRaisesRegex(ValueError, "signature"):
            inventory(index)
        index["projects"][0]["versions"][0]["file"]["signature"] = "present"
        self.assertEqual(inventory(index)["signed_matches"], 1)
        index["projects"][-1]["versions"][0]["file"]["url"] = "file:///private.hpack"
        with self.assertRaisesRegex(ValueError, "public download"):
            inventory(index)

    def test_saved_report_matches_current_lock_without_freezing_live_counts(self):
        report = json.loads((ROOT / "database/max-registry.json").read_bytes())["current"]
        self.assertEqual(report["candidate"], TAB["metadata"](WATCH["CURRENT"])["version"])
        files = report["files"]
        self.assertEqual(len(files), report["expected"])
        self.assertEqual({f["id"]: (f["required"], f["kind"]) for f in files},
                         {k: (p["version"], p["kind"]) for k, p in TAB["pins"](WATCH["CURRENT"]).items()})
        self.assertEqual({row["id"] for row in files if row["reason"]}, set(report["gaps"]))
        self.assertEqual(sum(not row["reason"] for row in files), report["matched"])
        self.assertNotIn("installed", report)
        self.assertNotIn("file://", json.dumps(report))
