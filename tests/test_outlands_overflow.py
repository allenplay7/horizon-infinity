"""Check recorded two-guest inventory overflow and optional stopped Outlands captures."""
import ast
from collections import Counter
import json
import os
from pathlib import Path
import re
import unittest

REPORT = json.loads(Path(__file__).with_name("outlands-overflow.json").read_bytes())
FIXTURE = os.getenv("INFINITY_OUTLANDS_CPU_DIR")
INVENTORY_SLOTS = REPORT["player_inventory_slots"]
RECOVERY = REPORT["recovery"]


def read_fixture(name):
    return json.loads((Path(FIXTURE) / f"{name}.json").read_bytes())


def total(rows):
    counts = Counter()
    for row in rows:
        counts.update(row)
    return counts


def item_counts(counts):
    return Counter({item.removeprefix("minecraft:"): count for item, count in counts.items()})


def client_slots(capture):
    inventory = capture["inventory"]
    return {row["slot"]: row for row in (*inventory["hotbar"], *inventory["main"])}


def filled_slots(capture):
    return sum(row.get("item") is not None for row in client_slots(capture).values())


def slot_counts(capture):
    counts = Counter()
    for row in client_slots(capture).values():
        if row.get("item") is not None:
            counts[row["item"].removeprefix("minecraft:")] += row["count"]
    return counts


def catch_contents(rows):
    lanes = {}
    for position, data in rows.items():
        x, y, z = ast.literal_eval(position)
        counts = Counter()
        if isinstance(data, str):
            payload = data.split(" has the following block data: ", 1)[1]
            stacks = re.findall(r'\{count: (\d+), Slot: \d+b, id: "([^"]+)"\}', payload)
            if len(stacks) != payload.count("{"):
                raise ValueError("Unexpected hopper or barrel item data")
            for count, item in stacks:
                counts[item.removeprefix("minecraft:")] += int(count)
        else:
            if (data["x"], data["y"], data["z"]) != (x, y, z):
                raise ValueError("Hopper or barrel position differs from its capture key")
            for stack in data.get("Items", []):
                counts[stack["id"].removeprefix("minecraft:")] += stack["count"]
        lanes.setdefault((x, z), {})[y] = (counts, data)

    out = {"barrels": [], "hoppers": []}
    for column in sorted(lanes):
        barrel, hopper = sorted(lanes[column])
        if hopper != barrel + 1:
            raise ValueError("Expected a hopper one block above each barrel")
        for group, height, block in (("barrels", barrel, "minecraft:barrel"),
                                     ("hoppers", hopper, "minecraft:hopper")):
            counts, data = lanes[column][height]
            if isinstance(data, dict) and data["id"] != block:
                raise ValueError("Unexpected block in the overflow catch")
            out[group].append(dict(counts))
    return out


class OutlandsOverflowTests(unittest.TestCase):
    def test_recorded_close_and_restart_conserve_both_spills(self):
        closes = REPORT["closes"]
        self.assertEqual([sample["free_slots"] for sample in closes], [1, 0])
        self.assertEqual([sample["cursor"]["from_slot"] for sample in closes], [6, 7])
        self.assertEqual([sample["grid"]["from_slot"] for sample in closes], [23, 24])
        for sample in closes:
            self.assertEqual(sample["grid"]["grid_slot"], 100)
            self.assertEqual({sample["cursor"]["item"]: sample["cursor"]["count"],
                              sample["grid"]["item"]: sample["grid"]["count"]},
                             {"cobblestone": 64, "sandstone": 64})
            self.assertEqual(total((sample["returned_to_inventory"], sample["overflow"])),
                             {"cobblestone": 64, "sandstone": 64})
        first, stopped, restarted = (REPORT["catch"][phase] for phase in ("first_drain", "stopped", "restarted"))
        for capture in (first, stopped, restarted):
            self.assertEqual([len(capture[part]) for part in ("barrels", "hoppers")], [REPORT["catch_lanes"]] * 2)
        self.assertEqual(total(first["barrels"]), {"sandstone": 64})
        self.assertFalse(total(first["hoppers"]))
        self.assertEqual(sum(total(stopped["hoppers"]).values()), 121)
        self.assertEqual(sum(total(stopped["barrels"]).values()), 71)
        spilled = total(sample["overflow"] for sample in closes)
        self.assertEqual(total(stopped["barrels"] + stopped["hoppers"]), spilled)
        self.assertFalse(total(restarted["hoppers"]))
        self.assertEqual(total(restarted["barrels"]), spilled)
        self.assertEqual(total(restarted["barrels"]), RECOVERY["west_withdrew_from_catch"])


@unittest.skipUnless(FIXTURE, "requires the private Outlands hopper overflow captures")
class OutlandsOverflowFixtureTests(unittest.TestCase):
    def test_controlled_cursor_and_grid_closes(self):
        captures = {phase: read_fixture(f"trip-carry-W-{phase}")
                    for phase in ("safe", "hopper-open", "hopper-close", "packed", "spilled")}
        for phase, before, after, expected in (
            ("hopper-open", "safe", "hopper-close", REPORT["closes"][0]),
            ("packed", "hopper-close", "spilled", REPORT["closes"][1]),
        ):
            with self.subTest(phase=phase):
                sample, closed = captures[phase], captures[after]
                start_slots = client_slots(captures[before])
                self.assertEqual(filled_slots(sample), INVENTORY_SLOTS - expected["free_slots"])
                self.assertEqual(sample["screen"]["craft_size"], 2)
                for source in ("cursor", "grid"):
                    stack = expected[source]
                    original = start_slots[stack["from_slot"]]
                    self.assertEqual((original["item"], original["count"]),
                                     ("minecraft:" + stack["item"], stack["count"]))
                cursor = {"item": "minecraft:" + expected["cursor"]["item"], "count": expected["cursor"]["count"]}
                self.assertEqual(sample["screen"]["carried"], cursor)
                self.assertEqual(sample["inventory"]["carried"], cursor)
                grid, = [row for row in sample["screen"]["slots"] if row["slot"] == expected["grid"]["grid_slot"]]
                self.assertEqual((grid["item"], grid["count"]),
                                 ("minecraft:" + expected["grid"]["item"], expected["grid"]["count"]))
                for slot, material in expected["operator_filled_slots"].items():
                    supplied = client_slots(sample)[int(slot)]
                    self.assertEqual((supplied["item"], supplied["count"]), ("minecraft:" + material, 64))
                self.assertEqual(closed["screen"]["screen"], "playing")
                self.assertIsNone(closed["inventory"]["carried"])
                self.assertFalse(closed["items"])
                self.assertEqual(filled_slots(closed), INVENTORY_SLOTS)
                # Controller totals include the cursor, so compare just the inventory slots.
                self.assertEqual(slot_counts(closed),
                                 slot_counts(sample) + Counter(expected["returned_to_inventory"]))

    def test_stopped_hoppers_empty_into_the_same_barrels_after_restart(self):
        for phase, file in (("first_drain", "carry-first64"), ("stopped", "carry-restart-disk"),
                            ("restarted", "carry-complete")):
            with self.subTest(phase=phase):
                self.assertEqual(catch_contents(read_fixture(file)), REPORT["catch"][phase])

    def test_guest_slots_and_xp_survive_restart_and_cleanup(self):
        phases = ("carry-start", "full", "queue", "queueback", "retrieved", "restored", "reset")
        counts = {}
        for guest, prefix in (("west", "W"), ("east", "E")):
            with self.subTest(guest=guest):
                captures = {phase: read_fixture(f"trip-{prefix}-{phase}") for phase in phases}
                expected = REPORT["guests"][guest]
                counts[guest] = {phase: item_counts(row["inventory"]["counts"]) for phase, row in captures.items()}
                self.assertEqual(counts[guest]["full"], total((counts[guest]["carry-start"], expected["full_filler"])))
                self.assertEqual(filled_slots(captures["carry-start"]), expected["start_used_slots"])
                for phase in ("full", "queue", "queueback", "restored"):
                    self.assertEqual(filled_slots(captures[phase]), INVENTORY_SLOTS)
                for start, finish in (("carry-start", "reset"), ("full", "restored"), ("queue", "queueback")):
                    self.assertEqual(captures[start]["inventory"], captures[finish]["inventory"])
                for phase, row in captures.items():
                    self.assertEqual(row["state"]["gamemode"], REPORT["gamemode"], phase)
                    xp = row["state"]["player"]["xp"]
                    self.assertEqual({key: xp[key] for key in expected["xp"]}, expected["xp"], phase)
                    self.assertEqual(xp, captures["carry-start"]["state"]["player"]["xp"], phase)
                    self.assertIsNone(row["inventory"]["carried"], phase)

                disk = read_fixture(f"trip-{prefix}-queued-disk")
                self.assertEqual(disk["playerGameType"], 0)
                self.assertEqual({"level": disk["XpLevel"], "total": disk["XpTotal"]}, expected["xp"])
                self.assertEqual({
                    stack["Slot"]: (stack["id"], stack["count"], stack.get("components", {}))
                    for stack in disk["Inventory"]
                }, {
                    slot: (stack["item"], stack["count"], json.loads(stack.get("components", "{}")))
                    for slot, stack in client_slots(captures["queue"]).items()
                })

        west, east = counts["west"], counts["east"]
        self.assertEqual(west["retrieved"], west["queueback"]
                         - Counter(RECOVERY["operator_cleared_before_retrieval"])
                         + total((RECOVERY["west_withdrew_from_catch"], RECOVERY["east_returned_through_barrel"])))
        self.assertEqual(west["retrieved"], west["restored"])
        self.assertEqual(east["retrieved"], east["queueback"] - Counter(RECOVERY["east_returned_through_barrel"]))
        self.assertEqual(east["restored"], east["retrieved"] + Counter(RECOVERY["east_restored_filler"]))


if __name__ == "__main__":
    unittest.main()
