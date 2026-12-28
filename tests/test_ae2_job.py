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
MEMBERS = {"ae2:crafting_unit": "Crafting Unit", "ae2:crafting_accelerator": "Crafting Accelerator",
           "ae2:crafting_monitor": "Crafting Monitor"}
OUTPUT = "minecraft:oak_planks|0|0|"
LOG = "minecraft:oak_log|0|0|"
PATTERN = "ae2:crafting_pattern|0|0|"
OWNER = (11, "Owner", struct.pack(">iiiii", 4, 789012, 890123, 901234, 123456))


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


def item(*jobs, item_id=CPU, count=1, entity=CPU, extra=()):
    fields = [(8, "id", text(item_id)), number(3, "count", count), *extra]
    if jobs:
        data = compound((8, "id", text(entity)), *jobs)
        fields.append((10, "components", compound((10, "minecraft:block_entity_data", data))))
    return compound(*fields)


def drop(stack, *, pos=(-8.5, 128.25, 537.75), kind="minecraft:item", owner=OWNER):
    return compound(
        (8, "id", text(kind)),
        (9, "Pos", nbt_list(6, *(struct.pack(">d", axis) for axis in pos))),
        (11, "UUID", struct.pack(">iiiii", 4, 123456, 234567, 345678, 456789)),
        (10, "Item", stack),
        *((owner,) if owner is not None else ()),
    )


def hopper_cart(*items, pos=(-2.5, -16.75, 530.5), kind="minecraft:hopper_minecart", fields=()):
    return compound(
        (8, "id", text(kind)),
        (9, "Pos", nbt_list(6, *(struct.pack(">d", axis) for axis in pos))),
        (11, "UUID", struct.pack(">iiiii", 4, 123456, 234567, 345678, 456789)),
        (9, "Items", nbt_list(10, *items)),
        *fields,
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

    def store(self, *jobs, slot=0, count=1, duplicate=False, container="minecraft:barrel", item_id=CPU, entity=None):
        stack = item(*jobs, count=count, item_id=item_id, entity=item_id if entity is None else entity,
                     extra=(number(1, "Slot", slot),))
        entries = [stack] * (2 if duplicate else 1)
        return self.save((9, "Items", nbt_list(10, *entries)), block=container, entity=container)

    def save_loose(self, *entities, dimension="overworld", position=(-1, 33), version=5141, external=False):
        raw = b"\x0a\0\0" + compound(
            number(3, "DataVersion", version),
            (11, "Position", struct.pack(">iii", 2, *position)),
            (9, "Entities", nbt_list(10, *entities)),
        )
        folder = self.world / "dimensions" / "minecraft" / dimension / "entities"
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / "r.-1.1.mca"
        region_record(path, 2, zlib.compress(raw), external=external)
        return path

    def test_loose_item_checks_saved_chunk_even_at_a_different_y(self):
        paused = job(32, ((LOG, 8),), tasks=8,
                     fields=(number(1, "paused", 1), number(4, "sequence", 42)))
        region = self.save_loose(drop(item(paused)), drop(item(item_id="minecraft:stone")),
                                 drop(item(paused), kind="minecraft:item_display"),
                                 dimension="the_nether", external=True)
        external = region.with_name("c.-1.33.mcc")
        snapshot = [(path.read_bytes(), path.stat().st_mtime_ns) for path in (region, external)]
        output = self.check(1, "Saved AE2 job is paused.", ("--loose-item", "--dimension", "the_nether"))
        self.assertIn("Job sequence 42.", output)
        self.assertIn("Held stock 8 raw units across 1 resource types.", output)
        self.assertIn("Dropped Crafting Storage at block (-9, 128, 537).", output)
        self.assertIn("Saved player pickup target present.", output)
        self.assertNotIn("123456", output)
        self.assertNotIn("789012", output)
        self.assertEqual([(path.read_bytes(), path.stat().st_mtime_ns) for path in (region, external)], snapshot)

    def test_loose_item_idle_missing_and_ambiguous(self):
        mode = ("--loose-item",)
        self.check(2, "The world or entity region is missing.", mode)
        region = self.save_loose(drop(item()))
        region.write_bytes(bytes(8192))
        self.check(2, "No dropped Crafting Storage item found", mode)
        self.save_loose(drop(item(item_id="minecraft:stone")))
        self.check(2, "No dropped Crafting Storage item found", mode)
        self.save_loose(drop(item(), owner=None), *(drop(item(item_id=member)) for member in MEMBERS))
        output = self.check(0, "No saved AE2 job on the dropped Crafting Storage item", mode)
        self.assertIn("No saved player pickup target.", output)
        self.save_loose(drop(item()), drop(item(item_id="ae2:16k_crafting_storage")))
        self.check(2, "Multiple dropped Crafting Storage items", mode)
        self.save_loose(drop(item(count=2)))
        self.check(2, "Cannot verify a single loose Crafting Storage item", mode)

    def test_loose_non_storage_items_need_verified_jobs_and_keep_ambiguity(self):
        mode = ("--loose-item",)
        saved = job(0, ((LOG, 3),))
        plain = tuple(drop(item(item_id=member)) for member in MEMBERS)
        self.save_loose(*plain)
        self.check(2, "no other CPU job candidates", mode)
        for member, label in MEMBERS.items():
            with self.subTest(member=member):
                loaded = drop(item(saved, item_id=member, entity=member), owner=None)
                self.save_loose(loaded, *plain)
                output = self.check(1, "Saved AE2 job is return waiting.", mode)
                self.assertIn(f"Dropped {label} at block (-9, 128, 537).", output)
                self.assertIn("No saved player pickup target.", output)
                self.save_loose(loaded, drop(item()))
                self.check(2, "Multiple dropped AE2 CPU items", mode)

        member = "ae2:crafting_unit"
        malformed = drop(item((8, TOOL["JOB"], text("private malformed job")), item_id=member, entity=member))
        self.save_loose(malformed)
        output = self.check(2, "Cannot verify a saved AE2 job.", mode)
        self.assertNotIn("private malformed job", output)
        self.save_loose(malformed, drop(item(saved)))
        self.check(2, "Multiple dropped AE2 CPU items", mode)

    def test_loose_item_rejects_malformed_pickup_target(self):
        mode = ("--loose-item",)
        owners = (
            (8, "Owner", text("private invalid target")),
            (9, "Owner", nbt_list(3, *(struct.pack(">i", n) for n in (1, 2, 3, 4)))),
            *((11, "Owner", struct.pack(">" + "i" * (length + 1), length, *range(length)))
              for length in (0, 3, 5)),
        )
        for owner in owners:
            with self.subTest(tag=owner[0], size=len(owner[2])):
                self.save_loose(drop(item(job(0, ((LOG, 1),))), owner=owner))
                output = self.check(2, "pickup target has an invalid type or length", mode)
                self.assertNotIn("private invalid target", output)
                self.assertNotIn("123456", output)

    def test_loose_item_rejects_wrong_chunk_version_position_and_bad_data(self):
        mode = ("--loose-item",)
        for options in ({"version": 5140}, {"position": (-1, 32)}):
            self.save_loose(drop(item()), **options)
            self.check(2, "Check the dimension, coordinates and entity chunk data.", mode)
        self.check(2, "Check the dimension, coordinates and entity chunk data.",
                   (*mode, "--dimension", "minecraft:../overworld"))
        for pos in ((-16.01, 40, 530), (-3, float("nan"), 530), (-3, 530)):
            self.save_loose(drop(item(), pos=pos))
            self.check(2, "Check the dimension, coordinates and entity chunk data.", mode)
        path = self.save_loose(drop(item()))
        path.write_bytes(struct.pack(">I", 513) + bytes(8188))  # points beyond the header-only file
        self.check(2, "Check the dimension, coordinates and entity chunk data.", mode)
        path.write_bytes(bytes(41))
        self.check(2, "Check the dimension, coordinates and entity chunk data.", mode)
        self.save_loose(drop(item(job(0, ((LOG, 1),)), entity="ae2:16k_crafting_storage")))
        self.check(2, "Cannot verify a single loose Crafting Storage item", mode)
        self.save_loose(drop(item((8, TOOL["JOB"], text("private malformed data")))))
        output = self.check(2, "Cannot verify a saved AE2 job.", mode)
        self.assertNotIn("private malformed data", output)

    def test_item_location_modes_are_exclusive(self):
        loose = ("--loose-item",)
        stored = ("--container-slot", "0")
        cart = ("--hopper-cart-slot", "0")
        for args in (*loose, *stored), (*loose, *cart), (*stored, *cart):
            with self.subTest(args=args):
                with patch("sys.stderr", new_callable=StringIO), self.assertRaises(SystemExit) as error:
                    TOOL["main"]([str(self.world), *map(str, POS), *args])
                self.assertEqual(error.exception.code, 2)

    def test_hopper_cart_reads_saved_slots_at_exact_block_without_writing(self):
        loaded = job(0, ((LOG, 16),), fields=(number(4, "sequence", 42),))
        monitor = item(loaded, item_id="ae2:crafting_monitor", entity="ae2:crafting_monitor",
                       extra=(number(1, "Slot", 0),))
        idle_storage = item(extra=(number(1, "Slot", 4),))
        region = self.save_loose(hopper_cart(monitor, idle_storage),
                                 hopper_cart(idle_storage, pos=(-2.5, -17.25, 530.5)),
                                 hopper_cart(kind="minecraft:chest_minecart"), drop(item(loaded)),
                                 dimension="the_nether", external=True)
        paths = region, region.with_name("c.-1.33.mcc")
        before = [(path.read_bytes(), path.stat().st_mtime_ns) for path in paths]
        nether = ("--dimension", "minecraft:the_nether")
        output = self.check(1, "Saved AE2 job is return waiting.", ("--hopper-cart-slot", "0", *nether))
        self.assertIn("Job sequence 42.", output)
        self.assertIn("Held stock 16 raw units across 1 resource types.", output)
        self.assertIn("Hopper minecart at block (-3, -17, 530), slot 0.", output)
        self.assertNotIn("123456", output)
        self.assertNotIn("pickup target", output)
        self.check(0, "No saved AE2 job on the Crafting Storage item", ("--hopper-cart-slot", "4", *nether))
        self.assertEqual([(path.read_bytes(), path.stat().st_mtime_ns) for path in paths], before)

    def test_hopper_cart_rejects_missing_ambiguous_or_invalid_entities(self):
        mode = ("--hopper-cart-slot", "0")
        self.check(2, "The world or entity region is missing.", mode)
        self.save_loose(hopper_cart(kind="minecraft:chest_minecart"), hopper_cart(pos=(-3, -18, 530)))
        self.check(2, "No saved hopper minecart found", mode)
        storage = item(extra=(number(1, "Slot", 0),))
        self.save_loose(hopper_cart(storage), hopper_cart(pos=(-3, -17, 530)))
        self.check(2, "Multiple saved hopper minecarts found", mode)
        for pos in ((-16.01, -17, 530), (-3, float("nan"), 530), (-3, 530)):
            with self.subTest(pos=pos):
                self.save_loose(hopper_cart(storage), hopper_cart(pos=pos))
                self.check(2, "Check the dimension, coordinates and entity chunk data.", mode)
        self.save_loose(hopper_cart(storage), version=5140)
        self.check(2, "Check the dimension, coordinates and entity chunk data.", mode)

    def test_hopper_cart_rejects_invalid_slot_or_job(self):
        mode = ("--hopper-cart-slot", "0")
        storage = item(extra=(number(1, "Slot", 0),))
        cases = (
            hopper_cart(),
            hopper_cart(storage, storage),
            hopper_cart(storage, item(extra=(number(1, "Slot", 5),))),
            hopper_cart(item(extra=(number(3, "Slot", 0),))),
            hopper_cart(item(count=2, extra=(number(1, "Slot", 0),))),
            hopper_cart(item(item_id="ae2:crafting_unit", extra=(number(1, "Slot", 0),))),
            hopper_cart(storage, fields=((8, "LootTable", text("private:pending")),)),
            hopper_cart(storage, fields=((8, "Items", text("private ambiguous items")),)),
        )
        for index, cart in enumerate(cases):
            with self.subTest(case=index):
                self.save_loose(cart)
                output = self.check(2, "Cannot verify", mode)
                self.assertNotIn("private", output)
        malformed = item((8, TOOL["JOB"], text("private malformed job")), extra=(number(1, "Slot", 0),))
        self.save_loose(hopper_cart(malformed))
        output = self.check(2, "The job data is invalid or unsupported.", mode)
        self.assertNotIn("private malformed job", output)
        for slot in ("-1", "5"):
            self.check(2, "Hopper minecart slot must be between 0 and 4.", ("--hopper-cart-slot", slot))

    def test_cpu_item_waiting_to_return_materials(self):
        held = ((LOG, 15), (OUTPUT, 4))
        for block, slot in (("minecraft:barrel", 0), ("minecraft:chest", 26), ("minecraft:hopper", 4)):
            path = self.store(job(0, held, fields=(number(4, "sequence", 123384),)),
                              slot=slot, container=block)
            before = path.read_bytes(), path.stat().st_mtime_ns
            result = self.check(1, "Saved AE2 job is return waiting.", ("--container-slot", str(slot)))
            self.assertIn("Job sequence 123384.", result)
            self.assertIn("Held stock 19 raw units across 2 resource types.", result)
            self.assertEqual((path.read_bytes(), path.stat().st_mtime_ns), before)

    def test_container_slot_rejects_wrong_or_uncertain_stack(self):
        args = ("--container-slot", "0")
        self.store()
        self.check(0, "No saved AE2 job on the Crafting Storage item", args)
        for options in ({"duplicate": True}, {"slot": -1}, {"slot": 1}, {"count": 2},
                        {"entity": "ae2:16k_crafting_storage"}, {"container": "minecraft:furnace"}):
            self.store(job(0, ((LOG, 1),)), **options)
            self.check(2, "Cannot verify a single Crafting Storage item", args)
        self.store(slot=5, container="minecraft:hopper")
        self.check(2, "Cannot verify a single Crafting Storage item", ("--container-slot", "5"))
        self.store((8, "unknown", text("private")))
        self.check(2, "Cannot verify a single Crafting Storage item", args)
        self.store(job(1, ((LOG, 0),)))
        self.check(2, "Cannot verify a saved AE2 job", args)

    def test_container_slot_accepts_each_non_storage_member_with_a_saved_job(self):
        args = ("--container-slot", "0")
        for member in MEMBERS:
            with self.subTest(member=member):
                self.store(item_id=member)
                self.check(2, "Cannot verify a single Crafting Storage item or job-bearing CPU item", args)
                self.store(job(0, ((LOG, 1),)), item_id=member)
                self.check(1, "Saved AE2 job is return waiting.", args)
                self.store(job(0, ((LOG, 1),)), item_id=member, entity=CPU)
                self.check(2, "Cannot verify a single Crafting Storage item or job-bearing CPU item", args)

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
    def test_recovered_hopper_cart_job_from_dedicated_server(self):
        world = Path(QA) / "workshop-core-pair" / "mek-cart-fixture"
        status, lines = TOOL["check_cart_job"](world, "minecraft:overworld", (411, 225, 296), 0)
        self.assertEqual(status, 1)
        self.assertIn("Saved AE2 job is return waiting.", lines)
        self.assertIn("Job sequence 180508.", lines)
        self.assertIn("Held stock 16 raw units across 1 resource types.", lines)
        self.assertIn("Hopper minecart at block (411, 225, 296), slot 0.", lines)
        self.assertNotIn("target", " ".join(lines))
        for pos, slot in [((411, 225, 296), 1), ((411, 226, 296), 0)]:
            status, _ = TOOL["check_cart_job"](world, "minecraft:overworld", pos, slot)
            self.assertEqual(status, 2)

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
