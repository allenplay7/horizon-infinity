"""Replay a paused job on a plain Crafting Unit through two mining attempts."""

from collections import Counter
from hashlib import sha256
from itertools import product
import json
import unittest

from test_workshop_core_pair import (
    BASE, CAPTURES, JOB, TESTS, UNIT, block_data, capture, cell_stock, held_stock, pattern_recipe,
    short_key, wood_value,
)


REPORT = json.loads((TESTS / "workshop-cpu-plain.json").read_bytes())
PICKUP = json.loads((TESTS / "workshop-cpu-pickup.json").read_bytes())
MEMBERS, PAUSED, VEIN, INCOMPLETE = (REPORT[k] for k in ("members", "paused_job", "vein_miner", "incomplete"))
PICK = "minecraft:stone_pickaxe"
WOOL = "minecraft:blue_wool"


def sample(stage):
    return capture("plain-" + stage)


def guest(frame):
    player, = frame["players"].values()
    return player


def slots(frame):
    inventory = guest(frame)["inventory"]
    return [item for item in inventory["hotbar"] + inventory["main"] if item.get("item")]


def pick_damage(frame):
    pick, = [item for item in slots(frame) if item["item"] == PICK]
    return pick["damage"]


def data(frame, role):
    return block_data(frame["data"][role])


class PlainCpuReceiptTests(unittest.TestCase):
    def test_formed_rectangle_anchors_to_the_plain_unit(self):
        self.assertEqual((REPORT["version"], REPORT["sha256"]), (PICKUP["version"], PICKUP["sha256"]))
        self.assertEqual(REPORT["drive_start"], PICKUP["finish"])
        axes = [sorted(set(axis)) for axis in zip(*MEMBERS.values())]
        self.assertEqual([len(axis) for axis in axes], [1, 2, 2])
        self.assertEqual(sorted(map(tuple, MEMBERS.values())), list(product(*axes)))
        self.assertEqual(MEMBERS["plain"], min(MEMBERS.values()))

    def test_one_order_and_the_recovered_idle_blocks_balance(self):
        self.assertEqual(wood_value(REPORT["drive_loaded"]), wood_value(PAUSED["held"]))
        self.assertEqual(wood_value(PAUSED["held"]), wood_value({PAUSED["output"]: PAUSED["remaining"]}))
        self.assertEqual(PAUSED["queued"], {"oak_planks": PAUSED["held"]["oak_log"], "chest": PAUSED["remaining"]})
        self.assertEqual(VEIN["planned"] - VEIN["broken"], 1)
        self.assertEqual(VEIN["broken"], VEIN["ordinary_units_dropped"])
        self.assertEqual(INCOMPLETE["ordinary_blocks_recovered"], {UNIT: VEIN["ordinary_units_dropped"], BASE: 1})


@unittest.skipUnless(CAPTURES, "requires private Workshop plain CPU captures")
class PlainCpuFixtureTests(unittest.TestCase):
    def test_guest_order_places_the_paused_job_on_the_formed_plain_anchor(self):
        archive = CAPTURES.parent / "ae2-v9.hmod"
        self.assertEqual(sha256(archive.read_bytes()).hexdigest(), REPORT["sha256"])
        start, loaded, paused = (sample(stage) for stage in ("start", "loaded", "paused"))
        self.assertEqual(cell_stock(data(start, "drive")), REPORT["drive_start"])
        self.assertEqual(cell_stock(data(loaded, "drive")), REPORT["drive_loaded"])
        first_inv = Counter(guest(start)["inventory"]["counts"])
        safe_chests = Counter({"minecraft:chest": REPORT["drive_start"]["chest"]})
        self.assertEqual(guest(loaded)["inventory"]["counts"], first_inv + safe_chests)
        self.assertEqual(guest(paused)["inventory"]["counts"], first_inv + safe_chests)
        self.assertEqual(set(paused["blocks"]) - {"drive"}, MEMBERS.keys())
        for role, coords in MEMBERS.items():
            self.assertIn("formed=true", loaded["blocks"][role][0])
            self.assertIn("formed=true", paused["blocks"][role][0])
            self.assertNotIn(JOB, data(loaded, role))
            entity = data(paused, role)
            self.assertEqual([entity[k] for k in "xyz"], coords)
            self.assertEqual(entity["id"], BASE if role == "base" else UNIT)
            self.assertEqual(JOB in entity, role == "plain")
        anchor = data(paused, "plain")
        job = anchor[JOB]
        self.assertEqual((job["sequence"], anchor["ae2_sequence"]), (PAUSED["sequence"],) * 2)
        self.assertEqual((job["paused"], short_key(job["output"]), job["remaining"]),
                         (1, PAUSED["output"], PAUSED["remaining"]))
        self.assertEqual(held_stock(job["inventory"]), PAUSED["held"])
        self.assertEqual({pattern_recipe(task["key"]): task["count"] for task in job["tasks"]}, PAUSED["queued"])
        self.assertEqual(len(job["work"]), PAUSED["in_flight"])
        self.assertEqual(cell_stock(data(paused, "drive")), {})

    def test_full_inventory_vein_mining_breaks_only_the_two_ordinary_units(self):
        paused, full, vein = (sample(stage) for stage in ("paused", "full", "vein"))
        self.assertEqual([len(slots(frame)) for frame in (full, vein)], [VEIN["occupied_slots"]] * 2)
        before = Counter(guest(paused)["inventory"]["counts"])
        self.assertEqual(guest(full)["inventory"]["counts"], before + Counter({WOOL: VEIN["filler_added"]}))
        self.assertEqual(data(full, "plain"), data(paused, "plain"))
        self.assertEqual(guest(full)["ground"]["entities"], [])
        self.assertEqual(full["result"]["keys"], ["Backquote"])
        self.assertEqual(full["result"]["target"]["block"]["pos"], MEMBERS["corner"])
        self.assertEqual(pick_damage(vein) - pick_damage(full), VEIN["pick_wear"])
        result = vein["result"]["mine"]
        self.assertEqual(result["pos"], MEMBERS["corner"])
        self.assertEqual(result["picked_up"], {})
        self.assertEqual(result["drops"], {UNIT: VEIN["ordinary_units_dropped"]})
        self.assertEqual(result["items_left_on_ground"], 1)
        logged = f'Shapeless broke {VEIN["broken"]} of {VEIN["planned"]} planned blocks'
        self.assertTrue(any(logged in line for line in vein["result"]["logs"]))
        dropped, = guest(vein)["ground"]["entities"]
        self.assertEqual(dropped["item"], {"item": UNIT, "count": VEIN["ordinary_units_dropped"]})
        for role in ("top", "corner"):
            self.assertEqual(vein["blocks"][role], ["minecraft:air"])
        for role in ("plain", "base"):
            self.assertIn("formed=true", vein["blocks"][role][0])
            self.assertEqual(data(vein, role), data(paused, role))
        self.assertEqual(guest(vein)["inventory"]["counts"], guest(full)["inventory"]["counts"])

    def test_direct_refusal_keeps_the_incomplete_plain_anchor_through_save(self):
        paused, vein, invalid, denied, saved = (sample(stage) for stage in ("paused", "vein", "invalid", "denied", "disk"))
        for frame in (paused, vein, invalid, denied):
            self.assertEqual(guest(frame)["state"]["gamemode"], "survival")
        self.assertEqual(invalid["result"]["pos"], MEMBERS["base"])
        self.assertEqual(invalid["result"]["picked_up"], {BASE: 1})
        self.assertEqual(pick_damage(invalid) - pick_damage(vein), INCOMPLETE["pick_wear_removing_storage"])
        before, after = (Counter(guest(frame)["inventory"]["counts"]) for frame in (vein, invalid))
        self.assertEqual(after - before, INCOMPLETE["ordinary_blocks_recovered"])
        self.assertEqual(before - after, {WOOL: INCOMPLETE["filler_removed"]})
        self.assertTrue(all("components" not in item for item in slots(invalid) if item["item"] in {BASE, UNIT}))
        self.assertEqual([len(slots(frame)) for frame in (invalid, denied)], [VEIN["occupied_slots"]] * 2)
        self.assertEqual(guest(denied)["inventory"], guest(invalid)["inventory"])
        self.assertEqual(pick_damage(denied) - pick_damage(invalid), INCOMPLETE["pick_wear_on_refusal"])
        result = denied["result"]
        self.assertEqual(result["pos"], MEMBERS["plain"])
        self.assertGreater(result["ticks"], 0)
        self.assertEqual(result["block_before"], result["block"])
        self.assertEqual((result["picked_up"], result["drops"], result["on_ground"]), ({}, {}, []))
        self.assertEqual(result["items_left_on_ground"], INCOMPLETE["drops_on_refusal"])
        self.assertIn("formed=false", denied["blocks"]["plain"][0])
        self.assertIn("busy=false", denied["blocks"]["plain"][0])
        self.assertEqual(guest(denied)["ground"]["entities"], [])
        self.assertEqual([data(frame, "plain") for frame in (invalid, denied)], [data(paused, "plain")] * 2)
        self.assertEqual(saved["data"]["plain"], data(paused, "plain"))
        self.assertEqual(saved["data"]["drive"], data(denied, "drive"))
        self.assertEqual(cell_stock(saved["data"]["drive"]), {})
        for role in ("base", "top", "corner"):
            self.assertEqual(denied["blocks"][role], ["minecraft:air"])
            self.assertEqual(saved["blocks"][role], "minecraft:air")
            self.assertIsNone(saved["data"][role])
