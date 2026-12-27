"""Exercise crafting control clicks against a simulated inventory and cursor."""
from collections import Counter
from pathlib import Path
import runpy
import unittest

ROOT = Path(__file__).resolve().parents[1]
CRAFT = runpy.run_path(str(ROOT / "tools/smoke-registry.py"))["craft"]
REDSTONE = "minecraft:redstone"
IRON = "minecraft:iron_ingot"
OUTPUT = "ae2:4k_crafting_storage"


class CraftScreen:
    def __init__(self, inventory, recipe, carried=None):
        self.inventory = inventory.copy()
        self.recipe = recipe
        self.grid = {}
        self.carried = carried
        self.clicks = []

    def __call__(self, command, *args):
        if command == "inventory":
            counts = Counter()
            for item, count in self.inventory.values():
                counts[item] += count
            return {"counts": counts}
        if command == "screen":
            slots = self.inventory | self.grid
            if self.grid == self.recipe:
                slots[200] = (OUTPUT, 1)
            return {"slots": [{"slot": slot, "item": item, "count": count}
                              for slot, (item, count) in slots.items()],
                    "carried": self.carried}
        assert command == "click-slot", command
        self.clicks.append(args)
        slot, *buttons = args
        if buttons == ["shift"]:
            assert slot == 200 and self.grid == self.recipe and self.carried is None
            self.grid.clear()
            self.inventory[35] = (OUTPUT, 1)
        elif buttons == ["right"]:
            item, held = self.carried
            existing, count = self.grid.get(slot, (item, 0))
            assert 100 <= slot < 200 and existing == item
            self.grid[slot] = (item, count + 1)
            self.carried = (item, held - 1) if held > 1 else None
        elif self.carried is None:
            self.carried = self.inventory.pop(slot)
        else:
            assert slot not in self.inventory
            self.inventory[slot] = self.carried
            self.carried = None


class CraftStacksTests(unittest.TestCase):
    def test_split_stacks_place_repeated_slots_and_return_only_the_remainder(self):
        ctl = CraftScreen({3: (REDSTONE, 7), 9: (REDSTONE, 12)},
                          {100: (REDSTONE, 8), 101: (REDSTONE, 8)})
        CRAFT(ctl, {REDSTONE: [100] * 8 + [101] * 8}, OUTPUT, 1)
        self.assertEqual(ctl.clicks, [(3,), *[(100, "right")] * 7, (9,), (100, "right"),
                                     *[(101, "right")] * 8, (9,), (200, "shift")])
        self.assertEqual(ctl.inventory, {9: (REDSTONE, 3), 35: (OUTPUT, 1)})
        self.assertIsNone(ctl.carried)

    def test_first_single_stack_that_covers_the_recipe_takes_priority(self):
        ctl = CraftScreen({2: (REDSTONE, 2), 5: (REDSTONE, 4), 7: (REDSTONE, 64)},
                          {slot: (REDSTONE, 1) for slot in range(100, 104)})
        CRAFT(ctl, {REDSTONE: range(100, 104)}, OUTPUT, 1)
        self.assertEqual(ctl.clicks, [(5,), *((slot, "right") for slot in range(100, 104)),
                                     (200, "shift")])
        self.assertEqual(ctl.inventory, {2: (REDSTONE, 2), 7: (REDSTONE, 64), 35: (OUTPUT, 1)})
        self.assertIsNone(ctl.carried)

    def test_insufficient_eligible_stock_refuses_before_moving_other_ingredients(self):
        inventory = {0: (IRON, 4), 3: (REDSTONE, 7), 9: (REDSTONE, 8), 40: (REDSTONE, 64)}
        ctl = CraftScreen(inventory, {100: (IRON, 1), 101: (REDSTONE, 16)})
        with self.assertRaisesRegex(ValueError, "Missing stack for minecraft:redstone"):
            CRAFT(ctl, {IRON: [100], REDSTONE: [101] * 16}, OUTPUT, 1)
        self.assertEqual(ctl.clicks, [])
        self.assertEqual(ctl.inventory, inventory)
        self.assertEqual(ctl.grid, {})
        self.assertIsNone(ctl.carried)

    def test_crafting_requires_an_empty_cursor(self):
        inventory = {3: (REDSTONE, 1)}
        ctl = CraftScreen(inventory, {100: (REDSTONE, 1)}, carried=(IRON, 1))
        with self.assertRaisesRegex(ValueError, "Cursor is not empty"):
            CRAFT(ctl, {REDSTONE: [100]}, OUTPUT, 1)
        self.assertEqual(ctl.clicks, [])
        self.assertEqual(ctl.inventory, inventory)
        self.assertEqual(ctl.carried, (IRON, 1))
