"""Cross-check the live encounter, pearl diagnostic and restart measurements."""
from collections import Counter
import json
from pathlib import Path
import runpy
import unittest

ROOT = Path(__file__).resolve().parents[1]
RUN = json.loads((ROOT / "tests/workshop-end.json").read_bytes())
POINTS = RUN["checkpoints"]
SAVE = runpy.run_path(str(ROOT / "integrations/worldgen/check_end_fight.py"))
END = "minecraft:the_end"


class WorkshopEndPlay(unittest.TestCase):
    def test_portal_and_reentry(self):
        gate = RUN["portal"]["counts"]
        self.assertEqual(gate["minecraft:end_portal_frame"], 12)
        self.assertEqual(gate["minecraft:end_portal"], 9)
        for name in ("arrival", "second_entry"):
            self.assertEqual(POINTS[name]["position"], [100.5, 49, 0.5])
            self.assertEqual(POINTS[name]["dimension"], END)
        self.assertEqual(POINTS["arrival"]["dragon_hp"], 200)
        self.assertEqual(POINTS["arena"]["crystals"], 10)
        self.assertEqual(POINTS["cleared"]["crystals"], 0)
        self.assertIsNone(POINTS["second_entry"]["dragon_hp"])
        self.assertEqual(POINTS["credits"]["screen"], "win")
        for name in ("returned", "second_exit"):
            self.assertEqual(POINTS[name]["dimension"], "minecraft:overworld")
            self.assertEqual(POINTS[name]["screen"], "playing")
            self.assertGreater(POINTS[name]["xp"], 0)
        self.assertEqual(POINTS["returned"]["xp"], POINTS["second_exit"]["xp"])
        SAVE["validate"](RUN["closed_save"])

    def test_refined_obsidian_sword(self):
        sword = RUN["sword"]
        end = POINTS["finishing"]
        self.assertEqual(end["held"], "mekanismtools:refined_obsidian_sword")
        wear = sword["durability_before_swing"] + [end["durability"]]
        hp = [POINTS["cleared"]["dragon_hp"]] + sword["remaining_hp"]
        self.assertEqual(hp[0], sword["before"])
        self.assertEqual(len(hp), len(wear))
        damage = Counter()
        for old, new, start, stop in zip(hp, hp[1:], wear, wear[1:]):
            self.assertGreaterEqual(old, new)
            self.assertEqual(start - stop, int(new < old))
            damage[old - new] += 1
        self.assertGreater(damage[sword["attack"]], 0)
        self.assertGreater(damage[4], 0)
        self.assertEqual(hp[-1], end["dragon_hp"])
        self.assertEqual(hp[-1], 1)
        self.assertIsNone(POINTS["victory"]["dragon_hp"])
        self.assertEqual(POINTS["second_out"]["durability"], end["durability"])

    def test_gateway_crossings(self):
        for name in ("crawl2", "second_out", "loaded_pearl", "resumed"):
            self.assertEqual(POINTS[name]["dimension"], END)
            self.assertLess(POINTS[name]["position"][0], -1100)
        for name in ("back_crawl", "second_back"):
            self.assertEqual(POINTS[name]["dimension"], END)
            self.assertAlmostEqual(POINTS[name]["position"][0], -92, delta=4)
        for name in ("unloaded_control", "unloaded_wait"):
            self.assertEqual(POINTS[name]["position"], [-91.5, 74, 35.5])
        # Activating the destination completed the stalled throw without a second pearl.
        self.assertEqual(POINTS["unloaded_wait"]["count"], POINTS["resumed"]["count"])
        self.assertEqual(POINTS["resumed"]["position"], POINTS["loaded_pearl"]["position"])
