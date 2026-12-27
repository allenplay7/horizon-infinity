"""Exercise the two Workshop CPU block removals against private captures if present."""
from collections import Counter
import json
import unittest

from test_workshop_core_pair import (
    BASE, CAPTURES, JOB, RECOVERY, TESTS, UNIT, block_data, capture, cell_stock, held_stock,
    inventory, screen_title, wood_value,
)

RUN = json.loads((TESTS / "workshop-carry.json").read_bytes())
CELL = "ae2:item_storage_cell_1k"
DATA = "minecraft:block_entity_data"


def read(stage):
    return capture("carry-" + stage)


def block(receipt, key):
    found, = (entry for entry in receipt["blocks"].values() if entry["id"] == key)
    return found


def slot(record, player, item):
    found, = (s for s in record["players"][player]["inventory"]["hotbar"] if s.get("item") == item)
    return found


def component(stack):
    return block_data("item has the following block data: " + stack["components"])


class WorkshopCarryTests(unittest.TestCase):
    def test_order_value_and_restored_items(self):
        original = RUN["start"]
        self.assertEqual(original, RECOVERY["storage_after_finish"])
        value = wood_value(original) + 4 * RUN["supplied_logs"]
        self.assertEqual(RUN["order_chests"] * 8, RUN["supplied_logs"] * 4)
        self.assertEqual(value, 488)
        self.assertEqual(wood_value(RUN["paused"]["held"]), value - wood_value(original))
        paused, active = RUN["paused"], RUN["running"]
        self.assertEqual(Counter(paused["held"]) + Counter(original), paused["returned"])
        self.assertEqual(Counter(active["held_at_break"]) + Counter(original), active["returned"])
        self.assertEqual(wood_value(active["returned"]), value)
        self.assertEqual(RUN["finish"]["closed_drive"], {"chest": original["chest"] + RUN["order_chests"]})
        self.assertEqual(wood_value(RUN["finish"]["closed_drive"]), value)
        self.assertEqual((RUN["finish"]["target_tps"], RUN["finish"]["restored_tps"]), (60, 20))


@unittest.skipUnless(CAPTURES, "requires the private two-guest storage block captures")
class WorkshopCarryFixtures(unittest.TestCase):
    def assert_no_drops(self, record):
        self.assertEqual(len(record["players"]), 2)
        for guest in record["players"]:
            self.assertEqual(guest["state"]["gamemode"], "survival")
            self.assertEqual(guest["items"]["entities"], [])
            self.assertIsNone(guest["screen"].get("carried"))

    def test_pause_and_mine_with_a_second_player_watching(self):
        start, plan, paused, broken = map(read, ("start", "plan", "paused", "broken"))
        for stage in (start, plan, paused, broken):
            self.assert_no_drops(stage)
        self.assertEqual(cell_stock(block_data(start["drive"])), RUN["start"])
        self.assertEqual(cell_stock(block_data(plan["drive"])), {"oak_log": RUN["supplied_logs"]})
        self.assertEqual(inventory(plan)[0]["minecraft:chest"], RUN["start"]["chest"])
        self.assertEqual(inventory(start), inventory(paused))
        cpu = block_data(paused["cpu"])
        job = cpu[JOB]
        self.assertEqual(job["sequence"], cpu["ae2_sequence"])
        self.assertEqual((job["remaining"], job["paused"], job["work"]), (RUN["order_chests"], 1, []))
        self.assertEqual(held_stock(job["inventory"]), RUN["paused"]["held"])
        self.assertEqual(cell_stock(block_data(paused["drive"])), RUN["start"])
        self.assertEqual(block_data(broken["drive"]), block_data(paused["drive"]))
        for record in (paused, broken):
            self.assertEqual(screen_title(record["players"][1]), "Crafting Unit")
        result = broken["extra"]["result"]
        self.assertTrue(result["ok"])
        self.assertEqual(result["block_before"].partition("[")[0], BASE)
        self.assertEqual(result["picked_up"], {BASE: 1})
        self.assertEqual((result["drops"], result["items_left_on_ground"]), ({}, 0))
        self.assertEqual(broken["extra"]["views"]["base"], ["minecraft:air"] * 2)
        self.assertEqual(inventory(broken), [inventory(paused)[0] + Counter({BASE: 1}), inventory(paused)[1]])
        self.assertEqual(slot(broken, 0, "minecraft:stone_pickaxe")["damage"],
                         slot(paused, 0, "minecraft:stone_pickaxe")["damage"] + 1)

    def test_carry_and_transfer_across_the_first_restart(self):
        paused, broken, joined, barrel, handoff = map(read, ("paused", "broken", "rejoin-item", "barrel", "handoff"))
        disk = read("disk-item")
        self.assertFalse(any(b["id"] == BASE for b in disk["blocks"].values()))
        self.assertNotIn(JOB, block(disk, UNIT))
        self.assertEqual(block(disk, "ae2:drive"), block_data(broken["drive"]))
        self.assertEqual([p["inventory"] for p in joined["players"]],
                         [p["inventory"] for p in broken["players"]])
        original = block_data(paused["cpu"])[JOB]
        cancelled = {**original, "remaining": 0, "tasks": [], "work": []}
        del cancelled["paused"]
        expected = {DATA: {"id": BASE, JOB: cancelled}}
        saved, = [s for inv in disk["players"].values() for s in inv if s["id"] == BASE]
        self.assertIn(saved, disk["players"]["west"])
        self.assertEqual((saved["count"], saved["components"]), (1, expected))
        self.assertEqual(component(slot(joined, 0, BASE)), expected)
        stored, = block_data(barrel["extra"])["Items"]
        self.assertEqual((stored["id"], stored["count"], stored["components"]), (BASE, 1, expected))
        self.assertEqual(inventory(barrel), inventory(paused))
        self.assertFalse(block_data(handoff["extra"]).get("Items"))
        self.assertEqual(component(slot(handoff, 1, BASE)), expected)
        self.assertEqual(component(slot(handoff, 0, CELL)), block_data(paused["drive"])["Items"][0]["components"])
        self.assertEqual(inventory(handoff), [inventory(paused)[0] + Counter({CELL: 1}),
                                              inventory(paused)[1] + Counter({BASE: 1})])
        for stage in (joined, barrel, handoff):
            self.assert_no_drops(stage)

    def test_place_without_a_cell_then_restart_with_returns_pending(self):
        handoff, blocked, joined = map(read, ("handoff", "blocked", "rejoin-blocked"))
        disk = read("disk-blocked")
        self.assertEqual(blocked["extra"]["result"]["inventory_change"], {BASE: -1})
        self.assertEqual(inventory(blocked), [inventory(handoff)[0], inventory(handoff)[1] - Counter({BASE: 1})])
        self.assertEqual([p["inventory"] for p in joined["players"]],
                         [p["inventory"] for p in blocked["players"]])
        self.assertEqual(block(disk, BASE)[JOB], component(slot(handoff, 1, BASE))[DATA][JOB])
        self.assertFalse(block(disk, "ae2:drive").get("Items"))
        self.assertFalse(any(s["id"] == BASE for inv in disk["players"].values() for s in inv))
        for stage in (blocked, joined):
            self.assert_no_drops(stage)
            self.assertEqual(block_data(stage["cpu"]), block(disk, BASE))
            self.assertEqual(block_data(stage["drive"]), block(disk, "ae2:drive"))

        cell, = [s for s in disk["players"]["west"] if s["id"] == CELL]
        self.assertEqual(cell["components"], component(slot(handoff, 0, CELL)))
        returned = read("returned")
        self.assert_no_drops(returned)
        self.assertNotIn(JOB, block_data(returned["cpu"]))
        self.assertEqual(cell_stock(block_data(returned["drive"])), RUN["paused"]["returned"])
        self.assertEqual(inventory(returned), inventory(read("start")))

    def test_active_order_interrupted_during_plank_production(self):
        plan, progress, broken, placed = map(read, ("active-plan", "active-progress", "active-broken", "active-returned"))
        for record in (plan, broken, placed):
            self.assert_no_drops(record)
        self.assertEqual(cell_stock(block_data(plan["drive"])), RUN["paused"]["returned"])
        job = block_data(progress["cpu"])[JOB]
        self.assertEqual(held_stock(job["inventory"]), RUN["paused"]["held"])
        self.assertEqual(job["remaining"], RUN["order_chests"])
        self.assertFalse(job.get("paused"))
        self.assertEqual(len(job["work"]), 1)
        self.assertGreater(job["sequence"], block_data(read("paused")["cpu"])[JOB]["sequence"])
        last = block_data(next(v for v in reversed(progress["during"]) if JOB in v))[JOB]
        expected = RUN["running"]["held_at_break"]
        self.assertEqual(held_stock(last["inventory"]), expected)
        self.assertEqual(last["sequence"], job["sequence"])
        self.assertEqual(len(last["work"]), 1)
        self.assertEqual(progress["result"]["picked_up"], {BASE: 1})
        self.assertEqual(progress["result"]["items_left_on_ground"], 0)
        self.assertEqual(inventory(broken), [inventory(plan)[0], inventory(plan)[1] + Counter({BASE: 1})])
        self.assertEqual(slot(broken, 1, "minecraft:stone_pickaxe")["damage"],
                         slot(plan, 1, "minecraft:stone_pickaxe")["damage"] + 1)
        carried = component(slot(broken, 1, BASE))[DATA][JOB]
        self.assertEqual(held_stock(carried["inventory"]), expected)
        self.assertEqual((carried["sequence"], carried["remaining"], carried["tasks"], carried["work"]),
                         (job["sequence"], 0, [], []))
        self.assertEqual(cell_stock(block_data(broken["drive"])), RUN["start"])
        self.assertEqual(placed["extra"]["result"]["inventory_change"], {BASE: -1})
        self.assertEqual(inventory(placed), inventory(plan))
        self.assertNotIn(JOB, block_data(placed["cpu"]))
        self.assertEqual(cell_stock(block_data(placed["drive"])), RUN["running"]["returned"])

    def test_fresh_order_finishes_with_only_the_returned_materials(self):
        finished, disk = read("finished"), read("disk-finished")
        self.assert_no_drops(finished)
        self.assertEqual(inventory(finished), inventory(read("start")))
        previous = component(slot(read("active-broken"), 1, BASE))[DATA][JOB]
        job = block_data(finished["extra"]["start"])[JOB]
        self.assertGreater(job["sequence"], previous["sequence"])
        self.assertEqual(job["remaining"], RUN["order_chests"])
        for key, target in (("fast", "target_tps"), ("after", "restored_tps")):
            self.assertIn(f'Target tick rate: {RUN["finish"][target]}.0 per second', finished["extra"]["speed"][key])
        self.assertEqual(cell_stock(block(disk, "ae2:drive")), RUN["finish"]["closed_drive"])
        for key in ("cpu", "drive", "provider", "assembler"):
            expected = block_data(finished[key])
            self.assertEqual(block(disk, expected["id"]), expected)
        self.assertEqual(block(disk, BASE)["ae2_sequence"], job["sequence"])
        self.assertNotIn(JOB, block(disk, BASE))
        self.assertEqual(block(disk, "ae2:pattern_provider"), block_data(read("start")["provider"]))
        for index, role in enumerate(("west", "east")):
            counts = Counter()
            for item in disk["players"][role]:
                counts[item["id"]] += item["count"]
            self.assertEqual(counts, inventory(finished)[index])


if __name__ == "__main__":
    unittest.main()
