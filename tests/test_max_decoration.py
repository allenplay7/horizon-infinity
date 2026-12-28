"""Offline controls for the Flower Fields decoration scanner."""
import json
from pathlib import Path
import runpy
import unittest

TOOL = runpy.run_path(str(Path(__file__).resolve().parents[1] / "tools/max_decoration.py"))
BIOME = TOOL["BIOME"]
TASSEL = "regions_unexplored:tassel"
LILY = TOOL["LILY"]


class DecorationTests(unittest.TestCase):
    def test_uses_both_saved_biome_cells_and_matching_halves(self):
        cells = {
            (2, 0, 3): (TASSEL, None, BIOME),
            (2, 1, 3): (TASSEL, "upper", BIOME),
            (3, 0, 3): (TASSEL, "lower", BIOME),
            (3, 1, 3): (TASSEL, "upper", "minecraft:plains"),
            (4, 0, 3): (TASSEL, "lower", "minecraft:plains"),
            (4, 1, 3): (TASSEL, "upper", BIOME),
            (5, 0, 3): (LILY, None, BIOME),
        }
        pairs, singles, invalid, examples = TOOL["count_flowers"](cells)
        self.assertEqual(pairs, {TASSEL: 1})
        self.assertEqual(singles, {LILY: 1})
        self.assertEqual(invalid, {"unmatched_lower": 1, "unmatched_upper": 1})
        self.assertEqual(examples[TASSEL]["lower"], (2, 0, 3))

    def test_rejects_assisted_or_unrelated_world_log(self):
        log = ('[Server thread/INFO]: Preparing level "Fixture"\n'
               '[Server thread/INFO]: Stopping server\n'
               "[Server thread/INFO]: Saving chunks for level 'ServerLevel[Fixture]'/minecraft:overworld\n")
        TOOL["check_log"]("Fixture", log)
        for event in (
            'System chat: Placed "regions_unexplored:patch_tall_flowers" at 1, 2, 3',
            "System chat: Changed the block at 1, 2, 3",
            "Player[/127.0.0.1:29753] logged in with entity id 1",
        ):
            with self.subTest(event=event), self.assertRaisesRegex(ValueError, "assisted placement"):
                TOOL["check_log"]("Fixture", event + "\n" + log)
        with self.assertRaisesRegex(ValueError, "final Overworld save"):
            TOOL["check_log"]("OtherWorld", log)

    def test_requires_saved_flat_selection_with_features(self):
        generator = {"type": "minecraft:flat", "settings": {"biome": BIOME, "features": 1}}
        root = {"data": {"seed": 1, "dimensions": {"minecraft:overworld": {"generator": generator}}}}

        class FakeNbt:
            def __init__(self, raw):
                pass

            def root(self):
                return root

        packs = ["vanilla"]
        nbt = {"_NBT": FakeNbt, "_read_bounded": lambda _: b"", "_inflate": lambda *_: b"",
               "world_packs": lambda _: packs}
        self.assertEqual(TOOL["world_settings"](Path("unused"), nbt), (1, generator))
        packs.append("file/altered")
        with self.assertRaisesRegex(ValueError, "Unexpected world datapack"):
            TOOL["world_settings"](Path("unused"), nbt)
        packs.pop()
        generator["settings"]["features"] = 0
        with self.assertRaisesRegex(ValueError, "decoration enabled"):
            TOOL["world_settings"](Path("unused"), nbt)

    def test_saved_block_palette_and_biome_lookup_preserve_both_cell_indexes(self):
        class FakeNbt:
            def __init__(self, raw):
                pass

            def root(self):
                return {"sections": [{"Y": 0, "block_states": {"palette": [TASSEL, "minecraft:air"]}}]}

        def palette(indexed, *, biome):
            self.assertFalse(biome)
            self.assertEqual(indexed["palette"], ["slot:0", "slot:1"])
            return ["slot:0"] + ["slot:1"] * 4095

        nbt = {"_NBT": FakeNbt, "_palette": palette}
        fields = ["minecraft:plains"] * 4096
        fields[0] = BIOME
        cells = TOOL["flower_cells"](b"", {0: {"biomes": fields}}, -1, -2, nbt, lambda x: (x, None))
        self.assertEqual(cells, {(-16, 0, -32): (TASSEL, None, BIOME)})


if __name__ == "__main__":
    unittest.main()
