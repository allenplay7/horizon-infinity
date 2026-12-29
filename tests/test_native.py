"""Offline preflight regressions using synthetic packages."""
import hashlib
import importlib.util
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

SCRIPT = Path(__file__).resolve().parents[1] / "tools" / "audit-native.py"
spec = importlib.util.spec_from_file_location("audit_native", SCRIPT)
audit_native = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit_native)
BINARY = b"\x00asm\x01\x00\x00\x00"


class NativeAuditTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def package(self, mod_id, metadata="", files=None, native=False):
        path = self.root / f"{mod_id}.hmod"
        manifest = f'id = "{mod_id}"\nversion = "1.0.0"\napi = "0.2"\nside = "both"\n'
        if native:
            pins = audit_native.TARGET
            manifest += metadata + "\n[native]\n" + "".join(
                f'{key} = "{pins[key]}"\n' for key in ("game", "horizon", "mixins")
            )
            payload = {"Cargo.toml": '[package]\nversion = "1.0.0"\n', "src/lib.rs": ""}
        else:
            manifest += metadata + f'\n[wasm]\nsha512 = "{hashlib.sha512(BINARY).hexdigest()}"\n'
            payload = {"mod.wasm": BINARY}
        with ZipFile(path, "w") as package:
            for name, content in {"horizon-mod.toml": manifest, **payload, **(files or {})}.items():
                package.writestr(name, content)
        return path

    def run_audit(self, *paths, pins=(), sources=None):
        return audit_native.audit(paths, pins, sources, audit_native.TARGET)

    def test_native_checks_sdk_archive_pin_and_machine_recipes(self):
        path = self.package("native_one", files={
            "data/native_one/machine/test.json": '[{"id":"native_one:cook"}]',
            "data/native_one/horizon/block/tin_ore.json": "{}",
        }, native=True)
        pin = self.root / "lock.json"
        pin.write_text(json.dumps({"native_one": {
            "version": "1.0.0", "sha256": audit_native.file_digest(path),
        }}))
        report = self.run_audit(path, pins=(pin,))
        self.assertEqual(report["packages"]["native_one"]["machine_recipe_ids"], ["native_one:cook"])
        self.assertEqual(report["packages"]["native_one"]["ore_block_ids"], ["native_one:tin_ore"])
        self.assertEqual([finding["code"] for finding in report["findings"]], ["ore-worldgen-unverified"])
        self.assertIn("source-mismatch", {finding["code"] for finding in self.run_audit(
            path, sources=self.root
        )["findings"]})
        pin.write_text(json.dumps({"native_one": {"version": "1.0.0", "sha256": "incorrect"}}))
        self.assertIn("pin-mismatch", {finding["code"] for finding in self.run_audit(
            path, pins=(pin,)
        )["findings"]})

    def test_conflicts_requirements_and_optional_dependencies(self):
        one = self.package("one", metadata=(
            'namespaces = ["shared"]\n'
            '[dependencies]\nmissing = ">=1, <2"\n'
            'optional_mod = { version = "^2", optional = true }\n'
            '[incompatible]\ntwo = { version = "^1" }\n'
        ), files={
            "data/shared/recipe/example.json": "{}",
            "data/c/tags/item/ingots/lead.json": '{"values":["one:lead"]}',
        })
        two = self.package("two", metadata='namespaces = ["shared"]\n', files={
            "data/shared/recipe/example.json": '{"type":"two:machine"}',
            "data/c/tags/item/ingots/lead.json": '{"replace":true,"values":["two:lead"]}',
        })
        report = self.run_audit(one, two)
        self.assertEqual({finding["code"] for finding in report["findings"]}, {
            "missing-dependency", "optional-dependency-absent", "incompatible-package",
            "namespace-collision", "resource-collision", "shared-tag-replacement",
        })
        self.assertEqual(report["resource_collisions"]["data/c/tags/item/ingots/lead.json"][
            "replacement_packages"
        ], ["two"])

    def test_detects_equivalent_recipe_inputs_with_different_results(self):
        recipe = {
            "type": "minecraft:crafting_shaped",
            "pattern": ["AB"],
            "key": {"A": "minecraft:coal", "B": "minecraft:stick"},
            "result": {"id": "one:foo"},
        }
        one = self.package("one", files={"data/one/recipe/example.json": json.dumps(recipe)})
        recipe["pattern"] = ["BA"]
        recipe["result"] = {"id": "two:foo"}
        two = self.package("two", files={"data/two/recipe/example.json": json.dumps(recipe)})
        report = self.run_audit(one, two)
        self.assertEqual({finding["code"] for finding in report["findings"]}, {"recipe-input-conflict"})

    def test_malformed_archives_and_wasm_fail_preflight(self):
        unsafe = self.package("unsafe", files={"../escape": ""})
        broken = self.package("broken", files={"mod.wasm": b"no"})
        report = self.run_audit(unsafe, broken)
        self.assertEqual({finding["code"] for finding in report["findings"]}, {
            "invalid-archive", "wasm-header", "wasm-digest-mismatch",
        })

    def test_semver(self):
        matches = audit_native.version_matches
        self.assertTrue(matches("^1", "1.6.2"))
        self.assertTrue(matches(">=0.10.12, <0.11", "0.10.12"))
        self.assertFalse(matches(">=0.10.12, <0.11", "0.11.0"))
        self.assertFalse(matches("^0.1", "0.2.0"))
        self.assertTrue(matches("=0.4.0", "0.4.0+hz.0342a42"))
        self.assertFalse(matches("^0.8", "0.8.7-preview.12.1"))
        self.assertTrue(matches("^0.8.7-preview.1", "0.8.7-preview.12.1"))

    def test_stock_semver_matching(self):
        matches = audit_native.stock_version_matches
        for rule, version, expected in (
            ("^26.3", "26.3", True),
            ("=26.0", "26", True),
            ("=0.10.12+foundry.17.4", "0.10.12+foundry.17.5", True),
            ("", "1.0.0-alpha", True),
            (" x ", "1.0.0-alpha", True),
            ("X", "1.0.0-alpha", True),
            ("1.*.*", "1.3.0", True),
            (">1.*", "2.0.0", True),
            (">1.*", "1.9.0", False),
            (">=1.2, <1.4", "1.3", True),
            ("^1.2, >1.2.0-alpha", "1.2-beta", True),
            (">=1.2, >1.2.0-alpha", "1.2-beta", False),
            ("~1.2, >1.2.0-alpha", "1.2-beta", False),
            ("~1.2.0, >1.2.1-alpha", "1.2.1-beta", True),
            ("^0.8", "0.8.7-preview.12.1", False),
            ("^0.8.7-preview.1", "0.8.7-preview.12.1", True),
        ):
            with self.subTest(rule=rule, version=version):
                self.assertIs(matches(rule, version), expected)

    def test_stock_semver_rejects_malformed_ranges(self):
        matches = audit_native.stock_version_matches
        for rule in ("*, >=1", "=1.2-alpha", "1.*.2", "=01.2.0", "\t=1.2.0",
                     "=1.2.0+first..second", "1.2.0-alpha.01", "1.2.0,",
                     ", ".join(["1"] * 33), "18446744073709551616"):
            with self.subTest(rule=rule), self.assertRaises(ValueError):
                matches(rule, "1.2.0")
        for version in ("1.2.0+first..second", "1.2.0-alpha.01", "01.2"):
            with self.subTest(version=version), self.assertRaises(ValueError):
                matches("^1", version)



if __name__ == "__main__":
    unittest.main()
