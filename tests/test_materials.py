"""Verify the optional materials archive and its source linkage offline."""
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import tomllib
import unittest
from zipfile import ZipFile

MATERIALS = Path(__file__).resolve().parents[1] / "integrations" / "materials"
SPEC = importlib.util.spec_from_file_location("build_materials", MATERIALS / "build-materials.py")
builder = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = builder
SPEC.loader.exec_module(builder)


class MaterialsTests(unittest.TestCase):
    def test_distributed_archive_matches_source_and_hash(self):
        path = MATERIALS / "build" / builder.ARCHIVE
        expected = builder.package_entries()
        with ZipFile(path) as archive:
            self.assertIsNone(archive.testzip())
            self.assertEqual(archive.namelist(), sorted(expected))
            self.assertEqual({name: archive.read(name) for name in archive.namelist()}, expected)
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        self.assertEqual(
            path.with_name(path.name + ".sha256").read_text().split(), [digest, path.name]
        )

    def test_ore_outputs_and_tags_are_linked_once(self):
        entries = builder.package_entries()
        mod_id = builder.ID
        manifest = tomllib.loads(entries["horizon-mod.toml"].decode())
        self.assertEqual(manifest["dependencies"]["mekanism"], "=0.4.0+hz.0342a42")
        modifier = json.loads(entries[f"data/{mod_id}/neoforge/biome_modifier/mekanism_ores.json"])
        self.assertEqual(modifier["step"], "underground_ores")
        self.assertEqual(modifier["biomes"], "#minecraft:is_overworld")
        self.assertEqual(modifier["features"], [builder.feature_id(material) for material in builder.VEINS])
        self.assertEqual(len(modifier["features"]), len(set(modifier["features"])))
        for material in builder.VEINS:
            configured = json.loads(entries[f"data/{mod_id}/worldgen/feature/ore/{material}.json"])
            placed = json.loads(entries[f"data/{mod_id}/worldgen/placed_feature/ore/{material}.json"])
            self.assertEqual(placed["feature"], builder.feature_id(material))
            self.assertEqual(configured["type"], "minecraft:ore")
            self.assertEqual([target["state"] for target in configured["targets"]], builder.ore_ids(material))
            self.assertEqual(
                [target["target"]["tag"] for target in configured["targets"]],
                ["minecraft:stone_ore_replaceables", "minecraft:deepslate_ore_replaceables"],
            )
            self.assertEqual(placed["placement"][-1], {"type": "minecraft:biome"})
            for registry in ("block", "item"):
                tag = json.loads(entries[f"data/c/tags/{registry}/ores/{material}.json"])
                self.assertEqual(tag, {"replace": False, "values": builder.ore_ids(material)})
        self.assertFalse(any("/horizon/block/" in name for name in entries))
        for excluded in ("salt", "sulfur"):
            self.assertNotIn(f"data/c/tags/item/ores/{excluded}.json", entries)

    def test_silver_crafting_is_a_one_way_material_sink(self):
        entries = builder.package_entries()
        mod_id = builder.ID
        recipe_path = f"data/{mod_id}/recipe/silver_ingot.json"
        self.assertEqual([name for name in entries if "/recipe/" in name], [recipe_path])
        recipe = json.loads(entries[recipe_path])
        self.assertEqual(recipe["ingredients"], ["minecraft:iron_ingot"] * 2 + ["minecraft:gold_ingot"])
        self.assertEqual(recipe["result"], {"count": 1, "id": builder.SILVER})
        tag = json.loads(entries["data/c/tags/item/ingots/silver.json"])
        self.assertEqual(tag, {"replace": False, "values": [builder.SILVER]})
        model = json.loads(entries[f"assets/{mod_id}/items/silver_ingot.json"])
        self.assertEqual(model["model"]["model"], "minecraft:item/iron_ingot")

    def test_profile_rejects_existing_generation(self):
        with TemporaryDirectory() as temp:
            path = Path(temp) / "other.hmod"
            with ZipFile(path, "w") as archive:
                archive.writestr("horizon-mod.toml", 'id = "other"\nversion = "1.0.0"')
                archive.writestr("data/other/worldgen/feature/extra.json", '{"state":"mekanism:tin_ore"}')
            pins = {"other": {"version": "1.0.0", "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}}
            with self.assertRaisesRegex(ValueError, "already uses a Mekanism ore"):
                builder.verify_profile([path], pins)


    def test_survey_filters_non_palette_names(self):
        import runpy
        names = runpy.run_path(str(MATERIALS / "survey.py"))["names"]
        ore = b"mekanism:tin_ore"
        palette = b"\x09\x00\x07palette\x08\x00\x00\x00\x01" + len(ore).to_bytes(2, "big") + ore
        self.assertEqual({"mekanism:tin_ore"}, names(b"mekanism:lead_ore" + palette * 2))
        with self.assertRaises(ValueError):
            names(palette[:-1])

    def test_atm_bands(self):
        files = builder.package_entries(atm=True)
        prefix = "data/infinity_materials/"
        self.assertIn(builder.ATM_VERSION.encode(), files["horizon-mod.toml"])
        ids = json.loads(files[prefix + "neoforge/biome_modifier/mekanism_ores.json"])["features"]
        self.assertEqual(10, len(set(ids)))
        self.assertEqual(20, sum("/worldgen/" in path for path in files))
        attempts = {}
        for name in ids:
            path = name.split(":")[1] + ".json"
            ore = path.split("/")[1]
            placed = json.loads(files[prefix + "worldgen/placed_feature/" + path])
            config = json.loads(files[prefix + "worldgen/feature/" + path])
            self.assertEqual(name, placed["feature"])
            self.assertEqual(builder.solid_targets(ore), config["targets"])
            attempts[ore] = attempts.get(ore, 0) + placed["placement"][0]["count"]
            if name.endswith("osmium/upper"):
                self.assertEqual({"type": "minecraft:trapezoid", "min_inclusive": {"absolute": 72},
                                  "max_inclusive": {"below_top": -24}, "plateau": 8},
                                 placed["placement"][2]["height"])
            if name.endswith("uranium/buried"):
                self.assertEqual(0.75, config["discard_chance_on_air_exposure"])
        self.assertEqual({"fluorite": 8, "lead": 8, "osmium": 79, "tin": 26, "uranium": 11}, attempts)


if __name__ == "__main__":
    unittest.main()
