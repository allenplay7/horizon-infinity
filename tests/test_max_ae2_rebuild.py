"""Test the same-source AE2 release gate without storing binary fixtures."""

from hashlib import sha512
from io import BytesIO
import json
from pathlib import Path
import runpy
import unittest
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
TOOL = runpy.run_path(str(ROOT / "tools/max_ae2_rebuild.py"))


def release(version, sdk, wasm):
    return {
        "Cargo.toml": f"""
[package]
name = "ae2-horizon-drive"
version = "{version}"

[package.metadata.horizon]
sdk = "{sdk}"
""".encode(),
        "Cargo.lock": f"""
version = 4

[[package]]
name = "ae2-horizon-drive"
version = "{version}"
dependencies = ["horizon-mod-api"]

[[package]]
name = "horizon-mod-api"
version = "0.2.0"
""".encode(),
        "horizon-mod.toml": f"""
id = "ae2_horizon"
version = "{version}"
side = "both"
capabilities = ["registries"]

[wasm]
sha512 = "{sha512(wasm).hexdigest()}"
toolchain = "stable"
""".encode(),
        "mod.wasm": wasm,
        "uses.json": json.dumps({"schema": 1, "made_for": sdk, "entries": []}).encode(),
        "src/lib.rs": b"source",
        "data/ae2/example.json": b"{}",
        "NOTICE": b"upstream notice",
    }


def archive(members):
    sink = BytesIO()
    with ZipFile(sink, "w") as package:
        for name, data in members.items():
            package.writestr(name, data)
    sink.seek(0)
    return ZipFile(sink)


class Ae2Rebuild(unittest.TestCase):
    def setUp(self):
        wasm_header = b"\x00asm\x01\x00\x00\x00"
        self.public = release(TOOL["PUBLIC_VERSION"], TOOL["PUBLIC_SDK"], wasm_header + b"old")
        self.candidate = release(TOOL["REBUILD_VERSION"], TOOL["REBUILD_SDK"], wasm_header + b"new")

    def compare(self, **kwargs):
        with archive(self.public) as baseline, archive(self.candidate) as candidate:
            return TOOL["compare"](baseline, candidate, **kwargs)

    def test_expected_rebuild(self):
        report = self.compare()
        self.assertEqual(set(report["changed"]), TOOL["REBUILD_FILES"])
        self.assertFalse(report["lock"]["dependency_graph_changed"])

    def test_source_and_asset_changes_are_refused(self):
        for key in ("src/lib.rs", "data/ae2/example.json", "NOTICE"):
            with self.subTest(key=key):
                old = self.candidate[key]
                self.candidate[key] = b"changed"
                with self.assertRaisesRegex(ValueError, "Unexpected AE2 member changes"):
                    self.compare()
                self.candidate[key] = old
        self.candidate["src/extra.rs"] = b"extra"
        with self.assertRaisesRegex(ValueError, "member set changed"):
            self.compare()

    def test_manifest_and_cargo_permissions_cannot_change(self):
        manifest = self.candidate["horizon-mod.toml"]
        self.candidate["horizon-mod.toml"] = manifest.replace(b'"registries"', b'"network"')
        with self.assertRaisesRegex(ValueError, "Unexpected AE2 manifest change"):
            self.compare()
        self.candidate["horizon-mod.toml"] = manifest
        self.candidate["Cargo.toml"] += b'\n[dependencies]\nunreviewed = "0.1"\n'
        with self.assertRaisesRegex(ValueError, "Unexpected Cargo.toml change"):
            self.compare()

    def test_wasm_hash_and_uses_sdk_are_checked(self):
        wasm = self.candidate["mod.wasm"]
        self.candidate["mod.wasm"] += b"changed"
        with self.assertRaisesRegex(ValueError, "WASM SHA-512 mismatch"):
            self.compare()
        self.candidate["mod.wasm"] = wasm
        self.candidate["uses.json"] = self.public["uses.json"]
        with self.assertRaisesRegex(ValueError, "Uses metadata"):
            self.compare()

    def test_lock_graph_requires_exact_reviewed_digest(self):
        lock = self.candidate["Cargo.lock"].replace(b'version = "0.2.0"', b'version = "0.2.1"')
        self.candidate["Cargo.lock"] = lock
        with self.assertRaisesRegex(ValueError, "dependency graph changed"):
            self.compare()
        result = self.compare(reviewed_lock_sha256=TOOL["sha256"](lock))
        self.assertTrue(result["lock"]["dependency_graph_changed"])

class InstalledConsumer(unittest.TestCase):
    def setUp(self):
        self.key = "infinity_core"
        self.old = {
            "horizon-mod.toml": b'''id = "infinity_core"
version = "0.1.1"
[dependencies]
ae2_horizon = "=0.8.7-preview.12.1"
other = "=1.0.0"
''',
            "data/infinity_core/recipe/example.json": b"{}",
        }
        self.new = {**self.old, "horizon-mod.toml": self.old["horizon-mod.toml"]
                    .replace(b'"0.1.1"', b'"0.1.2-ae2qa.1"')
                    .replace(b'=0.8.7-preview.12.1', b'=0.8.7-preview.13.3')}

    def verify(self):
        with archive(self.old) as baseline, archive(self.new) as candidate:
            return TOOL["check_consumer"](self.key, candidate, baseline)

    def test_manifest_only_relock(self):
        self.assertEqual(self.verify(), {"ae2_horizon": "=0.8.7-preview.13.3", "other": "=1.0.0"})

    def test_rejects_stale_and_unrelated_dependency_changes(self):
        correct = self.new["horizon-mod.toml"]
        self.new["horizon-mod.toml"] = correct.replace(b"preview.13.3", b"preview.12.1")
        with self.assertRaisesRegex(ValueError, "relocked consumer dependencies"):
            self.verify()
        self.new["horizon-mod.toml"] = correct.replace(b'=1.0.0', b'=1.0.1')
        with self.assertRaisesRegex(ValueError, "consumer manifest change"):
            self.verify()

    def test_rejects_changed_recipe_and_executable_member(self):
        self.new["data/infinity_core/recipe/example.json"] = b'{"changed":true}'
        with self.assertRaisesRegex(ValueError, "consumer payload change"):
            self.verify()
        self.new["mod.wasm"] = b"executable"
        with self.assertRaisesRegex(ValueError, "data-only consumer"):
            self.verify()

    def test_rejects_duplicate_catalog_requirement(self):
        row = {"id": self.key, "version": "0.1.2-ae2qa.1", "sha256": "1" * 64}
        with self.assertRaisesRegex(ValueError, "Duplicate mod"):
            TOOL["lock_rows"]([row, row])
