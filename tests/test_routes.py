import json
from pathlib import Path
import runpy
import tempfile
import unittest
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
ROUTES = runpy.run_path(str(ROOT / "tools" / "check-routes.py"))
Recipe = ROUTES["Recipe"]
normal_recipe = ROUTES["normal_recipe"]
resolve_recipes = ROUTES["resolve_recipes"]
machine_rules = ROUTES["machine_rules"]


class RouteTests(unittest.TestCase):
    def test_unseeded_recoloring_cycle_stays_unreachable(self):
        recipes = [
            Recipe("dye white", "rs:white_controller", (("rs:blue_controller",),)),
            Recipe("dye blue", "rs:blue_controller", (("rs:white_controller",),)),
        ]
        reached, candidates = resolve_recipes(recipes, {}, set())
        self.assertNotIn("rs:white_controller", reached)
        self.assertIn("cycle", json.dumps(ROUTES["describe"]("rs:white_controller", reached, candidates)))

    def test_tag_alternatives_resolve_without_confusing_and_or(self):
        recipes = [Recipe("forge", "sample:fixture", (("#c:sheet", "sample:alternate"), ("minecraft:coal",)))]
        tags = {"c:sheet": ("#c:metals",), "c:metals": ("minecraft:copper_ingot",)}
        empty, _ = resolve_recipes(recipes, tags, {"minecraft:copper_ingot"})
        reached, _ = resolve_recipes(recipes, tags, {"minecraft:coal", "minecraft:copper_ingot"})
        self.assertNotIn("sample:fixture", empty)
        self.assertEqual(reached["sample:fixture"]["uses"], ["minecraft:coal", "minecraft:copper_ingot"])

    def test_smelting_requires_fuel_and_station(self):
        row = {"type": "minecraft:smelting", "ingredient": "minecraft:raw_iron", "result": {"id": "minecraft:iron_ingot"}}
        rule = normal_recipe("minecraft:iron_ingot_from_smelting_raw_iron", row, set())
        materials = {"minecraft:raw_iron", "minecraft:coal"}
        reached, _ = resolve_recipes([rule], {}, materials)
        self.assertNotIn("minecraft:iron_ingot", reached)
        reached, _ = resolve_recipes([rule], {}, materials | {"minecraft:furnace"})
        self.assertIn("minecraft:iron_ingot", reached)

    def test_mod_conditions_skip_missing_or_unsupported_integrations(self):
        recipe = {
            "type": "minecraft:crafting_shapeless",
            "ingredients": ["minecraft:stone"],
            "result": {"id": "sample:output"},
            "neoforge:conditions": [{"type": "neoforge:mod_loaded", "modid": "fixture"}],
        }
        self.assertIsNone(normal_recipe("gated", recipe, set()))
        self.assertIsNotNone(normal_recipe("gated", recipe, {"fixture"}))
        recipe["neoforge:conditions"] = [{"type": "neoforge:unknown", "modid": "fixture"}]
        self.assertIsNone(normal_recipe("gated", recipe, {"fixture"}))

    def test_ae2_crank_bootstrap_and_refined_storage_energy_gate(self):
        tags = ROUTES["BUILTIN_TAGS"]
        recipes = machine_rules({}, tags)
        plain = {"minecraft:compass", "ae2:charger", *ROUTES["RS_TARGETS"]}
        blocked, _ = resolve_recipes(recipes, tags["item"], plain)
        self.assertNotIn("ae2:meteorite_compass", blocked)
        self.assertNotIn("@refined/supply-requirement", blocked)
        reached, _ = resolve_recipes(recipes, tags["item"], plain | {"ae2:crank", "@config/refined-energy-off"})
        self.assertIn("ae2:meteorite_compass", reached)
        self.assertIn("@refined/supply-requirement", reached)

    def test_nexus_uses_block_ore_tags_and_casing_for_each_tier(self):
        tags = {
            "block": {"c:ores/copper": ("minecraft:copper_ore",), "c:ores/iron": ("minecraft:iron_ore",)},
            "item": {
                "infinity_nexus_core:up_1": ("infinity_nexus_core:redstone_component",),
                "infinity_nexus_core:up_3": ("infinity_nexus_core:reinforced_component",),
            },
        }
        data = {
            f"infinity_nexus_miner:miner/minecraft/{ore}_ore": {
                "type": "infinity_nexus_miner:mining",
                "ingredient": f"#c:ores/{ore}",
                "level": f"#infinity_nexus_core:up_{tier}",
                "output": {"id": f"minecraft:raw_{ore}"},
            }
            for ore, tier in (("copper", 1), ("iron", 3))
        }
        starter = {
            "infinity_nexus_miner:miner", "minecraft:coal", "@world/miner-structure",
            "infinity_nexus_core:redstone_component", "infinity_nexus_miner:wood_structure",
            "infinity_nexus_core:basic_component", "infinity_nexus_core:reinforced_component",
            "@terrain/minecraft:copper_ore", "@terrain/minecraft:iron_ore",
        }
        recipes = machine_rules(data, tags)
        reached, _ = resolve_recipes(recipes, tags["item"], starter)
        self.assertIn("@nexus/raw_copper", reached)
        self.assertIn("infinity_nexus_miner:amber_crystal", reached)
        self.assertNotIn("infinity_nexus_miner:marine_crystal", reached)
        self.assertNotIn("@nexus/raw_iron", reached)
        reached, _ = resolve_recipes(recipes, tags["item"], starter | {"infinity_nexus_miner:stone_structure"})
        self.assertIn("infinity_nexus_miner:marine_crystal", reached)
        self.assertNotIn("@nexus/raw_iron", reached)
        reached, _ = resolve_recipes(recipes, tags["item"], starter | {"infinity_nexus_miner:copper_structure"})
        self.assertIn("@nexus/raw_iron", reached)

    def test_archives_layer_tags_with_replace_and_check_vanilla_version(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            vanilla = root / "vanilla.jar"
            package = root / "mod.hmod"
            tag = "data/c/tags/block/ores/copper.json"
            with ZipFile(vanilla, "w") as jar:
                jar.writestr("version.json", '{"id":"26.4.1"}')
                jar.writestr(tag, '{"values":["minecraft:test_vanilla_ore"]}')
            with ZipFile(package, "w") as jar:
                jar.writestr("horizon-mod.toml", 'id = "fixture"')
                jar.writestr(tag, '{"replace":true,"values":[{"id":"fixture:ore","required":false}]}')
            _, tags, mods = ROUTES["read_sources"](vanilla, [package])
            self.assertEqual(tags["block"]["c:ores/copper"], ["fixture:ore"])
            self.assertEqual(mods, {"fixture"})
            with ZipFile(vanilla, "w") as jar:
                jar.writestr("version.json", '{"id":"26.3"}')
            with self.assertRaisesRegex(ValueError, "not the Minecraft 26.4.1"):
                ROUTES["read_sources"](vanilla, [package])


if __name__ == "__main__":
    unittest.main()
