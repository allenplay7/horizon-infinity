"""Offline checks of cached resource and saved-world correspondence."""
from io import BytesIO
import json
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

TOOL = runpy.run_path(str(Path(__file__).resolve().parents[1] / "tools/max_overlays.py"))


class OverlayTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name)

    def write(self, name, data):
        (self.home / name).write_text(json.dumps(data), encoding="utf-8")

    def test_cache_key_and_world_recipe_pass_must_belong_to_one_session(self):
        launch = ("Horizon: content from 120 mod(s) in /tmp/.horizon-cache/mod-content/1234567890abcdef\n"
                  "Horizon: live features ready in 2s\n"
                  "Horizon: the network recipes are built (0 pack files, inert packs: true)\n")
        complete = launch + "Horizon: the network recipes are built (17872 pack files, inert packs: false)\n"
        self.assertEqual(TOOL["cache_for"](self.home, complete),
                         (self.home / ".horizon-cache/mod-content/1234567890abcdef", 17872))
        for bad in (launch, complete * 2, complete.replace("1234567890abcdef", "../another/cache")):
            with self.assertRaises(ValueError):
                TOOL["cache_for"](self.home, bad)

    def test_ore_needs_every_warning_config_placement_item_and_biome_reference(self):
        archive = BytesIO()
        fixes, placed, items, warnings = {}, {}, {}, []
        with ZipFile(archive, "w") as z:
            for i in range(28):
                key = f"silentgems:overworld/test_{i}"
                base = f"data/silentgems/worldgen/{{}}/overworld/test_{i}.json"
                config = {"type": "minecraft:ore", "targets": [{"state": key}]}
                fixes[base.format("feature")] = config
                items[key] = {}
                placed[key] = json.dumps({"feature": key})
                z.writestr(base.format("configured_feature"), json.dumps(config))
                z.writestr(base.format("placed_feature"), placed[key])
                warnings.append(f"mod silentgems: {base.format('configured_feature')}: not read:")
        self.write("placed_features.json", placed)
        self.write("biomes.json", {"example": json.dumps({"features": [list(placed)]})})
        with ZipFile(archive) as z:
            def check():
                return TOOL["check_ores"](z, self.home, fixes, items, "\n".join(warnings))

            self.assertEqual(check(), 28)
            warnings.append(warnings[0])
            with self.assertRaisesRegex(ValueError, "warning paths"):
                check()
            warnings.pop()
            with patch.dict(fixes, {next(iter(fixes)): {}}), self.assertRaisesRegex(ValueError, "override"):
                check()
            with patch.dict(items, {}, clear=True), self.assertRaisesRegex(ValueError, "ore placement"):
                check()
            self.write("biomes.json", {"example": json.dumps({"features": [[]]})})
            with self.assertRaisesRegex(ValueError, "ore placement"):
                check()

    def test_split_pool_weights_preserve_input_and_reject_competing_override(self):
        file = self.home / "demo.hmod"
        name = "data/demo/worldgen/template_pool/entry.json"
        pool = {"elements": [{"weight": 301, "element": "demo:room"}]}
        with ZipFile(file, "w") as z:
            z.writestr(name, json.dumps(pool))
        self.write("template_pools.json", {"demo:entry": json.dumps(pool)})
        change = {name: {"elements": [{"weight": n, "element": "demo:room"} for n in (150, 150, 1)]}}
        with patch.dict(TOOL["CONTENT"]["POOLS"], {"demo": 1}, clear=True):
            def check():
                return TOOL["check_pools"]({"demo": file}, self.home, change, True)

            self.assertEqual(check(), 1)
            change[name]["elements"].pop()
            with self.assertRaisesRegex(ValueError, "override"):
                check()

    def test_noise_warning_requires_both_converted_overrides(self):
        noises = TOOL["CONTENT"]["NOISE"]["NOISES"]
        warning = "mod regions_unexplored: its noises are left out: invalid world generation field: base_octave"
        self.write("noises.json", {})
        data = BytesIO()
        with ZipFile(data, "w") as z:
            for name, (old, _) in noises.items():
                z.writestr(name, json.dumps(old))
        world = {key: new for key, (_, new) in noises.items()}
        with ZipFile(data) as z:
            self.assertEqual(TOOL["check_noises"](z, self.home, world, warning), 2)
            with self.assertRaisesRegex(ValueError, "diagnostics"):
                TOOL["check_noises"](z, self.home, world, "")
            world.popitem()
            with self.assertRaisesRegex(ValueError, "override"):
                TOOL["check_noises"](z, self.home, world, warning)

    def test_drop_tables_require_registered_items(self):
        docs = {f"data/test/loot_table/blocks/{i}.json": [{"name": f"test:item{i}"}] for i in range(508)}
        docs["data/test/loot_table/blocks/0.json"].append({"name": "test:extra"})
        items = {entry["name"]: {} for values in docs.values() for entry in values}
        self.assertEqual(TOOL["check_drops"](docs, items), 508)
        del items["test:extra"]
        with self.assertRaisesRegex(ValueError, "loot"):
            TOOL["check_drops"](docs, items)

    def test_recipe_check_resolves_literal_alternatives_and_ignores_tag_selectors(self):
        recipe = {"type": "minecraft:crafting_shapeless",
                  "ingredients": ["#ae2:knife", ["minecraft:copper_ingot", "mekanism:ingot_tin"]],
                  "result": {"id": "ae2:cable_anchor"}}
        items = dict.fromkeys(["minecraft:copper_ingot", "mekanism:ingot_tin", "ae2:cable_anchor"])
        self.assertEqual(TOOL["check_recipe_items"]({"anchor": recipe}, items), 1)
        items.pop("mekanism:ingot_tin")
        with self.assertRaisesRegex(ValueError, "mekanism:ingot_tin"):
            TOOL["check_recipe_items"]({"anchor": recipe}, items)

    def test_report_repeated_diagnostics_once_and_reject_ignored_fix(self):
        warning = ("Horizon: data pack worldgen: file/map.zip: worldgen: 2 files the generator does not read\n"
                   "Horizon: a client command was left out: `storagedelight client`: duplicate\n")
        self.assertEqual(TOOL["diagnostics"](warning * 2),
                         dict(ignored_worldgen_files={"map.zip": 2}, excluded_commands=["storagedelight client"]))
        with self.assertRaisesRegex(ValueError, "ignored"):
            TOOL["diagnostics"](warning.replace("map.zip", "zzz_infinity_features.zip"))
