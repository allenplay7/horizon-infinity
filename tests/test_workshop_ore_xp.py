"""Mining XP with both gamerule-aware trial packages on the same Workshop world."""

from hashlib import sha256
import json
import tomllib
import unittest
from zipfile import ZipFile

import test_workshop_ore_baseline as ore
from test_workshop_core_pair import CAPTURES, ROOT, TESTS, block_data, cell_stock

REPORT = json.loads((TESTS / "workshop-ore-xp.json").read_bytes())
RUNS = {k: dict(zip(ore.REPORT["columns"], v, strict=True)) for k, v in REPORT["runs"].items()}


class MiningExperienceTests(unittest.TestCase):
    def test_patches_and_base_versions(self):
        for name, group in (("veinminer", "vein_miner"), ("autopickup", "autopickup")):
            pin = REPORT[name]
            patch = ROOT / "integrations" / name / "block-xp.patch"
            self.assertEqual(sha256(patch.read_bytes()).hexdigest(), pin["patch"])
            self.assertEqual(pin["base"], ore.REPORT[group]["sha256"])
            self.assertNotEqual(pin["base"], pin["sha256"])
            self.assertIn(f'+version = "{pin["version"]}"', patch.read_text(encoding="utf8"))

    def test_no_experience_or_items_for_disabled_block_drops(self):
        matrix = set()
        for name, case in RUNS.items():
            if case["block_drops"]:
                continue
            matrix.add((case["blocks"], case["autopickup"]))
            self.assertFalse(ore.RUNS[name]["block_drops"])
            self.assertEqual(case["miner_xp"][0], case["miner_xp"][1])
            self.assertFalse(case["inventory_gain"] or case["ground_items"])
        self.assertEqual(REPORT["columns"], ore.REPORT["columns"])
        self.assertEqual(matrix, {(n, enabled) for n in (1, 12) for enabled in (True, False)})

    def test_enabled_drops_and_wear(self):
        self.assertEqual(set(RUNS), set(ore.RUNS) | {"distant"})
        xp = ore.REPORT["first_save"]["xp"][0]
        for name, case in RUNS.items():
            with self.subTest(run=name):
                if name in ore.RUNS:
                    for field in ("blocks", "block_drops", "autopickup"):
                        self.assertEqual(case[field], ore.RUNS[name][field])
                before, after = case["pick_damage"]
                self.assertEqual(after - before, case["blocks"])
                self.assertEqual(case["miner_xp"][0], xp)
                xp = case["miner_xp"][1]
                if not case["block_drops"]:
                    continue
                increase = xp - case["miner_xp"][0]
                if name == "silk":
                    self.assertEqual(increase, 0)
                    self.assertEqual(case["inventory_gain"], ore.REPORT["vein_input"])
                    continue
                self.assertIn(increase, range(3 * case["blocks"], 7 * case["blocks"] + 1))
                drops = case["inventory_gain"] if case["autopickup"] else case["ground_items"]
                if name == "fortune":
                    self.assertIn(drops[ore.DIAMOND], range(13, 49))
                else:
                    self.assertEqual(drops, {ore.DIAMOND: case["blocks"]})
        start, broken, replacement, finished = REPORT["last_use_xp"]
        self.assertEqual((start, broken), (xp, replacement))
        self.assertIn(broken - start, range(3, 8))
        self.assertIn(finished - replacement, range(33, 78))
        self.assertEqual(REPORT["mending_damage"], [100, 93, 93, 0])
        self.assertEqual(REPORT["mending_xp"], [finished] * 3 + [finished + 19])
        self.assertEqual(REPORT["saved_xp"], [finished + 19, 15])


@unittest.skipUnless(CAPTURES, "requires private Workshop mining XP snapshots")
class MiningExperiencePairTests(ore.OreReplay, unittest.TestCase):
    def test_trial_packages(self):
        for name, mod, archive in (("veinminer", "gearbox_veinminer", "vein2"),
                                   ("autopickup", "autopickup", "pickup1")):
            pin = REPORT[name]
            path = CAPTURES.parent / (archive + ".hmod")
            self.assertEqual(sha256(path.read_bytes()).hexdigest(), pin["sha256"])
            with ZipFile(path) as package:
                info = tomllib.loads(package.read("horizon-mod.toml").decode())
                self.assertEqual((info["id"], info["version"]), (mod, pin["version"]))

    def test_two_guests_and_block_drops(self):
        self.check_runs(RUNS, "fixed-")
        self.check_recovery("fixed-")

    def test_last_use_stops_the_chain(self):
        before, broken, new_pick, after = map(ore.sample, (
            "last-before", "last-after", "remainder-before", "remainder-after"))
        for frame in (before, broken, new_pick, after):
            self.assert_pair(frame, {"chest": 93})
            self.assertFalse(any(ore.ground_items(p) for p in ore.players(frame)))
            self.assertEqual(ore.players(frame)[1]["inventory"], ore.players(before)[1]["inventory"])
        self.assertEqual(ore.held_pick(before)["durability_left"], 1)
        self.assertNotIn(ore.PICK, ore.inventory_counts(broken)[0])
        self.assertIn("Shapeless broke 1 of 12 planned blocks", "".join(broken["log"]))
        self.assertIn("Shapeless broke 11 of 11 planned blocks", "".join(after["log"]))
        self.assertEqual(ore.ore_views(broken)[0].count(ore.AIR), 1)
        self.assertEqual(ore.ore_views(broken), ore.ore_views(new_pick))
        self.assertEqual(ore.ore_views(after), ((ore.AIR,) * 12,) * 2)
        self.assertEqual(ore.held_pick(after)["damage"], 11)
        self.assertEqual(broken["result"]["picked_up"][ore.PICK], -1)
        self.assertEqual([ore.xp_totals(f)[0] for f in (before, broken, new_pick, after)], REPORT["last_use_xp"])
        for frame, amount in ((broken, 1), (after, 11)):
            self.assertEqual(frame["result"]["picked_up"][ore.DIAMOND], amount)
            self.assertEqual(ore.inventory_counts(frame)[0][ore.DIAMOND], amount)

    def test_mending_on_one_block_and_a_vein(self):
        stages = ["mending-before", "mending-after", "mending-vein-before", "mending-vein-after"]
        frames = [ore.sample(k) for k in stages]
        for frame in frames:
            self.assert_pair(frame, {"chest": 93})
            self.assertEqual(json.loads(ore.held_pick(frame)["components"])["minecraft:enchantments"],
                             {"minecraft:mending": 1})
            self.assertEqual(ore.xp_totals(frame)[1], 15)
        self.assertEqual([ore.held_pick(f).get("damage", 0) for f in frames], REPORT["mending_damage"])
        self.assertEqual([ore.xp_totals(f)[0] for f in frames], REPORT["mending_xp"])
        for frame, count in ((frames[1], 1), (frames[3], 12)):
            self.assertEqual(frame["result"]["picked_up"], {ore.DIAMOND: count})
            self.assertEqual([view["entities"] for view in frame["orbs"]], [[], []])

    def test_temporary_site_and_cpu_on_disk(self):
        end = ore.sample("final-disk")
        self.assertEqual(end.pop("ore_area"), [ore.AIR] * 12)
        self.assertEqual(end, ore.capture("plain-stock-disk"))
        self.assertEqual(cell_stock(end["data"]["drive"]), {"chest": 93})

    def test_original_inventory_and_drive(self):
        start, restarted, end = map(ore.sample, ("first-save", "restart", "final"))
        self.assertEqual(ore.xp_totals(start), ore.xp_totals(restarted))
        self.assertEqual(ore.xp_totals(end), tuple(REPORT["saved_xp"]))
        self.assertTrue(ore.block_drops_enabled(end))
        for frame in (restarted, end):
            self.assertEqual(cell_stock(block_data(frame["drive"])), {"chest": 93})
            self.assertEqual(ore.ore_views(frame), ((ore.AIR,) * 12,) * 2)
            for old, new in zip(ore.players(start), ore.players(frame), strict=True):
                self.assertEqual(new["inventory"], old["inventory"])
                self.assertEqual(new["state"]["player"]["position"], old["state"]["player"]["position"])
                self.assertFalse(ore.ground_items(new))
            self.assertTrue(all("ON  (server default)" in line for line in frame["settings"]))
