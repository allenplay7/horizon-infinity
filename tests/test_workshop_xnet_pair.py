"""Check the paired XNet verifier and optionally inspect a closed Workshop save."""
import json
import os
from pathlib import Path
import runpy
import unittest


ROOT = Path(__file__).resolve().parents[1]
CHECK = runpy.run_path(str(ROOT / "integrations/automation/check_xnet_pair.py"))
COPPER = "minecraft:copper_ingot"
STONE = "minecraft:stone"


def stack(item, count, slot=0):
    return {"id": item, "count": count, "Slot": slot}


def fixture(blocked=False):
    shared = (23, 24, 23, 24)
    earlier = (24, 9, 10, 23, 17, 14, 17, 16)
    drain = (0, 17, 17, 0, 10, 9, 9, 8)
    store = {}
    endpoints = []
    for index in range(8):
        frequency = f"public,{4310 + index // 2}"
        copper = shared[index // 2]
        store[frequency] = [stack(COPPER, copper)] if blocked else []
        output = [stack(COPPER, 64), *(stack(STONE, 64, slot) for slot in range(1, 27))]
        if not blocked and index in (1, 2, 4, 7):
            output[1] = stack(COPPER, copper, 1)
        endpoints.append({
            "controller": {"ch0": CHECK["layout"](index)[2], "ch0.type": "item", "ch0.enabled": 1},
            "chest": {"frequency": frequency, "uid": 100 + index, "Items": store[frequency].copy()},
            "hopper": {},
            "named": {},
            "earlier": {"Items": [stack(COPPER, earlier[index])]},
            "drain": {"Items": [stack(COPPER, drain[index])] if drain[index] else []},
            "output": {"Items": output},
        })
    if not blocked:
        endpoints[0]["named"]["Items"] = [
            stack(COPPER, 11) | {"components": {"minecraft:custom_name": "Transit"}}]
        endpoints[2]["named"]["Items"] = [
            stack("minecraft:diamond_pickaxe", 1) | {
                "components": {"minecraft:custom_name": "Quarry", "minecraft:damage": 81}}]
    return {"store": store, "endpoints": endpoints}


class WorkshopXNetPairSave(unittest.TestCase):
    def test_transfer_record_balances_each_channel(self):
        record = json.loads((ROOT / "tests/workshop-xnet-pair.json").read_bytes())
        self.assertEqual(sum(record["initial_copper_per_channel"]), 50)
        for trial in ("last_item_staggered", "last_item_aligned"):
            self.assertEqual(len(record[trial]), 4)
            for pair in record[trial]:
                self.assertIn(pair, ([1, 0], [0, 1]))
        self.assertEqual(len(record["channels"]), 4)
        for j, row in enumerate(record["channels"]):
            self.assertEqual(row["channel"], 4310 + j)
            sides = slice(2 * j, 2 * j + 2)
            self.assertEqual(row["earlier"], list(CHECK["EARLIER_OUTPUT"][sides] + CHECK["DRAIN_OUTPUT"][sides]))
            self.assertEqual(sum(row["earlier"]), 50)
            self.assertEqual(row["blocked"], [64, 64])
            self.assertEqual(row["waiting"], CHECK["SHARED"][j])
            expected = sum(row["prefilled"]) + row["input"]
            self.assertEqual(sum(row["blocked"]) + row["waiting"], expected)
            self.assertEqual(sum(row["released"]), expected)
            for side in range(2):
                added = row["waiting"] if (2 * j + side) in CHECK["OPENED"] else 0
                self.assertEqual(row["released"][side], 64 + added)

    def test_checkpoints(self):
        CHECK["validate"](fixture())
        CHECK["validate"](fixture(blocked=True), blocked=True)
        with self.assertRaisesRegex(ValueError, "shared inventory"):
            CHECK["validate"](fixture(blocked=True))

    def test_route_coordinates_across_dimensions(self):
        dimension, parts, route = CHECK["layout"](7)
        self.assertEqual(dimension, "minecraft:the_nether")
        self.assertEqual(parts["chest"][0], (86, 119, 45))
        self.assertEqual(parts["earlier"][0], (88, 119, 45))
        self.assertTrue(route.startswith("86,120,45,down,ext,10,0,w,stack,"))
        self.assertIn(";87,120,45,down,ins,10,0,w,single,", route)

    def test_named_tool_damage_and_duplicates(self):
        state = fixture()
        tool = state["endpoints"][2]["named"]["Items"]
        tool[0]["components"]["minecraft:damage"] = 0
        with self.assertRaisesRegex(ValueError, "named cargo"):
            CHECK["validate"](state)
        tool[0]["components"]["minecraft:damage"] = 81
        state["endpoints"][3]["named"]["Items"] = tool
        with self.assertRaisesRegex(ValueError, "named cargo"):
            CHECK["validate"](state)

    def test_mutations_fail(self):
        changes = (
            ("controller", "ch0.enabled", 0, "XNet stack route"),
            ("controller", "ch0", CHECK["layout"](0)[2].replace(COPPER, STONE), "XNet stack route"),
            ("chest", "uid", 101, "chest identity"),
            ("chest", "Items", [stack(COPPER, 1)], "differs from backing store"),
            ("hopper", "Items", [stack(COPPER, 1)], "hopper inventory"),
            ("earlier", "Items", [stack(COPPER, 23)], "earlier inventory"),
            ("drain", "Items", [stack(COPPER, 1)], "drain inventory"),
            ("output", "Items", [], "capacity-test output"),
            ("named", "Items", [stack(COPPER, 11)], "named cargo"),
        )
        for name, field, value, error in changes:
            with self.subTest(name=name, field=field):
                state = fixture()
                state["endpoints"][0][name][field] = value
                with self.assertRaisesRegex(ValueError, error):
                    CHECK["validate"](state)

    @unittest.skipUnless(os.environ.get("INFINITY_XNET_PAIR_WORLD"), "local Workshop XNet pair save")
    def test_closed_world(self):
        world = Path(os.environ["INFINITY_XNET_PAIR_WORLD"])
        CHECK["validate"](CHECK["snapshot"](world))
