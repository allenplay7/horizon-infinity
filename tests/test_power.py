"""Structural and quantity checks for the optional Powah starter route."""

from collections import Counter
import hashlib
from io import BytesIO
import json
from pathlib import Path
import tomllib
import unittest
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
OVERLAY = ROOT / "integrations" / "energy"
PIN = json.loads((ROOT / "pack" / "harvest.json").read_bytes())["packages"]["powah"]
IRON = "minecraft:iron_ingot"
COPPER = "minecraft:copper_ingot"
BARS = "minecraft:iron_bars"
NUGGET = "minecraft:iron_nugget"
FURNACE = "minecraft:furnace"
REDSTONE_BLOCK = "minecraft:redstone_block"
PASTE = "powah:dielectric_paste"
VERTICAL = "powah:dielectric_rod"
HORIZONTAL = "powah:dielectric_rod_horizontal"
CAPACITOR = "powah:capacitor_basic"
TINY = "powah:capacitor_basic_tiny"
CASING = "powah:dielectric_casing"
FURNATOR = "powah:furnator_starter"
CELL = "powah:energy_cell_starter"
CABLE = "powah:energy_cable_starter"
BRIDGE_RECIPE = OVERLAY / "data" / "infinity_power" / "recipe" / "dielectric_casing.json"

# Resource facts from the locked variants used in the walkthrough.
POWAH_COSTS = {
    "dielectric_paste": ({"#minecraft:coals": 3, "minecraft:clay_ball": 2, "minecraft:lava_bucket": 1}, PASTE, 24),
    "dielectric_rod": ({PASTE: 6, BARS: 3}, VERTICAL, 8),
    "dielectric_rod_h": ({PASTE: 6, BARS: 3}, HORIZONTAL, 8),
    "dielectric_rod_h_2": ({VERTICAL: 1}, HORIZONTAL, 1),
    "capacitor_basic": ({IRON: 4, PASTE: 2, REDSTONE_BLOCK: 1}, CAPACITOR, 4),
    "capacitor_basic_tiny": ({CAPACITOR: 1}, TINY, 2),
    "furnator_starter": ({PASTE: 5, TINY: 2, CASING: 1, FURNACE: 1}, FURNATOR, 1),
    "energy_cell_starter": ({IRON: 4, TINY: 4, CASING: 1}, CELL, 1),
    "cable_starter": ({HORIZONTAL: 6, NUGGET: 2, TINY: 1}, CABLE, 12),
}
VANILLA_COSTS = {
    "bucket": ({IRON: 3}, "minecraft:bucket", 1),
    "iron_bars": ({IRON: 6}, BARS, 16),
    "iron_nugget": ({IRON: 1}, NUGGET, 9),
    "redstone_block": ({"minecraft:redstone": 9}, REDSTONE_BLOCK, 1),
    "furnace": ({"#minecraft:stone_crafting_materials": 8}, FURNACE, 1),
}


def quantities(recipe):
    if recipe["type"] == "minecraft:crafting_shaped":
        inputs = [recipe["key"][slot] for row in recipe["pattern"] for slot in row if slot != " "]
    else:
        if recipe["type"] != "minecraft:crafting_shapeless":
            raise ValueError(f"Unsupported recipe {recipe['type']}")
        inputs = recipe["ingredients"]
    output = recipe["result"]
    return Counter(inputs), output["id"], output.get("count", 1)


def verify_powah_archive(payload):
    """Compare the walkthrough facts to an already acquired, locked archive in memory."""
    if hashlib.sha256(payload).hexdigest() != PIN["sha256"]:
        raise ValueError("Powah archive does not match the Harvest lock")
    with ZipFile(BytesIO(payload)) as archive:
        manifest = tomllib.loads(archive.read("horizon-mod.toml").decode())
        if (manifest["id"], manifest["version"]) != ("powah", PIN["version"]):
            raise ValueError("Powah manifest identity mismatch")
        for name, expected in POWAH_COSTS.items():
            recipe = json.loads(archive.read(f"data/powah/recipe/crafting/{name}.json"))
            if quantities(recipe) != expected:
                raise ValueError(f"Powah supply quantities changed for {name}")
        for path in archive.namelist():
            if not path.startswith("data/") or "/recipe/" not in path or not path.endswith(".json"):
                continue
            output = json.loads(archive.read(path)).get("result")
            item = output.get("id") if isinstance(output, dict) else output
            if item == CASING:
                raise ValueError(f"Upstream now supplies a casing recipe at {path}")


class PowerTests(unittest.TestCase):
    def test_power_overlay_requires_the_locked_powah_package(self):
        manifest = tomllib.loads((OVERLAY / "horizon-mod.toml").read_text(encoding="utf-8"))
        self.assertEqual(manifest["id"], "infinity_power")
        self.assertEqual(manifest["side"], "both")
        self.assertEqual(manifest["dependencies"], {"powah": "=" + PIN["version"]})
        self.assertNotIn("native", manifest)
        self.assertNotIn("wasm", manifest)

    def test_casing_recipe_consumes_four_rods_four_copper_one_iron(self):
        native_recipe = json.loads(BRIDGE_RECIPE.read_bytes())
        self.assertEqual(quantities(native_recipe), ({COPPER: 4, VERTICAL: 2, HORIZONTAL: 2, IRON: 1}, CASING, 1))

    def test_shopping_list_crafts_all_starter_parts_without_blaze(self):
        stock = Counter({
            IRON: 20, COPPER: 8, "minecraft:redstone": 9, "minecraft:cobblestone": 8,
            "minecraft:coal": 3, "minecraft:clay_ball": 2,
        })
        costs = VANILLA_COSTS | POWAH_COSTS | {"casing": quantities(json.loads(BRIDGE_RECIPE.read_bytes()))}
        costs["collect_lava"] = ({"minecraft:bucket": 1}, "minecraft:lava_bucket", 1)
        material_choices = {"#minecraft:coals": "minecraft:coal", "#minecraft:stone_crafting_materials": "minecraft:cobblestone"}
        batches = [
            ("bucket", 1), ("collect_lava", 1), ("furnace", 1), ("iron_bars", 1),
            ("iron_nugget", 1), ("redstone_block", 1), ("dielectric_paste", 1),
            ("dielectric_rod", 1), ("dielectric_rod_h", 1), ("dielectric_rod_h_2", 2),
            ("capacitor_basic", 1), ("capacitor_basic_tiny", 4), ("casing", 2),
            ("furnator_starter", 1), ("energy_cell_starter", 1), ("cable_starter", 1),
        ]
        for step, times in batches:
            cost, result, count = costs[step]
            for entry, amount in cost.items():
                item = material_choices.get(entry, entry)
                needed = amount * times
                self.assertGreaterEqual(stock[item], needed, f"{step} needs {item}")
                stock[item] -= needed
            stock[result] += count * times
        self.assertEqual(+stock, Counter({
            FURNATOR: 1, CELL: 1, CABLE: 12, BARS: 10, NUGGET: 7, PASTE: 5, VERTICAL: 2, TINY: 1,
        }))


if __name__ == "__main__":
    unittest.main()
