"""Test the locked ore replacements and rollback without touching a real profile."""
import hashlib
from pathlib import Path
import runpy
import tempfile
import tomllib
import unittest
from unittest.mock import patch
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
TOOL = runpy.run_path(str(ROOT / "tools/align-ores.py"))
GLOBALS = TOOL["align"].__globals__


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class AlignOresTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name) / "stage"
        self.capstone = ROOT / TOOL["COMBINED"]["CAPSTONE_PATH"]
        self.old = []
        for side in ("client", "server"):
            mods = self.root / side / "horizon-mods"
            mods.mkdir(parents=True)
            for filename, data in ((TOOL["MATERIALS"]["ARCHIVE"], b"fixture materials"),
                                   (self.capstone.name, self.capstone.read_bytes())):
                path = mods / filename
                path.write_bytes(data)
                self.old.append((side, path, digest(path)))
        world = self.root / "server/InfinityHarvest/datapacks"
        world.mkdir(parents=True)
        self.overlay = world / "zzz_infinity_endgame.zip"
        self.overlay.write_bytes(b"fixture overlay")
        patcher = patch.dict(GLOBALS, {
            "verify_inputs": lambda _: self.old,
            "read": lambda _: {"world_overlay_sha256": digest(self.overlay)},
        })
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_dry_run_and_apply_generate_both_exact_artifacts(self):
        planned = TOOL["align"](self.root)
        for _, path, old_hash in self.old:
            self.assertEqual(digest(path), old_hash)
        self.assertEqual(planned, TOOL["align"](self.root, apply=True))
        for side in ("client", "server"):
            mods = self.root / side / "horizon-mods"
            materials = mods / TOOL["MATERIALS"]["ATM_ARCHIVE"]
            capstone = mods / self.capstone.name
            self.assertEqual(digest(materials), TOOL["MATERIALS_SHA"])
            self.assertEqual(digest(capstone), TOOL["CAPSTONE_SHA"])
            self.assertFalse((mods / TOOL["MATERIALS"]["ARCHIVE"]).exists())
            with ZipFile(capstone) as changed, ZipFile(self.capstone) as original:
                manifest = tomllib.loads(changed.read("horizon-mod.toml").decode())
                self.assertEqual(manifest["version"], "0.1.0")
                self.assertEqual(manifest["dependencies"]["infinity_materials"], "=0.1.1-atm8.8")
                self.assertEqual(changed.namelist(), original.namelist())
                for member in original.namelist():
                    if member != "horizon-mod.toml":
                        self.assertEqual(changed.read(member), original.read(member))
        self.assertFalse((self.root / ".align-ores.lock").exists())

    def test_failure_on_final_link_restores_both_sides(self):
        link = Path.hardlink_to
        final_destination = self.root / "server/horizon-mods" / self.capstone.name

        def fail_final(destination, source):
            if destination == final_destination and not source.name.endswith(".original"):
                raise OSError("mocked final link failure")
            return link(destination, source)

        with patch.object(Path, "hardlink_to", fail_final):
            with self.assertRaisesRegex(OSError, "mocked final link failure"):
                TOOL["align"](self.root, apply=True)
        for _, path, old_hash in self.old:
            self.assertEqual(digest(path), old_hash)
        for side in ("client", "server"):
            self.assertFalse((self.root / side / "horizon-mods" / TOOL["MATERIALS"]["ATM_ARCHIVE"]).exists())
        self.assertFalse((self.root / ".align-ores.lock").exists())
        self.assertFalse(list(self.root.parent.glob(".align-ores-*")))

    def test_rejects_started_world_and_existing_atm_archive(self):
        level = self.overlay.parent.parent / "level.dat"
        level.touch()
        with self.assertRaisesRegex(ValueError, "before first world start"):
            TOOL["align"](self.root, apply=True)
        level.unlink()
        existing = self.root / "server/horizon-mods" / TOOL["MATERIALS"]["ATM_ARCHIVE"]
        existing.write_bytes(b"do not overwrite")
        with self.assertRaisesRegex(ValueError, "changed during preflight"):
            TOOL["align"](self.root, apply=True)
        self.assertEqual(existing.read_bytes(), b"do not overwrite")
        for _, path, old_hash in self.old:
            self.assertEqual(digest(path), old_hash)


if __name__ == "__main__":
    unittest.main()
