"""Check paired Workshop brine delivery, crystallization and salt handoff."""

from collections import Counter
import json
from pathlib import PureWindowsPath
import re
import unittest

from test_workshop_core_pair import CAPTURES, TESTS, block_data, capture, inventory, screen_title
from test_workshop_mekanism_upgrades import TRUNCATED_PROCESS, items


PAIR = json.loads((TESTS / "workshop-mekanism-pair.json").read_bytes())
ARCHIVE = json.loads((TESTS / "workshop-mekanism-upgrades.json").read_bytes())["archive_trial"]
DELIVERY, CRYSTAL, HANDOFF = (PAIR[key] for key in ("delivery", "crystallizer", "handoff"))
MODEL = ARCHIVE["crystallizer"]
BRINE, SALT, REDSTONE = "mekanism:brine", "mekanism:salt", "minecraft:redstone"
CHEMICAL, INPUT = "mekanism_chemical", "mekanism_crystallizer_input"
PROGRESS, WORK = "mekanism_crystallizer_progress", "mekanism_crystallizer_work"


def sample(stage):
    return capture("brine-" + stage)


def blocks(stage):
    data = sample(stage)
    time = int(re.fullmatch(r"The game time is (\d+) tick\(s\)", data["time"])[1])
    return time, [block_data(TRUNCATED_PROCESS.sub("", line)) for line in data["blocks"]]


class BrinePairReceiptTests(unittest.TestCase):
    def test_charging_and_recipe_conserve_materials_at_every_checkpoint(self):
        self.assertEqual((PAIR["engine"], PAIR["multiplier"]), (ARCHIVE["engine"], ARCHIVE["maxUpgradeMultiplier"]))
        self.assertEqual(CRYSTAL["speed_upgrades"], MODEL["speed"])
        energy_per_tick = MODEL["joules_per_tick"] * 2 // 5
        self.assertEqual(CRYSTAL["initial_fe"], CRYSTAL["paid_before_pause"] * energy_per_tick)
        for paid, progress, brine, salt, redstone, fe in CRYSTAL["checkpoints"]:
            with self.subTest(paid=paid):
                cycles, expected_progress = divmod(paid, MODEL["ticks"])
                self.assertEqual(progress, expected_progress)
                self.assertEqual(brine, DELIVERY["brine_in_tank"] - cycles * MODEL["brine_supplied_by_command"])
                self.assertEqual(salt, CRYSTAL["starting_salt"] + cycles * MODEL["salt"])
                injected = CRYSTAL["initial_fe"] + (CRYSTAL["redstone_added"] - redstone) * CRYSTAL["fe_per_redstone"]
                self.assertEqual(fe, injected - energy_per_tick * paid)
                self.assertLessEqual(fe, MODEL["redstone_capacity_fe"])

    def test_two_guests_move_one_stack_to_barrel(self):
        self.assertEqual(HANDOFF["overlapping_quick_moves"], PAIR["guests"])
        stack = CRYSTAL["checkpoints"][-1][3]
        self.assertEqual(HANDOFF["salt_taken_by_guest_sorted"], [0, stack])
        self.assertEqual(HANDOFF["salt_in_barrel"], stack)
        self.assertEqual(HANDOFF["tracked_blocks_unchanged_after_stock_restart"], DELIVERY["tubes"] + 3)


@unittest.skipUnless(CAPTURES, "requires the private paired Workshop captures")
class BrinePairFixtureTests(unittest.TestCase):
    def assert_crystal(self, crystal, progress, brine, salt, redstone, fe):
        self.assertEqual(crystal["id"], "mekanism:chemical_crystallizer")
        self.assertEqual(crystal["mekanism_upgrades"], {"speed": CRYSTAL["speed_upgrades"]})
        self.assertEqual(crystal.get(PROGRESS, 0), progress)
        self.assertEqual(crystal.get(WORK), MODEL["recipe"] if progress else None)
        self.assertEqual(crystal.get(INPUT), {"id": BRINE, "amount": brine} if brine else None)
        expected_items = items(1, SALT, salt)
        if redstone:
            expected_items += items(2, REDSTONE, redstone)
        self.assertEqual(crystal.get("Items", []), expected_items)
        self.assertEqual(crystal["energy"], fe)

    def test_packaged_engine_and_one_tick_pipe_delivery(self):
        self.assertEqual(PureWindowsPath(sample("active")["engine"]).name, PAIR["engine"])
        _, installed = blocks("installed")
        filled_at, filled = blocks("filled")
        arrived_at, arrived = blocks("flow1")
        self.assertEqual(arrived_at - filled_at, DELIVERY["ticks_to_crystallizer"])
        tank, *tubes, crystal = installed
        self.assertEqual(tank["id"], "mekanism:basic_chemical_tank")
        self.assertEqual([tube["id"] for tube in tubes], ["mekanism:basic_pressurized_tube"] * DELIVERY["tubes"])
        offsets = [tuple(b[axis] - a[axis] for axis in "xyz") for a, b in zip(installed, installed[1:])]
        self.assertEqual(offsets, [(0, 0, -1), (0, 0, -1), (0, -1, 0)])
        amount = DELIVERY["brine_in_tank"]
        self.assertEqual(filled, [tank | {CHEMICAL: {"id": BRINE, "amount": amount}}, *tubes, crystal])
        self.assertEqual(arrived, [tank, *tubes, crystal | {INPUT: {"id": BRINE, "amount": amount}}])
        self.assert_crystal(crystal, 0, 0, CRYSTAL["starting_salt"], 0, 0)

    def test_power_starvation_and_two_completion_boundaries(self):
        start, _ = blocks("flow1")
        paused_at, paused = blocks("paused")
        held_at, held = blocks("held")
        self.assertEqual(paused_at - start, CRYSTAL["paid_before_pause"])
        self.assertEqual(held_at - paused_at, CRYSTAL["unpowered_ticks"])
        self.assertEqual(held, paused)
        self.assert_crystal(held[-1], CRYSTAL["paid_before_pause"], DELIVERY["brine_in_tank"],
                            CRYSTAL["starting_salt"], 0, 0)
        for paid, *expected in CRYSTAL["checkpoints"]:
            with self.subTest(paid=paid):
                time, checked = blocks(f"tick{paid}")
                self.assertEqual(time - held_at, paid - CRYSTAL["paid_before_pause"])
                self.assertEqual(checked[:-1], held[:-1])
                self.assert_crystal(checked[-1], *expected)

    def assert_guest_slots(self, guests, title, slot, salt):
        self.assertEqual(len(guests), PAIR["guests"])
        for guest in guests:
            self.assertTrue(guest["server"]["joined"])
            self.assertEqual(guest["state"]["gamemode"], "survival")
            self.assertEqual(screen_title(guest), title)
            output, = [entry for entry in guest["screen"]["slots"] if entry["slot"] == slot]
            self.assertEqual(output, {"slot": slot, "item": SALT, "count": salt} if salt else {"slot": slot, "item": None})

    def test_both_guests_see_the_output_and_only_one_receives_it(self):
        before, taken = (sample(stage) for stage in ("before", "taken"))
        original = inventory(before)
        first, second = (row[3] for row in CRYSTAL["checkpoints"] if row[0] % MODEL["ticks"] == 0)
        opening = (("open", CRYSTAL["starting_salt"]), ("almost", CRYSTAL["starting_salt"]),
                   ("first", first), ("second", second))
        for stage, salt in opening:
            frame = sample(stage)
            self.assert_guest_slots(frame["players"], "Chemical Crystallizer", 301, salt)
            self.assertEqual(inventory(frame), original)
        clicks = sample("click")
        self.assertEqual(len(clicks), HANDOFF["overlapping_quick_moves"])
        self.assertLess(max(start for start, _, _ in clicks), min(end for _, end, _ in clicks))
        self.assertTrue(all(result["ok"] for _, _, result in clicks))
        self.assert_guest_slots(taken["players"], "Chemical Crystallizer", 301, 0)
        gained = []
        for old, now in zip(original, inventory(taken), strict=True):
            salt = now[SALT] - old[SALT]
            self.assertEqual(now, old + Counter({SALT: salt}))
            gained.append(salt)
        self.assertEqual(sorted(gained), HANDOFF["salt_taken_by_guest_sorted"])
        barrel = sample("barrel")
        self.assert_guest_slots(barrel["players"], "Barrel", 300, HANDOFF["salt_in_barrel"])
        self.assertEqual(inventory(barrel), original)
        self.assertEqual([guest["inventory"] for guest in sample("returned")["players"]],
                         [guest["inventory"] for guest in before["players"]])

    def test_stock_restart_preserves_piped_blocks_and_barrel_stock(self):
        saved = sample("disk")
        normal = sample("normal")
        self.assertEqual(len(saved), HANDOFF["tracked_blocks_unchanged_after_stock_restart"])
        _, completed = blocks("tick282")
        tank, *tubes, crystal, barrel = saved
        self.assertEqual([tank, *tubes], completed[:-1])
        self.assertEqual(crystal, {key: value for key, value in completed[-1].items() if key != "Items"})
        self.assertEqual({key: value for key, value in barrel.items() if key != "keepPacked"}, block_data(normal["barrel"]))
        self.assertEqual(barrel["Items"], items(0, SALT, HANDOFF["salt_in_barrel"]))
        self.assertIn(f'Target tick rate: {HANDOFF["target_tps_restored"]:.1f}', normal["tick"])
        self.assertIn("not marked for force loading", normal["forced"])
        self.assertEqual(sample("stock-disk"), saved)
