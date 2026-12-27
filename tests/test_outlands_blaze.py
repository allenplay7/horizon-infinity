"""Check the seed-1 blaze farm separately from the unaided progression run."""
from pathlib import Path
import json
import unittest

from test_outlands_travel import EVIDENCE, TESTS, read

RUN = read(TESTS / "outlands-blaze.json")


def capture(label):
    return read(Path(EVIDENCE) / f"blaze{label}.json")


class BlazeTrial(unittest.TestCase):
    def test_progress_and_reward_math(self):
        base, drops = RUN["baseline"], RUN["rods_after_each_kill"]
        self.assertEqual(len(drops), RUN["final"]["kills"])
        self.assertTrue(all(0 <= b - a <= 1 for a, b in zip([0] + drops, drops)))
        for result in (RUN["restart"], RUN["final"]):
            n = result["kills"]
            self.assertEqual((result["rods"], result["xp"], result["wear"]),
                             (drops[n - 1], base["xp"] + 10*n, base["wear"] + n*len(RUN["health_after_hits"])))
        chapters = read(TESTS.parent / "progression/chapters.json")
        reward, = [v for c in chapters["chapters"] for v in c["goals"] if v["id"] == RUN["return"]["reward"]]
        self.assertEqual(set(reward["items"]), {"minecraft:quartz", "minecraft:blaze_rod"})
        self.assertEqual(RUN["return"]["xp"], RUN["final"]["xp"] + reward["xp"])
        self.assertEqual(RUN["return"]["xp"], RUN["return"]["xp_after_retake"])


@unittest.skipUnless(EVIDENCE, "requires disposable blaze farm measurements")
class BlazeSnapshots(unittest.TestCase):
    def test_channel_and_escape(self):
        blocks = {tuple(r[:3]): r[3] for r in capture("1-shape")["blocks"]}
        self.assertEqual(blocks[tuple(RUN["spawner"])], "minecraft:spawner")
        x, y, z = RUN["spawn_cell"]
        self.assertNotIn((x, y, z), blocks)
        self.assertNotIn((x, y+1, z), blocks)
        self.assertEqual(blocks[x, y+2, z], "minecraft:cobblestone")
        self.assertEqual(RUN["attack_position"], [x+1, y-1, z])
        lx, ly, lz = RUN["ladder"]
        for column in range(x+1, lx):
            self.assertIn("cobblestone_slab[type=top", blocks[column, y, z])
            self.assertNotIn((column, y-1, z), blocks)
            self.assertIn((column, y-2, z), blocks)
        for height in range(ly, ly+6):
            self.assertIn("minecraft:ladder", blocks[lx, height, lz])
        self.assertEqual(capture("1-path")["state"]["player"]["block_pos"][1], 65)
        self.assertEqual(capture("1-back")["state"]["player"]["block_pos"], RUN["attack_position"])

    def test_death_recovery_hits_and_drops(self):
        self.assertEqual(capture("1-chfirst")["state"]["player"]["health"], 0)
        self.assertEqual(capture("1-open")["inventory"]["counts"], capture("1-target")["inventory"]["counts"])
        labels = [("1-target", "1-line1")] + [(f"1-pair{i}a", f"1-pair{i}b") for i in range(1, 8)]
        labels.append(("1-reloada", "1-reloadb"))
        hits = [json.loads(s) for s in (Path(EVIDENCE)/"blaze1-line.jsonl").read_bytes().splitlines()]
        for i, ((a, b), actions) in enumerate(zip(labels, hits, strict=True), 1):
            before, after = capture(a), capture(b)
            mob, = [v for v in before["mobs"]["entities"] if v["id"] == actions[0]["target"]]
            self.assertEqual(mob["type"], "minecraft:blaze")
            self.assertEqual({v["target"] for v in actions}, {mob["id"]})
            self.assertEqual([v["health"] for v in actions], RUN["health_after_hits"])
            self.assertFalse(actions[-1]["alive"])
            held = after["inventory"]["held"]
            self.assertEqual((held["item"], held["damage"]), (RUN["sword"], RUN["baseline"]["wear"]+4*i))
            self.assertEqual(after["inventory"]["counts"].get("minecraft:blaze_rod", 0),
                             RUN["rods_after_each_kill"][i-1])
            player = after["state"]["player"]
            self.assertEqual((player["health"], player["xp"]["total"]), (20, RUN["baseline"]["xp"]+10*i))

    def test_low_ceiling_reload_and_chest_reward(self):
        before, after = capture("1-finish"), capture("2-open")
        self.assertEqual(before["inventory"], after["inventory"])
        for field in ("position", "health", "xp"):
            self.assertEqual(before["state"]["player"][field], after["state"]["player"][field])
        reward = RUN["return"]
        for tag in ("2-return", "2-retake"):
            shot = capture(tag)
            self.assertEqual(shot["state"]["player"]["xp"]["total"], reward["xp"])
            self.assertEqual(shot["inventory"]["counts"]["minecraft:quartz"], reward["quartz_from_chest"])
            self.assertEqual(shot["inventory"]["counts"]["minecraft:blaze_rod"], RUN["final"]["rods"])
        for item in ("minecraft:blaze_rod", "minecraft:quartz"):
            self.assertNotIn(item, capture("2-store")["inventory"]["counts"])
