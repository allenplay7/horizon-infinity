"""Verify the Workshop salt line through its first restart and both Miner trials."""

from collections import Counter
from hashlib import sha256
from io import BytesIO
import json
from math import ceil, floor
import re
import runpy
from zipfile import ZipFile, ZipInfo
import unittest

from test_workshop_core_pair import CAPTURES, ROOT, TESTS, block_data, capture
from test_workshop_mekanism_upgrades import ledger


REPORT = json.loads((TESTS / "workshop-salt-line.json").read_bytes())
MINING = REPORT["mining"]
MORTAR = REPORT["mortar"]
OXIDIZER = REPORT["oxidizer"]
CRYSTALLIZER = REPORT["crystallizer"]
TAG = REPORT["tag"]
MINER = REPORT["miner"]
SALT = MINER["output"]


def snapshot(stage):
    return capture(f"salt-{stage}")


def time(sample):
    return int(re.fullmatch(r"The game time is (\d+) tick\(s\)", sample["time"])[1])


def item(slot, id_, count=1):
    return {"Slot": slot, "id": id_, "count": count}


def stacks(rows):
    return Counter(rows["inventory"]["counts"])


class WorkshopSaltLineReceiptTests(unittest.TestCase):
    def test_mined_rock_mortar_and_miner_arithmetic(self):
        materials = Counter(MORTAR["grid"].values())
        self.assertEqual(materials, {"minecraft:cobblestone": 3, "minecraft:stick": 1})
        before, after = MINING["damage_before_after"]
        self.assertEqual((MINING["rocks_mined"], after - before, MORTAR["ground_salt_yield"]), (1, 1, 2))
        self.assertEqual(OXIDIZER["input_supplied_by_command"], {MORTAR["ground_salt"]: 1, "minecraft:redstone": 2})
        self.assertEqual(OXIDIZER["brine_mb"], CRYSTALLIZER["remaining_brine_mb"])
        self.assertEqual(TAG["ores"], [MINING["ore"], "expandeddelight:deepslate_salt_ore"])
        self.assertEqual((MINER["outputs_after_each_ore"], MINER["component_damage_after_each_ore"]), ([1, 2], [1, 2]))
        pins = json.loads((ROOT / "pack/workshop-silver.json").read_bytes())
        self.assertEqual((TAG["before_sha256"], TAG["after_sha256"]), (pins["silver_anchors"], pins["sha256"]))

    def test_paid_ticks_fit_the_world_override(self):
        trial = CRYSTALLIZER
        rules = runpy.run_path(str(ROOT / "tools/workshop-mekanism.py"))
        profile, world, speed = (trial[key] for key in ("profile_multiplier", "world_multiplier", "speed_upgrades"))
        self.assertEqual((profile, world), (rules["DEFAULT"], rules["ATM10"]))
        self.assertEqual((floor(200 * profile ** (-speed / 8)), floor(200 * world ** (-speed / 8))), (149, 141))
        paid, initial = trial["paid_ticks"], trial["energy_supplied_by_command_fe"]
        world_cost = ceil(400 * world ** (2 * speed / 8))
        profile_cost = ceil(400 * profile ** (2 * speed / 8))
        self.assertEqual(ledger(world_cost, paid), (initial, 0))
        profile_spent, profile_credit = ledger(profile_cost, paid)
        self.assertEqual((initial - profile_spent, profile_credit), (246, 2))
        self.assertGreater(ledger(profile_cost, paid + 1)[0], initial)
        fuel = OXIDIZER["input_supplied_by_command"]["minecraft:redstone"]
        self.assertEqual(OXIDIZER["ticks"] * OXIDIZER["fe_per_tick"], fuel * OXIDIZER["fe_per_redstone"])


@unittest.skipUnless(CAPTURES, "requires the private Workshop salt line snapshots")
class WorkshopSaltLineFixtureTests(unittest.TestCase):
    def test_natural_ore_and_tool_wear(self):
        deposit, broken = snapshot("deposit"), snapshot("break")
        self.assertEqual(deposit["seed"], f'Seed: [{MINING["seed"]}]')
        sites = deposit["sites"]
        self.assertEqual(len({tuple(site[:3]) for site in sites}), MINING["observed_ore_blocks"])
        self.assertTrue(all(site[3] == "Test passed" for site in sites))
        self.assertIn(MINING["deposit"] + ["Test passed"], sites)
        self.assertEqual(broken["pos"], MINING["deposit"])
        self.assertTrue(broken["ok"])
        self.assertEqual((broken["block_before"], broken["block"]), (MINING["ore"], "minecraft:air"))
        self.assertEqual(broken["picked_up"], {MINING["rock"]: MINING["rocks_mined"]})
        self.assertEqual((broken["on_ground"], broken["items_left_on_ground"]), ([], 0))

        before, after = snapshot("before-west"), snapshot("mined")
        self.assertEqual([side["state"]["gamemode"] for side in (before, after)], ["survival"] * 2)
        old, new = (side["inventory"]["held"] for side in (before, after))
        self.assertEqual([old["item"], new["item"]], [MINING["pickaxe"]] * 2)
        self.assertEqual([old["damage"], new["damage"]], MINING["damage_before_after"])
        self.assertEqual(old["durability_left"] - new["durability_left"], 1)
        self.assertEqual(broken["held"], new)
        self.assertEqual(stacks(after), stacks(before) + Counter(broken["picked_up"]))

    def test_assisted_crafting_grid_and_live_mortar(self):
        before, grid, crafted = (snapshot(stage) for stage in ("craft-before", "craft-grid", "crafted"))
        slots = {int(slot): name for slot, name in MORTAR["grid"].items()}
        materials = Counter(slots.values())
        for sample, expected_grid in ((before, {}), (grid, slots | {200: MORTAR["item"]})):
            self.assertEqual(sample["screen"]["craft_size"], 3)
            self.assertIsNone(sample["screen"]["carried"])
            actual = {stack["slot"]: stack["item"] for stack in sample["screen"]["slots"]
                      if 100 <= stack["slot"] <= 200 and stack["item"]}
            self.assertEqual(actual, expected_grid)
            self.assertTrue(all(stack["count"] == 1 for stack in sample["screen"]["slots"]
                                if stack["slot"] in actual))
        self.assertEqual(grid["state"]["input"]["last_origin"], "agent")
        self.assertEqual(stacks(grid), stacks(before) - materials)
        self.assertEqual(stacks(crafted), stacks(grid) + Counter({MORTAR["item"]: 1}))
        self.assertEqual(crafted["screen"]["screen"], "playing")
        placed, ground, after = (snapshot(stage) for stage in ("place", "grind", "mortar"))
        self.assertTrue(placed["ok"] and placed["changed"] and ground["ok"])
        self.assertEqual(placed["block_before"], "minecraft:air")
        self.assertEqual(placed["block"]["block"], MORTAR["item"])
        self.assertEqual(placed["inventory_change"], {MORTAR["item"]: -1})
        self.assertFalse(ground["changed"])
        self.assertEqual(ground["block"], placed["block"])
        self.assertEqual(ground["inventory_change"], {MINING["rock"]: -1, MORTAR["ground_salt"]: MORTAR["ground_salt_yield"]})
        expected = stacks(crafted)
        expected.update(placed["inventory_change"])
        expected.update(ground["inventory_change"])
        self.assertEqual(stacks(after), +expected)

    def test_command_fed_oxidizer_and_brine_transfer(self):
        base, first, last, finished, transferred = (
            snapshot(stage) for stage in ("setup", "ox1", "ox99", "ox100", "ox102")
        )
        ticks = OXIDIZER["ticks"]
        self.assertEqual([time(sample) - time(base) for sample in (first, last, finished, transferred)],
                         [1, ticks - 1, ticks, ticks + OXIDIZER["transfer_ticks"]])
        for sample, active in ((first, 1), (last, ticks - 1)):
            oxidizer, tank, tube1, tube2, crystallizer, _ = map(block_data, sample["blocks"])
            self.assertEqual(oxidizer["id"], "mekanism:chemical_oxidizer")
            self.assertEqual(oxidizer["mekanism_chemical_work"], OXIDIZER["recipe"])
            self.assertEqual(oxidizer["mekanism_chemical_ticks"], active)
            salt = item(0, MORTAR["ground_salt"], OXIDIZER["input_supplied_by_command"][MORTAR["ground_salt"]])
            fuel = OXIDIZER["input_supplied_by_command"]["minecraft:redstone"]
            redstone = item(2, "minecraft:redstone", fuel - 1)
            self.assertEqual(oxidizer["Items"], [salt, redstone] if active == 1 else [salt])
            used_fuel = 1 if active == 1 else fuel
            self.assertEqual(oxidizer["energy"], used_fuel * OXIDIZER["fe_per_redstone"] - active * OXIDIZER["fe_per_tick"])
            self.assertNotIn("mekanism_chemical", tank)
            self.assertTrue(all("chemical" not in tube for tube in (tube1, tube2)))
            self.assertNotIn("mekanism_crystallizer_input", crystallizer)

        brine = {"id": "mekanism:brine", "amount": OXIDIZER["brine_mb"]}
        for sample, carried in ((finished, False), (transferred, True)):
            oxidizer, tank, tube1, tube2, crystallizer, _ = map(block_data, sample["blocks"])
            self.assertEqual(oxidizer["energy"], 0)
            self.assertTrue(all(key not in oxidizer for key in ("Items", "mekanism_chemical_ticks", "mekanism_chemical_work")))
            self.assertEqual(tank["id"], "mekanism:basic_chemical_tank")
            self.assertEqual(tank.get("mekanism_chemical"), None if carried else brine)
            self.assertTrue(all(tube["id"] == "mekanism:basic_pressurized_tube" and "chemical" not in tube
                                for tube in (tube1, tube2)))
            self.assertEqual(crystallizer.get("mekanism_crystallizer_input"), brine if carried else None)
            self.assertEqual(crystallizer["energy"], 0)
            self.assertNotIn("Items", crystallizer)

    def test_unpowered_crystallizer_survives_restart_under_world_override(self):
        settings = snapshot("settings")
        for scope in ("profile", "world"):
            self.assertEqual(settings[scope], {"maxUpgradeMultiplier": CRYSTALLIZER[f"{scope}_multiplier"]})
        before, paused, held, resumed = (snapshot(stage) for stage in ("ox102", "pause", "hold", "resume"))
        self.assertEqual(time(paused) - time(before), CRYSTALLIZER["paid_ticks"])
        self.assertEqual(time(held) - time(paused), CRYSTALLIZER["starved_ticks"])
        self.assertGreater(time(resumed), time(held))
        rows = [block_data(text) for text in paused["blocks"]]
        self.assertEqual(rows, [block_data(text) for text in held["blocks"]])
        self.assertEqual(rows, [block_data(text) for text in resumed["blocks"]])
        saved = snapshot("pause-disk")
        self.assertEqual(rows, [{key: value for key, value in row.items() if key != "keepPacked"} for row in saved])
        crystallizer, barrel = rows[-2:]
        self.assertEqual(crystallizer["id"], "mekanism:chemical_crystallizer")
        self.assertEqual(crystallizer["mekanism_crystallizer_progress"], CRYSTALLIZER["paid_ticks"])
        self.assertEqual(crystallizer["mekanism_crystallizer_work"], CRYSTALLIZER["recipe"])
        self.assertEqual(crystallizer["mekanism_crystallizer_input"], {
            "id": "mekanism:brine", "amount": CRYSTALLIZER["remaining_brine_mb"],
        })
        self.assertEqual(crystallizer["mekanism_upgrades"], {"speed": CRYSTALLIZER["speed_upgrades"]})
        self.assertEqual(crystallizer["energy"], 0)
        self.assertNotIn("Items", crystallizer)
        self.assertEqual(barrel["Items"], [item(0, SALT, CRYSTALLIZER["existing_barrel_salt"])])

    def test_reviewed_ore_tag_added_without_changing_other_members(self):
        tag = f'#{TAG["id"]}'
        before, after = snapshot("block-tags"), snapshot("resume")["extra"]
        self.assertTrue(before[tag].startswith(f'Unknown block tag \'{TAG["id"]}\''))
        self.assertEqual(after[tag], "Test passed")
        for result in (before, after):
            self.assertEqual(result[TAG["ores"][0]], "Test passed")
            self.assertEqual(result["#minecraft:mineable/pickaxe"], "Test passed")
            self.assertEqual(result["#c:ores"], "Test failed")
        pack = snapshot("pack-info")
        self.assertEqual((pack["old"], pack["new"]), (TAG["before_sha256"], TAG["after_sha256"]))
        updated = (CAPTURES / "salt-pack.zip").read_bytes()
        self.assertEqual(sha256(updated).hexdigest(), pack["new"])
        # Recover the exact baseline in memory. The local backups may be moved back on restore.
        baseline = BytesIO()
        with ZipFile(BytesIO(updated)) as amended, ZipFile(baseline, "w") as original:
            self.assertEqual(amended.namelist().count(TAG["member"]), 1)
            self.assertEqual(json.loads(amended.read(TAG["member"])), {"replace": False, "values": TAG["ores"]})
            for name in amended.namelist():
                if name != TAG["member"]:
                    member = ZipInfo(name)
                    member.create_system = 0
                    original.writestr(member, amended.read(name))
        self.assertEqual(sha256(baseline.getvalue()).hexdigest(), pack["old"])

    def test_assembled_miner_outputs_salt_with_both_ore_types(self):
        stages = ("miner-before", "miner-assembled", "miner-normal", "miner-deep-before", "miner-deep")
        samples = [snapshot(stage) for stage in stages]
        machines = [block_data(sample["machine"]) for sample in samples]
        logic = item(13, "infinity_nexus_core:logic_component")
        self.assertEqual([machine["structure"] for machine in machines], [0, 1, 1, 1, 1])
        self.assertEqual(machines[0]["Items"], [logic, item(17, "infinity_nexus_miner:iron_structure", MINER["assembly_blocks_used"])])
        self.assertEqual(machines[1]["Items"], [logic])
        self.assertEqual(machines[2], machines[3] | {"verify": machines[2]["verify"]})
        expected_ores = [TAG["ores"][0]] * 3 + [TAG["ores"][1]] * 2
        for sample, machine, ore in zip(samples, machines, expected_ores, strict=True):
            self.assertEqual(machine["id"], "infinity_nexus_miner:miner")
            self.assertEqual((machine["active"], machine["progress"], machine["energy"]), (0, 0, 0))
            self.assertTrue(sample["ore"]["loaded"])
            self.assertEqual((sample["ore"]["block"], sample["ore"]["state"]), (ore, ore))
            self.assertEqual((sample["salt"], sample["tag"]), ("Test passed", "Test passed"))
        for index, (sample, machine, ore) in enumerate(zip(samples[2::2], machines[2::2], TAG["ores"], strict=True)):
            with self.subTest(ore=ore):
                self.assertGreaterEqual(time(sample) - time(samples[index * 2 + 1]), MINER["max_progress"])
                self.assertEqual((machine["render_item"], machine["max_progress"]), (ore, MINER["max_progress"]))
                self.assertEqual(machine["Items"], [
                    item(0, SALT, MINER["outputs_after_each_ore"][index]),
                    logic | {"components": {"minecraft:damage": MINER["component_damage_after_each_ore"][index]}},
                ])
