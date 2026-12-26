"""Offline regression tests for native staging and launcher isolation."""
import hashlib
import json
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

SCRIPT = Path(__file__).resolve().parents[1] / "tools" / "install-native.py"
api = runpy.run_path(str(SCRIPT))["install_profile"].__globals__


class LauncherDouble:
    def __init__(self, path):
        self.old = {"id": "original", "name": "Original", "home": str(path / "original"), "selected": True}
        self.new = {"id": "new", "name": "Preview", "home": str(path / "new"), "selected": True}
        self.created = False
        self.calls = []

    def query(self, *args):
        self.calls.append(args)
        match args:
            case ("instance", "list"):
                return [self.old, self.new] if self.created else [self.old]
            case ("instance", "create", "Preview"):
                self.created = True
                self.old["selected"] = False
                Path(self.new["home"]).mkdir()
                return self.new
            case ("instance", "version", instance, version):
                if instance != self.new["id"]:
                    raise AssertionError("attempted to modify an existing instance")
                self.new["version"] = version
                return self.new
            case ("instance", "select", "original"):
                self.old["selected"] = True
                self.new["selected"] = False
                return self.old
            case _:
                raise AssertionError(f"unexpected launcher call: {args}")

    def build(self, folder, instance):
        self.calls.append(("build", instance))
        raise ValueError("compiler failed")


class NativeInstallTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def test_content_manifest_and_checksum_follow_lock(self):
        mod_id = "infinity_expedition_frontier"
        archive_path = self.root / f"{mod_id}-0.1.1.hmod"
        with ZipFile(archive_path, "w") as archive:
            archive.writestr("horizon-mod.toml", f'id = "{mod_id}"\n'
                             'version = "0.1.1"\napi = "0.2"\nside = "both"\n')
        pin = {"file": archive_path.name, "version": "0.1.1",
               "sha256": hashlib.sha256(archive_path.read_bytes()).hexdigest()}
        with patch.dict(api, {"ROOT": self.root, "CONTENT_DIRECTORIES": {mod_id: "."}}), patch.dict(
            api["BUILD"], {"read": lambda _path: {mod_id: pin}}
        ):
            self.assertEqual(api["content_packages"]()[mod_id][2], pin["sha256"])
            pin["sha256"] = "0" * 64
            with self.assertRaisesRegex(ValueError, "locked checksum mismatch"):
                api["content_packages"]()

    def test_trust_required_before_launcher_access(self):
        launcher = LauncherDouble(self.root)
        with self.assertRaisesRegex(ValueError, "--trust-native-code"):
            api["install_profile"](self.root, launcher, self.root, "Preview")
        self.assertEqual(launcher.calls, [])

    def test_build_failure_preserves_previous_selection(self):
        launcher = LauncherDouble(self.root)
        game = self.root / api["VERSION"]
        game.mkdir()
        (game / ".installed").touch()
        stage = self.root / "review"
        stage.mkdir()
        (stage / "horizon-mods").mkdir()
        (stage / "horizon-mods" / "sample.hmod").write_bytes(b"sample")
        digest = hashlib.sha256(b"sample").hexdigest()
        source_review = {"native": {}, "runtime": {"sample": {"file": "sample.hmod", "sha256": digest}}}
        with patch.dict(api, {"verify_for_install": lambda path: source_review,
                              "configuration": lambda *_args: None}), patch.dict(
            api["NATIVE"], {"stage": lambda *_args: None}
        ), patch.dict(api["BUILD"], {"read": lambda _path: {}}):
            with self.assertRaisesRegex(ValueError, "compiler failed"):
                api["install_profile"](stage, launcher, self.root, "Preview", trust_native_code=True)
        self.assertIn(("build", "new"), launcher.calls)
        self.assertEqual(launcher.calls[-1], ("instance", "select", "original"))
        self.assertTrue(launcher.old["selected"])
        self.assertFalse(Path(launcher.old["home"]).exists())
        self.assertEqual((Path(launcher.new["home"]) / "horizon-mods.txt").read_text(), "mod.sample:true\n")

    def test_refuses_an_existing_instance_name(self):
        launcher = LauncherDouble(self.root)
        game = self.root / api["VERSION"]
        game.mkdir()
        (game / ".installed").touch()
        with patch.dict(api, {"verify_for_install": lambda _stage: {}}):
            with self.assertRaisesRegex(ValueError, "instance with that name exists"):
                api["install_profile"](self.root, launcher, self.root, "original", trust_native_code=True)
        self.assertEqual(launcher.calls, [("instance", "list")])

    def test_review_refuses_modified_or_extra_native_files(self):
        source = self.root / "native"
        source.mkdir()
        original = b"fn main() {}"
        path = source / "lib.rs"
        path.write_bytes(original)
        package = self.root / "native.hmod"
        with ZipFile(package, "w") as archive:
            archive.writestr("lib.rs", original)
        with ZipFile(package) as archive:
            expected = hashlib.sha256(b"lib.rs" + len(original).to_bytes(8, "little") + original)
            self.assertEqual(api["source_digest"](archive, source), expected.hexdigest())
            path.write_bytes(b"different")
            with self.assertRaisesRegex(ValueError, "source changed"):
                api["source_digest"](archive, source)
            path.write_bytes(original)
            (source / "build.rs").touch()
            with self.assertRaisesRegex(ValueError, "file list changed"):
                api["source_digest"](archive, source)

    def test_verifies_native_receipt_and_binary(self):
        tag = "native-0342a42-123456789abc"
        folder = self.root / tag
        folder.mkdir()
        native = {"example": {"version": "1.0.0", "sha256": "source-digest"}}
        dll = folder / "example.dll"
        dll.write_bytes(b"binary")
        raw = {
            "base": api["VERSION"], "horizon": api["SDK_COMMIT"], "horizon_mixins": api["MIXINS_COMMIT"],
            "target": "client", "external_source": True, "left_out": [],
            "mods": [{"id": "example", **native["example"]}],
            "libraries": [{"file": "example.dll", "sha256": hashlib.sha256(b"binary").hexdigest(),
                           "kind": "mod", "mod": "example"}],
        }
        receipt = folder / "native-mods.json"
        receipt.write_text(json.dumps(raw), "utf-8")
        self.assertEqual(api["verify_build"](self.root, tag, native), receipt)
        dll.write_bytes(b"tampered")
        with self.assertRaisesRegex(ValueError, "library checksum mismatch"):
            api["verify_build"](self.root, tag, native)


if __name__ == "__main__":
    unittest.main()
