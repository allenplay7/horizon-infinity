import importlib.util
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import MagicMock, Mock, patch
from urllib.request import HTTPRedirectHandler


SCRIPT = Path(__file__).resolve().parents[1] / "tools" / "watch.py"
SPEC = importlib.util.spec_from_file_location("watch", SCRIPT)
watch = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(watch)


class WatchTests(unittest.TestCase):
    def setUp(self):
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        (self.root / "pack").mkdir()
        (self.root / "database").mkdir()
        for _, filename, key in watch.LOCKS:
            self.write_json(f"pack/{filename}", {key: {}} if key else {})
        self.write_json("database/horizon-ports.json", {})

    def write_json(self, relative, value):
        (self.root / relative).write_text(json.dumps(value), encoding="utf-8")

    def test_includes_every_external_profile_and_deduplicates_compass_and_repositories(self):
        compass = self.pin(source="https://github.com/Flux/Tools/tree/main/compass")
        self.write_json("pack/pack.lock.json", {"base": self.pin()})
        self.write_json("pack/expansion.lock.json", {"mods": {"papillon_compass": compass}})
        self.write_json("pack/field-trial.json", {
            "field": self.pin(source="https://github.com/flux/tools.git"),
        })
        self.write_json("pack/native.lock.json", {"native": self.native_pin()})
        self.write_json("pack/next-trials.json", {"candidates": {
            "papillon_compass": compass,
            "native_trial": self.pin(native={"horizon": "test-build"},
                                     source="https://github.com/flux/tools/tree/main/trial"),
        }})
        port_head = {**self.pin(), "size": 555}
        self.write_json("database/horizon-ports.json", {
            "base": {"versions": [port_head], "source": "https://github.com/flux/tools"},
            "papillon_compass": {"versions": [port_head]},
            "field": {"versions": [{**port_head, "version": "2", "sha256": "b" * 64}]},
            "native": {"versions": [{**port_head, "version": "2", "sha256": "b" * 64}],
                       "source": "https://github.com/wrong/unrelated-port"},
        })
        responses = {
            watch.GITHUB_SEARCH: {"items": [{"html_url": "z"}, {"html_url": "a"}]},
            watch.GITLAB_SEARCH: [{"web_url": "b"}, {"web_url": "a"}],
            f"{watch.GITHUB_API}/repos/flux/tools/releases?per_page=5": [],
            f"{watch.GITHUB_API}/repos/author/native-port/releases?per_page=5": {"unavailable": 403},
        }
        fetch = Mock(side_effect=responses.__getitem__)
        report = watch.collect(self.root, fetch)
        self.assertEqual(set(report["pins"]), {"base", "papillon_compass", "field", "native", "native_trial"})
        self.assertEqual(report["pins"]["papillon_compass"][0]["profiles"], ["expanded", "next-trials"])
        self.assertEqual(set(report["updates"]), {"field"})
        self.assertEqual(report["pins"]["base"][0]["registry_status"], "current")
        self.assertEqual(report["upstream_native"]["native"][0]["status"], "blocked")
        self.assertEqual(report["pins"]["native"][0]["registry_status"], "upstream_native")
        self.assertEqual(report["pins"]["native_trial"][0]["registry_status"], "missing_registry_release")
        self.assertEqual(report["github"], ["a", "z"])
        self.assertEqual(report["gitlab"], ["a", "b"])
        self.assertEqual(fetch.call_count, len(responses))
        self.assertFalse((self.root / "database/watch.json").exists())

    def test_missing_non_github_and_unavailable_sources_are_distinct(self):
        self.write_json("pack/pack.lock.json", {
            "missing": self.pin(), "other_host": self.pin(source="https://gitlab.com/example/port"),
            "not_found": self.pin(source="https://github.com/author/missing"),
            "outage": self.pin(source="https://github.com/author/outage"),
        })
        responses = {
            watch.GITHUB_SEARCH: {"unavailable": 429}, watch.GITLAB_SEARCH: {"unavailable": 503},
            f"{watch.GITHUB_API}/repos/author/missing/releases?per_page=5": {"unavailable": 404},
            f"{watch.GITHUB_API}/repos/author/outage/releases?per_page=5": {"unavailable": 503},
        }
        report = watch.collect(self.root, Mock(side_effect=responses.__getitem__))
        self.assertEqual(
            {key: pins[0]["source_status"] for key, pins in report["pins"].items()},
            {"missing": "missing_source", "other_host": "unsupported_source", "not_found": "not_found",
             "outage": "unavailable"},
        )

    def test_native_leads_require_matching_asset_and_pinned_release_provenance(self):
        pin = self.native_pin()
        pin["id"] = "native"
        rows = [
            self.release("publisher-unrelated", "other-2.0.hmod"),
            self.release("v2", "native-2.0.hmod"),
            self.release("mirror", "native-1.0.hmod", "sha256:" + pin["sha256"]),
            self.release("v1", "native-1.0.hmod", "sha256:" + pin["sha256"]),
            self.release("v0", "native-0.9.hmod"),
        ]
        result = watch.native_release_report(pin, rows, "checked")
        self.assertEqual(result["status"], "release_leads")
        self.assertEqual([row["tag"] for row in result["newer_releases"]], ["v2"])
        self.assertTrue(result["pinned_digest_verified"])
        self.assertEqual(watch.native_release_report(pin, rows[:2], "checked")["status"],
                         "pinned_release_not_seen")
        changed = [self.release("v1", "native-1.0.hmod", "sha256:" + "b" * 64)]
        self.assertEqual(watch.native_release_report(pin, changed, "checked")["status"],
                         "pinned_asset_changed")

    def test_credentials_are_api_only_and_not_forwarded_across_redirects(self):
        opener = MagicMock()
        opener.return_value.__enter__.return_value.read.return_value = b"[]"
        with patch.dict(watch.os.environ, {"GITHUB_TOKEN": "fixture-token"}), patch.object(watch, "urlopen", opener):
            watch.get(watch.GITHUB_SEARCH)
            watch.get(watch.GITLAB_SEARCH)
            watch.get("https://api.github.com.example.net/")
        github, gitlab, lookalike = [args[0][0] for args in opener.call_args_list]
        self.assertEqual(github.get_header("Authorization"), "Bearer fixture-token")
        self.assertIsNone(gitlab.get_header("Authorization"))
        self.assertIsNone(lookalike.get_header("Authorization"))
        redirected = HTTPRedirectHandler().redirect_request(
            github, None, 302, "Found", {}, "https://example.net/"
        )
        self.assertIsNone(redirected.get_header("Authorization"))

    @staticmethod
    def pin(**extra):
        return {
            "version": "1", "sha256": "a" * 64,
            "url": "https://github.com/horizon-rust/horizon-mods/releases/download/v1/artifact.hmod",
            **extra,
        }

    @classmethod
    def native_pin(cls):
        return cls.pin(
            native="test-build",
            release="https://github.com/Author/Native-Port/releases/tag/v1",
            url="https://github.com/Author/Native-Port/releases/download/v1/native-1.0.hmod",
        )

    @staticmethod
    def release(tag, name, digest=None):
        return {
            "tag_name": tag, "html_url": f"https://github.com/author/native-port/releases/tag/{tag}",
            "assets": [{"name": name, "digest": digest}],
        }


if __name__ == "__main__":
    unittest.main()
