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



class BatchCraftScreen(CraftScreen):
    def __init__(self, amounts, *, yields=None, fault=None):
        super().__init__({3: (REDSTONE, 10), 35: (OUTPUT, 12)}, {})
        self.amounts = iter(amounts)
        self.yields = iter(yields) if yields is not None else None
        self.fault = fault
        self.pending = False
        self.waits = 0
        self.predictions = []
        self.shift_clicks = 0

    def __call__(self, command, *args):
        if command == "screen":
            assert not self.pending, "Read the client prediction before waiting for reconciliation"
            state = super().__call__(command, *args)
            state["slots"] = [slot for slot in state["slots"] if slot["slot"] != 200]
            if self.grid:
                output = IRON if self.waits and self.fault == "preview" else OUTPUT
                state["slots"].append({"slot": 200, "item": output, "count": 4})
            return state
        if command == "inventory":
            assert not self.pending, "Read the client prediction before waiting for reconciliation"
            return super().__call__(command, *args)
        if command == "click-slot" and args == (200, "shift"):
            assert self.grid and self.carried is None and not self.pending
            self.shift_clicks += 1
            self.predictions.append(self.inventory[35][1] + self.grid[100][1] * 4)
            self.pending = True
            return {"ok": True}
        if command == "wait":
            assert self.pending and args[0] >= 9
            consumed = next(self.amounts)
            yield_count = next(self.yields) if self.yields is not None else consumed * 4
            item, grid_count = self.grid[100]
            left = grid_count - consumed
            if left:
                self.grid[100] = (IRON if self.fault == "grid" else item, left)
            else:
                self.grid.clear()
            if self.fault == "cursor":
                self.carried = (OUTPUT, 1)
            self.inventory[35] = (OUTPUT, self.inventory[35][1] + yield_count)
            self.pending = False
            self.waits += 1
            return {"ok": True}
        return super().__call__(command, *args)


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


class CraftBatchTests(unittest.TestCase):
    def craft_three(self, ctl, quantity=12):
        CRAFT(ctl, {REDSTONE: iter([100] * 3)}, OUTPUT, quantity)

    def test_delayed_prediction_correction_accepts_partial_then_full_remainder(self):
        ctl = BatchCraftScreen([1, 2])
        self.craft_three(ctl)
        self.assertEqual(ctl.predictions, [24, 24])
        self.assertEqual(ctl.shift_clicks, 2)
        self.assertEqual(ctl.waits, 2)
        self.assertEqual(ctl.inventory, {3: (REDSTONE, 7), 35: (OUTPUT, 24)})
        self.assertEqual(ctl.grid, {})
        self.assertIsNone(ctl.carried)

    def test_full_batch_needs_one_shift_click(self):
        ctl = BatchCraftScreen([3])
        self.craft_three(ctl)
        self.assertEqual(ctl.shift_clicks, 1)
        self.assertEqual(ctl.waits, 1)
        self.assertEqual(ctl.inventory[35], (OUTPUT, 24))

    def test_nonmultiple_quantity_never_takes_the_preview(self):
        ctl = BatchCraftScreen([])
        with self.assertRaisesRegex(ValueError, "positive multiple"):
            self.craft_three(ctl, 10)
        self.assertEqual(ctl.shift_clicks, 0)

    def test_batch_refuses_unsafe_retry(self):
        cases = [
            (0, None, None, "Wrong batch yield"),
            (1, [16], None, "Wrong batch yield"),
            (1, [5], None, "Wrong batch yield"),
            (1, [8], None, "Unexpected grid"),
            (2, [12], None, "Unexpected grid"),
            (1, None, "grid", "Unexpected grid"),
            (1, None, "cursor", "Cursor is not empty"),
            (1, None, "preview", "Unexpected recipe preview"),
        ]
        for amount, yields, fault, message in cases:
            with self.subTest(amount=amount, yields=yields, fault=fault):
                ctl = BatchCraftScreen([amount], yields=yields, fault=fault)
                with self.assertRaisesRegex(ValueError, message):
                    self.craft_three(ctl)
                self.assertEqual(ctl.shift_clicks, 1)
