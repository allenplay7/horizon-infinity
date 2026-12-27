import codecs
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
TOOL = runpy.run_path(str(ROOT / "tools/viewer-files.py"))
check = TOOL["check"]
switch = TOOL["switch"]


def package(kind="wasm", mod_id="jei_horizon", version="0.5.0"):
    output = io.BytesIO()
    with ZipFile(output, "w") as archive:
        archive.writestr("horizon-mod.toml", f'id="{mod_id}"\nversion="{version}"\n[{kind}]\n')
    return output.getvalue()


class ViewerFilesTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.home = Path(directory.name).resolve() / "profile"
        self.mods = self.home / "horizon-mods"
        self.mods.mkdir(parents=True)
        self.flags = self.home / "horizon-mods.txt"
        self.before = codecs.BOM_UTF8 + b"mod.other:true\r\n  mod.jei_horizon : true \r\nkey.other.toggle:key.keyboard.m"
        self.flags.write_bytes(self.before)
        self.stock = self.mods / "jei_horizon-0.5.0.hmod"
        self.before_archive = package()
        self.stock.write_bytes(self.before_archive)
        self.keep = self.home / TOOL["KEEP"]
        # Preserve the real pin's package name plus version and mock the reviewed bytes.
        patcher = patch.dict(switch.__globals__, ROOT=self.home)
        patcher.start()
        self.addCleanup(patcher.stop)
        lock = self.home / "pack/pack.lock.json"
        lock.parent.mkdir()
        pin = json.loads((ROOT / "pack/pack.lock.json").read_text(encoding="utf-8"))
        pin["jei_horizon"].update(
            sha256=hashlib.sha256(self.before_archive).hexdigest(), size=len(self.before_archive),
        )
        lock.write_text(json.dumps(pin), encoding="utf-8")
        self.paged = {}
        pins = []
        for version in ("0.5.0+infinity.5", "0.5.0+infinity.3"):
            path = self.mods / f"jei_horizon-{version}.hmod"
            data = package(version=version)
            self.paged[version] = path, data
            pins.append({"file": path.name, "version": version,
                         "sha256": hashlib.sha256(data).hexdigest(), "size": len(data)})
        lock.with_name("jei-batches.json").write_text(
            json.dumps({**pins[0], "legacy": pins[1:]}), encoding="utf-8",
        )

    def test_paged_roundtrip_and_duplicate_rejection(self):
        for path, data in self.paged.values():
            path.write_bytes(data)
            with self.assertRaisesRegex(ValueError, "Two active JEI archives"):
                check(self.home, False)
            path.unlink()
        self.stock.unlink()
        for version, (path, data) in self.paged.items():
            with self.subTest(version=version):
                path.write_bytes(data)
                self.assertEqual(check(self.home, False), version)
                switch(self.home, True)
                self.assertEqual(check(self.home, True), version)
                self.assertEqual(self.keep.read_bytes(), data)
                self.assertFalse(path.exists())
                switch(self.home, False)
                self.assertEqual(path.read_bytes(), data)
                self.assertFalse(self.stock.exists())
                self.assertEqual(self.flags.read_bytes(), self.before)
                path.unlink()
        for path, data in self.paged.values():
            path.write_bytes(data)
        with self.assertRaisesRegex(ValueError, "Two active JEI archives"):
            check(self.home, False)

    def assert_stock(self):
        self.assertEqual(self.flags.read_bytes(), self.before)
        self.assertEqual(self.stock.read_bytes(), self.before_archive)
        self.assertFalse(self.keep.exists())
        self.assertEqual(list(self.home.glob(".infinity-viewer-*")), [])

    def test_roundtrip_preserves_unrelated_bytes_and_hardlinks(self):
        unrelated = self.mods / "other.hmod"
        original = package(mod_id="other")
        unrelated.write_bytes(original)
        link = self.home / "stock-cache"
        link.hardlink_to(self.stock)
        check(self.home, False)
        switch(self.home, True)
        check(self.home, True)
        self.assertEqual(self.flags.read_bytes(), self.before.replace(b": true ", b": false "))
        self.assertTrue(self.keep.samefile(link))
        self.assertFalse(self.stock.exists())
        switch(self.home, False)
        self.assert_stock()
        self.assertTrue(self.stock.samefile(link))
        self.assertEqual(unrelated.read_bytes(), original)

    def test_duplicate_and_native_archive_by_identity(self):
        extra = self.mods / "renamed.HMOD"
        for kind in ("wasm", "native"):
            extra.write_bytes(package(kind))
            with self.assertRaisesRegex(ValueError, "second viewer"):
                switch(self.home, True)
            self.assert_stock()

    def test_wrong_flag_and_corrupt_archive_stop_before_mutation(self):
        for bad in (self.before + b"\nmod.jei_horizon:true", self.before.replace(b": true ", b": false ")):
            self.flags.write_bytes(bad)
            with self.assertRaisesRegex(ValueError, "exactly one"):
                switch(self.home, True)
            self.assertEqual(self.flags.read_bytes(), bad)
            self.assertEqual(self.stock.read_bytes(), self.before_archive)
        self.flags.write_bytes(self.before)
        self.stock.write_bytes(b"invalid")
        with self.assertRaisesRegex(ValueError, "locked stock archive"):
            switch(self.home, True)
        self.assertEqual(self.stock.read_bytes(), b"invalid")
        self.assertEqual(self.flags.read_bytes(), self.before)

    def test_symlink_destination_is_never_overwritten(self):
        try:
            self.keep.symlink_to(self.home / "missing")
        except OSError as error:
            self.skipTest(f"Symlinks unavailable: {error}")
        with self.assertRaisesRegex(ValueError, "redirected path"):
            switch(self.home, True)
        self.assertTrue(self.keep.is_symlink())
        self.assertEqual(self.flags.read_bytes(), self.before)

    def test_replace_failure_rolls_back_archive_in_both_directions(self):
        with patch("os.replace", side_effect=PermissionError("mock flags failure")):
            with self.assertRaises(PermissionError):
                switch(self.home, True)
        self.assert_stock()
        switch(self.home, True)
        with patch("os.replace", side_effect=PermissionError("mock flags failure")):
            with self.assertRaises(PermissionError):
                switch(self.home, False)
        check(self.home, True)
        self.assertEqual(list(self.home.glob(".infinity-viewer-*")), [])

    def test_archive_move_failure_leaves_flags_as_before(self):
        with patch.object(Path, "rename", side_effect=PermissionError("mock move failure")):
            with self.assertRaises(PermissionError):
                switch(self.home, True)
        self.assert_stock()


if __name__ == "__main__":
    unittest.main()
