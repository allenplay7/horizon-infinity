"""Check the shared AE2 inventory and both orders before and after a solo restart."""
import json
import os
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "integrations/materials"))
from horizon_chunks import block_entities, chunks

WORLD = os.getenv("INFINITY_WIRELESS_WORLD")
DATA = json.loads((ROOT / "tests/workshop-wireless.json").read_bytes())
A, B = "102,-101", "103,-100"
LOG, PLANK, CHEST = ("minecraft:" + name + "|0|0|" for name in ("oak_log", "oak_planks", "chest"))


def cell(line):
    drive, = line["101,-100"]["Items"]
    assert drive["id"] == "ae2:item_storage_cell_1k"
    content = drive["components"]["minecraft:custom_data"]["ae2:cell"]
    return sorted(zip(content["k"], content["a"], strict=True))


class WirelessTests(unittest.TestCase):
    def test_charge_and_range_trial(self):
        self.assertEqual(DATA["charger_samples"], [2400, 20800])
        # Deposit, denied withdrawal, boosted withdrawal, return, JEI view, reservations.
        self.assertEqual(DATA["stored_logs"], [96, 96, 32, 96, 96, 8])
        self.assertEqual(DATA["pending"]["101,-99"]["Items"],
                         [{"Slot": 0, "id": "ae2:wireless_booster", "count": 4}])

    def test_wireless_jei_recipe_transfer(self):
        transfer = DATA["transfer"]
        full = {"chest": 12, "oak_log": 8, "oak_planks": 256}
        handheld = [0, "ae2:wireless_crafting_terminal", 1]
        # Initial, missing input, single, returned, denied, shift, returned, wired checks.
        self.assertEqual(transfer["cell"], [full, full, full | {"oak_log": 7}, full, full,
                                           {"chest": 12, "oak_planks": 256}, full, full, full])
        for key, quantity in (("wire-ok", 1), ("denied", 0), ("boostrecipe", 8)):
            slots = [handheld]
            if quantity:
                slots.extend([[336, "minecraft:oak_log", quantity], [345, "minecraft:oak_planks", 4]])
            self.assertEqual(transfer["menus"][key], slots)

    def test_two_assemblers_overlap(self):
        events = DATA["parallel"]
        self.assertEqual(set(events), {"104,-101", "105,-100"})
        self.assertCountEqual([job["cpu"] for job in events.values()], [A, B])
        start = max(job["start"] for job in events.values())
        stop = min(job["end"] for job in events.values())
        self.assertGreater(stop, start)
        for machine, event in events.items():
            x, z = map(int, event["cpu"].split(","))
            self.assertEqual(DATA["pending"][machine]["ae2_crafting_cpu"], [x, 220, z])

    def test_reserved_materials(self):
        line = DATA["pending"]
        self.assertEqual(cell(line), [(LOG, 8)])
        for key, result, count, budget, tasks in (
                (A, PLANK, 256, 64, [56]), (B, CHEST, 12, 24, [23, 12])):
            job = line[key]["ae2_crafting_job"]
            self.assertEqual(job["sequence"], line[key]["ae2_sequence"])
            self.assertEqual((job["output"], job["remaining"]), (result, count))
            held = {row["key"]: row["count"] for row in job["inventory"]}
            self.assertEqual(held[LOG] * 4 + held[PLANK], budget * 4)
            self.assertEqual([t["count"] for t in job["tasks"]], tasks)

    def check_result(self, line):
        for key in A, B:
            self.assertNotIn("ae2_crafting_job", line[key])
            self.assertEqual(line[key]["ae2_sequence"], DATA["pending"][key]["ae2_sequence"])
        self.assertEqual(cell(line), sorted([(LOG, 8), (PLANK, 256), (CHEST, 12)]))
        output = dict(cell(line))
        self.assertEqual(output[LOG] * 4 + output[PLANK] + output[CHEST] * 8,
                         DATA["stored_logs"][0] * 4)
        self.assertEqual(line["101,-99"]["Items"], DATA["pending"]["101,-99"]["Items"])
        for key in "104,-101", "105,-100":
            self.assertFalse(line[key].get("Items"))

    def test_reopened(self):
        self.check_result(DATA["finished"])

    @unittest.skipUnless(WORLD, "needs the stopped Workshop wireless test world")
    def test_installed_world(self):
        for key, raw in chunks(Path(WORLD), "minecraft:overworld"):
            if key == (6, -7):
                entities = block_entities(raw)
                self.check_result({f"{x},{z}": v for (x, y, z), v in entities.items() if y == 220})
                return
        self.fail("Missing wireless test chunk")


PAIR = json.loads((ROOT / "tests/workshop-wireless-pair.json").read_bytes())
PAIR_WORLD = os.getenv("INFINITY_WIRELESS_PAIR_WORLD")


class WirelessPairTests(unittest.TestCase):
    def test_server_material_balance(self):
        worth = {"oak_log": 4, "oak_planks": 1, "chest": 8}
        for name, state in PAIR.items():
            with self.subTest(name=name):
                value = sum(worth[k] * n for k, n in state["storage"].items())
                for player in state["players"]:
                    value += sum(worth[k] * n for k, n in player["inventory"].values())
                    value += sum(worth[k] for k in player["grid"].values())
                    self.assertGreater(player["battery"], 0)
                # Four existing planks and one log initially, then two additional logs.
                expected = 8 if name in ("open", "loaded", "one", "first-request", "first-output") else 16
                self.assertEqual(value, expected)

    def test_synced_menus(self):
        for name, state in PAIR.items():
            if name in ("open", "rejoined"):
                continue  # initial menu and inventory packets arrived separately
            for i, guest in enumerate(state["players"]):
                with self.subTest(stage=name, guest=i):
                    menu = guest["inventory"] | {"2": ["ae2:wireless_crafting_terminal", 1]}
                    if state["storage"]:
                        menu["300"] = [next(iter(state["storage"])), 1]
                    grid = guest["grid"]
                    for slot, item in grid.items():
                        menu[str(336 + int(slot))] = [item, 1]
                    if grid:
                        menu["345"] = ["oak_planks", 4] if grid == {"0": "oak_log"} else ["chest", 1]
                    self.assertEqual(guest["menu"], menu)

    def test_transfer_and_reconnection(self):
        def grids(key):
            return [p["grid"] for p in PAIR[key]["players"]]

        log = {"0": "oak_log"}
        chest = {str(i): "oak_planks" for i in range(9) if i != 4}
        self.assertEqual(grids("first-request"), [{}, log])
        self.assertEqual(grids("second-request"), [log, log])
        self.assertEqual(PAIR["sixteen"]["storage"], {"oak_planks": 16})
        self.assertEqual(grids("chest-grid"), [chest, chest])
        for key in ("separate", "rejoined", "restored"):
            self.assertEqual(grids(key), [{}, chest])
            self.assertEqual(PAIR[key]["players"][0]["inventory"], {"0": ["chest", 1]})
        self.assertEqual(PAIR["stored"]["storage"], {"chest": 2})
        self.assertEqual(grids("stored"), [{}, {}])

    @unittest.skipUnless(PAIR_WORLD, "needs the stopped wireless multiplayer test world")
    def test_persisted_chests(self):
        for key, raw in chunks(Path(PAIR_WORLD), "minecraft:overworld"):
            if key == (23, 18):
                entities = block_entities(raw)
                self.assertEqual(entities[372, 220, 299]["id"], "ae2:wireless_access_point")
                stack, = entities[371, 220, 299]["Items"]
                cell_data = stack["components"]["minecraft:custom_data"]["ae2:cell"]
                self.assertEqual(list(cell_data["a"]), [2])
                self.assertEqual(cell_data["k"], [CHEST])
                return
        self.fail("Missing wireless multiplayer test chunk")
