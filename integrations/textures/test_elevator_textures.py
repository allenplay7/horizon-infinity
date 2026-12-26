"""Offline pixel-preservation checks for the ElevatorID encoding adapter."""

import io
from pathlib import Path
import runpy
import struct
import unittest
from zipfile import ZipFile
import zlib

HERE = Path(__file__).resolve().parent
TOOL = runpy.run_path(str(HERE / "build-elevator-textures.py"))


class ElevatorTextures(unittest.TestCase):
    def adam7_fixture(self):
        expected = [bytes((column * 11 + row * 19) % 256 for column in range(48)) for row in range(16)]
        scanlines = bytearray()
        for x, y, dx, dy in (
            (0, 0, 8, 8), (4, 0, 8, 8), (0, 4, 4, 8), (2, 0, 4, 4),
            (0, 2, 2, 4), (1, 0, 2, 2), (0, 1, 1, 2),
        ):
            for row in range(y, 16, dy):
                scanlines.append(0)
                for column in range(x, 16, dx):
                    scanlines.extend(expected[row][column * 3:column * 3 + 3])
        header = struct.pack(">IIBBBBB", 16, 16, 8, 2, 0, 0, 1)
        entries = [(b"IHDR", header), (b"gAMA", struct.pack(">I", 45455)),
                   (b"IDAT", zlib.compress(scanlines)), (b"IEND", b"")]
        return TOOL["PNG"] + b"".join(TOOL["chunk"](*entry) for entry in entries), expected

    def test_deinterlace_preserves_raster_and_color_metadata(self):
        payload, expected = self.adam7_fixture()
        decoded = TOOL["chunks"](TOOL["deinterlace"](payload))
        self.assertEqual(decoded[0][1][-1], 0)
        self.assertEqual(decoded[1], (b"gAMA", struct.pack(">I", 45455)))
        self.assertEqual(zlib.decompress(decoded[2][1]), b"".join(b"\0" + row for row in expected))

    def test_decoder_validates_crc_and_filters(self):
        payload, _ = self.adam7_fixture()
        corrupt = bytearray(payload)
        corrupt[22] ^= 1
        with self.assertRaisesRegex(ValueError, "checksum differs"):
            TOOL["deinterlace"](bytes(corrupt))
        previous = bytes((80, 100, 120, 75, 90, 135))
        for kind, filtered, expected in (
            (0, (11, 12, 13, 14, 15, 16), (11, 12, 13, 14, 15, 16)),
            (1, (11, 12, 13, 14, 15, 16), (11, 12, 13, 25, 27, 29)),
            (2, (11, 12, 13, 14, 15, 16), (91, 112, 133, 89, 105, 151)),
            (3, (11, 12, 13, 14, 15, 16), (51, 62, 73, 77, 91, 120)),
            (4, (11, 12, 13, 14, 15, 16), (91, 112, 133, 105, 115, 151)),
        ):
            with self.subTest(filter=kind):
                self.assertEqual(bytes(TOOL["unfilter"](kind, bytes(filtered), previous)), bytes(expected))

    def test_locked_build_has_only_seven_non_interlaced_textures(self):
        root = TOOL["ROOT"]
        source = root / ".cache/elevatorid.hmod"
        if not source.is_file():
            self.skipTest("Workshop ElevatorID archive is not cached")
        encoded = TOOL["prepare"](source)
        with ZipFile(io.BytesIO(encoded)) as pack, ZipFile(source) as original:
            textures = [name for name in pack.namelist() if name.endswith(".png")]
            self.assertEqual(len(textures), 7)
            self.assertEqual(set(pack.namelist()) - set(textures), {"LICENSE", "LICENSE-NOTICE.md", "pack.mcmeta"})
            for name in textures:
                with self.subTest(texture=name):
                    self.assertEqual(original.read(name)[28], 1)
                    self.assertEqual(pack.read(name)[28], 0)


if __name__ == "__main__":
    unittest.main()
