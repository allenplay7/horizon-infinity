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

    def setup_fps(self, position="top_left"):
        path = self.cache / "fps_overlay.hmod"
        self.archive(path, "fps_overlay")
        self.pins["fps_overlay"] = {"file": path.name, "version": "1", "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
        self.flags.write_bytes(self.initial + b"\nmod.chunkmap:true\n")
        config = self.profile / "config" / "chunkmap-common.toml"
        config.parent.mkdir()
        config.write_text(f'minimap_position = "{position}"\n', "utf8")
        return self.mods / ".horizon-mod-data" / "fps_overlay" / "corner"

    def test_fps_seeds_bottom_right_for_outlands_and_removes_only_its_seed(self):
        corner = self.setup_fps()
        self.stage(["fps_overlay"], check=True)
        self.assertFalse(corner.parent.exists())
        self.stage(["fps_overlay"])
        self.assertEqual(corner.read_bytes(), b"3")
        self.assertTrue(json.loads(self.receipt.read_bytes())["fps_corner_seeded"])
        lows = corner.with_name("lows")
        lows.write_bytes(b"true")
        self.stage(remove=True)
        self.assertFalse(corner.exists())
        self.assertEqual(lows.read_bytes(), b"true")

    def test_bottom_right_map_seeds_left_and_only_removes_its_own_choice(self):
        corner = self.setup_fps("bottom_right")
        self.stage(["fps_overlay"])
        self.assertEqual(corner.read_bytes(), b"2")
        self.assertEqual(json.loads(self.receipt.read_bytes())["fps_corner"], 2)
        self.stage(remove=True)
        self.assertFalse(corner.exists())
        self.stage(["fps_overlay"])
        corner.write_bytes(b"3")
        self.stage(remove=True)
        self.assertEqual(corner.read_bytes(), b"3")

    def test_legacy_receipt_removes_original_corner_even_after_map_changes(self):
        corner = self.setup_fps()
        self.stage(["fps_overlay"])
        managed = json.loads(self.receipt.read_bytes())
        managed.pop("fps_corner")
        self.receipt.write_text(json.dumps(managed))
        (self.profile / "config/chunkmap-common.toml").write_text('minimap_position = "bottom_right"')
        self.stage(remove=True)
        self.assertFalse(corner.exists())

    def test_parent_references_do_not_look_like_redirected_fps_settings(self):
        corner = self.setup_fps("bottom_right")
        self.profile = self.profile / "config" / ".."
        self.stage(["fps_overlay"])
        self.assertEqual(corner.read_bytes(), b"2")
        self.stage(remove=True)
        self.assertFalse(corner.exists())

    def test_invalid_corner_receipt_does_not_remove_player_files(self):
        corner = self.setup_fps("bottom_right")
        self.stage(["fps_overlay"])
        managed = json.loads(self.receipt.read_bytes())
        for unexpected in [True, 0, 1, None, "2"]:
            managed["fps_corner"] = unexpected
            self.receipt.write_text(json.dumps(managed))
            with self.assertRaises(ValueError):
                self.stage(remove=True)
            self.assertEqual(corner.read_bytes(), b"2")

    def test_fps_removal_preserves_changed_settings(self):
        corner = self.setup_fps()
        self.stage(["fps_overlay"])
        corner.write_bytes(b"2")
        self.stage(remove=True)
        self.assertEqual(corner.read_bytes(), b"2")

    def test_fps_install_preserves_modern_and_legacy_player_choices(self):
        corner = self.setup_fps()
        corner.parent.mkdir(parents=True)
        corner.write_bytes(b"2")
        self.stage(["fps_overlay"])
        self.assertEqual(corner.read_bytes(), b"2")
        self.stage(remove=True)
        self.assertEqual(corner.read_bytes(), b"2")

        corner.unlink()
        legacy = self.profile / "horizon-extras.txt"
        legacy.write_bytes(b"fpsCorner:bottom_left\nfpsLows:true\n")
        self.stage(["fps_overlay"])
        self.assertFalse(corner.exists())
        self.stage(remove=True)
        self.assertEqual(legacy.read_bytes(), b"fpsCorner:bottom_left\nfpsLows:true\n")

    def test_fps_skips_unreviewed_minimap_layout(self):
        corner = self.setup_fps("top_right")
        self.stage(["fps_overlay"])
        self.assertFalse(corner.exists())

    def test_fps_removal_rolls_back_seed_when_receipt_cannot_be_removed(self):
        corner = self.setup_fps()
        self.stage(["fps_overlay"])
        original_unlink = Path.unlink

        def fail_receipt(path, *args, **kwargs):
            if path == self.receipt:
                raise OSError("locked receipt")
            return original_unlink(path, *args, **kwargs)

        with patch.object(Path, "unlink", fail_receipt):
            with self.assertRaisesRegex(OSError, "locked receipt"):
                self.stage(remove=True)
        self.assertEqual(corner.read_bytes(), b"3")
        self.assertTrue(self.receipt.exists())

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
