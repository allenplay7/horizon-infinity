"""Check the paired CPU checkpoints and optionally the stopped Workshop save."""
import json
import os
from pathlib import Path
import sys
import unittest


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "integrations/materials"))
from horizon_chunks import block_entities, chunks


WORLD = os.getenv("INFINITY_TERMINAL_PAIR_WORLD")
RECORD = ROOT / "tests/workshop-cpu-pair.json"
PHASES = (
    "cpucommit", "cpuone", "cpustill", "cpuresumed", "cpuprogress", "cpudone",
    "cancelpending", "cancelreturn",
)
PLANK_VALUE = {"oak_log": 4, "oak_planks": 1, "chest": 8}
RETURNED = {"oak_log": 30, "oak_planks": 8}
FINAL = {"chest": 24, **RETURNED}


class WorkshopCpuPairTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.record = json.loads(RECORD.read_bytes())

    def test_material_conservation(self):
        ticks = []
        for index, name in enumerate(PHASES):
            with self.subTest(phase=name):
                phase = self.record[name]
                ticks.append(phase["tick"])
                self.assertIs(type(phase["tick"]), int)
                self.assertIs(type(phase["sequence"]), int)
                self.assertGreater(phase["sequence"], 0)
                self.assertIs(type(phase["paused"]), bool)
                plank_value = 0
                for stock in (phase["held"], phase["cell"]):
                    self.assertLessEqual(stock.keys(), PLANK_VALUE.keys())
                    for item, count in stock.items():
                        self.assertIs(type(count), int)
                        self.assertGreater(count, 0)
                        plank_value += PLANK_VALUE[item] * count
                self.assertEqual(plank_value, (48 if index < 6 else 80) * 4)
        self.assertEqual(ticks, sorted(ticks))

    def test_one_order_commits_and_the_other_guest_can_pause_it(self):
        record = self.record
        sequence = record["cpucommit"]["sequence"]
        for name in PHASES[:6]:
            with self.subTest(phase=name):
                phase = record[name]
                self.assertEqual(phase["sequence"], sequence)
                self.assertEqual(phase["requested"], None if name == "cpudone" else 24)
                self.assertEqual(phase["paused"], name in ("cpuone", "cpustill"))
        one, still = record["cpuone"], record["cpustill"]
        self.assertGreaterEqual(still["tick"] - one["tick"], 160)
        self.assertEqual(still["held"], one["held"])
        self.assertEqual(still["cell"], one["cell"])
        self.assertNotEqual(record["cpuprogress"]["held"], still["held"])
        self.assertEqual(record["cpudone"]["held"], {})
        self.assertEqual(record["cpudone"]["cell"], {"chest": 24})

    def test_cancel_returns_finished_intermediate_material(self):
        pending, returned = (self.record[name] for name in PHASES[-2:])
        self.assertGreater(pending["sequence"], self.record["cpudone"]["sequence"])
        self.assertEqual(returned["sequence"], pending["sequence"])
        self.assertGreater(returned["tick"], pending["tick"])
        self.assertIs(pending["paused"], True)
        self.assertEqual(pending["requested"], 16)
        self.assertEqual(pending["held"], RETURNED)
        self.assertEqual(pending["cell"], {"chest": 24})
        self.assertIs(returned["paused"], False)
        self.assertIsNone(returned["requested"])
        self.assertEqual(returned["held"], {})
        self.assertEqual(returned["cell"], FINAL)

    @unittest.skipUnless(WORLD, "requires the stopped two-guest Workshop test world")
    def test_stopped_world(self):
        raw = next((payload for key, payload in chunks(Path(WORLD), "minecraft:overworld")
                    if key == (24, 18)), None)
        self.assertIsNotNone(raw, "missing two-guest CPU test chunk")
        entities = block_entities(raw)
        cpu = entities[390, 220, 299]
        self.assertEqual(cpu["id"], "ae2:1k_crafting_storage")
        self.assertNotIn("ae2_crafting_job", cpu)
        self.assertEqual(cpu["ae2_sequence"], self.record["cancelreturn"]["sequence"])

        drive = entities[389, 220, 299]
        self.assertEqual(drive["id"], "ae2:drive")
        stack, = drive["Items"]
        self.assertEqual((stack["Slot"], stack["id"], stack["count"]), (0, "ae2:item_storage_cell_1k", 1))
        cell = stack["components"]["minecraft:custom_data"]["ae2:cell"]
        self.assertEqual(len(cell["k"]), len(FINAL))
        self.assertEqual(dict(zip(cell["k"], cell["a"], strict=True)),
                         {f"minecraft:{item}|0|0|": count for item, count in FINAL.items()})

        assembler = entities[388, 220, 298]
        self.assertEqual(assembler["id"], "ae2:molecular_assembler")
        self.assertFalse(assembler.get("Items"))
        provider = entities[388, 220, 299]
        self.assertEqual(provider["id"], "ae2:pattern_provider")
        self.assertCountEqual(
            [(item["Slot"], item["id"], item["count"]) for item in provider["Items"]],
            [(slot, "ae2:crafting_pattern", 1) for slot in (0, 1)],
        )
        recipes = [
            item["components"]["minecraft:custom_data"]["ae2_pattern"]["recipe"]
            for item in provider["Items"]
        ]
        self.assertCountEqual(recipes, ["minecraft:oak_planks", "minecraft:chest"])
        for x in (388, 390):
            terminal = entities[x, 220, 300]
            self.assertEqual(terminal["id"], "ae2:crafting_terminal")
            self.assertFalse(terminal.get("Items"))


if __name__ == "__main__":
    unittest.main()
