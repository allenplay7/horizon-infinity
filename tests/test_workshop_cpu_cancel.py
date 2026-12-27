"""Paired Cancel calls on a paused and a running AE2 job, then a fresh order."""
from collections import Counter
import json
import os
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "integrations/materials"))
from horizon_chunks import block_entities, chunk_at

WORLD = os.getenv("INFINITY_CPU_CANCEL_WORLD")
REPORT = json.loads((ROOT / "tests/workshop-cpu-cancel.json").read_bytes())
STATES = REPORT["states"]
VALUE = {"oak_log": 4, "oak_planks": 1, "chest": 8}


class WorkshopCancellationTests(unittest.TestCase):
    def test_two_overlapping_controller_calls(self):
        self.assertEqual(set(REPORT["calls_ms"]), {"pause", "cancel-paused", "cancel-running"})
        for name, pair in REPORT["calls_ms"].items():
            with self.subTest(name=name):
                west, east = pair
                self.assertEqual(min(west[0], east[0]), 0)
                self.assertLess(max(west[0], east[0]), min(west[1], east[1]))

    def test_conservation(self):
        initial = {"chest": 32, "oak_log": 42}
        self.assertEqual(STATES["loaded"]["cell"], initial)
        self.assertEqual(set(STATES), {
            "loaded", "paused", "still", "returned", "working", "assembling",
            "stopped", "settled", "rejoined", "resupplied", "done",
        })
        for name, state in STATES.items():
            with self.subTest(checkpoint=name):
                stock = Counter()
                for location in ("held", "cell"):
                    for key, count in state[location].items():
                        self.assertIn(key, VALUE)
                        self.assertIs(type(count), int)
                        self.assertGreater(count, 0)
                        stock[key] += count
                self.assertEqual(sum(VALUE[k] * v for k, v in stock.items()), 32 * 8 + 42 * 4)
                self.assertIs(state["paused"], name in {"paused", "still"})
                self.assertEqual(bool(state["held"]), state["remaining"] is not None)

    def test_paused_return(self):
        paused, still, returned = (STATES[k] for k in ("paused", "still", "returned"))
        self.assertEqual(paused["remaining"], 21)
        self.assertEqual(still["held"], {"oak_log": 39, "oak_planks": 12})
        self.assertEqual(still["cell"], {"chest": 32})
        self.assertEqual(still, {**paused, "tick": still["tick"]})
        self.assertGreater(still["tick"] - paused["tick"], 120)
        self.assertEqual(returned["cell"], Counter(still["held"]) + Counter(still["cell"]))
        self.assertFalse(returned["held"])

    def test_running_return_and_restart(self):
        working, assembling, stopped = (STATES[k] for k in ("working", "assembling", "stopped"))
        self.assertEqual(working["remaining"], 11)
        self.assertEqual(assembling["cell"], {"chest": 32, "oak_log": 20})
        self.assertEqual(assembling["held"], {"chest": 1, "oak_planks": 80})
        # One more chest completed between the last running sample and cancellation.
        self.assertEqual(stopped["cell"], {"chest": 34, "oak_log": 20, "oak_planks": 72})
        self.assertIsNone(stopped["remaining"])
        for name in ("settled", "rejoined"):
            self.assertEqual(STATES[name], {**stopped, "tick": STATES[name]["tick"]})
        self.assertEqual(STATES["resupplied"]["remaining"], 11)
        self.assertEqual(STATES["done"]["cell"], {"chest": 45, "oak_log": 16})
        self.assertFalse(STATES["done"]["held"])

    def test_order_identity(self):
        sequence = tick = -1
        for group in (("loaded",), ("paused", "still", "returned"),
                      ("working", "assembling", "stopped", "settled", "rejoined"),
                      ("resupplied", "done")):
            self.assertGreater(STATES[group[0]]["sequence"], sequence)
            sequence = STATES[group[0]]["sequence"]
            for key in group:
                self.assertEqual(STATES[key]["sequence"], sequence)
                self.assertGreater(STATES[key]["tick"], tick)
                tick = STATES[key]["tick"]

    @unittest.skipUnless(WORLD, "requires the stopped Workshop cancellation trial")
    def test_saved_network(self):
        entities = block_entities(chunk_at(Path(WORLD), "minecraft:overworld", (25, 18)))
        cpu = entities[406, 220, 299]
        self.assertEqual(cpu["id"], "ae2:1k_crafting_storage")
        self.assertNotIn("ae2_crafting_job", cpu)
        self.assertEqual(cpu["ae2_sequence"], STATES["done"]["sequence"])
        drive = entities[405, 220, 299]
        self.assertEqual(drive["id"], "ae2:drive")
        stack, = drive["Items"]
        self.assertEqual((stack["id"], stack["count"]), ("ae2:item_storage_cell_1k", 1))
        cell = stack["components"]["minecraft:custom_data"]["ae2:cell"]
        self.assertCountEqual(zip(cell["k"], cell["a"], strict=True),
                              [(f"minecraft:{k}|0|0|", n) for k, n in STATES["done"]["cell"].items()])
        patterns = entities[404, 220, 299]["Items"]
        self.assertCountEqual([
            (item["Slot"], item["id"], item["count"],
             item["components"]["minecraft:custom_data"]["ae2_pattern"]["recipe"])
            for item in patterns
        ], [(0, "ae2:crafting_pattern", 1, "minecraft:oak_planks"),
            (1, "ae2:crafting_pattern", 1, "minecraft:chest")])
        for pos in ((404, 220, 298), (404, 220, 300), (406, 220, 300)):
            self.assertFalse(entities[pos].get("Items"))


if __name__ == "__main__":
    unittest.main()
