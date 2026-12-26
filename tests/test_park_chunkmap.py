import os
from pathlib import Path
import runpy
import struct
import tempfile
import unittest
from unittest.mock import patch


TOOL = runpy.run_path(str(Path(__file__).resolve().parents[1] / "tools/park-chunkmap.py"))
WORLD = "sp_InfinityCamps"


def segment(key=WORLD, region="minecraft_overworld/t.3.-1.bin"):
    path = f"worlds/{key}/{region}".encode()
    data = b"CMR3test region"
    return b"CMJ1" + struct.pack("<II", len(path), len(data)) + path + data


class ChunkMapJournalTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.profile = Path(temporary.name).resolve()
        self.base = self.profile / "horizon-mod-data/chunkmap"
        self.world = self.base / "worlds" / WORLD
        self.world.mkdir(parents=True)
        self.active = self.world / "pending.0.bin"
        self.active.write_bytes(segment())
        self.park = self.profile / TOOL["PARK"] / WORLD

    def operate(self, action="check", stopped=False, key=WORLD):
        return TOOL["operate"](self.profile, key, action=action, stopped=stopped)

    def test_check_and_reversible_rename_preserve_other_state(self):
        other_world = self.base / "worlds/mp_example_25565"
        other_world.mkdir()
        surface = self.world / "minecraft_overworld"
        surface.mkdir()
        keep = [self.world / "waypoints.txt", self.world / "structures.txt", surface / "p.0.0.bin",
                surface / "t.0.0.bin", self.world / "pending.01.bin", self.world / "pending.4294967296.bin",
                self.base / "claims.txt", other_world / "pending.0.bin"]
        for path in keep:
            path.write_bytes(b"leave me")
        original = self.active.stat()
        self.assertEqual(self.operate(), ((1, len(segment()), 1), (0, 0, 0)))
        self.assertFalse(self.park.exists())
        with self.assertRaisesRegex(ValueError, "stopped"):
            self.operate("park")
        self.assertTrue(self.active.exists())

        self.assertEqual(self.operate("park", stopped=True), ((0, 0, 0), (1, len(segment()), 1)))
        parked = self.park / self.active.name
        self.assertFalse(self.active.exists())
        self.assertEqual(parked.stat().st_ino, original.st_ino)
        self.assertEqual(parked.stat().st_mtime_ns, original.st_mtime_ns)
        self.assertEqual(self.operate("restore", stopped=True), ((1, len(segment()), 1), (0, 0, 0)))
        self.assertEqual(self.active.read_bytes(), segment())
        self.assertTrue(all(path.read_bytes() == b"leave me" for path in keep))

    def test_actual_cave_layers_accept_positive_and_negative_heights(self):
        data = segment(region="minecraft_overworld/caves/c95_32/t.10.-6.bin")
        data += segment(region="minecraft_overworld/caves/c-1_32/t.10.-6.bin")[4:]
        self.active.write_bytes(data)
        self.assertEqual(self.operate(), ((1, len(data), 2), (0, 0, 0)))
        self.operate("park", stopped=True)
        self.operate("restore", stopped=True)
        self.assertEqual(self.active.read_bytes(), data)

    def test_restore_refuses_new_journal_even_without_basename_collision(self):
        self.operate("park", stopped=True)
        new_segment = self.world / "pending.1.bin"
        new_segment.write_bytes(segment(region="minecraft_overworld/caves/c71_32/t.2.0.bin"))
        with self.assertRaisesRegex(ValueError, "Both journals exist"):
            self.operate("restore", stopped=True)
        self.assertTrue(new_segment.is_file())
        self.assertTrue((self.park / self.active.name).is_file())

    def test_reject_cross_world_and_truncated_records(self):
        for blob in (segment("sp_Other"), segment(region="../minecraft_overworld/t.3.-1.bin"), segment()[:-1]):
            self.active.write_bytes(blob)
            with self.assertRaises(ValueError):
                self.operate("park", stopped=True)
            self.assertEqual(self.active.read_bytes(), blob)
            self.assertFalse(self.park.exists())
        with self.assertRaisesRegex(ValueError, "exact"):
            self.operate(key="../" + WORLD)

    def test_reject_redirected_segment(self):
        self.active.unlink()
        outside = self.profile / "outside"
        outside.write_bytes(segment())
        try:
            os.symlink(outside, self.active)
        except OSError as error:
            self.skipTest(f"Symlinks unavailable: {error}")
        with self.assertRaisesRegex(ValueError, "redirected"):
            self.operate("park", stopped=True)
        self.assertTrue(self.active.is_symlink())

    def test_rename_failure_restores_earlier_moves(self):
        second = self.world / "pending.1.bin"
        second.write_bytes(segment())
        rename = Path.rename

        def fail_second(path, target):
            if path == second:
                raise OSError("test interrupted rename")
            return rename(path, target)

        with patch.object(Path, "rename", fail_second):
            with self.assertRaisesRegex(OSError, "interrupted rename"):
                self.operate("park", stopped=True)
        self.assertTrue(self.active.exists())
        self.assertTrue(second.exists())
        self.assertFalse((self.park / self.active.name).exists())


if __name__ == "__main__":
    unittest.main()
