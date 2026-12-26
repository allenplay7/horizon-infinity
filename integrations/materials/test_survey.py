"""Check that comparisons use coordinates, including negative region indices."""
from pathlib import Path
import runpy
import tempfile
import unittest
import zlib

SURVEY = runpy.run_path(str(Path(__file__).with_name("survey.py")))


def region(folder, x, z, slots):
    folder.mkdir(exist_ok=True)
    data = bytearray(8192)
    for index, name in slots.items():
        offset = len(data) // 4096
        data[4 * index:4 * index + 4] = offset.to_bytes(3, "big") + b"\x01"
        raw = b"\x09\x00\x07palette\x08\x00\x00\x00\x01" + len(name).to_bytes(2, "big") + name
        body = b"\x02" + zlib.compress(raw)
        data += (len(body).to_bytes(4, "big") + body).ljust(4096, b"\x00")
    (folder / f"r.{x}.{z}.mca").write_bytes(data)


class OreSurveyTests(unittest.TestCase):
    def test_intersection_excludes_extra_chunks(self):
        with tempfile.TemporaryDirectory() as tmp:
            baseline, trial = Path(tmp) / "old", Path(tmp) / "new"
            region(baseline, -1, -2, {1023: b"minecraft:stone", 3: b"mekanism:tin_ore"})
            region(trial, -1, -2, {1023: b"mekanism:osmium_ore", 4: b"mekanism:lead_ore"})
            self.assertIn((-1, -33), SURVEY["by_chunk"](baseline))
            self.assertEqual(SURVEY["survey"](baseline)["saved_chunks"], 2)
            result = SURVEY["survey"](trial, baseline)
            self.assertEqual(result["baseline"], {"saved_chunks": 1, "chunks_with_name": {}})
            self.assertEqual(result["candidate"], {
                "saved_chunks": 1, "chunks_with_name": {"mekanism:osmium_ore": 1}})

    def test_no_matching_regions(self):
        with tempfile.TemporaryDirectory() as tmp:
            baseline, trial = Path(tmp) / "old", Path(tmp) / "new"
            region(baseline, 0, -1, {0: b"minecraft:stone"})
            region(trial, 0, 1, {0: b"minecraft:stone"})
            with self.assertRaisesRegex(ValueError, "no matching chunk positions"):
                SURVEY["survey"](trial, baseline)
