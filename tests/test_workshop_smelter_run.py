"""Check the paired inventories, blocked furnace and portable layout planner."""
import json
from pathlib import Path
import re
import runpy
import shutil
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]
RUN = json.loads((ROOT / "tests/workshop-smelter.json").read_bytes())
CHECK = runpy.run_path(str(ROOT / "integrations/automation/check_smelter.py"))
STAGES = RUN["observations"]


class WorkshopSmelterRun(unittest.TestCase):
    def test_furnace_and_item_filters(self):
        count = RUN["inputs"]["raw_iron_per_batch"]
        for name, row in STAGES.items():
            with self.subTest(stage=name):
                self.assertEqual(row["ore"], {"cobblestone": 9})
                self.assertEqual(row["fuel"], {"charcoal": 3})
                self.assertEqual(row["local"], row["remote"])
                # Two views of one shared inventory. Count it once.
                in_furnace = sum(row["furnace"].values())
                if "barrel" in row:
                    self.assertEqual(row["barrel"], {"iron_ingot": count})
                    self.assertFalse(row["hopper"])
                if name in ("full", "before_restart", "after_restart", "blocked", "backed_up"):
                    self.assertEqual(row["local"], [54, 54])
                    self.assertEqual(in_furnace, count)
                elif name == "settled":
                    self.assertEqual(row["local"], [54, 53 + count])
                    self.assertFalse(row["furnace"])
                else:
                    self.assertEqual(in_furnace + row["local"][1], count)
        self.assertEqual(STAGES["before_restart"], STAGES["after_restart"])
        self.assertEqual(STAGES["before_restart"]["furnace"], {"raw_iron": 5, "iron_ingot": 3})
        self.assertEqual(STAGES["backed_up"]["furnace"], {"iron_ingot": count})
        self.assertEqual(STAGES["verified"]["local"], [1, count])
        CHECK["validate"](RUN["save"])

    def test_energy_channel(self):
        self.assertEqual(STAGES["gated"]["starter_fe"], 0)
        self.assertGreater(STAGES["gated"]["basic_fe"], 0)
        self.assertGreater(STAGES["running"]["starter_fe"], 0)
        self.assertEqual(STAGES["verified"]["starter_fe"], 48000)
        self.assertEqual(STAGES["verified"]["basic_fe"], 0)
        for row in STAGES.values():
            self.assertEqual(row["starter_fe"] % 32, 0)

    def test_open_remote_inventory(self):
        menu = RUN["remote_menu"]
        for sample in menu.values():
            self.assertEqual(sample["chest_dirt"] + sample["player_dirt"], 54)
        self.assertEqual(menu["filled"]["chest_dirt"], 54)
        self.assertEqual(menu["settled"]["chest_dirt"], 53)
        self.assertEqual(menu["settled"]["chest_iron_ingot"], 8)
        self.assertEqual(menu["cleared"]["player_dirt"], 54)
        self.assertEqual(menu["cleared"]["chest_iron_ingot"], 8)

    @unittest.skipUnless(shutil.which("node"), "Node.js required to run the offline planner")
    def test_interactive_layout(self):
        page = (ROOT / "docs/smelter.html").read_text("utf8")
        source = re.search('<script id="layout">(.+?)</script>', page, re.S)[1]
        program = source + "console.log(JSON.stringify([blueprint(1,222,-8,271), blueprint(-20,70,5,390)]))"
        base, moved = json.loads(subprocess.check_output(["node", "-"], input=program.encode()))
        self.assertEqual([cmd[1:] for _, group in base["config"] for cmd in group], RUN["commands"])
        self.assertEqual(len(base["blocks"]), 26)
        positions = {tuple(map(int, b["pos"].split())) for b in base["blocks"]}
        self.assertEqual(len(positions), len(base["blocks"]))
        for key, (pos, _) in CHECK["PARTS"].items():
            if key not in ("barrel", "hopper"):
                self.assertIn(pos, positions)
        self.assertEqual(moved["config"][0][1][-1], "/dimstorage channel -6 69 9 390")
        for old, new in zip(base["blocks"], moved["blocks"], strict=True):
            expected = [int(n) + d for n, d in zip(old["pos"].split(), (-21, -152, 13))]
            self.assertEqual(expected, list(map(int, new["pos"].split())))
