"""Offline and cached-pin tests for the client-only bundle."""
import hashlib
import json
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
TOOL = runpy.run_path(str(ROOT / "tools/stage-client-extras.py"))
GLOBALS = TOOL["plan"].__globals__


class ClientExtrasTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name)
        self.profile, self.cache = root / "client", root / "cache"
        self.mods = self.profile / "horizon-mods"
        self.mods.mkdir(parents=True)
        self.cache.mkdir()
        self.flags = self.profile / "horizon-mods.txt"
        self.initial = b"# user text\r\nmod.base:true"
        self.flags.write_bytes(self.initial)
        self.receipt = self.profile / TOOL["RECEIPT"]
        self.archive(self.mods / "base.hmod", "base")
        self.pins = {}
        for key in ("extra_one", "extra_two"):
            path = self.cache / (key + ".hmod")
            self.archive(path, key)
            self.pins[key] = {"file": path.name, "version": "1", "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
        mocked = patch.dict(GLOBALS, {
            "read_lock": lambda: self.pins,
            "verify_additions": lambda cache, selected: [TOOL["EXPAND"]["inspect"](cache / p["file"])
                                                         for p in selected.values()],
        })
        mocked.start()
        self.addCleanup(mocked.stop)

    def archive(self, path, key):
        with ZipFile(path, "w") as archive:
            archive.writestr("horizon-mod.toml", f'id="{key}"\nside="client"\nversion="1"\n')

    def stage(self, names=(), **options):
        return TOOL["stage"](self.profile, names, cache=self.cache, **options)

    def test_select_check_and_remove_only_what_was_installed(self):
        self.assertEqual(self.stage(["extra_one"], check=True), ["extra_one"])
        self.assertFalse(self.receipt.exists())
        self.assertFalse((self.mods / "extra_one.hmod").exists())
        self.stage(["extra_one"])
        installed = self.mods / "extra_one.hmod"
        self.assertTrue(installed.samefile(self.cache / "extra_one.hmod"))
        self.assertFalse((self.mods / "extra_two.hmod").exists())
        self.assertEqual(self.flags.read_bytes(), self.initial + b"\nmod.extra_one:true\n")
        self.flags.write_bytes(self.initial + b"\nmod.extra_one : false\n")
        self.assertEqual(self.stage(remove=True), ["extra_one"])
        self.assertFalse(installed.exists())
        self.assertFalse(self.receipt.exists())
        self.assertEqual(self.flags.read_bytes(), self.initial)

    def test_foreign_matching_archive_is_never_adopted_or_removed(self):
        existing = self.mods / "extra_one.hmod"
        existing.hardlink_to(self.cache / "extra_one.hmod")
        with self.assertRaisesRegex(ValueError, "already present"):
            self.stage(["extra_one"])
        with self.assertRaisesRegex(ValueError, "Not installed by this tool"):
            self.stage(["extra_one"], remove=True)
        self.assertTrue(existing.exists())
        self.assertEqual(self.flags.read_bytes(), self.initial)

    def test_changed_archive_blocks_entire_removal(self):
        self.stage()
        path = self.mods / "extra_two.hmod"
        path.unlink()
        path.write_bytes(b"changed")
        flags, receipt = self.flags.read_bytes(), self.receipt.read_bytes()
        with self.assertRaisesRegex(ValueError, "changed"):
            self.stage(remove=True)
        self.assertEqual(self.flags.read_bytes(), flags)
        self.assertEqual(self.receipt.read_bytes(), receipt)
        self.assertTrue((self.mods / "extra_one.hmod").exists())
        self.assertEqual(path.read_bytes(), b"changed")

    def test_removal_rolls_back_if_receipt_cannot_be_removed(self):
        self.stage()
        flags = self.flags.read_bytes()
        original_unlink = Path.unlink

        def fail_receipt(path, *args, **kwargs):
            if path == self.receipt:
                raise OSError("locked receipt")
            return original_unlink(path, *args, **kwargs)

        with patch.object(Path, "unlink", fail_receipt):
            with self.assertRaisesRegex(OSError, "locked receipt"):
                self.stage(remove=True)
        self.assertEqual(self.flags.read_bytes(), flags)
        self.assertTrue(self.receipt.exists())
        for key in self.pins:
            self.assertTrue((self.mods / (key + ".hmod")).samefile(self.cache / (key + ".hmod")))

    def test_second_install_link_failure_rolls_back_first(self):
        original_link = Path.hardlink_to

        def fail_second(path, source):
            if path == self.mods / "extra_two.hmod":
                raise OSError("locked second archive")
            return original_link(path, source)

        with patch.object(Path, "hardlink_to", fail_second):
            with self.assertRaisesRegex(OSError, "locked second archive"):
                self.stage()
        self.assertEqual(list(self.mods.glob("extra_*.hmod")), [])
        self.assertFalse(self.receipt.exists())
        self.assertEqual(self.flags.read_bytes(), self.initial)


class PublishedPinsTests(unittest.TestCase):
    def test_real_cached_client_pins(self):
        pins = TOOL["read_lock"]()
        self.assertEqual(set(pins), {"smooth_swapping", "particlerain", "fps_overlay"})
        cache = ROOT / ".cache"
        if not all((cache / pin["file"]).is_file() for pin in pins.values()):
            self.skipTest("Optional client extras have not been cached")
        with patch.dict(GLOBALS, {"verify_additions": TOOL["verify_additions"]}):
            packages = TOOL["verify_additions"](cache, pins)
        self.assertEqual({p.id for p in packages}, set(pins))
        self.assertTrue(all(p.manifest["side"] == "client" for p in packages))


if __name__ == "__main__":
    unittest.main()
