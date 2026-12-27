"""Check the smelter validator and optionally inspect a closed Workshop save."""
from copy import deepcopy
import os
from pathlib import Path
import runpy
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
CHECK = runpy.run_path(str(ROOT / "integrations/automation/check_smelter.py"))


def stack(item, count):
    return {"Slot": 0, "id": f"minecraft:{item}", "count": count}


def item_route(source, target, item):
    settings = "10,0,w,single,1,-,ignored,first,off,off,off,-"
    gates = "off,off,off,off"
    return {
        "type": "item", "enabled": 1,
        "entries": f"{source},ext,{settings},minecraft:{item},{gates};{target},ins,{settings},{gates}",
    }


FIXTURE = {
    "channels": [
        item_route("3,222,-8,down", "6,222,-8,down", "raw_iron"),
        item_route("4,222,-8,down", "5,221,-8,east", "coal"),
        item_route("6,220,-8,up", "10,222,-8,down", "iron_ingot"),
        {"type": "energy", "enabled": 1,
         "entries": ("12,222,-8,down,ext,0,32,-,ignored,off,off,off,off;"
                     "14,222,-8,down,ins,0,32,-,ignored,off,off,off,off")},
    ],
    "items": {
        "raw": [stack("cobblestone", 9)], "fuel": [stack("charcoal", 3)],
        "furnace": [], "hopper": [], "barrel": [stack("iron_ingot", 8)], "furnator": [],
        "output": [stack("iron_ingot", 8)], "mirror": [stack("iron_ingot", 8)],
    },
    "frequencies": {"output": "public,271", "mirror": "public,271"},
    "energy": {"basic": 0, "starter": 48_000},
}


class WorkshopSmelterSave(unittest.TestCase):
    def test_completed_and_drained_output(self):
        CHECK["validate"](FIXTURE)
        state = deepcopy(FIXTURE)
        for chest in ("output", "mirror"):
            state["items"][chest] = []
        CHECK["validate"](state, ingots=0)
        with self.assertRaisesRegex(ValueError, "inventory at output"):
            CHECK["validate"](state)

    def test_changed_route_fails(self):
        changes = (
            (0, "enabled", 0), (1, "type", "fluid"),
            (1, "entries", FIXTURE["channels"][1]["entries"].replace("minecraft:coal", "minecraft:charcoal")),
            (2, "entries", FIXTURE["channels"][2]["entries"].replace("6,220,-8,up", "6,220,-8,down")),
            (3, "entries", FIXTURE["channels"][3]["entries"].replace("0,32", "0,64")),
        )
        for channel, field, value in changes:
            with self.subTest(channel=channel, field=field, value=value):
                state = deepcopy(FIXTURE)
                state["channels"][channel][field] = value
                with self.assertRaisesRegex(ValueError, "XNet"):
                    CHECK["validate"](state)

    def test_changed_saved_result_fails(self):
        changes = (
            ("items", "raw", [stack("cobblestone", 9), {**stack("raw_iron", 1), "Slot": 1}]),
            ("items", "fuel", []),
            ("items", "barrel", [stack("iron_ingot", 7)]),
            ("items", "hopper", [stack("iron_ingot", 1)]),
            ("items", "furnace", [stack("iron_ingot", 1)]),
            ("items", "mirror", [stack("iron_ingot", 7)]),
            ("items", "mirror", [{**stack("iron_ingot", 8), "Slot": 1}]),
            ("frequencies", "mirror", "public,272"),
            ("energy", "starter", 47_999),
        )
        for section, key, value in changes:
            with self.subTest(section=section, key=key, value=value):
                state = deepcopy(FIXTURE)
                state[section][key] = value
                with self.assertRaises(ValueError):
                    CHECK["validate"](state)

    def test_snapshot(self):
        entities = {}
        columns = {}
        for key, (pos, block) in CHECK["PARTS"].items():
            x, y, z = pos
            blocks = columns.setdefault((x // 16, z // 16), ["minecraft:air"] * 4096)
            blocks[(y % 16) * 256 + (z % 16) * 16 + x % 16] = block
            if key == "solar":
                continue
            data = entities[pos] = {"id": block}
            if key in FIXTURE["items"] and FIXTURE["items"][key]:
                data["Items"] = FIXTURE["items"][key]
            if key in FIXTURE["frequencies"]:
                data["frequency"] = FIXTURE["frequencies"][key]
        controller = entities[1, 222, -8]
        for index, channel in enumerate(FIXTURE["channels"]):
            controller[f"ch{index}.type"] = channel["type"]
            controller[f"ch{index}.enabled"] = channel["enabled"]
            controller[f"ch{index}"] = channel["entries"]
        entities[14, 221, -8]["energy"] = 48_000
        snapshot = CHECK["snapshot"]
        with patch.dict(snapshot.__globals__, chunks=lambda *_: [(key, key) for key in columns],
                        decode=lambda key: (*key, {13: {"block_states": columns[key]}}),
                        block_entities=lambda _: entities):
            self.assertEqual(snapshot(Path(".")), FIXTURE)
            del entities[15, 221, -4]
            with self.assertRaisesRegex(ValueError, "Missing dimstorage:dimensional_chest"):
                snapshot(Path("."))

    @unittest.skipUnless(os.environ.get("INFINITY_SMELTER_WORLD"), "local Workshop smelter save")
    def test_closed_world(self):
        CHECK["validate"](CHECK["snapshot"](Path(os.environ["INFINITY_SMELTER_WORLD"])))
