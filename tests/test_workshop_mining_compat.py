"""Replay crop harvesting, protected jobs and disabled drops on AutoPickup .4."""

from collections import Counter
from hashlib import sha256
import json
import unittest

from test_workshop_core_pair import CAPTURES, JOB, ROOT, TESTS, UNIT, block_data, capture, cell_stock
from test_workshop_cpu_collector import NO_BLOCK_ENTITY, NO_ENTITY, NOTICES, notice_delta, pick_damage
from test_workshop_mining_jobs import payload
from test_workshop_mining_pair import PAIR, assert_pair_run, barrier_intervals, debug_awards
from test_workshop_ore_baseline import (
    AIR, PICK, block_drops_enabled, ground_items, inventory_counts, ore_views, players, xp_totals,
)


REPORT = json.loads((TESTS / "workshop-mining-compat.json").read_bytes())
PATCH = ROOT / "integrations/autopickup/furnace-xp.patch"
WHEAT = "minecraft:wheat"
SEEDS = "minecraft:wheat_seeds"
RIPE = WHEAT + "[age=7]"
YOUNG = WHEAT + "[age=0]"
FARMLAND = "minecraft:farmland[moisture=7]"
HOPPER = "minecraft:hopper[enabled=true,facing=down]"
BASE_AT, CPU_AT, SIDE_AT = 2, 8, 10
CPU_POS = [408, 221, 298]


def sample(stage):
    return capture("furn-ore-suite-" + stage)


class MiningCompatibilityReceiptTests(unittest.TestCase):
    def test_reviewed_binary_matches_the_optional_trial_pin(self):
        mod = REPORT["autopickup"]
        self.assertEqual(mod["version"], "1.4.21+infinity.4")
        self.assertRegex(mod["sha256"], r"^[0-9a-f]{64}$")
        self.assertEqual(sha256(PATCH.read_bytes()).hexdigest(), mod["patch_sha256"])
        self.assertIn(f'+version = "{mod["version"]}"', PATCH.read_text(encoding="utf8"))
        trial = json.loads((ROOT / "pack/workshop-mining.json").read_bytes())["autopickup"]
        self.assertEqual((trial["version"], trial["sha256"]), (mod["version"], mod["sha256"]))
        stock = json.loads((ROOT / "pack/workshop-outlands.json").read_bytes())
        for side in ("client", "server"):
            self.assertEqual(stock[side]["autopickup"], trial["original"])
            self.assertEqual(stock[side]["clumps"], REPORT["clumps"]["sha256"])
        self.assertIs(REPORT["clumps"]["enabled"], True)

    def test_receipt_conserves_crops_jobs_and_disabled_drops(self):
        crops = REPORT["harvest"]
        self.assertEqual({name: row["clicks"] for name, row in crops.items()}, {"single": 1, "double": 2})
        for row in crops.values():
            wheat, seeds = map(sum, zip(*row["gain"], strict=True))
            self.assertEqual((row["crop"], wheat), (YOUNG, 1))
            self.assertIn(seeds, range(4))
        self.assertIsNone(crops["single"]["timing_ns"])
        self.assertGreater(crops["double"]["timing_ns"][1], 0)
        jobs = REPORT["jobs"]
        self.assertEqual(set(jobs), {"hopper", "recover", "dual"})
        for row in jobs.values():
            self.assertEqual(row["retained"] + row["recovered"], row["input"])
            self.assertEqual(row["wear"][1] - row["wear"][0], row["recovered"])
        self.assertEqual([jobs[name]["recovered"] for name in ("hopper", "recover", "dual")], [0, 1, 2])
        disabled = REPORT["no_drops"]
        self.assertEqual(disabled["blocks_broken"], [6, 6])
        self.assertEqual(disabled["rolled_items"], disabled["blocks_broken"])
        self.assertEqual([end - start for start, end in disabled["wear"]], disabled["blocks_broken"])
        self.assertEqual((disabled["awarded_items"], disabled["xp_gain"]), ([0, 0], [0, 0]))
        self.assertGreater(disabled["timing_ns"][1], 0)


@unittest.skipUnless(CAPTURES, "requires private paired Workshop compatibility captures")
class MiningCompatibilityReplayTests(unittest.TestCase):
    def setUp(self):
        self.start = sample("initial")

    def assert_clean(self, frame):
        self.assertEqual(frame["drive"], self.start["drive"])
        self.assertEqual(list(xp_totals(frame)), REPORT["xp"])
        self.assertEqual([view["entities"] for view in frame["orbs"]], [[], []])
        for guest in players(frame):
            self.assertTrue(guest["server"]["joined"])
            self.assertEqual(guest["server"]["decode_errors"], 0)
            self.assertEqual(guest["state"]["gamemode"], "survival")
            self.assertFalse(ground_items(guest))

    def assert_plot(self, frame, tiles):
        expected = [tiles.get(index, AIR) for index in range(12)]
        self.assertEqual(frame["ores"], [expected, expected])

    def test_pins_and_initial_workshop_state(self):
        host_and_guests = capture("furn-suite-pins").values()
        self.assertEqual(len(host_and_guests), 3)
        expected = (REPORT["autopickup"]["sha256"], REPORT["clumps"]["enabled"], REPORT["clumps"]["sha256"])
        for row in host_and_guests:
            self.assertEqual((row["autopickup"], row["clumps"], row["clumps_sha"]), expected)
        self.assert_clean(self.start)
        self.assert_plot(self.start, {})
        self.assertEqual([self.start[key] for key in ("base", "cpu", "side")], [NO_BLOCK_ENTITY] * 3)
        self.assertEqual(cell_stock(block_data(self.start["drive"])), REPORT["drive"])
        self.assertTrue(block_drops_enabled(self.start))
        self.assertIn("Target tick rate: 20.0 per second.", self.start["rate"])

    def test_single_and_paired_right_click_harvests_replant_once(self):
        for label, row in REPORT["harvest"].items():
            with self.subTest(harvest=label):
                before, after = map(sample, (label + "-before", label + "-after"))
                for frame, crop in ((before, RIPE), (after, row["crop"])):
                    self.assert_clean(frame)
                    self.assertTrue(block_drops_enabled(frame))
                    self.assert_plot(frame, {BASE_AT: FARMLAND, CPU_AT: crop})
                self.assertEqual(len(before["views"]), 2)
                for view in before["views"]:
                    self.assertEqual(view["kind"], "block")
                    self.assertEqual((view["block"]["pos"], view["block"]["state"]), (CPU_POS, RIPE))
                actions = after["actions"]
                self.assertEqual(len(actions), row["clicks"])
                for start, end, action in actions:
                    self.assertGreater(end, start)
                    self.assertTrue(action["ok"])
                if row["timing_ns"] is not None:
                    self.assertEqual(list(barrier_intervals(actions)), row["timing_ns"])
                for prev, now, (wheat, seeds) in zip(inventory_counts(before), inventory_counts(after), row["gain"], strict=True):
                    self.assertEqual((prev[WHEAT], prev[SEEDS]), (0, 0))
                    self.assertEqual(now, prev + Counter({WHEAT: wheat, SEEDS: seeds}))

    def test_live_hopper_preserves_the_job_and_mined_jobs_keep_separate_payloads(self):
        sources = [block_data(capture("plain-" + name + "-before")["data"]["plain"])[JOB]
                   for name in ("fixed", "manual")]
        for label, row in REPORT["jobs"].items():
            with self.subTest(job_trial=label):
                before, after = map(sample, (label + "-before", label + "-after"))
                for frame in (before, after):
                    self.assert_clean(frame)
                    self.assertTrue(block_drops_enabled(frame))
                original = [block_data(before[key])[JOB] for key in ("cpu", "side")[:row["input"]]]
                self.assertEqual(original, sources[:row["input"]])
                result = after["result"]
                target = before["target"]["block"]
                self.assertEqual((target["pos"], target["state"]), (CPU_POS, result["block_before"]))
                self.assertEqual(before["keys"], ["Backquote"] if label == "dual" else [])
                self.assertTrue(result["ok"])
                self.assertEqual(result["pos"], CPU_POS)
                self.assertEqual((result["drops"], result["on_ground"], result["items_left_on_ground"]), ({}, [], 0))
                expected_items = {UNIT: row["recovered"]} if row["recovered"] else {}
                self.assertEqual(result["picked_up"], expected_items)
                west_before, east_before = players(before)
                west_after, east_after = players(after)
                self.assertEqual(east_after["inventory"], east_before["inventory"])
                self.assertEqual([pick_damage(west_before), pick_damage(west_after)], row["wear"])
                for guest in (west_before, west_after):
                    self.assertEqual(guest["inventory"]["held"]["item"], PICK)
                self.assertEqual(inventory_counts(after)[0], inventory_counts(before)[0] + Counter(expected_items))
                unit_tiles = {index: result["block_before"] for index in (CPU_AT, SIDE_AT)[:row["input"]]}
                if label == "hopper":
                    self.assert_plot(before, unit_tiles | {BASE_AT: HOPPER})
                    self.assertEqual(before["ores"], after["ores"])
                    self.assertEqual(after["cpu"], before["cpu"])
                    self.assertEqual(west_after["inventory"], west_before["inventory"])
                    self.assertEqual(result["block"], result["block_before"])
                    self.assertEqual(notice_delta(before, after, NOTICES["hopper"]), (1, 0))
                    self.assertEqual((after["base"], block_data(after["base"])["Items"]), (before["base"], []))
                else:
                    self.assert_plot(before, unit_tiles)
                    self.assert_plot(after, {})
                    self.assertEqual((result["block"], after["cpu"], after["side"]), (AIR, NO_BLOCK_ENTITY, NO_BLOCK_ENTITY))
                    self.assertEqual(notice_delta(before, after, NOTICES["hopper"]), (0, 0))
                returned = [stack for stack in west_after["inventory"]["hotbar"] if stack.get("item") == UNIT]
                self.assertEqual([stack["count"] for stack in returned], [1] * row["recovered"])
                expected_jobs = [dict(job, remaining=0, tasks=[], work=[]) for job in original[:row["recovered"]]]
                for job in expected_jobs:
                    del job["paused"]
                self.assertCountEqual([payload(stack) for stack in returned], expected_jobs)
                if label == "dual":
                    awards, other = debug_awards(before, after)
                    award, = awards
                    self.assertEqual((award.broken, award.planned, award.damage_before, award.damage_after, award.xp),
                                     (2, 2, *row["wear"], 0))
                    self.assertEqual(other, ())

    def test_disabled_drops_give_neither_items_nor_experience_to_either_miner(self):
        before, after, settled = (sample("nodrops-" + label) for label in ("before", "after", "settled"))
        for frame in (before, after, settled):
            self.assert_clean(frame)
        disabled = REPORT["no_drops"]
        expected = {
            "block_drops": False,
            "debug": [[blocks, blocks, rolled, xp] for blocks, rolled, xp in zip(
                disabled["blocks_broken"], disabled["rolled_items"], disabled["xp_gain"], strict=True)],
            "inventory_gain": [{}, {}],
            "wear": [end - start for start, end in disabled["wear"]],
            "xp_gain": disabled["xp_gain"],
            "timing_ns": disabled["timing_ns"],
        }
        assert_pair_run(self, before, after, expected, ore_input=PAIR["fixtures"]["adjacent"], drive=REPORT["drive"])
        self.assertEqual([[pick_damage(first), pick_damage(last)] for first, last in zip(
            players(before), players(after), strict=True)], disabled["wear"])
        self.assertEqual(ore_views(settled), ore_views(after))
        self.assertEqual(inventory_counts(settled), inventory_counts(before))
        self.assertEqual([sum(event[2]["picked_up"].values()) for event in after["outcomes"]], disabled["awarded_items"])
        self.assertEqual((before["original"], after["recheck"], settled["remaining"]), (NO_ENTITY,) * 3)
