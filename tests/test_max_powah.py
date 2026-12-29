"""Ensure modded mining failures cannot pass using only the stone control."""
from pathlib import Path
import runpy
import unittest

PROBE = runpy.run_path(str(Path(__file__).resolve().parents[1] / "tools/max_powah.py"))


class PowahMining(unittest.TestCase):
    def test_both_tools_six_ores_and_one_control(self):
        ordinary, silk = PROBE["expected_items"]()
        self.assertEqual([ordinary[i][1] for i in range(6)], [1, 2, 4] * 2)
        self.assertEqual([silk[i] for i in range(6)], [(ore, 1) for ore in PROBE["POSITIONS"].values()])
        self.assertEqual(ordinary[8], ("minecraft:cobblestone", 1))
        self.assertEqual(silk[8], ("minecraft:stone", 1))
        commands = list(PROBE["commands"]())
        self.assertEqual(sum(line.startswith("loot replace block ") for line in commands), 14)
        self.assertEqual(sum("silk_touch" in line for line in commands), 7)
        self.assertEqual(commands[-1], "save-all flush")

    def test_rejects_empty_or_invalid_saved_stacks(self):
        row = {"Slot": 0, "count": 1, "id": "powah:uraninite_raw"}
        items = PROBE["items"]
        chest = {"id": "minecraft:chest", "Items": [row]}
        self.assertEqual(items(chest), {0: ("powah:uraninite_raw", 1)})
        for bad in ([row, row], [row | {"count": 0}], [row | {"Slot": 27}], [row | {"count": True}]):
            with self.subTest(rows=bad), self.assertRaises(ValueError):
                items(chest | {"Items": bad})
        with self.assertRaises(ValueError):
            items(chest | {"id": "minecraft:barrel"})
