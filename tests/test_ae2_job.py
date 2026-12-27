"""Check saved AE2 CPU status with synthetic and optional stopped worlds."""

from io import StringIO
import os
from pathlib import Path
import runpy
import struct
import tempfile
import unittest
from unittest.mock import patch
import zlib


ROOT = Path(__file__).resolve().parents[1]
TOOL = runpy.run_path(str(ROOT / "tools/check-ae2-job.py"))
NBT = runpy.run_path(str(ROOT / "integrations/materials/test_horizon_chunks.py"))
chunk, compound, nbt_list, palette, region_record, section, text = (
    NBT[name] for name in ("chunk", "compound", "nbt_list", "palette", "region_record", "section", "text")
)
QA = os.getenv("INFINITY_OUTLANDS_CPU_DIR")
POS = (-3, -17, 530)
CPU = "ae2:4k_crafting_storage"
OUTPUT = "minecraft:oak_planks|0|0|"
LOG = "minecraft:oak_log|0|0|"
PATTERN = "ae2:crafting_pattern|0|0|"


def number(tag, field, n):
    return tag, field, struct.pack({1: ">b", 3: ">i", 4: ">q"}[tag], n)


def entries(field, *pairs):
    return 9, field, nbt_list(10, *(
        compound((8, "key", text(key)), number(4, "count", count)) for key, count in pairs
    ))


def work(*positions):
    return 9, "work", nbt_list(10, *(compound(
        (8, "pattern", text(PATTERN)),
        (11, "machine", struct.pack(">iiii", 3, *position)),
        number(4, "until", 100),
    ) for position in positions))


def job(remaining, held, *, tasks=0, fields=()):
    queue = ((PATTERN, tasks),) if tasks else ()
    return 10, TOOL["JOB"], compound(
        (8, "output", text(OUTPUT)), number(3, "remaining", remaining), entries("inventory", *held),
        entries("tasks", *queue), *fields,
    )


class SavedCpuTests(unittest.TestCase):
    def setUp(self):
        self.world = Path(self.enterContext(tempfile.TemporaryDirectory()))

    def save(self, *fields, block=CPU, entity=CPU, dimension="overworld", duplicate=False):
        index = (POS[1] % 16) * 256 + (POS[2] % 16) * 16 + POS[0] % 16
        blocks = palette([text("air"), text(block)], 4, [int(i == index) for i in range(4096)])
        raw = chunk(section(-2, blocks, palette([text("plains")])))[:-1]
        record = compound((8, "id", text(entity)), *(number(3, k, n) for k, n in zip("xyz", POS)), *fields)
        entities = (record, record) if duplicate else (record,) if entity else ()
        raw += compound((9, "block_entities", nbt_list(10, *entities)))
        folder = self.world / "dimensions" / "minecraft" / dimension / "region"
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / "r.-1.1.mca"
        region_record(path, 2, zlib.compress(raw))
        return path

    def check(self, expected_status, expected_message, args=()):
        with patch("sys.stdout", new_callable=StringIO) as output:
            result = TOOL["main"]([str(self.world), *map(str, POS), *args])
        self.assertEqual(result, expected_status)
        self.assertIn(expected_message, output.getvalue())
        for private in (str(self.world), OUTPUT, LOG, PATTERN):
            self.assertNotIn(private, output.getvalue())
        return output.getvalue()

    def test_active_job_with_pending_work_and_held_output(self):
        path = self.save(job(64, ((LOG, 11), (OUTPUT, 20)), tasks=11, fields=(
            number(4, "sequence", 912), work((0, 2, 3)), entries("pending", (LOG, 2)),
        )))
        original = path.read_bytes(), path.stat().st_mtime_ns
        output = self.check(1, "Saved AE2 job is active.")
        self.assertIn("Job sequence 912.", output)
        self.assertIn("Recorded remaining output 64. Still to produce 44.", output)
        self.assertIn("Queued crafts 11 (1 in flight). Pending external units 2.", output)
        self.assertIn("Held stock 31 raw units across 2 resource types.", output)
        self.assertEqual((path.read_bytes(), path.stat().st_mtime_ns), original)

    def test_paused_legacy_fields_and_return_waiting(self):
        for remaining, held, tasks, fields, status in (
            (64, ((LOG, 16),), 16, (number(1, "paused", 1),), "paused"),
            (0, ((LOG, 15), (OUTPUT, 4)), 0, (number(1, "paused", 1),), "return waiting (saved paused flag set)"),
            (64, ((OUTPUT, 64),), 0, (), "return waiting"),
        ):
            with self.subTest(status=status):
                self.save(job(remaining, held, tasks=tasks, fields=fields))
                output = self.check(1, f"Saved AE2 job is {status}.")
                self.assertIn("Job sequence not recorded.", output)

    def test_verified_idle_storage_and_other_cpu_member(self):
        self.save(number(4, "ae2_sequence", 42), dimension="the_nether")
        self.check(0, "No saved AE2 job at this crafting storage block.", ("--dimension", "minecraft:the_nether"))
        member = "ae2:crafting_unit"
        self.save(block=member, entity=member)
        self.check(2, "Use the job anchor or a crafting storage block.")
        self.save(job(0, ((LOG, 1),)), block=member, entity=member)
        self.check(1, "Saved AE2 job is return waiting.")

    def test_wrong_missing_and_duplicate_blocks_do_not_pass_as_idle(self):
        self.check(2, "The world or region is missing.")
        self.save(block="minecraft:chest", entity="minecraft:chest")
        self.check(2, "Cannot verify a saved CPU block")
        self.save(entity="")
        self.check(2, "Cannot verify a saved CPU block")
        self.save(entity="minecraft:chest")
        self.check(2, "Check the dimension, coordinates and chunk data.")
        self.save(duplicate=True)
        self.check(2, "Check the dimension, coordinates and chunk data.")
        self.check(2, "Check the dimension, coordinates and chunk data.", ("--dimension", "minecraft:../overworld"))

    def test_bad_job_is_inconclusive_and_does_not_print_raw_values(self):
        for malformed in (
            (8, TOOL["JOB"], text("private malformed data")),
            job(1, ((LOG, 2), (LOG, 3)), tasks=1),
            job(1, ((LOG, 0),), tasks=1),
            job(1, (("private malformed data", 2),), tasks=1),
            job(1, ((LOG, 1),), tasks=1, fields=(number(3, "paused", 1),)),
            job(1, ((LOG, 1),), tasks=1, fields=(work((0, 1, 2), (0, 1, 2)),)),
        ):
            self.save(malformed)
            output = self.check(2, "Cannot verify a saved AE2 job.")
            self.assertNotIn("private malformed data", output)
        self.save(job(1, ((LOG, 1),), tasks=1, fields=(number(3, "remaining", 1),)))
        self.check(2, "Check the dimension, coordinates and chunk data.")


@unittest.skipUnless(QA, "requires the stopped Outlands CPU fixtures")
class SavedCpuFixtureTests(unittest.TestCase):
    def test_interrupted_and_recovered_outlands_saves(self):
        point = (162, 29, 174)
        stopped = Path(QA)
        active = stopped / "camp" / "saves" / "InfinityFast"
        finished = stopped / "fastfix" / "saves" / "InfinityFast"
        status, lines = TOOL["check_job"](active, "minecraft:overworld", point)
        self.assertEqual(status, 1)
        self.assertIn("Saved AE2 job is active.", lines)
        self.assertIn("Job sequence 126868.", lines)
        self.assertIn("Recorded remaining output 64. Still to produce 44.", lines)
        self.assertIn("Queued crafts 11 (1 in flight). Pending external units 0.", lines)
        self.assertIn("Held stock 31 raw units across 2 resource types.", lines)
        status, lines = TOOL["check_job"](finished, "minecraft:overworld", point)
        self.assertEqual(status, 0)
        self.assertIn("No saved AE2 job at this crafting storage block.", lines)


if __name__ == "__main__":
    unittest.main()
