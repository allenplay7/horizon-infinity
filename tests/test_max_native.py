"""Offline guards for the Max native launcher preflight."""
import contextlib
import hashlib
import io
import json
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
MAX = runpy.run_path(str(ROOT / "tools/max_native.py"))
API = MAX["API"]
TAG = "native-0342a42-000000000000"


class MaxNativeTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.versions = self.base / "versions"
        self.versions.mkdir()

    def test_runtime_evidence_matches_both_max_inventories(self):
        proof = json.loads((ROOT / "tests/max119.json").read_bytes())
        pins = json.loads((ROOT / "pack/workshop-outlands.json").read_bytes())
        mods = proof["mods"]
        self.assertEqual(len(mods), 119)
        self.assertEqual(set(mods), pins["client"].keys() | pins["native"].keys())
        self.assertEqual({k for k, v in mods.items() if v["side"] != "client"},
                         pins["server"].keys() | pins["native"].keys())
        self.assertEqual({k for k, v in mods.items() if v["package"] == "native"},
                         pins["native"].keys())
        self.assertTrue(all("enabled" in v["evidence"] for v in mods.values()))
        self.assertEqual(sum("compiled_wasm" in v["evidence"] for v in mods.values()), 30)
        self.assertEqual(sum("item_registered" in v["evidence"] for v in mods.values()), 60)
        self.assertEqual(proof["world"]["world_packs"], 14)
        for field in ("world", "items", "table"):
            self.assertEqual(proof["craft"][field], proof["reopen"][field])
        self.assertEqual(proof["reopen"]["items"]["infinity_core:infinity_core"], 1)

    def test_offline_index_excludes_revoked_files_and_other_sdks(self):
        def version(n, *, api=API, game="26.4.1"):
            return {"version": str(n), "file": {"sha256": str(n)}, "api": api, "game": game}

        rows = [{"id": "trinkets", "kind": "native-mod", "versions": [
                    version(5, api="native-1/newer"), version(4), version(3, game="26.3"), version(2)]},
                {"id": "things", "kind": "native-mod", "versions": [version(1)]},
                {"id": "carryon", "kind": "mod", "versions": [version(1)]}]
        index = {"schema": 1, "projects": rows,
                 "revoked": [{"id": "trinkets", "sha256": "4"}, {"id": "things"}]}
        result = MAX["registry_report"](index)
        self.assertEqual(result["matching_sdk_count"], 1)
        self.assertEqual(result["matching_sdk_versions"]["trinkets"], ["2"])
        self.assertEqual(len(result["matching_sdk_versions"]), 33)
        self.assertEqual(result["latest_apis"], {"native-1/newer": 1, "unavailable": 32})
        rows.append(rows[0])
        with self.assertRaisesRegex(ValueError, "ambiguous"):
            MAX["registry_report"](index)

    def test_stock_version_or_missing_permission_never_passes(self):
        with self.assertRaisesRegex(ValueError, "native version tag"):
            MAX["verify_build"](self.versions, "nightly-2026-12-25-0342a42")
        with self.assertRaisesRegex(ValueError, "permission"):
            MAX["verify_build"](self.versions, TAG)
        self.assertFalse((self.base / "settings.json").exists())
        self.assertEqual(list(self.versions.iterdir()), [])

    def test_receipt_rejects_duplicate_libraries_and_unexpected_patches(self):
        rows = [{"mod": key, "kind": "patch", "file": key + ".dll"}
                for key in sorted(MAX["PATCHES"])]
        mod = {"mod": "mod", "kind": "mod", "file": "one.dll"}
        rows.append(mod)
        for row in rows:
            (self.base / row["file"]).write_bytes(b"library")
        MAX["verify_libraries"](self.base, {"libraries": rows}, {"mod"})
        for changed in (rows + [mod], rows[:-1], [dict(rows[0], mod="other")] + rows[1:],
                        [dict(rows[0], file="ONE.dll")] + rows[1:]):
            with self.assertRaisesRegex(ValueError, "libraries"):
                MAX["verify_libraries"](self.base, {"libraries": changed}, {"mod"})

    def test_detects_source_changes_even_when_receipt_and_dll_match(self):
        workshop = MAX["WORKSHOP"]
        pins = workshop["projects"](atm_seeds=True, safe_quarry=True)
        folder = self.versions / TAG
        sources = folder / "horizon-native-mods"
        sources.mkdir(parents=True)
        for name in pins:
            (sources / name).mkdir()
        record = {"mods": [dict(id=name, **pin) for name, pin in pins.items()],
                  "base": workshop["BASE"], "libraries": []}
        (folder / "native-mods.json").write_text(json.dumps(record))
        calls = []

        def source_hash(path, rules):
            calls.append(path.name)
            return pins[path.name]["sha256"]

        with patch.dict(workshop, consent=lambda _: True, prepared_resources=lambda _: None,
                        verify_engine=lambda *_: folder), \
                patch.dict(MAX["verify_build"].__globals__, verify_libraries=lambda *_: None), \
                patch.dict(MAX["CHECK"], source_hash=source_hash):
            result = MAX["verify_build"](self.versions, TAG)
            self.assertTrue(result["atm_seeds"] and result["safe_quarry"])
            self.assertCountEqual(calls, pins.keys())
            with patch.dict(MAX["CHECK"], source_hash=lambda *_: "modified"):
                with self.assertRaisesRegex(ValueError, "Changed installed"):
                    MAX["verify_build"](self.versions, TAG)

    def test_home_rejects_duplicate_modified_missing_and_disabled_mods(self):
        mods = self.base / "horizon-mods"
        mods.mkdir()
        archive = mods / "trial.hmod"
        with ZipFile(archive, "w") as zipped:
            zipped.writestr("horizon-mod.toml", 'id = "trial"\n')
        pins = {"trial": hashlib.sha256(archive.read_bytes()).hexdigest()}
        flags = self.base / "horizon-mods.txt"
        flags.write_text("mod.trial:true\n")
        check = MAX["verify_archives"]
        self.assertEqual(check(self.base, pins), 1)
        for setting in ("mod.trial:false\n", "mod.trial:true\nmod.trial:false\n", ""):
            flags.write_text(setting)
            with self.assertRaisesRegex(ValueError, "enablement"):
                check(self.base, pins)
        flags.write_text("mod.trial:true\n")
        with self.assertRaisesRegex(ValueError, "changed archive"):
            check(self.base, {"trial": "different"})
        with self.assertRaisesRegex(ValueError, "Missing archives"):
            check(self.base, pins | {"absent": "digest"})
        (mods / "second.hmod").write_bytes(archive.read_bytes())
        with self.assertRaisesRegex(ValueError, "duplicate"):
            check(self.base, pins)

    def test_cli_uses_reviewed_max_archives_for_the_native_variant(self):
        tag = {"base": "test", "native": 33, "safe_quarry": True, "atm_seeds": True,
               "mek_upgrades": False}
        checked = {}

        def archives(home, pins):
            checked.update(pins)
            return len(pins)

        stream = io.StringIO()
        with patch.dict(MAX["main"].__globals__, verify_build=lambda *_: tag,
                        verify_archives=archives), contextlib.redirect_stdout(stream):
            MAX["main"](["--versions", str(self.versions), "--build", TAG, "--home", str(self.base)])
        self.assertEqual(json.loads(stream.getvalue())["total"], 119)
        self.assertEqual(checked["infinity_core"], MAX["WORKSHOP"]["tool"]("ae2-harvest")["SHA256"])
