"""Compare full-inventory reconnects and personal-grid overflow offline."""

from collections import Counter
import json
from pathlib import Path
import runpy
import unittest

from test_outlands_travel import EVIDENCE, TESTS, read


RECEIPT = read(TESTS / "outlands-full-rejoins.json")
REJOINS = RECEIPT["reconnects"]
INVENTORY = RECEIPT["inventory"]
CLOSE = RECEIPT["menu_close"]


class OutlandsFullRejoinsTests(unittest.TestCase):
    def test_paired_reports_cover_both_full_guests(self):
        travel = read(TESTS / "outlands-travel.json")
        for key in ("edition", "horizon", "archives", "versions"):
            self.assertEqual(RECEIPT[key], travel[key])
        self.assertEqual(REJOINS["paired_rounds"], [4, 12])
        rounds = sum(REJOINS["paired_rounds"])
        checks = len(INVENTORY["guests"]) * rounds
        for key in ("guest_checks", "fresh_waila_replies", "unchanged_inventory_checks"):
            self.assertEqual(REJOINS[key], checks)
        self.assertEqual(set(REJOINS["timings_by_target"]), {guest["target"] for guest in INVENTORY["guests"]})
        for timing in REJOINS["timings_by_target"].values():
            for samples in timing.values():
                self.assertEqual(len(samples), rounds)
                self.assertTrue(all(type(value) is int and value >= 0 for value in samples))

    def test_supply_and_close_counts_balance(self):
        first, second = INVENTORY["guests"]
        for guest in (first, second):
            start, gear, full, done = guest["items"]
            self.assertEqual(gear - start, len(INVENTORY["supplied_equipment"]))
            self.assertEqual(full - gear, guest["supplied_fill"][1])
            self.assertEqual(done, full)
        one, two = CLOSE["one_free"], CLOSE["two_free"]
        self.assertEqual(len(one["free_slots_before_close"]), 1)
        self.assertEqual(len(two["free_slots_before_close"]), 2)
        self.assertEqual(one["dropped"], CLOSE["grid"]["stack"])
        self.assertEqual(two["dropped_items"], 0)
        self.assertEqual(CLOSE["granite_grant"]["stack"][1], one["cleared_from_recipient"][1])
        self.assertEqual(CLOSE["first_guest_held_items_each_close"], first["items"][-1])
        self.assertEqual(CLOSE["combined_held_items_after_transfer"], first["items"][-1] + second["items"][-1])


@unittest.skipUnless(EVIDENCE, "requires the offline full-inventory reconnect and overflow captures")
class OutlandsFullRejoinsFixtureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tool = runpy.run_path(str(TESTS.parent / "tools/test-waila-reconnect.py"))
        cls.stack = staticmethod(tool["stack_snapshot"])
        cls.slot_snapshot = staticmethod(tool["inventory_snapshot"])

    @staticmethod
    def capture(label):
        return read(Path(EVIDENCE) / f"trip-{label}.json")

    def slots(self, sample, guest):
        state, inventory = sample["state"], sample["inventory"]
        xp = state["player"]["xp"]
        self.assertEqual([xp["total"], xp["level"]], guest["xp"])
        self.assertEqual(state["gamemode"], "survival")
        counts = Counter(inventory["counts"])
        if inventory["carried"] is not None:
            item, count, *_ = self.stack(inventory["carried"])
            counts[item] -= count
            if counts[item] == 0:
                del counts[item]
        # The control inventory summary counts the cursor but excludes the 2×2 grid.
        return dict(self.slot_snapshot(inventory | {"counts": dict(counts)}))

    def item_stack(self, stack):
        item, count = stack
        return self.stack({"item": item, "count": count})

    @staticmethod
    def stock(slots, *extra_stacks):
        counts = Counter()
        for item, count, *metadata in [stack for stack in slots.values() if stack] + list(extra_stacks):
            counts[(item, *metadata)] += count
        return counts

    def test_every_local_report_matches_its_timing_and_index(self):
        reports = [read(Path(EVIDENCE) / f"stressfull{index}.json")["rounds"] for index in (1, 2)]
        self.assertEqual([len(rounds) for rounds in reports], REJOINS["paired_rounds"])
        for index, record in enumerate(reports[0] + reports[1]):
            self.assertEqual(record, {
                target: REJOINS["jei_index"] | {key: values[index] for key, values in timing.items()}
                for target, timing in REJOINS["timings_by_target"].items()
            })

    def test_reconnects_keep_every_slot_sword_component_and_equipped_item(self):
        size = INVENTORY["main_and_hotbar_slots"]
        equipment = {int(slot): self.item_stack([item, 1]) for slot, item in INVENTORY["supplied_equipment"].items()}
        for side, guest in zip(("W", "E"), INVENTORY["guests"], strict=True):
            stages = [self.capture(f"{side}-{phase}") for phase in INVENTORY["item_checkpoints"]]
            start, gear, full, done = [self.slots(sample, guest) for sample in stages]
            for sample, items in zip(stages, guest["items"], strict=True):
                self.assertEqual(sum(sample["inventory"]["counts"].values()), items)
                self.assertIsNone(sample["inventory"]["carried"])
                self.assertEqual(sample["state"]["screen"], "playing")
            self.assertTrue(all(start[slot] is None for slot in equipment))
            for slot, expected in equipment.items():
                self.assertEqual(gear[slot][:4], expected[:4])
                self.assertGreater(gear[slot][4], 0)
            self.assertEqual(gear, start | {slot: gear[slot] for slot in equipment})
            filler, supplied = guest["supplied_fill"]
            empty = [slot for slot in range(size) if gear[slot] is None]
            stack_size = supplied // len(empty)
            self.assertEqual(len(empty) * stack_size, supplied)
            self.assertEqual(stack_size, 64)
            self.assertEqual(full, gear | {slot: self.item_stack([filler, stack_size]) for slot in empty})
            self.assertEqual(done, full)
            self.assertEqual(stages[-1]["state"]["looking_at"]["block"]["block"], "minecraft:" + guest["target"])
            sword, = [stack for stack in done.values() if stack and stack[0] == "minecraft:diamond_sword"]
            self.assertEqual(sword[3], guest["sword_damage"])
            self.assertEqual(json.loads(sword[2][1]), {
                "minecraft:damage": guest["sword_damage"],
                "minecraft:enchantments": {"minecraft:looting": INVENTORY["looting_level"]},
            })

    def test_one_slot_drops_the_grid_stack_but_two_slots_return_both(self):
        first, second = INVENTORY["guests"]
        west = {phase: self.capture(f"carry-W-{phase}")
                for phase in ("blocked", "onefree", "closed", "after", "room", "safe")}
        east = {phase: self.capture(f"carry-E-{phase}") for phase in ("wait", "collected")}
        before = self.slots(self.capture("W-stressdone"), first)
        granite = CLOSE["granite_grant"]
        grid = self.item_stack(CLOSE["grid"]["stack"])
        cursor = self.item_stack(CLOSE["cursor"]["stack"])
        closed = before | {granite["slot"]: self.item_stack(granite["stack"])}
        one, two = CLOSE["one_free"], CLOSE["two_free"]
        self.assertEqual(before[granite["slot"]], grid)
        self.assertEqual(before[CLOSE["cursor"]["source_slot"]], cursor)

        for phase, free, held in (
            ("blocked", [23], grid),
            ("onefree", one["free_slots_before_close"], cursor),
            ("room", two["free_slots_before_close"], cursor),
        ):
            sample = west[phase]
            slots = self.slots(sample, first)
            self.assertEqual(slots, closed | dict.fromkeys(free))
            self.assertEqual(sample["screen"]["craft_size"], 2)
            occupied_grid = [(row["slot"], self.stack({key: value for key, value in row.items() if key != "slot"}))
                             for row in sample["screen"]["slots"] if 100 <= row["slot"] <= 103 and row["item"]]
            self.assertEqual(occupied_grid, [(CLOSE["grid"]["slot"], grid)])
            self.assertEqual(self.stack(sample["screen"]["carried"]), held)
            self.assertEqual(self.stack(sample["inventory"]["carried"]), held)
            self.assertEqual(sample["items"], [])

        for phase in ("closed", "after", "safe"):
            self.assertEqual(self.slots(west[phase], first), closed)
            self.assertIsNone(west[phase]["inventory"]["carried"])
            self.assertEqual(west[phase]["state"]["screen"], "playing")
            self.assertEqual(self.stock(closed).total(), CLOSE["first_guest_held_items_each_close"])
        self.assertEqual(self.slots(self.capture("W-overflow"), first), closed)
        drop, = west["closed"]["items"]
        seen, = east["wait"]["items"]
        self.assertEqual(seen["id"], drop["id"])
        self.assertEqual(drop["type"], "minecraft:item")
        self.assertEqual(self.stack(drop["item"]), self.item_stack(one["dropped"]))
        self.assertEqual(west["after"]["items"], [])
        self.assertEqual(len(west["safe"]["items"]), two["dropped_items"])
        room = self.slots(west["room"], first)
        self.assertEqual(self.stock(room, grid, cursor), self.stock(closed))
        one_free = self.slots(west["onefree"], first)
        self.assertEqual(self.stock(one_free, grid, cursor), self.stock(closed, grid))

        waiting = self.slots(east["wait"], second)
        collected = self.slots(east["collected"], second)
        removed = self.item_stack(one["cleared_from_recipient"])
        slot = one["recipient_slot"]
        self.assertEqual(waiting, self.slots(self.capture("E-stressdone"), second))
        self.assertEqual(waiting[slot], removed)
        self.assertEqual(collected, waiting | {slot: grid})
        self.assertEqual(collected, self.slots(self.capture("E-overflow"), second))
        self.assertEqual(east["collected"]["items"], [])
        total = self.stock(closed) + self.stock(collected)
        starting = self.stock(before) + self.stock(waiting)
        grant = self.item_stack(granite["stack"])
        self.assertEqual(total + self.stock({}, removed), starting + self.stock({}, grant))
        self.assertEqual(total.total(), CLOSE["combined_held_items_after_transfer"])


if __name__ == "__main__":
    unittest.main()
