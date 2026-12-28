"""Offline field-fixture checks without installed world archives."""
from pathlib import Path
import runpy
import unittest

TOOL = runpy.run_path(str(Path(__file__).resolve().parents[1] / "tools/max_tall_flowers.py"))
AIR = ("minecraft:air", None)
LILY = TOOL["FLOWERS"][-1]


def field():
    result = {}
    for x in range(145, 176):
        for z in range(129, 160):
            for y, block in ((158, "minecraft:grass_block"), (159, "minecraft:air"), (160, "minecraft:air"),
                             (163, "minecraft:grass_block"), (164, "minecraft:air"), (165, "minecraft:glass")):
                result[x, y, z] = (block, None)
    coordinates = ((145, 129), (145, 145), (161, 129), (161, 145), (146, 130), (146, 131))
    for (x, z), name in zip(coordinates, TOOL["FLOWERS"][:-1], strict=True):
        result[x, 159, z] = (name, None if x == 145 else "lower")
        result[x, 160, z] = (name, "upper")
    result[149, 159, 129] = (LILY, None)
    result[149, 164, 129] = (LILY, None)
    return result


class FlowerBedTests(unittest.TestCase):
    def test_all_flowers_in_four_chunks_with_optional_stations(self):
        blocks = field()
        report = TOOL["check_beds"](blocks)
        self.assertEqual(report["paired"], 6)
        self.assertEqual(set(report["open"]), set(TOOL["FLOWERS"]))
        self.assertEqual(set(report["paired_per_chunk"]), {str(chunk) for chunk in TOOL["FIELD_CHUNKS"]})
        self.assertEqual(report["under_glass"], {LILY: 1})
        for position, station in TOOL["FIELD_STATIONS"].items():
            blocks[position] = (station, None)
            x, y, z = position
            blocks[x, y - 1, z] = ("minecraft:dirt", None)
        report = TOOL["check_beds"](blocks)
        self.assertEqual(report["stations"], {str(p): s for p, s in TOOL["FIELD_STATIONS"].items()})
        self.assertEqual(report["paired"], 6)

    def test_rejects_orphan_ceiling_violation_unexpected_station_or_missing_type(self):
        double = TOOL["FLOWERS"][0]
        for position, state, expected in (
            ((145, 160, 129), AIR, "Unpaired"),
            ((145, 159, 129), (double, "upper"), "Unpaired"),
            ((145, 165, 129), AIR, "ceiling"),
            ((149, 158, 141), ("minecraft:dirt", None), "Incorrect soil"),
            ((146, 164, 129), (double, "lower"), "under glass"),
            ((147, 159, 129), ("minecraft:smithing_table", None), "Unexpected open-bed"),
            ((149, 159, 129), AIR, "all seven"),
        ):
            with self.subTest(position=position):
                blocks = field()
                blocks[position] = state
                with self.assertRaisesRegex(ValueError, expected):
                    TOOL["check_beds"](blocks)

    def test_no_saved_field_can_be_read_without_matching_final_overworld_save(self):
        check = TOOL["check_field"]
        for log in ("", "Saving chunks for level 'ServerLevel[MaxFlowers]'/minecraft:overworld",
                    "Stopping server\nSaving chunks for level 'ServerLevel[Other]'/minecraft:overworld"):
            with self.subTest(log=log), self.assertRaisesRegex(ValueError, "No final Overworld save"):
                check(Path("MaxFlowers"), log)

    def test_decode_keeps_upper_lower_palette_indices_and_absolute_positions(self):
        class FixtureNbt:
            def __init__(self, raw):
                self.cx, self.cz = raw

            def root(self):
                palette = [{"id": "regions_unexplored:tassel", "properties": {"half": "lower"}},
                           {"Name": "regions_unexplored:tassel", "Properties": {"half": "upper"}}]
                return {"status": "full", "xPos": self.cx, "zPos": self.cz,
                        "sections": [{"Y": section, "block_states": {"palette": palette}} for section in (9, 10)]}

        calls = []

        def capture(world, dimension, chunk):
            self.assertEqual(dimension, "minecraft:overworld")
            calls.append(chunk)
            return bytes(chunk)

        def palette(indexed, *, biome):
            self.assertFalse(biome)
            self.assertEqual(indexed["palette"], ["slot:0", "slot:1"])
            return ["slot:0", "slot:1"] * 2048

        blocks, hashes = TOOL["read_field_chunks"](Path("unused"),
                                                    {"chunk_at": capture, "_NBT": FixtureNbt, "_palette": palette})
        self.assertEqual(calls, list(TOOL["FIELD_CHUNKS"]))
        self.assertEqual(len(hashes), 4)
        self.assertEqual(blocks[(144, 159, 128)], ("regions_unexplored:tassel", "lower"))
        self.assertEqual(blocks[(145, 160, 128)], ("regions_unexplored:tassel", "upper"))


if __name__ == "__main__":
    unittest.main()
