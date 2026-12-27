"""Check full-inventory CPU mining, including the ground drop and a hopper transfer."""
from collections import Counter
import json
from math import floor
import unittest

from test_workshop_carry import CELL, DATA, RUN, component, slot
from test_workshop_core_pair import (
    BASE, CAPTURES, JOB, TESTS, block_data, capture, cell_stock, held_stock, inventory, wood_value,
)

TRIAL = json.loads((TESTS / "workshop-cpu-drop.json").read_bytes())
FILLER = "minecraft:blue_wool"


def read(stage):
    return capture("overflow-" + stage)


class CpuDropTotals(unittest.TestCase):
    def test_each_return_funds_the_same_order(self):
        self.assertEqual(TRIAL["start"], RUN["finish"]["closed_drive"])
        self.assertEqual(TRIAL["miner_slots_occupied"], 36)
        finish = TRIAL["finish"]
        value = TRIAL["supplied_logs"] * 4
        for stage in ("paused", "running"):
            self.assertEqual(wood_value(TRIAL[stage]["held"]), value)
        self.assertEqual(wood_value(finish["crafted"]), value)
        self.assertEqual(Counter(TRIAL["start"]) + Counter(finish["crafted"]), finish["closed_drive"])
        self.assertEqual(finish["tick_targets"][-1], 20)


@unittest.skipUnless(CAPTURES, "requires local Workshop CPU drop captures")
class CpuDropCaptures(unittest.TestCase):
    def check_break(self, result, inv):
        slots = inv["hotbar"] + inv["main"]
        self.assertEqual(sum(bool(s.get("item")) for s in slots), TRIAL["miner_slots_occupied"])
        self.assertEqual(inv["counts"][FILLER], 33 * 64)
        self.assertEqual(inv["counts"]["minecraft:chest"], TRIAL["start"]["chest"])
        self.assertNotIn(BASE, inv["counts"])
        self.assertTrue(result["ok"])
        self.assertIn("busy=true", result["block_before"])
        self.assertEqual(result["block"], "minecraft:air")
        self.assertEqual((result["picked_up"], result["drops"], result["items_left_on_ground"]),
                         ({}, {BASE: 1}, 1))

    def check_ground(self, entities, stage):
        entity, = entities
        self.assertEqual((entity["item"]["item"], entity["item"]["count"]), (BASE, 1))
        self.assertEqual(list(map(floor, entity["pos"])), TRIAL[stage]["drop"])

    def check_cancelled(self, job, stage):
        self.assertEqual(job["sequence"], TRIAL[stage]["sequence"])
        self.assertEqual((job["remaining"], job["tasks"], job["work"]), (0, [], []))
        self.assertEqual(held_stock(job["inventory"]), TRIAL[stage]["held"])

    def test_saved_drop_and_pickup_with_one_slot(self):
        paused, broken, disk, restart, picked = map(read, ("paused", "break", "disk", "restart", "picked"))
        original = block_data(paused["cpu"])[JOB]
        self.assertEqual(original["paused"], 1)
        self.assertEqual(original["sequence"], TRIAL["paused"]["sequence"])
        self.assertEqual(held_stock(original["inventory"]), TRIAL["paused"]["held"])
        self.check_break(broken["extra"], broken["inventory"])
        for record in (broken, restart):
            self.check_ground(record["ground"], "paused")
            self.assertEqual(record["inventory"]["counts"], paused["inventory"]["counts"])
            self.assertEqual(block_data(record["drive"]), block_data(paused["drive"]))
        self.assertEqual((disk["block"], disk["code"], disk["job"]), (BASE, 1, original["sequence"]))
        self.assertEqual(disk["stock"], {s["key"]: s["count"] for s in original["inventory"]})
        self.assertEqual((disk["remaining"], disk["tasks"], disk["work"]), (0, {}, 0))
        self.assertFalse(picked["ground"])
        expected = Counter(restart["inventory"]["counts"]) - Counter({FILLER: 64})
        self.assertEqual(picked["inventory"]["counts"], expected + Counter({BASE: 1}))
        stack, = (s for s in picked["inventory"]["hotbar"] if s.get("item") == BASE)
        saved = component(stack)[DATA][JOB]
        self.check_cancelled(saved, "paused")
        for stage in ("blocked", "waited"):
            record = read(stage)
            self.assertEqual(record["inventory"]["counts"][CELL], 1)
            self.assertFalse(block_data(record["drive"]).get("Items"))
            self.assertEqual(block_data(record["cpu"])[JOB], saved)
        restored = read("returned")
        self.assertNotIn(JOB, block_data(restored["cpu"]))
        self.assertEqual(cell_stock(block_data(restored["drive"])), TRIAL["paused"]["held"])

    def test_second_guest_can_recover_the_running_order_through_a_hopper(self):
        before, mined, caught = map(read, ("pair-pre", "pair-mined", "pair-caught"))
        self.assertEqual(cell_stock(block_data(before["drive"])), TRIAL["paused"]["held"])
        self.check_break(mined["extra"], mined["players"][0]["inventory"])
        self.assertEqual(inventory(before), inventory(mined))
        for guest in mined["players"]:
            self.check_ground(guest["items"]["entities"], "running")
        miner, collector = inventory(mined)
        self.assertEqual(inventory(caught), [miner, collector + Counter({BASE: 1})])
        carried = component(slot(caught, 1, BASE))
        self.check_cancelled(carried[DATA][JOB], "running")
        for stage, source, empty in (("hopper-locked", "hopper", "barrel"),
                                     ("hopper-sent", "barrel", "hopper")):
            record = read(stage)
            self.assertFalse(any(BASE in inv for inv in inventory(record)))
            self.assertFalse(block_data(record["extra"][empty])["Items"])
            container = block_data(record["extra"][source])
            self.assertEqual([container[axis] for axis in "xyz"], TRIAL["running"][source])
            stored, = container["Items"]
            self.assertEqual((stored["id"], stored["count"], stored["components"]), (BASE, 1, carried))
        for stage in ("pair-caught", "hopper-locked", "hopper-sent", "pair-return"):
            self.assertFalse(any(p["items"]["entities"] for p in read(stage)["players"]))
        restored = read("pair-return")
        self.assertEqual(cell_stock(block_data(restored["drive"])), TRIAL["running"]["held"])
        self.assertNotIn(JOB, block_data(restored["cpu"]))

    def test_closed_save_has_exactly_the_combined_chests(self):
        made, finish, disk = map(read, ("pair-made", "finish", "disk-finish"))
        self.assertEqual(cell_stock(block_data(made["drive"])), TRIAL["finish"]["crafted"])
        self.assertEqual(inventory(made)[0]["minecraft:chest"], TRIAL["start"]["chest"])
        self.assertEqual(finish["extra"]["lock"], "minecraft:redstone_block")
        for key in ("cpu", "drive", "provider", "assembler"):
            live = block_data(finish[key])
            self.assertEqual(live, disk[",".join(str(live[axis]) for axis in "xyz")])
        self.assertEqual(cell_stock(disk["405,220,299"]), TRIAL["finish"]["closed_drive"])
        self.assertEqual(disk["406,220,299"]["ae2_sequence"], TRIAL["finish"]["sequence"])
        self.assertFalse(any(JOB in block for block in disk.values()))
        for key in ("408,220,301", "408,221,301"):
            self.assertFalse(disk[key]["Items"])
        for guest in finish["players"]:
            self.assertFalse(guest["items"]["entities"])
            self.assertFalse({BASE, CELL, FILLER, "minecraft:chest", "minecraft:oak_log",
                              "minecraft:oak_planks"}.intersection(guest["inventory"]["counts"]))


if __name__ == "__main__":
    unittest.main()
