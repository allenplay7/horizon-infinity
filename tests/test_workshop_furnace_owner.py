"""Replay the local owner's output click after the Infinity item art check."""
import json
from pathlib import Path
import runpy
import unittest

from test_workshop_core_pair import CAPTURES, ROOT, block_data
from test_workshop_furnace_xp import GOLD, OUTPUT, RAW_GOLD, RECIPE


@unittest.skipUnless(CAPTURES, "requires the private InfinityIcons client captures")
class IntegratedFurnaceTests(unittest.TestCase):
    def test_output_was_awarded_once_and_survived_save(self):
        def sample(tag):
            return json.loads((Path(CAPTURES).parent / "icon-check" / f"owner-{tag}.json").read_bytes())

        build = sample("build")
        trial = json.loads((ROOT / "pack/workshop-mining.json").read_bytes())
        self.assertEqual(build["autopickup"], trial["autopickup"]["sha256"])
        self.assertTrue(build["global_config"]["autoPickupBlockXp"])
        tiles = runpy.run_path(str(ROOT / "integrations/textures/build-infinity-items.py"))["ITEMS"]
        expected = {ns + ":" + item: 1 for item, ns in tiles.items()}
        for stage, xp, ingots in (("initial", 83, False), ("inputs", 83, False), ("shift-before", 83, False),
                                  ("shift-after", 87, True), ("reopen", 87, True), ("finish", 87, False)):
            with self.subTest(stage=stage):
                frame = sample(stage)
                self.assertEqual(frame["state"]["world"], "InfinityIcons")
                self.assertEqual(frame["state"]["gamemode"], "creative" if stage == "finish" else "survival")
                self.assertEqual(frame["inventory"]["counts"], expected | ({GOLD: 4} if ingots else {}))
                self.assertEqual(frame["state"]["player"]["xp"]["total"], xp)
                self.assertEqual(frame["orbs"]["entities"], [])
                self.assertEqual(frame["loose"]["entities"], [])
                if stage in ("initial", "finish"):
                    self.assertEqual(frame["block"], "minecraft:air")
                    continue
                data = block_data(frame["furnace"])
                self.assertEqual(data["id"], "minecraft:furnace")
                if stage == "inputs":
                    # The host had already finished one ingot at the first sample.
                    self.assertEqual({i["id"]: i["count"] for i in data["Items"]}, {RAW_GOLD: 3, GOLD: 1})
                    self.assertEqual(data["RecipesUsed"], {RECIPE: 1})
                    continue
                self.assertEqual(frame["screen"]["screen"], "container")
                full = stage == "shift-before"
                self.assertEqual(data["Items"], [OUTPUT] if full else [])
                self.assertEqual(data["RecipesUsed"], {RECIPE: 4} if full else {})
                slot, = (s for s in frame["screen"]["slots"] if s["slot"] == 302)
                self.assertEqual(slot.get("item"), GOLD if full else None)
                if stage == "shift-after":
                    self.assertTrue(frame["result"]["ok"])
        disk = sample("disk")
        self.assertEqual(disk["before"]["XpTotal"], 83)
        self.assertEqual(disk["after"], disk["before"] | {"XpTotal": 87})
        self.assertEqual({i["id"]: i["count"] for i in disk["after"]["Inventory"]}, expected)
