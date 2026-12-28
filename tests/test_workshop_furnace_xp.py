"""Replay two-guest furnace XP and block-break timing on the Workshop fixture."""

from collections import Counter
import json
import re
import unittest

from test_workshop_core_pair import CAPTURES, TESTS, block_data, capture
from test_workshop_mining_pair import barrier_intervals
from test_workshop_ore_baseline import AIR, block_drops_enabled, inventory_counts, players


REPORT = json.loads((TESTS / "workshop-furnace-xp.json").read_bytes())
SLAB = json.loads((TESTS / "workshop-mining-xp.json").read_bytes())["slab"]
RUNS, BATCHES = REPORT["runs"], REPORT["batches"]
GOLD = "minecraft:gold_ingot"
RAW_GOLD = "minecraft:raw_gold"
TORCH = "minecraft:torch"
SNOW = "minecraft:snow"
RECIPE = "minecraft:gold_ingot_from_smelting_raw_gold"
ORIGIN = [408, 220, 298]
OUTPUT = {"Slot": 2, "id": GOLD, "count": 4}
GAME_TIME = re.compile(r"The game time is (\d+) tick\(s\)")


def sample(stage):
    return capture("furn-" + stage)


def parse_tick(reply):
    match = GAME_TIME.fullmatch(reply)
    if match:
        return int(match[1])
    if reply and "fail" not in reply.lower():
        raise ValueError("Unrecognized furnace timing response")
    return None


def tick_bounds(after):
    """Read successful console probes, preserving the older post-only format."""
    pre, post = [], []
    for first, second in after["observations"]:
        if isinstance(first, str):
            pre.append(parse_tick(first))
        elif type(first) is not int or first < 0:
            raise ValueError("Invalid elapsed time in furnace probe")
        post.append(parse_tick(second))
    finish, = (value for value in post if value is not None)
    if post[-1] != finish:
        raise ValueError("Furnace probes continued past the first successful postcondition")
    return [max(value for value in [parse_tick(after["first"]), *pre] if value is not None), finish]


def xp(frame):
    return [guest["player"]["xp"]["total"] for guest in players(frame)]


class FurnaceReportTests(unittest.TestCase):
    def test_public_batches_balance_xp_and_include_a_same_tick_creative_control(self):
        self.assertTrue(any(row["block"] == AIR for row in RUNS.values()))
        self.assertEqual({stage.split("-", 1)[0] for stage in RUNS}, set(BATCHES))
        for prefix, batch in BATCHES.items():
            with self.subTest(batch=prefix):
                self.assertIs(type(batch["clumps"]), bool)
                self.assertIn(batch["version"], ("1.4.21+infinity.3", "1.4.21+infinity.4"))
                measured = [row for stage, row in RUNS.items() if stage.startswith(prefix + "-")]
                delta = [sum(pair) for pair in zip(*(row["gain"] for row in measured), strict=True)]
                self.assertEqual(batch["finish"], [a + b for a, b in zip(batch["start"], delta, strict=True)])
                same_tick_creative = []
                for row in measured:
                    self.assertIs(type(row["creative"]), bool)
                    self.assertIn(row["block"], (AIR, TORCH, SNOW))
                    self.assertIn(row["gain"], ([4, 0], [0, 4]))
                    if row["block"] == AIR:
                        self.assertIsNone(row["ticks"])
                        self.assertFalse(row["creative"])
                        self.assertEqual(row["gain"], [0, 4])
                        continue
                    start, finish = row["ticks"]
                    self.assertGreater(finish, start)
                    if row["block"] == TORCH and row["creative"] and finish - start == 1:
                        same_tick_creative.append(row["gain"])
                    if row["block"] == TORCH and not row["creative"]:
                        self.assertEqual(row["gain"], [0, 4])
                self.assertTrue(same_tick_creative)
                expected = [4, 0] if batch["version"].endswith(".3") else [0, 4]
                self.assertEqual(same_tick_creative, [expected] * len(same_tick_creative))


@unittest.skipUnless(CAPTURES, "requires the private Workshop furnace XP snapshots")
class FurnaceCaptureTests(unittest.TestCase):
    def assert_snapshot(self, frame, drive):
        self.assertEqual(frame["drive"], drive)
        for guest, total in zip(players(frame), xp(frame), strict=True):
            self.assertEqual(guest["errors"], 0)
            self.assertEqual(int(guest["xp"].rsplit(": ", 1)[1]), total)
            self.assertEqual((guest["ground"], guest["orbs"]), ([], []))

    def test_furnace_output_xp_and_console_tick_bounds(self):
        slab_runs = {
            f"suite-slab{i}": dict(ticks=ticks, gain=gain, block=SNOW, creative=False)
            for i, (ticks, gain) in enumerate(zip(SLAB["bounds"], SLAB["payouts"], strict=True), 1)
        }
        for stage, row in (RUNS | slab_runs).items():
            with self.subTest(stage=stage):
                before, after = (sample(stage + "-" + end) for end in ("before", "after"))
                if stage in slab_runs:
                    self.assertEqual(players(before)[1]["player"]["position"], SLAB["standing"])
                self.assert_snapshot(before, before["drive"])
                self.assert_snapshot(after, before["drive"])
                self.assertEqual(after.get("creative", False), row["creative"])
                self.assertEqual([end - start for start, end in zip(xp(before), xp(after), strict=True)], row["gain"])
                block = row["block"] if row["block"] != SNOW else SNOW + "[layers=1]"
                self.assertEqual(before["origin"], [block, block])
                self.assertEqual(after["origin"], [AIR, AIR])
                for old, new in zip(players(before), players(after), strict=True):
                    for key in ("position", "health"):
                        self.assertEqual(old["player"][key], new["player"][key])
                input_counts, output_counts = inventory_counts(before), inventory_counts(after)
                self.assertTrue(all(GOLD not in inv and TORCH not in inv for inv in input_counts))
                torch = Counter({TORCH: 1}) if row["block"] == TORCH and not row["creative"] else Counter()
                self.assertEqual(output_counts, (input_counts[0] + torch, input_counts[1] + Counter({GOLD: 4})))
                full, empty = (block_data(frame["furnace"]) for frame in (before, after))
                self.assertEqual((full["id"], full["cooking_total_time"]), ("minecraft:furnace", 200))
                self.assertEqual((full["Items"], full["RecipesUsed"]), ([OUTPUT], {RECIPE: 4}))
                self.assertEqual((empty["Items"], empty["RecipesUsed"]), ([], {}))
                self.assertEqual(empty["id"], full["id"])
                result, = (slot for slot in before["screen"]["slots"] if slot["slot"] == 302)
                self.assertEqual((result["item"], result["count"]), (GOLD, 4))
                if block == AIR:
                    self.assertNotIn("events", after)
                    continue
                bounds = tick_bounds(after)
                self.assertEqual(bounds, row["ticks"])
                self.assertLessEqual(parse_tick(before["time"]), bounds[0])
                self.assertLessEqual(bounds[1], parse_tick(after["time"]))
                aim = before["aim"]["block"]
                self.assertEqual((aim["pos"], aim["state"]), (ORIGIN, block))
                self.assertTrue(aim["loaded"])
                # Local call intervals validate the inputs. The console probes bracket mutations.
                barrier_intervals(after["events"])
                self.assertTrue(all(out["ok"] for _, _, out in after["events"]))
                if row["block"] == SNOW:
                    broken = after["events"][0][2]
                    self.assertEqual((broken["pos"], broken["block_before"], broken["block"]), (ORIGIN, block, AIR))
                    self.assertEqual((broken["picked_up"], broken["drops"]), ({}, {}))

    def test_real_raw_gold_was_smelted_before_the_control_extraction(self):
        for stage, row in RUNS.items():
            if row["block"] != AIR:
                continue
            with self.subTest(stage=stage):
                loaded, cooked = (sample(stage + "-" + end) for end in ("loaded", "before"))
                self.assert_snapshot(loaded, cooked["drive"])
                self.assertEqual(xp(loaded), xp(cooked))
                self.assertLess(parse_tick(loaded["time"]), parse_tick(cooked["time"]))
                furnace = block_data(loaded["furnace"])
                raw, = (stack for stack in furnace["Items"] if stack["Slot"] == 0)
                self.assertEqual(raw["id"], RAW_GOLD)
                made = furnace["RecipesUsed"].get(RECIPE, 0)
                output = [stack for stack in furnace["Items"] if stack["Slot"] == 2]
                self.assertEqual(output, [OUTPUT | {"count": made}] if made else [])
                self.assertEqual(raw["count"] + made, 4)
                self.assertEqual(furnace["cooking_total_time"], 200)

    def test_staged_batches_restore_the_floor_inventory_and_rate(self):
        for prefix, batch in BATCHES.items():
            with self.subTest(batch=prefix):
                first, last = (sample(prefix + "-" + end) for end in ("initial", "final"))
                for frame in (first, last):
                    self.assert_snapshot(frame, first["drive"])
                    self.assertTrue(block_drops_enabled(frame))
                    self.assertIn("Target tick rate: 20.0 per second.", frame["rate"])
                    self.assertEqual(frame["origin"], [AIR, AIR])
                    self.assertEqual(frame["furnace"], "The target block is not a block entity")
                self.assertEqual((xp(first), xp(last)), (batch["start"], batch["finish"]))
                for old, new in zip(players(first), players(last), strict=True):
                    self.assertEqual(old["inventory"], new["inventory"])
                    for key in ("position", "health"):
                        self.assertEqual(old["player"][key], new["player"][key])
                runs = [(sample(stage + "-before"), sample(stage + "-after"))
                        for stage in RUNS if stage.startswith(prefix + "-")]
                measured = xp(first)
                for before, after in sorted(runs, key=lambda pair: parse_tick(pair[0]["time"])):
                    self.assert_snapshot(before, first["drive"])
                    self.assertEqual(xp(before), measured)
                    measured = xp(after)
                self.assertEqual(measured, xp(last))
