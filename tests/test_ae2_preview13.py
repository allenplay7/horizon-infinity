"""Check the isolated, source-built AE2 Preview 13.1 migration."""
from collections import Counter
from pathlib import Path
import json
import runpy
import unittest

from test_outlands_cpu import (CPU_POS, DRIVE_POS, FIXTURE, JOB, LOG, PLANKS, PROVIDER_POS,
                               ROOT, SEQUENCE, block_entities, chunk_at, saved_player_stock, stored_items)
from test_outlands_travel import read

TRIAL = read(ROOT / "tests/ae2-preview13.json")
UPDATES = runpy.run_path(str(ROOT / "tools/check-updates.py"))


class PreviewTests(unittest.TestCase):
    def test_model_and_version_barriers(self):
        one, two = TRIAL["first"], TRIAL["second"]
        self.assertEqual(one["order"], one["logs"] * 4 + one["planks"])
        self.assertEqual(two["order"], two["paused_logs"] * 4 + two["paused_planks"])
        self.assertEqual(two["order"], two["supplied_logs"] * 4)
        self.assertEqual(TRIAL["base_items"] + one["order"], one["stored_total"])
        self.assertEqual(one["stored_total"] + two["order"], two["stored_total"])
        self.assertEqual(len(UPDATES["ae2_progression_paths"]()), TRIAL["build"]["progression_files_unchanged"])
        trial = dict(version=TRIAL["version"], side="both")
        for label, roles in UPDATES["staged_profiles"]().items():
            if label not in ("Full Outlands", "Workshop"):
                continue
            for role, pins in roles.items():
                with self.subTest(profile=label, role=role), self.assertRaises(ValueError) as err:
                    UPDATES["check_roles"](trial, "ae2_horizon", [(role, pins)], {"ae2_horizon": trial})
                for mod in ("infinity_core", "infinity_expedition"):
                    self.assertIn(mod + " reports incompatible ae2_horizon", str(err.exception))


@unittest.skipUnless(FIXTURE, "requires the private Preview 13 trial")
class SavedPreviewTests(unittest.TestCase):
    folder = Path(FIXTURE or ".")

    def test_pause_resume_and_pattern_across_four_shutdowns(self):
        source = self.folder / "camp/saves/InfinityFast"
        trial = self.folder / "ae13-stopped"
        old, new = [block_entities(chunk_at(world, "minecraft:overworld", (10, 10))) for world in (source, trial)]
        self.assertEqual(saved_player_stock(source), saved_player_stock(trial))
        drive = stored_items(old[DRIVE_POS])
        self.assertEqual(drive.total(), TRIAL["base_items"])
        first, second, third, fourth = [read(self.folder / f"a13-{label}-disk.json")
                                        for label in ("first", "second", "third", "fourth")]
        self.assertEqual(first["cpu"][SEQUENCE], old[CPU_POS][SEQUENCE])
        job = second["cpu"][JOB]
        self.assertEqual(job["paused"], 1)
        self.assertEqual(job["remaining"], TRIAL["second"]["order"])
        self.assertCountEqual(job["inventory"], [
            {"key": item + "|0|0|", "count": TRIAL["second"][key]}
            for item, key in [(LOG, "paused_logs"), (PLANKS, "paused_planks")]
        ])
        self.assertNotEqual(first["cpu"][SEQUENCE], job["sequence"])
        self.assertEqual(job["sequence"], new[CPU_POS][SEQUENCE])
        for i, shot in enumerate([first, second, third, fourth]):
            self.assertEqual(old[PROVIDER_POS]["Items"], shot["provider"]["Items"])
            if i != 1:
                self.assertNotIn(JOB, shot["cpu"])
            added = TRIAL["first"]["order"] + (TRIAL["second"]["order"] if i >= 2 else 0)
            self.assertEqual(stored_items(shot["drive"]), drive + Counter({PLANKS + "|0|0|": added}))
        for k, v in TRIAL["provider"].items():
            self.assertEqual(third["provider"][k], v)
        self.assertEqual(new[CPU_POS], fourth["cpu"])
        self.assertEqual(json.loads(json.dumps(new[DRIVE_POS])), fourth["drive"])
        self.assertEqual(new[PROVIDER_POS], fourth["provider"])
        speed = read(self.folder / "a13-speed.json")
        self.assertEqual(speed["start"]["chat"], ["The game is sprinting"])
        self.assertIn("20.0 per second", str(speed["end"]["chat"]))
        self.assertIn("busy=false", speed["cpu"]["state"])

    def test_delayed_pickups_and_wear(self):
        for block in TRIAL["mining"]:
            sample = read(self.folder / f"a13-{block}.json")
            before, after = sample["before"], sample["after"]
            gained = Counter({"ae2:" + block: 1})
            if block == "charger":
                self.assertIn("ae2:certus_quartz_crystal", str(sample["machine"]))
                gained["ae2:certus_quartz_crystal"] = 1
            elif block == "mysterious_cube":
                gained = Counter({"ae2:" + name + "_press": 1 for name in
                                  ("calculation_processor", "engineering_processor", "logic_processor", "silicon")})
            self.assertTrue(sample["reply"]["ok"])
            self.assertEqual(sample["reply"]["block"], "minecraft:air")
            self.assertFalse(sample["items"]["entities"])
            self.assertEqual(Counter(before["counts"]) + gained, after["counts"])
            self.assertEqual(after["held"]["damage"], before["held"]["damage"] + 1)

    def test_recipe_reads_and_busy_calls(self):
        for name, n in zip(("first", "second", "third", "fourth"), TRIAL["busy_notices"], strict=True):
            log = (self.folder / f"a13{name}.log").read_text(encoding="utf-8")
            self.assertEqual(log.count("its wasm group is busy"), n)
            self.assertIn("JEI crafting ready: 5588 recipes", log)
            self.assertNotIn("trap/", log)
