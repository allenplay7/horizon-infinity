"""Exercise Chunk Map recovery with synthetic CMJ1 containers and CMR3 tiles."""
import os
from pathlib import Path
import runpy
import struct
import tempfile
import unittest
from unittest.mock import patch


TOOL = runpy.run_path(str(Path(__file__).resolve().parents[1] / "tools/compact-chunkmap.py"))
WORLD = "sp_Test"
LAYER = "minecraft_overworld"
CAVES = LAYER + "/caves/c-1_32"


def packed(tiles, color):
    raw_size = len(tiles) * 256 * 6
    runs, tail = divmod(raw_size, 128)
    body = bytes([129, color]) * runs
    if tail:
        body += bytes([257 - tail, color]) if tail > 1 else bytes([0, color])
    return b"CMR3" + struct.pack("<H", len(tiles)) + bytes(tiles) + body


def records(entries):
    data = bytearray(b"CMJ1")
    for key, region in entries.items():
        path = key.encode("ascii")
        data.extend(struct.pack("<II", len(path), len(region)))
        data.extend(path)
        data.extend(region)
    return bytes(data)


class CompactChunkMapTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.profile = Path(temp.name).resolve()
        self.base = self.profile / "horizon-mod-data/chunkmap"
        self.world = self.base / "worlds" / WORLD
        self.world.mkdir(parents=True)
        self.now = 1_700_000_000_000_000_000

    def write(self, name, blob, *, seconds):
        path = self.world / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(blob)
        timestamp = self.now + seconds * 1_000_000_000
        os.utime(path, ns=(timestamp, timestamp))
        return path

    def journal(self, number, entries, *, seconds=1):
        return self.write(f"pending.{number}.bin", records({
            f"worlds/{WORLD}/{key}": value for key, value in entries.items()
        }), seconds=seconds)

    def run_recovery(self, *, apply=False, stopped=False):
        return TOOL["run"](self.profile, WORLD, apply=apply, stopped=stopped)

    def test_recovery_updates_preserves_and_creates_exact_region_bytes(self):
        unchanged = packed([5], 40)
        old = packed([1], 10)
        old_container = records({"t.0.0.bin": old, "t.1.0.bin": unchanged})
        dst = self.write(f"{LAYER}/p.0.0.bin", old_container, seconds=0)
        updated = packed([1, 2], 20)
        cave = packed([63], 30)
        segment = self.journal(0, {f"{LAYER}/t.0.0.bin": updated, f"{CAVES}/t.10.-6.bin": cave})
        saved_segment = segment.read_bytes()
        waypoint = self.write("waypoints.txt", b"# keep player waypoints\r\n", seconds=-1)
        claims = self.base / "claims.txt"
        claims.write_bytes(b"keep claims")
        structure = self.write("structures.txt", b"keep discovered structure", seconds=0)
        before = {path: (path.read_bytes(), path.stat().st_mtime_ns) for path in (waypoint, claims, structure)}
        self.assertEqual(self.run_recovery(), (1, 2, 2, None))
        self.assertEqual(dst.read_bytes(), old_container)
        self.assertTrue(segment.exists())
        with self.assertRaisesRegex(ValueError, "stopped"):
            self.run_recovery(apply=True)

        segments, regions, containers, backup = self.run_recovery(apply=True, stopped=True)
        self.assertEqual((segments, regions, containers), (1, 2, 2))
        self.assertEqual(TOOL["decode"](dst.read_bytes(), dst.name), {
            "t.0.0.bin": updated, "t.1.0.bin": unchanged,
        })
        new = self.world / CAVES / "p.2.-2.bin"
        self.assertEqual(TOOL["decode"](new.read_bytes(), new.name), {"t.10.-6.bin": cave})
        self.assertEqual((backup / LAYER / dst.name).read_bytes(), old_container)
        self.assertEqual((backup / segment.name).read_bytes(), saved_segment)
        self.assertFalse(segment.exists())
        for path, state in before.items():
            self.assertEqual((path.read_bytes(), path.stat().st_mtime_ns), state)

    def test_strictly_newer_container_wins_but_equal_timestamp_replays(self):
        late = packed([1, 2], 20)
        original = records({"t.0.0.bin": late})
        dst = self.write(f"{LAYER}/p.0.0.bin", original, seconds=2)
        segment = self.journal(0, {f"{LAYER}/t.0.0.bin": packed([1], 10)})
        timestamp = dst.stat().st_mtime_ns
        self.assertEqual(self.run_recovery(), (1, 0, 0, None))
        self.run_recovery(apply=True, stopped=True)
        self.assertEqual(dst.read_bytes(), original)
        self.assertEqual(dst.stat().st_mtime_ns, timestamp)
        self.assertFalse(segment.exists())

        replay = packed([1, 2, 3], 30)
        self.journal(0, {f"{LAYER}/t.0.0.bin": replay}, seconds=2)
        self.run_recovery(apply=True, stopped=True)
        self.assertEqual(TOOL["decode"](dst.read_bytes(), dst.name), {"t.0.0.bin": replay})

    def test_refuses_any_update_that_would_lose_tile_indexes(self):
        older = packed([1, 2], 10)
        newer = packed([2], 20)
        first = self.journal(0, {f"{LAYER}/t.0.0.bin": older})
        second = self.journal(1, {f"{LAYER}/t.0.0.bin": newer}, seconds=2)
        with self.assertRaisesRegex(ValueError, "older journal segment"):
            self.run_recovery(apply=True, stopped=True)
        self.assertTrue(first.exists())
        first.unlink()
        dst = self.write(f"{LAYER}/p.0.0.bin", records({"t.0.0.bin": older}), seconds=0)
        original = dst.read_bytes()
        with self.assertRaisesRegex(ValueError, "extra explored tiles"):
            self.run_recovery(apply=True, stopped=True)
        self.assertEqual(dst.read_bytes(), original)
        self.assertTrue(second.exists())

    def test_rejects_corrupt_packbits_indexes_and_container(self):
        duplicate_index = packed([1, 1], 7)
        truncated = packed([1], 7)[:-1]
        invalid_header = bytearray(packed([1], 7))
        invalid_header[7] = 128
        for invalid in (duplicate_index, truncated, bytes(invalid_header)):
            with self.subTest(invalid=invalid[:10]):
                self.journal(0, {f"{LAYER}/t.0.0.bin": invalid})
                with self.assertRaises(ValueError):
                    self.run_recovery()
        valid = packed([1], 7)
        segment = self.journal(0, {f"{LAYER}/t.0.0.bin": valid})
        for corrupt in (b"CMJ1\x00", records({"t.4.0.bin": valid})):
            dst = self.write(f"{LAYER}/p.0.0.bin", corrupt, seconds=0)
            with self.subTest(corrupt=corrupt[:10]), self.assertRaises(ValueError):
                self.run_recovery(apply=True, stopped=True)
            self.assertEqual(dst.read_bytes(), corrupt)
        self.assertTrue(segment.is_file())

    def test_refuses_traversal_cross_world_and_unreviewed_dimension(self):
        tile = packed([0], 0)
        for name in (f"worlds/{WORLD}/../minecraft_overworld/t.0.0.bin",
                     "worlds/sp_other/minecraft_overworld/t.0.0.bin",
                     f"worlds/{WORLD}/custom_dimension/t.0.0.bin"):
            original = records({name: tile})
            segment = self.write("pending.0.bin", original, seconds=1)
            with self.subTest(path=name), self.assertRaisesRegex(ValueError, "outside|layer"):
                self.run_recovery(apply=True, stopped=True)
            self.assertEqual(segment.read_bytes(), original)
        self.assertEqual(list(self.profile.glob(".infinity-chunkmap-originals-*")), [])

    def test_write_failure_rolls_back_replaced_and_new_containers(self):
        old = packed([1], 1)
        original = records({"t.0.0.bin": old})
        dst = self.write(f"{LAYER}/p.0.0.bin", original, seconds=0)
        timestamp = dst.stat().st_mtime_ns
        segment = self.journal(0, {f"{LAYER}/t.0.0.bin": packed([1], 2), f"{LAYER}/t.4.0.bin": old})
        new = self.world / LAYER / "p.1.0.bin"
        real_sync = os.fsync
        calls = 0

        def fail_second(fd):
            nonlocal calls
            calls += 1
            if calls == 2:
                raise OSError("fsync failed")
            return real_sync(fd)

        with patch.object(os, "fsync", fail_second):
            with self.assertRaisesRegex(OSError, "fsync failed"):
                self.run_recovery(apply=True, stopped=True)
        self.assertEqual(calls, 2)
        self.assertEqual(dst.read_bytes(), original)
        self.assertEqual(dst.stat().st_mtime_ns, timestamp)
        self.assertFalse(new.exists())
        self.assertTrue(segment.exists())
        self.assertFalse((self.profile / ".infinity-chunkmap-park.lock").exists())


if __name__ == "__main__":
    unittest.main()
