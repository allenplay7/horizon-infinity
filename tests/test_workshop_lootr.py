"""Offline checks for the Workshop Lootr source repair."""

from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile


TOOL = runpy.run_path(str(Path(__file__).resolve().parents[1] / "tools/workshop-lootr.py"))
INSTALL = TOOL["install"]
SOURCE_HASH = TOOL["SOURCE_HASH"]
FILES = TOOL["FILES"]
COMMIT = "a" * 40


class WorkshopLootrTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.source = self.root / "native-source/lootr"
        self.cache = self.root / "cache"
        self.archive = self.cache / f"lootr-horizon-{COMMIT}.zip"
        expected = self.root / "expected"
        self.input = {name: name.encode() + b"\r\n" for name in FILES}
        self.report = b"launcher-generated report"
        for root, files in (
            (self.source, {name: b"stock" for name in FILES} | {"uses.json": self.report}),
            (expected, self.input),
        ):
            for name, data in (files | {"horizon-mod.toml": b"stock manifest"}).items():
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
        self.pin = {"commit": COMMIT, "original": SOURCE_HASH(self.source), "source": SOURCE_HASH(expected)}

    def write_archive(self, path, contents):
        with ZipFile(path, "w") as bundle:
            for name, data in contents.items():
                bundle.writestr(f"lootr-horizon-{COMMIT}/{name}", data)
            bundle.writestr(f"lootr-horizon-{COMMIT}/horizon-mod.toml", b"ignore upstream manifest")
            bundle.writestr(f"lootr-horizon-{COMMIT}/../../unexpected", b"ignore unrelated archive member")

    def test_uses_cached_exact_members_and_preserves_hardlinks(self):
        self.cache.mkdir()
        self.write_archive(self.archive, self.input)
        original_source = self.root / "shared.rs"
        original_source.hardlink_to(self.source / "src/lib.rs")
        original_manifest = self.root / "shared.toml"
        original_manifest.hardlink_to(self.source / "horizon-mod.toml")
        with patch.object(TOOL["subprocess"], "run") as curl:
            self.assertEqual(INSTALL(self.source, self.cache, self.pin), self.pin["source"])
        curl.assert_not_called()
        for name, data in self.input.items():
            self.assertEqual((self.source / name).read_bytes(), data)
        self.assertFalse((self.source / "uses.json").exists())
        self.assertEqual(original_source.read_bytes(), b"stock")
        self.assertTrue(original_manifest.samefile(self.source / "horizon-mod.toml"))
        self.assertFalse((self.root / "unexpected").exists())

    def test_downloads_into_temporary_file_then_caches_verified_archive(self):
        def download(args, *, check):
            self.assertTrue(check)
            self.assertIn("--max-filesize", args)
            self.assertIn(f"https://codeload.github.com/allenplay7/lootr-horizon/zip/{COMMIT}", args)
            self.assertNotEqual(Path(args[-1]), self.archive)
            self.write_archive(Path(args[-1]), self.input)

        with patch.object(TOOL["subprocess"], "run", side_effect=download) as curl:
            INSTALL(self.source, self.cache, self.pin)
        curl.assert_called_once()
        self.assertTrue(self.archive.is_file())
        self.assertEqual(SOURCE_HASH(self.source), self.pin["source"])

    def test_rejects_missing_member_and_wrong_digest_without_touching_stock_source(self):
        self.cache.mkdir()
        for changes, error in (
            ({name: data for name, data in self.input.items() if name != "src/lib.rs"}, "missing"),
            (self.input | {"src/lib.rs": b"different"}, "reviewed digest"),
        ):
            with self.subTest(error=error):
                self.write_archive(self.archive, changes)
                with patch.object(TOOL["subprocess"], "run") as curl:
                    with self.assertRaisesRegex(ValueError, error):
                        INSTALL(self.source, self.cache, self.pin)
                curl.assert_not_called()
                self.assertEqual(SOURCE_HASH(self.source), self.pin["original"])
                self.assertEqual((self.source / "uses.json").read_bytes(), self.report)

    def test_rejects_invalid_pin_and_unexpected_stock_source_before_downloading(self):
        with patch.object(TOOL["subprocess"], "run") as curl:
            with self.assertRaisesRegex(ValueError, "Invalid Lootr source pin"):
                INSTALL(self.source, self.cache, self.pin | {"commit": "../other"})
            with self.assertRaisesRegex(ValueError, "locked stock package"):
                INSTALL(self.source, self.cache, self.pin | {"original": "b" * 64})
        curl.assert_not_called()
        self.assertFalse(self.cache.exists())

    def test_restores_stock_source_if_publishing_directory_fails(self):
        self.cache.mkdir()
        self.write_archive(self.archive, self.input)
        rename = Path.rename

        def fail_patched_directory(path, target):
            if path.name == "lootr" and target == self.source:
                raise OSError("publish failed")
            return rename(path, target)

        with (
            patch.object(TOOL["subprocess"], "run") as curl,
            patch.object(Path, "rename", fail_patched_directory),
            self.assertRaisesRegex(OSError, "publish failed"),
        ):
            INSTALL(self.source, self.cache, self.pin)
        curl.assert_not_called()
        self.assertEqual(SOURCE_HASH(self.source), self.pin["original"])
        self.assertEqual((self.source / "uses.json").read_bytes(), self.report)
