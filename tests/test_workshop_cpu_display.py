"""AE2 menu observations during one paused, upgraded and resumed dedicated job."""
import json
import os
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "integrations/materials"))
from horizon_chunks import block_entities, chunks

DATA = json.loads((ROOT / "tests/workshop-cpu-display.json").read_bytes())
WORLD = os.getenv("INFINITY_TERMINAL_PAIR_WORLD")


class CpuDisplayTests(unittest.TestCase):
    def test_visible_status(self):
        for phase, counts in (("before", (9, 8)), ("after", (0, 0)), ("reopened", (0, 0))):
            report = DATA[phase]
            for view, expected in zip(("west", "east"), counts, strict=True):
                sequence = report[view]
                self.assertEqual(len(sequence), 36)
                self.assertLessEqual(set(sequence), {"R", "O"})
                self.assertEqual(sequence.count("O"), expected)
            self.assertEqual(len(report["ms"]), 36)
            self.assertTrue(all(a < b for a, b in zip(report["ms"], report["ms"][1:])))

        for view in ("west", "east"):
            self.assertEqual(DATA["paused"][view], "PPP")

    def test_preserve_materials_and_job_identity(self):
        stages = DATA["job"]
        self.assertEqual(stages["saved"], stages["reopened"])
        self.assertEqual(stages["saved"]["held"], {"oak_log": 48, "oak_planks": 64})
        for name, state in stages.items():
            with self.subTest(name=name):
                self.assertEqual(state["sequence"], stages["saved"]["sequence"])
                self.assertEqual(state["paused"], name in {"saved", "reopened", "cycles"})
                self.assertEqual(state["requested"], None if name == "done" else 32)
                stock = state["held"] if name != "done" else state["cell"]
                self.assertEqual(state["cell"] if name != "done" else state["held"], {})
                value = {"oak_log": 4, "oak_planks": 1, "chest": 8}
                self.assertEqual(sum(value[k] * n for k, n in stock.items()), 64 * 4)
        self.assertLess(stages["cycles"]["held"]["oak_log"], stages["saved"]["held"]["oak_log"])
        self.assertEqual(stages["done"]["cell"], {"chest": 32})

    @unittest.skipUnless(WORLD, "requires the stopped two-guest Workshop test world")
    def test_final_inventory(self):
        raw = next(data for pos, data in chunks(Path(WORLD), "minecraft:overworld") if pos == (25, 18))
        entities = block_entities(raw)
        cpu = entities[406, 220, 299]
        self.assertEqual(cpu["id"], "ae2:1k_crafting_storage")
        self.assertEqual(cpu["ae2_sequence"], DATA["job"]["saved"]["sequence"])
        self.assertNotIn("ae2_crafting_job", cpu)
        drive, = entities[405, 220, 299]["Items"]
        self.assertEqual(drive["id"], "ae2:item_storage_cell_1k")
        content = drive["components"]["minecraft:custom_data"]["ae2:cell"]
        self.assertEqual(content["k"], ["minecraft:chest|0|0|"])
        self.assertEqual(list(content["a"]), [32])
        for pos in ((404, 220, 298), (404, 220, 300), (406, 220, 300)):
            self.assertFalse(entities[pos].get("Items"))


if __name__ == "__main__":
    unittest.main()
