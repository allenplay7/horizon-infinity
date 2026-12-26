"""Verify exact table preservation and local archive input constraints."""
from copy import deepcopy
from pathlib import Path
import runpy
import tempfile
import unittest


REPAIR = runpy.run_path(str(Path(__file__).with_name("build-powah-loot.py")))


class RepairTests(unittest.TestCase):
    def sample(self, ore, count):
        return {
            "type": "minecraft:block", "random_sequence": f"powah:blocks/{ore}",
            "pools": [{"rolls": 1, "entries": [{"type": "minecraft:alternatives", "children": [
                {"type": "minecraft:item", "name": f"powah:{ore}", "condition": {"type": REPAIR["SILK"]}},
                {"type": "minecraft:item", "name": "powah:uraninite_raw", "modifier": [
                    {"type": "minecraft:set_count", "count": count, "add": False},
                    {"type": "minecraft:apply_bonus", "enchantment": "minecraft:fortune", "formula": "minecraft:ore_drops"},
                    {"type": "minecraft:explosion_decay"},
                ]},
            ]}]}],
        }

    def test_all_six_change_only_the_condition(self):
        self.assertEqual(len(REPAIR["COUNTS"]), 6)
        for ore, count in REPAIR["COUNTS"].items():
            with self.subTest(ore=ore):
                upstream = self.sample(ore, count)
                fixed = REPAIR["repair"](deepcopy(upstream), ore, count)
                condition = fixed["pools"][0]["entries"][0]["children"][0]
                self.assertEqual(condition["condition"], REPAIR["SILK"])
                condition["condition"] = {"type": REPAIR["SILK"]}
                self.assertEqual(fixed, upstream)

    def test_reject_economy_or_codec_drift(self):
        with self.assertRaisesRegex(ValueError, "unexpected loot shape"):
            REPAIR["repair"](self.sample("uraninite_ore", 64), "uraninite_ore", 2)

    def test_wrong_archive_and_world_format(self):
        self.assertEqual(REPAIR["META"]["pack"]["min_format"], [129,0])
        with tempfile.TemporaryDirectory() as scratch:
            source = Path(scratch) / "powah.hmod"
            source.write_bytes(b"not a release")
            with self.assertRaisesRegex(ValueError, "exact Harvest"):
                REPAIR["build"](source)


if __name__ == "__main__":
    unittest.main()
