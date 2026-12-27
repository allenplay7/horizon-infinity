"""Compare two guests' menus against server inventories and the stopped test world."""
import json
import os
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "integrations/materials"))
from horizon_chunks import block_entities, chunks

WORLD = os.getenv("INFINITY_TERMINAL_PAIR_WORLD")
STATES = json.loads((ROOT / "tests/workshop-terminal-pair.json").read_bytes())["snapshots"]


class SharedCraftingTests(unittest.TestCase):
    def test_menu_mirrors(self):
        for name, state in STATES.items():
            for i, menu in enumerate(state["menus"]):
                with self.subTest(stage=name, guest=i):
                    expected = dict(state["players"][i])
                    if state["cell"]:
                        # Slot 300 is the storage icon. Only the server cell has the actual count.
                        expected["300"] = [state["cell"][0], 1]
                    grid = state["grids"][i]
                    expected.update({str(336 + int(k)): v for k, v in grid.items()})
                    if grid == {"0": ["oak_log", 1]}:
                        expected["345"] = ["oak_planks", 4]
                    elif len(grid) == 8:
                        expected["345"] = ["chest", 1]
                    self.assertEqual(menu, expected)

    def test_supply(self):
        for name, state in STATES.items():
            with self.subTest(stage=name):
                stacks = [v for group in state["players"] + state["grids"] for v in group.values()]
                if state["cell"]:
                    stacks.append(state["cell"])
                values = {"oak_log": 4, "oak_planks": 1, "chest": 8}
                expected = 4 if name in {"before", "deposit", "request", "crafted"} else 12
                self.assertEqual(sum(values[item] * count for item, count in stacks), expected)

    def test_competing_requests(self):
        log = {"0": ["oak_log", 1]}
        self.assertEqual(STATES["request"]["grids"], [{}, log])
        self.assertEqual(STATES["crafted"]["players"], [{}, {"0": ["oak_planks", 4]}])
        self.assertEqual(STATES["request-two"]["grids"], [log, log])
        self.assertEqual(STATES["planks"]["cell"], ["oak_planks", 12])
        ring = {str(i): ["oak_planks", 1] for i in range(9) if i != 4}
        self.assertEqual(STATES["chest-request"]["grids"], [{}, ring])
        self.assertEqual(STATES["chest-request"]["cell"], ["oak_planks", 4])
        self.assertEqual(STATES["chest"]["grids"], [{}, {str(i): ring[str(i)] for i in range(4)}])
        self.assertEqual(STATES["return"]["cell"], ["oak_planks", 4])
        self.assertEqual(STATES["exchange"], STATES["rejoin"])
        self.assertEqual(STATES["rejoin"]["players"], [{"0": ["oak_planks", 4]}, {}])
        self.assertEqual(STATES["rejoin"]["cell"], ["chest", 1])

    @unittest.skipUnless(WORLD, "requires the stopped two-guest Workshop test world")
    def test_saved_cell(self):
        for key, raw in chunks(Path(WORLD), "minecraft:overworld"):
            if key == (22, 18):
                blocks = block_entities(raw)
                for x in (359, 361):
                    terminal = blocks[x, 220, 299]
                    self.assertEqual(terminal["id"], "ae2:crafting_terminal")
                    self.assertFalse(terminal.get("Items"))
                stack, = blocks[360, 220, 299]["Items"]
                self.assertEqual(stack["id"], "ae2:item_storage_cell_1k")
                data = stack["components"]["minecraft:custom_data"]["ae2:cell"]
                self.assertEqual(list(data["a"]), [1])
                self.assertEqual(data["k"], ["minecraft:chest|0|0|"])
                return
        self.fail("Missing shared crafting test chunk")
