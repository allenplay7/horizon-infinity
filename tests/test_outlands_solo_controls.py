"""Check the stock-to-candidate solo AE2 restart without opening Horizon."""

from collections import Counter
import json
import os
from pathlib import Path
import re
import runpy
import unittest


TESTS = Path(__file__).resolve().parent
CPU = runpy.run_path(str(TESTS / "test_outlands_cpu.py"))
LOG = CPU["LOG"]
PLANKS = CPU["PLANKS"]
JOB = CPU["JOB"]
SEQUENCE = CPU["SEQUENCE"]
TOTAL_PLANKS = 64
PLAYER_PLANKS = 2
HELD = ({LOG: 11, PLANKS: 20}, {LOG: 6, PLANKS: 40})


def read(path):
    return json.loads(path.read_bytes())


class OutlandsSoloControlTests(unittest.TestCase):
    def test_solo_checkpoints_account_for_the_original_order(self):
        previous = read(TESTS / "outlands-cpu.json")
        original = previous["interrupted"]
        self.assertEqual((previous["order"]["count"], original["player_planks"]), (TOTAL_PLANKS, PLAYER_PLANKS))
        self.assertEqual(HELD[0], {LOG: original["job"]["held_logs"], PLANKS: original["job"]["held_planks"]})
        self.assertEqual([stock[LOG] * 4 + stock[PLANKS] for stock in HELD], [TOTAL_PLANKS, TOTAL_PLANKS])
        self.assertEqual(HELD[1][PLANKS] - HELD[0][PLANKS], (HELD[0][LOG] - HELD[1][LOG]) * 4)


@unittest.skipUnless(os.getenv("INFINITY_OUTLANDS_CPU_DIR"), "requires the stopped solo recovery captures")
class OutlandsSoloControlFixtureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = Path(os.environ["INFINITY_OUTLANDS_CPU_DIR"])
        cls.original_world = cls.folder / "camp/saves/InfinityFast"

    def test_the_same_order_resumes_through_the_candidate_pause_and_save(self):
        cpu_pos, drive_pos = CPU["CPU_POS"], CPU["DRIVE_POS"]
        chunk = (cpu_pos[0] // 16, cpu_pos[2] // 16)
        entities = CPU["block_entities"](CPU["chunk_at"](self.original_world, "minecraft:overworld", chunk))
        original = {"cpu": entities[cpu_pos], "drive": entities[drive_pos]}
        paused = read(self.folder / "solo6-paused-disk.json")
        done = read(self.folder / "solo6-done-disk.json")

        sequence = original["cpu"][SEQUENCE]
        for snapshot, held, is_paused in zip((original, paused), HELD, (False, True), strict=True):
            cpu = snapshot["cpu"]
            job = cpu[JOB]
            self.assertEqual(cpu["id"], "ae2:4k_crafting_storage")
            self.assertEqual((cpu[SEQUENCE], job["sequence"]), (sequence, sequence))
            self.assertEqual((bool(job.get("paused")), job["remaining"], len(job["work"])),
                             (is_paused, TOTAL_PLANKS, 1))
            self.assertEqual(job["output"], PLANKS + "|0|0|")
            self.assertCountEqual(job["inventory"], [
                {"key": item + "|0|0|", "count": count} for item, count in held.items()
            ])
            self.assertEqual(sum(task["count"] for task in job["tasks"]), held[LOG])

        self.assertEqual(done["cpu"][SEQUENCE], sequence)
        self.assertNotIn(JOB, done["cpu"])
        baseline = CPU["stored_items"](original["drive"])
        self.assertEqual((len(baseline), baseline.total()), (9, 107))
        self.assertEqual(CPU["stored_items"](paused["drive"]), baseline)
        self.assertEqual(CPU["stored_items"](done["drive"]), baseline + Counter({PLANKS + "|0|0|": TOTAL_PLANKS}))

    def test_all_player_items_survive_and_the_terminal_shows_the_saved_output(self):
        before = CPU["saved_player_stock"](self.original_world)
        self.assertEqual(before[PLANKS], PLAYER_PLANKS)
        for phase in ("late", "rejoin", "resume", "finished", "ready"):
            with self.subTest(phase=phase):
                sample = read(self.folder / f"filter-W-solo6-{phase}.json")
                self.assertEqual(sample["state"]["gamemode"], "survival")
                self.assertIsNone(sample["inventory"]["carried"])
                self.assertEqual(sample["inventory"]["counts"], dict(before))

        terminal = sample["screen"]
        result, = [slot for slot in terminal["slots"]
                   if 300 <= slot["slot"] < 336 and slot["item"] == PLANKS]
        self.assertRegex(result["components"], rf'gui\.ae2\.horizon\.stored",with:\[{TOTAL_PLANKS}\]')

        log = (self.folder / "sixsolo.log").read_text(encoding="utf-8")
        pin = read(TESTS.parent / "pack/outlands-controls-v6.json")
        self.assertIn(f"when the world was saved, now {pin['version']}", log)
        self.assertEqual(log.count("JEI crafting ready: 5588 recipes,"), 2)
        self.assertNotRegex(log, r"stopped its group|wasm trap:")


if __name__ == "__main__":
    unittest.main()
