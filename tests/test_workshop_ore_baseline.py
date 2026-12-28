"""Replay ordinary Workshop ore drops and the original disabled-drops XP defects."""

from collections import Counter
from hashlib import file_digest
import json
import re
import tomllib
import unittest
from zipfile import ZipFile

from test_workshop_core_pair import CAPTURES, ROOT, TESTS, block_data, capture, cell_stock


REPORT = json.loads((TESTS / "workshop-ore-baseline.json").read_bytes())
RUNS = {name: dict(zip(REPORT["columns"], values, strict=True)) for name, values in REPORT["runs"].items()}
AIR = "minecraft:air"
DIAMOND = "minecraft:diamond"
ORE = "minecraft:diamond_ore"
DEEPSLATE = "minecraft:deepslate_diamond_ore"
PICK = "minecraft:diamond_pickaxe"


def sample(stage):
    return capture("ore-" + stage)


def players(frame):
    """The miner and observer in capture order."""
    miner, observer = frame["players"].values()
    return miner, observer


def inventory_counts(frame):
    return tuple(Counter(guest["inventory"]["counts"]) for guest in players(frame))


def xp_totals(frame):
    return tuple(int(row["XpTotal"].rsplit(": ", 1)[-1]) for row in frame["xp"])


def held_pick(frame):
    return players(frame)[0]["inventory"]["held"]


def ore_views(frame):
    return tuple(tuple(block.partition("[")[0] for block in view) for view in frame["ores"])


def ground_items(guest):
    stock = Counter()
    for entity in guest["ground"]["entities"]:
        stock[entity["item"]["item"]] += entity["item"]["count"]
    return stock


def block_drops_enabled(frame):
    match = re.search(r"\b(true|false)$", frame["rule"])
    if match is None:
        raise ValueError("Missing block_drops setting in the ore capture")
    return match[1] == "true"


def pickup_enabled(line):
    match = re.search(r"\b(ON|OFF)\s+\([^)]+\)$", line)
    if match is None:
        raise ValueError("Missing AutoPickup setting in the ore capture")
    return match[1] == "ON"


def auto_pickup_enabled(frame):
    return pickup_enabled(frame["pickup"])


class WorkshopOreBaselineReceiptTests(unittest.TestCase):
    def test_live_runs_balance_the_blocks_tools_items_and_xp(self):
        xp = REPORT["initial"]["xp"][0]
        for name, case in RUNS.items():
            with self.subTest(name=name):
                before, after = case["pick_damage"]
                self.assertEqual(after - before, case["blocks"])
                self.assertEqual(case["miner_xp"][0], xp)
                xp = case["miner_xp"][1]
                if case["block_drops"]:
                    yield_items = case["inventory_gain"] if case["autopickup"] else case["ground_items"]
                    self.assertGreaterEqual(sum(yield_items.values()), case["blocks"])
                else:
                    self.assertEqual((case["inventory_gain"], case["ground_items"]), ({}, {}))
        self.assertEqual(xp, REPORT["first_save"]["xp"][0])
        self.assertEqual(RUNS["silk"]["inventory_gain"], REPORT["vein_input"])
        self.assertEqual(RUNS["silk"]["miner_xp"][0], RUNS["silk"]["miner_xp"][1])
        self.assertEqual(RUNS["plain-manual"]["ground_items"], REPORT["manual_pickup"])

    def test_disabled_drops_baseline_records_both_xp_leak_paths(self):
        gains = {name: run["miner_xp"][1] - run["miner_xp"][0]
                 for name, run in RUNS.items() if not run["block_drops"]}
        leaks = REPORT["xp_leaks_with_block_drops_disabled"]
        self.assertEqual(gains, {"no-drops": leaks["vein_miner_and_autopickup"],
                                 "control": leaks["ordinary_break_with_autopickup"], "control-manual": 0,
                                 "no-drops-manual": leaks["vein_miner_with_autopickup_disabled"]})
        self.assertTrue(all(gains[name] > 0 for name in ("no-drops", "control", "no-drops-manual")))
        pins = json.loads((ROOT / "pack/workshop-outlands.json").read_bytes())
        for side in ("client", "server"):
            self.assertEqual(REPORT["autopickup"]["sha256"], pins[side]["autopickup"])


class OreReplay:
    def assert_pair(self, frame, stock):
        self.assertEqual(cell_stock(block_data(frame["drive"])), stock)
        miner, observer = players(frame)
        for guest in (miner, observer):
            self.assertEqual(guest["state"]["gamemode"], "survival")
            self.assertTrue(guest["server"]["joined"])
        first, second = ore_views(frame)
        self.assertEqual(first, second)

    def check_runs(self, runs, prefix=""):
        stock = REPORT["initial"]["drive"]
        for name, case in runs.items():
            with self.subTest(run=name):
                before, after = (sample(f"{prefix}{name}-{stage}") for stage in ("before", "after"))
                for frame in (before, after):
                    self.assert_pair(frame, stock)
                    for player in players(frame):
                        self.assertEqual(player["server"]["decode_errors"], 0)
                self.assertEqual(block_drops_enabled(before), case["block_drops"])
                self.assertEqual(auto_pickup_enabled(before), case["autopickup"])
                if "messages" in before:
                    block_xp, = [line for line in before["messages"] if line.startswith("Block XP ")]
                    self.assertEqual(pickup_enabled(block_xp), case["autopickup"])
                mined = case["blocks"]
                expected_ores = REPORT["single_input"] if mined == 1 else REPORT["vein_input"]
                self.assertEqual(Counter(ore_views(before)[0]), Counter(expected_ores) + Counter({AIR: 12 - mined}))
                self.assertEqual(ore_views(after), ((AIR,) * 12,) * 2)
                self.assertEqual(["Backquote"] if mined > 1 else [], before["keys"])
                result = after["result"]
                self.assertTrue(result["ok"])
                self.assertEqual((result["block_before"], result["block"]), (DEEPSLATE, AIR))
                self.assertEqual((result["picked_up"], result["drops"]), (case["inventory_gain"], case["ground_items"]))
                self.assertEqual(result["items_left_on_ground"], int(bool(case["ground_items"])))
                vein_logs = [line for line in after["log"] if "Shapeless broke" in line]
                self.assertEqual(len(vein_logs), int(mined > 1))
                if vein_logs:
                    self.assertIn(f"Shapeless broke {mined} of {mined} planned blocks", vein_logs[0])
                for frame, wear, xp in zip((before, after), case["pick_damage"], case["miner_xp"], strict=True):
                    pick = held_pick(frame)
                    self.assertEqual((pick["item"], pick.get("damage", 0)), (PICK, wear))
                    self.assertEqual(xp_totals(frame), (xp, REPORT["initial"]["xp"][1]))
                    enchantments = json.loads(pick.get("components", "{}")).get("minecraft:enchantments", {})
                    expected = {"fortune": {"minecraft:fortune": 3}, "silk": {"minecraft:silk_touch": 1}}
                    self.assertEqual(enchantments, expected.get(name, {}))
                miner_before, observer_before = inventory_counts(before)
                self.assertEqual(inventory_counts(after), (miner_before + Counter(case["inventory_gain"]), observer_before))
                self.assertEqual(players(after)[1]["inventory"], players(before)[1]["inventory"])
                self.assertEqual([ground_items(guest) for guest in players(before)], [{}, {}])
                self.assertEqual([ground_items(guest) for guest in players(after)], [case["ground_items"]] * 2)
                self.assertEqual([view["entities"] for view in after["orbs"]], [[], []])

    def check_recovery(self, prefix=""):
        dropped, recovered = (sample(prefix + "plain-manual-" + stage) for stage in ("after", "recovered"))
        first, second = (guest["ground"]["entities"] for guest in players(dropped))
        self.assertEqual([entity["id"] for entity in first], [entity["id"] for entity in second])
        self.assertEqual(len(first), 1)
        self.assertEqual(ground_items(players(dropped)[0]), REPORT["manual_pickup"])
        miner, observer = inventory_counts(dropped)
        self.assertEqual(inventory_counts(recovered), (miner + Counter(REPORT["manual_pickup"]), observer))
        self.assertEqual(xp_totals(recovered), xp_totals(dropped))
        self.assertEqual([ground_items(guest) for guest in players(recovered)], [{}, {}])


@unittest.skipUnless(CAPTURES, "requires private Workshop ore baseline snapshots")
class WorkshopOreBaselineFixtureTests(OreReplay, unittest.TestCase):
    def test_stopped_trial_archive_and_initial_first_save_sanity(self):
        archive = CAPTURES.parent / "vein1.hmod"
        with archive.open("rb") as stream:
            self.assertEqual(file_digest(stream, "sha256").hexdigest(), REPORT["vein_miner"]["sha256"])
        with ZipFile(archive) as package:
            manifest = tomllib.loads(package.read("horizon-mod.toml").decode())
        self.assertEqual((manifest["id"], manifest["version"]), ("gearbox_veinminer", REPORT["vein_miner"]["version"]))
        initial, saved = map(sample, ("initial", "first-save"))
        for frame, stage in ((initial, "initial"), (saved, "first_save")):
            self.assert_pair(frame, REPORT[stage]["drive"])
            self.assertEqual(xp_totals(frame), tuple(REPORT[stage]["xp"]))
            self.assertEqual(ore_views(frame), ((AIR,) * 12,) * 2)
            self.assertEqual([ground_items(guest) for guest in players(frame)], [{}, {}])
            self.assertEqual([pickup_enabled(line) for line in frame["settings"]], [True, True])
        self.assertEqual(block_drops_enabled(saved), REPORT["first_save"]["block_drops"])
        self.assertEqual([guest["inventory"] for guest in players(saved)],
                         [guest["inventory"] for guest in players(initial)])
        self.assertTrue(REPORT["first_save"]["autopickup_default"])
        restored, = [line for line in saved["messages"] if line.startswith("Block XP ")]
        self.assertTrue(pickup_enabled(restored))

    def test_live_ore_yields_wear_and_xp_for_both_guests(self):
        self.check_runs(RUNS)

    def test_manual_pickup_collects_the_same_single_ground_stack(self):
        self.check_recovery()
