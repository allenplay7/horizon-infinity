"""Regression checks for the read-only full Outlands recipe route."""

import json
import os
from pathlib import Path
import runpy
import unittest
from unittest.mock import patch
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
SURVIVAL = runpy.run_path(str(ROOT / "progression/outlands-survival.py"))


class ExpeditionSurvivalTests(unittest.TestCase):
    def test_charger_pattern_requires_equal_widths(self):
        row = {
            "type": "minecraft:crafting_shaped",
            "pattern": ["aba", "a  ", "aba"],
            "key": {"a": "#c:ingots/iron", "b": "#c:ingots/copper"},
            "result": {"id": "ae2:charger"},
        }
        normalize = SURVIVAL["recipe_rule"]
        self.assertEqual(normalize("ae2:charger", row, {"ae2_horizon"}).output, "ae2:charger")
        row["pattern"][1] = "a "
        self.assertIsNone(normalize("ae2:charger", row, {"ae2_horizon"}))

    def test_calculation_processor_requires_the_meteorite_press(self):
        routes = SURVIVAL["ROUTES"]
        tags = {"item": {}, "block": {}}
        machines = SURVIVAL["machine_rules"]({}, tags)
        structures = {
            "ae2:structure/meteorite": {},
            "ae2:structure_set/meteorite": {"structures": [{"structure": "ae2:meteorite"}]},
        }
        cube = "ae2:blocks/mysterious_cube"
        loot = {cube: {"pools": [{"entries": [{"type": "minecraft:item", "name": "ae2:calculation_processor_press"}]}]}}
        materials = {
            "ae2:meteorite_compass", "minecraft:diamond_pickaxe", "ae2:certus_quartz_crystal",
            "ae2:printed_silicon", "minecraft:redstone", "ae2:inscriber", "ae2:crank",
        }
        untooled = materials - {"minecraft:diamond_pickaxe"}
        for worldgen, tables, starting_items, expected in (
            (structures, loot, untooled | {"minecraft:iron_pickaxe"}, True),
            (structures, loot, untooled | {"minecraft:stone_pickaxe"}, False),
            (structures, loot, materials - {"ae2:meteorite_compass"}, False),
            (structures, loot, materials, True),
            (structures, {}, materials, False),
            ({}, loot, materials, False),
            (structures, loot, materials - {"ae2:crank"}, False),
        ):
            with self.subTest(expected=expected, worldgen=bool(worldgen), loot=bool(tables)):
                rules = machines + SURVIVAL["natural_rules"](tables, worldgen)
                reached, _ = routes["resolve_recipes"](rules, tags["item"], starting_items)
                self.assertEqual("ae2:calculation_processor" in reached, expected)

    def test_star_uses_engine_drop_and_needs_the_wither_materials(self):
        rules = SURVIVAL["natural_rules"]({"minecraft:entities/wither": {}}, {})
        materials = {"minecraft:soul_sand", "minecraft:wither_skeleton_skull"}
        resolve = SURVIVAL["ROUTES"]["resolve_recipes"]
        reached, _ = resolve(rules, {}, materials)
        self.assertIn("minecraft:nether_star", reached)
        reached, _ = resolve(rules, {}, materials - {"minecraft:wither_skeleton_skull"})
        self.assertNotIn("minecraft:nether_star", reached)

    def test_packaged_core_grids_and_yield(self):
        core = json.loads((ROOT / "pack/content.lock.json").read_bytes())["infinity_core"]
        with ZipFile(ROOT / "dist" / core["file"]) as archive:
            recipes = {
                f"infinity_core:{name}": json.loads(archive.read(f"data/infinity_core/recipe/{name}.json"))
                for name in ("relay", "infinity_core")
            }
        check = SURVIVAL["core_grid_errors"]
        self.assertEqual(check(recipes), [])
        core_recipe = recipes["infinity_core:infinity_core"]
        core_recipe["result"]["count"] = 2
        self.assertIn("yield", check(recipes)[0])
        core_recipe["result"]["count"] = 1
        core_recipe["pattern"][0] = " BB"
        self.assertIn("grid", check(recipes)[0])

    def test_storage_kit_shares_batches_and_excludes_reusable_equipment(self):
        cost = SURVIVAL["storage_kit"]
        steps = {"ae2:terminal": "test:terminal", "ae2:inscriber": "test:inscriber",
                 "ae2:quartz_glass": "test:glass", "ae2:fluix_crystal": "test:fluix"}

        def recipe(output, count, *inputs):
            return {"type": "minecraft:crafting_shapeless", "ingredients": inputs,
                    "result": {"id": "ae2:" + output, "count": count}}

        recipes = {
            "test:terminal": recipe("terminal", 1, "ae2:quartz_glass", "ae2:quartz_glass",
                                    "ae2:fluix_crystal", "ae2:fluix_crystal", "ae2:fluix_crystal"),
            "test:inscriber": recipe("inscriber", 1, "ae2:quartz_glass", "ae2:quartz_glass"),
            "test:glass": recipe("quartz_glass", 4, "minecraft:glass", "minecraft:glass"),
            "test:fluix": {"type": "ae2:transform", "ingredients": ["minecraft:quartz"],
                           "result": {"id": "ae2:fluix_crystal", "count": 2}},
        }
        with patch.dict(cost.__globals__, KIT_STEPS=steps):
            result = cost(recipes, {"block": {}, "item": {}}, {"ae2_horizon"}, ["ae2:terminal"])
            self.assertEqual(result["materials"], {"minecraft:glass": 2, "minecraft:quartz": 1})
            self.assertEqual(result["spares"], {"ae2:quartz_glass": 3})
            for bad in (0, -1, True, 1.5):
                recipes["test:glass"]["result"]["count"] = bad
                with self.assertRaisesRegex(ValueError, "yield"):
                    cost(recipes, {"block": {}, "item": {}}, {"ae2_horizon"}, ["ae2:terminal"])

    def test_audits_all_fifteen_against_a_verified_server_stage(self):
        jar = os.getenv("OUTLANDS_SURVIVAL_MINECRAFT_JAR")
        profile = os.getenv("OUTLANDS_SURVIVAL_SERVER")
        if jar is None and profile is None:
            self.skipTest("Requires OUTLANDS_SURVIVAL_MINECRAFT_JAR and OUTLANDS_SURVIVAL_SERVER")
        self.assertTrue(jar and profile, "Set both local Survival fixtures")
        profile = Path(profile)
        self.assertEqual(SURVIVAL["OUTLANDS"]["check"](profile, server=True, require_defaults=True), [])
        mods = sorted((profile / "horizon-mods").glob("*.hmod"))
        packs = sorted((profile / "InfinityOutlandsPlus/datapacks").glob("*.zip"))
        sources = SURVIVAL["read_staged"](Path(jar), mods, packs)
        audit = SURVIVAL["audit"]
        report = audit(*sources)
        self.assertEqual(len(report["milestones"]), 15)
        self.assertTrue(all(report["milestones"].values()), report["targets"])
        self.assertEqual(report["core_grid_errors"], [])
        self.assertEqual(report["final_crafts_ingredients"], {
            "ae2:engineering_processor": 2,
            "infinity_nexus_core:advanced_component": 2,
            "minecraft:copper_ingot": 4,
            "minecraft:echo_shard": 4,
            "minecraft:nether_star": 1,
            "minecraft:redstone": 4,
        })

        self.assertEqual(report["storage_kit_errors"], [])
        plan = report["storage_kit"]
        self.assertEqual(plan["materials"]["ae2:certus_quartz_crystal"], 21)
        self.assertEqual(plan["materials"]["minecraft:redstone"], 18)
        self.assertEqual(plan["batches"]["ae2:printed_silicon"], 6)
        self.assertEqual(plan["spares"]["ae2:fluix_glass_cable"], 2)
        self.assertEqual(plan["furnace_ticks"], 1200)

        recipes, tags, loot, worldgen, installed = sources
        cable = SURVIVAL["KIT_STEPS"]["ae2:fluix_glass_cable"]
        smaller = dict(recipes)
        smaller[cable] = recipes[cable] | {"result": dict(recipes[cable]["result"], count=1)}
        short = audit(smaller, tags, loot, worldgen, installed)
        self.assertTrue(short["milestones"]["storage_kit"])
        self.assertEqual(short["storage_kit"]["batches"]["ae2:fluix_glass_cable"], 2)
        self.assertTrue(short["storage_kit_errors"])
        missing = {name: row for name, row in recipes.items() if name != cable}
        self.assertIsNone(audit(missing, tags, loot, worldgen, installed)["storage_kit"])
        no_calculation_press = dict(loot)
        cube = json.dumps(loot["ae2:blocks/mysterious_cube"])
        no_calculation_press["ae2:blocks/mysterious_cube"] = json.loads(
            cube.replace("ae2:calculation_processor_press", "ae2:fixture_invalid_press")
        )
        blocked = audit(recipes, tags, no_calculation_press, worldgen, installed)["milestones"]
        self.assertIs(blocked["storage_kit"], True)
        self.assertIs(blocked["pattern_workshop"], False)
        self.assertIs(blocked["bulk_grid"], False)

        no_echo_shards = dict(loot)
        del no_echo_shards["minecraft:chests/ancient_city"]
        blocked = audit(recipes, tags, no_echo_shards, worldgen, installed)["milestones"]
        self.assertIs(blocked["dark_archive"], False)
        self.assertIs(blocked["engineering_stock"], False)
        self.assertIs(blocked["resonance_relay"], True)
        self.assertIs(blocked["infinity_core"], False)


if __name__ == "__main__":
    unittest.main()
