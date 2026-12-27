import json
from pathlib import Path
import unittest
from unittest.mock import patch
from zipfile import ZipFile
from io import BytesIO

import compare_workshop as check


def section(first, second, biome="minecraft:plains"):
    return [(2, -2, -1, {
        "block_states": (first, second) + ("minecraft:air",) * 4094,
        "biomes": (biome,) * 4096,
    })]


class CompareWorkshop(unittest.TestCase):
    def test_equal_counts_do_not_hide_moved_ores(self):
        ore, rock = "mekanism:tin_ore", "minecraft:stone"
        result = check.compare(section(ore, rock), section(rock, ore))
        self.assertEqual(result["solo_ores"], result["server_ores"])
        self.assertEqual(result["ore_differences"], 2)
        self.assertIn([33, -32, -16], result["examples"].values())

    def test_separate_biome_and_non_ore_changes(self):
        result = check.compare(section("a", "b"), section("c", "b", "minecraft:forest"))
        self.assertEqual(result["biome_differences"], 4096)
        self.assertEqual(result["ore_differences"], 0)
        self.assertEqual(result["block_id_differences"], 1)

    def test_missing_chunks_fail(self):
        with patch.object(check, "chunks", return_value=[]):
            with self.assertRaisesRegex(ValueError, "missing sample"):
                list(check.sample(Path("."), "overworld"))

    def test_ambiguous_gem_targets_fail(self):
        with ZipFile(BytesIO(), "w") as overlay:
            for name in ("a", "b"):
                overlay.writestr(f"data/silentgems/worldgen/feature/the_end/{name}.json",
                                 json.dumps({"type": "minecraft:ore",
                                             "targets": [{"state": "silentgems:gem_ore"}]}))
            with self.assertRaisesRegex(ValueError, "ambiguous"):
                check.gem_evidence(overlay, "the_end", {"solo_ores": {}, "server_ores": {}})

    def test_recorded_sample(self):
        record = Path(__file__).resolve().parents[2] / "tests/workshop-terrain.json"
        result = json.loads(record.read_bytes())
        self.assertEqual(result["seed"], 4242)
        self.assertEqual(len(result["world_packs_in_order"]), 13)
        pins = json.loads((record.parents[1] / "pack/workshop-outlands.json").read_bytes())
        self.assertEqual({k.removeprefix("file/"): v for k, v in result["world_packs_in_order"]},
                         pins["world"])
        for dim, start in check.AREAS.items():
            area = result["dimensions"][dim]
            self.assertEqual(area["first_chunk"], list(start))
            self.assertEqual(area["positions"], 49 * len(check.HEIGHTS[dim]) * 4096)
            self.assertEqual(area["ore_differences"], 0)
            self.assertEqual(area["biome_differences"], 0)
            self.assertEqual(area["solo_ores"], area["server_ores"])
            self.assertEqual(sum(area["changes"].values()), area["block_id_differences"])
            after = area["after_solo_visit"]
            self.assertEqual(sum(after["changes"].values()), after["block_id_differences"])
            for changes in [area["changes"], after["changes"]]:
                self.assertTrue(all(pair.startswith("block_states: minecraft:") and " -> minecraft:" in pair
                                    for pair in changes))
            gems = area["gem_targets_solo_server"]
            self.assertEqual(len(gems), {"overworld": 11, "the_nether": 8, "the_end": 9}[dim])
            self.assertTrue(all(a == b and a > 0 for a, b in gems.values()))
