"""Check the recorded player actions, not just a hand-written summary."""
from pathlib import Path
from collections import Counter
import gzip
import json
import runpy
import unittest

ROOT = Path(__file__).resolve().parents[1]


class RecordedSurvival(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with gzip.open(ROOT / "tests/journey.jsonl.gz", "rt", encoding="utf8") as stream:
            cls.events = [json.loads(line) for line in stream]

    def test_survival_context(self):
        allowed = runpy.run_path(str(ROOT / "tools/journey.py"))["ACTIONS"]
        self.assertTrue(all(e["action"][0] in allowed for e in self.events))
        states = [e["response"] for e in self.events if e["action"] == ["state"]]
        self.assertGreater(len(states), 10)
        for state in states:
            self.assertEqual(state["world"], "InfinityJourney")
            self.assertEqual(state["gamemode"], "survival")
        self.assertEqual(self.events[1]["action"], ["inventory"])
        self.assertEqual(self.events[1]["response"]["counts"], {})

    def test_mining_and_crafting(self):
        mining, crafting = Counter(), Counter()
        for last, event in zip(self.events, self.events[1:]):
            result = event["response"]
            if not result.get("ok"):
                continue
            if event["action"][0] == "break":
                mining[result["block_before"].split("[")[0]] += 1
            if event["action"] == ["click-slot", "200", "shift"]:
                self.assertEqual(last["action"], ["menu"])
                output = next(s["stack"] for s in last["response"]["slots"] if s["slot"] == 200)
                crafting[output["item"]] += output["count"]
        for block, minimum in {"spruce_log": 4, "iron_ore": 8, "coal_ore": 2, "copper_ore": 1}.items():
            self.assertGreaterEqual(mining["minecraft:" + block], minimum)
        for item in ("crafting_table", "wooden_pickaxe", "stone_pickaxe", "furnace"):
            self.assertGreaterEqual(crafting["minecraft:" + item], 1)
        self.assertEqual(crafting["ironfurnaces:iron_furnace"], 1)


    def test_furnace_output_and_reopen(self):
        def matching(command):
            return [(i, e["response"]) for i,e in enumerate(self.events) if e["action"][0] == command]
        placed = next(i for i,r in matching("place") if r["block"]["block"] == "ironfurnaces:iron_furnace")
        output = next(i for i,r in matching("menu") if i > placed and any(
            slot["slot"] == 302 and slot["stack"]["item"] == "minecraft:copper_ingot"
            and slot["stack"]["count"] == 2 for slot in r["slots"]))
        inventories = [(i,r["counts"]) for i,r in matching("inventory") if i > output]
        self.assertEqual(inventories[0][1]["minecraft:copper_ingot"], 2)
        self.assertEqual(inventories[0][1], inventories[1][1])
        self.assertTrue(any(i > inventories[1][0] and r.get("block") == "ironfurnaces:iron_furnace"
                            for i,r in matching("block")))
        self.assertTrue(any(i > inventories[1][0] and any(
            s["slot"] == 301 and s["stack"]["item"] == "minecraft:coal" and s["stack"]["count"] == 3
            for s in r["slots"]) for i,r in matching("menu")))

    def test_hopper_extraction_and_restart(self):
        previous = 0
        resets = []
        opened = ""
        hopper = []
        for index, event in enumerate(self.events):
            result = event["response"]
            command = event["action"][0]
            if command == "state":
                if result["ticks"] < previous:
                    resets.append(index)
                    opened = ""
                previous = result["ticks"]
            elif command == "interact":
                opened = result.get("block", {}).get("block")
            elif command == "close":
                opened = ""
            elif opened == "minecraft:hopper":
                self.assertNotEqual(command, "click-slot")
                if command == "menu":
                    contents = [slot["stack"] for slot in result["slots"] if slot["slot"] >= 300]
                    self.assertTrue(all(s["item"] == "minecraft:copper_ingot" for s in contents))
                    hopper.append((index, sum(s["count"] for s in contents)))
        self.assertEqual(len(resets), 2)
        self.assertEqual(sorted({count for i,count in hopper if i < resets[-1]}), [0,1,2])
        self.assertEqual(hopper[-1][1], 2)
        self.assertGreater(hopper[-1][0], resets[-1])
