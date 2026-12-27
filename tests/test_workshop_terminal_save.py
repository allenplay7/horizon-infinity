"""Read the two Workshop autocrafting checkpoints and optionally the closed test save."""
import json
import os
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "integrations/materials"))
from horizon_chunks import block_entities, chunks

WORLD = os.getenv("INFINITY_TERMINAL_WORLD")
RECORD = json.loads((ROOT / "tests/workshop-terminal.json").read_bytes())
LOG = "minecraft:oak_log"
PLANKS = "minecraft:oak_planks"
CHEST = "minecraft:chest"


def snapshot(world):
    for key, raw in chunks(Path(world), "minecraft:overworld"):
        if key == (5, -7):
            entities = block_entities(raw)
            return {point: entities[x, 220, z] for point in RECORD["finished"]
                    for x, z in [map(int, point.split(","))]}
    raise ValueError("Missing Workshop crafting test chunk")


def cargo(block):
    return [(s["Slot"], s["id"], s["count"]) for s in block.get("Items", [])]


class TerminalTests(unittest.TestCase):
    def check_line(self, line):
        self.assertEqual(cargo(line["84,-103"]), [(2, "minecraft:iron_ingot", 5)])
        self.assertEqual(line["85,-100"]["id"], "ae2:creative_energy_cell")
        self.assertEqual(cargo(line["86,-100"]), [(0, "ae2:item_storage_cell_1k", 1)])
        self.assertEqual(cargo(line["87,-100"]), [])
        self.assertEqual(cargo(line["86,-101"]), [])
        provider = line["89,-100"]
        self.assertEqual(cargo(provider), [(i, "ae2:crafting_pattern", 1) for i in range(2)])
        for s, item, recipe, slots in zip(provider["Items"], (LOG, PLANKS), (PLANKS, CHEST),
                                          ({0}, {0, 1, 2, 3, 5, 6, 7, 8}), strict=True):
            pattern = s["components"]["minecraft:custom_data"]["ae2_pattern"]
            self.assertEqual(pattern["recipe"], recipe)
            self.assertEqual(pattern["grid"], [{"id": item, "count": 1} if i in slots else {}
                                               for i in range(9)])
        self.assertEqual(list(line["90,-100"]["ae2_crafting_cpu"]), [88, 220, -100])
        self.assertEqual(line["88,-100"]["ae2_sequence"], RECORD["pending"]["88,-100"]["ae2_sequence"])

    def test_mid_job(self):
        line = RECORD["pending"]
        self.check_line(line)
        self.assertNotIn("components", line["86,-100"]["Items"][0])
        job = line["88,-100"]["ae2_crafting_job"]
        self.assertEqual((job["output"], job["remaining"]), (CHEST + "|0|0|", 6))
        self.assertEqual(job["sequence"], line["88,-100"]["ae2_sequence"])
        self.assertEqual([(s["key"], s["count"]) for s in job["inventory"]],
                         [(LOG + "|0|0|", 8), (PLANKS + "|0|0|", 16)])
        self.assertEqual([t["count"] for t in job["tasks"]], [8, 6])
        self.assertEqual(job["work"][0]["machine"], [90, 220, -100])
        self.assertEqual(job["work"][0]["until"], line["90,-100"]["ae2_crafting_until"])

    def check_complete(self, line):
        self.assertEqual(cargo(line["83,-103"]), [(2, "minecraft:iron_ingot", 5)])
        self.check_line(line)
        self.assertNotIn("ae2_crafting_job", line["88,-100"])
        stack = line["86,-100"]["Items"][0]
        cell = stack["components"]["minecraft:custom_data"]["ae2:cell"]
        self.assertEqual(list(cell["a"]), [6])
        self.assertEqual(cell["k"], [CHEST + "|0|0|"])
        self.assertEqual(cargo(line["90,-100"]), [])

    def test_finished(self):
        self.check_complete(RECORD["finished"])

    @unittest.skipUnless(WORLD, "requires the stopped Workshop terminal test world")
    def test_live_save(self):
        self.check_complete(snapshot(WORLD))
