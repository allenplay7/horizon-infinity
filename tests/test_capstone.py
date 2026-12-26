"""Check the original Workshop capstone data and local route validator."""
import io
import json
from pathlib import Path
import runpy
import tempfile
import tomllib
import unittest
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
CAPSTONE = runpy.run_path(str(ROOT / "progression/endgame/build-capstone.py"))


class CapstoneTests(unittest.TestCase):
    def test_packaged_bytes_and_provider_dependencies(self):
        output = io.BytesIO()
        CAPSTONE["build"](output)
        artifact = ROOT / "progression/endgame/build" / CAPSTONE["FILENAME"]
        self.assertEqual(output.getvalue(), artifact.read_bytes())
        with ZipFile(output) as archive:
            self.assertEqual(len(archive.namelist()), 8)
            manifest = tomllib.loads(archive.read("horizon-mod.toml").decode())
            self.assertEqual(manifest["side"], "both")
            deps = manifest["dependencies"]
            self.assertEqual(set(deps), {
                "computercraft", "elevatorid", "infinity_expedition", "infinity_materials",
                "infinity_workshop", "mekanismtools", "toms_storage",
            })
            self.assertTrue(all(version.startswith("=") for version in deps.values()))

    def test_recipe_uses_each_distinct_locked_input_once(self):
        namespace = CAPSTONE["ID"]
        item = CAPSTONE["ITEM"]
        entries = CAPSTONE["entries"]()
        path = f"data/{namespace}/recipe/frontier_beacon_core.json"
        recipe = json.loads(entries[path])
        symbols = "".join(recipe["pattern"]).replace(" ", "")
        self.assertEqual(len(symbols), len(set(symbols)))
        self.assertEqual(set(symbols), set(recipe["key"]))
        self.assertEqual(set(recipe["key"].values()), {
            "computercraft:computer_advanced", "elevatorid:elevator_white",
            "toms_storage:ts.crafting_terminal", "mekanismtools:refined_glowstone_pickaxe",
            "minecraft:netherite_ingot",
        })
        self.assertEqual(recipe["result"], {"count": 1, "id": item})
        self.assertNotIn(item, recipe["key"].values())
        self.assertIn(f"data/{namespace}/horizon/item/frontier_beacon_core.json", entries)

    def test_chain_partitions_ingredients_and_claims_only_inventory(self):
        namespace = CAPSTONE["ID"]
        entries = CAPSTONE["entries"]()
        parent, xp, gathered = "infinity_expedition:root", 0, []
        for index, key in enumerate(("signal_cabinet", "deep_access", "beacon_core")):
            advancement = json.loads(entries[f"data/{namespace}/advancement/{key}.json"])
            self.assertEqual(advancement["parent"], parent)
            parent = f"{namespace}:{key}"
            criterion = advancement["criteria"]["collected"]
            self.assertEqual(criterion["trigger"], "minecraft:inventory_changed")
            items = [row["items"] for row in criterion["conditions"]["items"]]
            if index == 2:
                self.assertEqual(items, [CAPSTONE["ITEM"]])
            else:
                gathered.extend(items)
            xp += advancement["rewards"]["experience"]
        self.assertEqual(set(gathered), set(CAPSTONE["RECIPES"]))
        self.assertEqual(xp, 34)

    def test_route_validator_detects_output_drift(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder)
            vanilla = source / "vanilla"
            recipes = {
                item: (vanilla if mod == "minecraft" else source / mod / "data" / mod / "recipe") / path
                for item, (mod, path) in CAPSTONE["RECIPES"].items()
            }
            recipes["toms_storage:ts.storage_terminal"] = (
                source / "toms_storage/data/toms_storage/recipe/storage_terminal.json"
            )
            recipes["mekanism:ingot_osmium"] = (
                source / "mekanism/data/mekanism/recipe/processing/osmium/ingot/from_ore_smelting.json"
            )
            for item, path in recipes.items():
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(json.dumps({"result": {"id": item}}), encoding="utf-8")
            self.assertEqual(CAPSTONE["validate_routes"](source, vanilla), 8)
            recipes["minecraft:netherite_ingot"].write_text(
                '{"result":{"id":"minecraft:iron_ingot"}}', encoding="utf-8"
            )
            with self.assertRaisesRegex(ValueError, "no longer supplies minecraft:netherite_ingot"):
                CAPSTONE["validate_routes"](source, vanilla)


if __name__ == "__main__":
    unittest.main()
