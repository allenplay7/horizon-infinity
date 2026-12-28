"""Follow mined salt from the mortar to both screens and the stopped server."""

import unittest

from test_workshop_salt_line import (
    CAPTURES, CRYSTALLIZER, MINER, MINING, MORTAR, OXIDIZER, REPORT, SALT,
    block_data, item, snapshot, stacks, time,
)


RUN = REPORT["processing"]
BATCH = RUN["mined_batch"]
CYCLE = RUN["reprocessing"]
SAVED = RUN["saved"]
GROUND = MORTAR["ground_salt"]


def line(sample):
    return list(map(block_data, sample["blocks"]))


def slot(player, index):
    stack, = (s for s in player["screen"]["slots"] if s["slot"] == index)
    return stack["item"], stack.get("count", 0)


def brine(amount):
    return {"id": "mekanism:brine", "amount": amount} if amount else None


class SaltBalanceTests(unittest.TestCase):
    def test_energy_and_salt_balance(self):
        units = MORTAR["ground_salt_yield"]
        self.assertEqual(BATCH["salt"], units)
        self.assertEqual(BATCH["brine_mb"], units * OXIDIZER["brine_mb"])
        oxidation = OXIDIZER["ticks"] * OXIDIZER["fe_per_tick"]
        crystallization = RUN["ticks_per_salt"] * RUN["fe_per_tick"]
        self.assertEqual(BATCH["oxidizer_fe"], units * oxidation)
        self.assertEqual(BATCH["crystallizer_fe"], units * crystallization)
        self.assertEqual(CYCLE["total_fe"], oxidation + crystallization)
        self.assertEqual(CYCLE["consumed"], CYCLE["returned"])
        self.assertEqual(SAVED["miner"], MINER["outputs_after_each_ore"][-1])
        self.assertEqual(SAVED["barrel"] + SAVED["crystallizer"],
                         CRYSTALLIZER["existing_barrel_salt"] + RUN["calibration_salt"] + BATCH["salt"])


@unittest.skipUnless(CAPTURES, "requires private two-player Workshop captures")
class SaltProcessingTests(unittest.TestCase):
    def check_screens(self, stage, count):
        players = snapshot(stage)["players"]
        self.assertEqual(len(players), RUN["guests"])
        for player in players:
            self.assertEqual(player["server"]["decode_errors"], 0)
            self.assertEqual(slot(player, 301), (SALT if count else None, count))
        return players

    def test_mortar_output_waits_while_calibration_finishes(self):
        before, after = snapshot("feed-before"), snapshot("feed-after")
        self.assertEqual(stacks(snapshot("mortar")), stacks(before))
        self.assertEqual(slot(before, 2), (GROUND, 2))
        self.assertEqual(slot(after, 300), (GROUND, 2))
        self.assertNotIn(GROUND, stacks(after))
        start = snapshot("funded")
        for stage, progress, energy, output in (("funded", 7, 42880, 0), ("tick140", 140, 320, 0), ("tick141", 141, 0, 1)):
            sample = snapshot(stage)
            oxidizer, _, _, _, crystal, _ = line(sample)
            self.assertEqual(oxidizer["Items"], [item(0, GROUND, 2)])
            self.assertEqual(time(sample) - time(start), progress - CRYSTALLIZER["paid_ticks"])
            self.assertEqual(crystal["energy"], energy)
            self.assertEqual(crystal.get("mekanism_crystallizer_progress", 0), progress % RUN["ticks_per_salt"])
            self.assertEqual(crystal.get("Items", []), [item(1, SALT)] if output else [])
        self.check_screens("pending", 0)
        self.check_screens("calibrated", RUN["calibration_salt"])

    def test_two_oxidizer_batches_reach_the_crystallizer(self):
        start = snapshot("rocks")
        self.assertEqual(line(start)[0]["Items"], [item(0, GROUND, 2), item(2, "minecraft:redstone", 4)])
        for stage, ticks, energy, tank_mb, crystal_mb in (
            ("rock1", 100, 8000, 15, 0), ("transfer1", 102, 7840, 0, 15),
            ("rock2", 200, 0, 15, 15), ("transfer2", 202, 0, 0, BATCH["brine_mb"]),
        ):
            sample = snapshot(stage)
            self.assertEqual(time(sample) - time(start), ticks)
            ox, tank, _, _, crystal, _ = line(sample)
            self.assertEqual(ox["energy"], energy)
            self.assertEqual(ox.get("Items", []), [item(0, GROUND)] if energy else [])
            self.assertEqual(tank.get("mekanism_chemical"), brine(tank_mb))
            self.assertEqual(crystal.get("mekanism_crystallizer_input"), brine(crystal_mb))
            self.assertEqual(crystal["Items"], [item(1, SALT)])

    def test_both_players_see_each_paid_output(self):
        start = snapshot("natural")
        crystal = line(start)[4]
        self.assertEqual(crystal["Items"], [item(1, SALT), item(2, "minecraft:redstone", 22)])
        self.assertEqual(crystal["energy"] + 22 * OXIDIZER["fe_per_redstone"], BATCH["crystallizer_fe"])
        for ticks in (140, 141, 281, 282):
            sample = snapshot(f"natural{ticks}")
            self.assertEqual(time(sample) - time(start), ticks)
            crystal = line(sample)[4]
            done, progress = divmod(ticks, RUN["ticks_per_salt"])
            self.assertEqual(crystal["energy"], BATCH["crystallizer_fe"] - RUN["fe_per_tick"] * ticks)
            self.assertEqual(crystal.get("mekanism_crystallizer_progress", 0), progress)
            self.assertEqual(crystal.get("mekanism_crystallizer_input"), brine(30 - 15 * done))
            self.assertEqual(crystal["Items"], [item(1, SALT, done + 1)])
            self.check_screens(f"seen{ticks}", done + 1)

    def test_second_player_reprocesses_one_salt(self):
        west, east = self.check_screens("handed", 0)
        self.assertEqual((stacks(west)[SALT], stacks(east)[SALT]), (0, 3))
        east = snapshot("cycle-start")["players"][1]
        self.assertEqual(slot(east, 300), (SALT, CYCLE["consumed"]))
        self.assertEqual(stacks(east)[SALT], 2)
        for key, transferred in (("cycle100", False), ("cycle102", True)):
            ox, tank, _, _, crystal, _ = line(snapshot(key))
            self.assertNotIn("Items", ox)
            self.assertEqual(ox["energy"], 0)
            self.assertEqual(tank.get("mekanism_chemical"), None if transferred else brine(15))
            self.assertEqual(crystal.get("mekanism_crystallizer_input"), brine(15) if transferred else None)
        charged, end = snapshot("cycle-charge"), snapshot("cycle-end")
        self.assertEqual(line(charged)[4]["energy"], 45120)
        self.assertEqual(time(end) - time(charged), RUN["ticks_per_salt"])
        self.assertEqual(line(end)[4]["Items"], [item(1, SALT, CYCLE["returned"])])
        west, east = snapshot("cycle-return")["players"]
        self.assertEqual(slot(west, 301), (SALT, 1))
        self.assertEqual(stacks(east)[SALT], 2)

    def test_stock_restart_preserves_builds_and_all_eight_salt(self):
        normal = snapshot("normal")
        self.assertIn("20.0 per second", normal["extra"]["tick"])
        self.assertTrue(all("not marked" in msg for msg in normal["extra"]["forced"]))
        previous = [snapshot("before-west"), snapshot("arrivals")["players"][1]]
        for old, new in zip(previous, snapshot("returned")["players"], strict=True):
            self.assertEqual(stacks(old), stacks(new))
            self.assertEqual(old["state"]["player"]["block_pos"], new["state"]["player"]["block_pos"])
            self.assertEqual(new["server"]["decode_errors"], 0)
        stock = list(map(block_data, snapshot("stock")))
        self.assertEqual(line(normal), stock[:-1])
        before, after = snapshot("end-disk"), snapshot("stock-disk")
        for miner in (before["miner"], after["miner"], stock[-1]):
            miner.pop("verify")  # periodic structure check counter
        self.assertEqual(before, after)
        self.assertEqual(stock[-1], after["miner"])
        self.assertEqual((after["frame"], after["air"]), (MINER["assembly_blocks_used"], 125))
        self.assertEqual(after["sites"][" ".join(map(str, MINING["deposit"]))], "minecraft:air")
        self.assertEqual(after["sites"]["601 40 -181"], MINING["ore"])
        self.assertEqual(after["sites"]["407 226 302"], MORTAR["item"])
        ox, tank, _, _, crystal, barrel = after["line"]
        self.assertEqual(ox["energy"] + crystal["energy"] + after["miner"]["energy"], 0)
        self.assertNotIn("mekanism_chemical", tank)
        self.assertNotIn("mekanism_crystallizer_input", crystal)
        self.assertEqual(barrel["Items"], [item(0, SALT, SAVED["barrel"])])
        self.assertEqual(crystal["Items"], [item(1, SALT, SAVED["crystallizer"])])
        self.assertEqual(after["miner"]["Items"][0], item(0, SALT, SAVED["miner"]))
