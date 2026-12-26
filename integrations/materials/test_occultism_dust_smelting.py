"""Offline integrity checks for the optional Occultism dust smelting source."""

import json
from pathlib import Path
import runpy
import tomllib
import unittest

MATERIALS = Path(__file__).resolve().parent
ROOT = MATERIALS.parents[1]
ADDON = MATERIALS / "occultism-dust-smelting"
AUDIT = runpy.run_path(str(ROOT / "tools" / "check-economy.py"))
METALS = ("copper", "gold", "iron")


class OccultismDustSmeltingTests(unittest.TestCase):
    def test_content_dependency_matches_the_occultism_trial(self):
        pins = json.loads((ROOT / "pack" / "next-trials.json").read_bytes())["candidates"]
        manifest = tomllib.loads((ADDON / "horizon-mod.toml").read_text(encoding="utf-8"))
        self.assertEqual(manifest["api"], "0.2")
        self.assertEqual(manifest["side"], "both")
        self.assertEqual(manifest["dependencies"], {
            "occultism_horizon": "=" + pins["occultism_horizon"]["version"]
        })
        self.assertNotIn("native", manifest)
        self.assertNotIn("wasm", manifest)

    def test_exactly_three_original_one_to_one_furnace_recipes(self):
        data = ADDON / "data"
        expected = {data / "infinity_occultism_dusts" / "recipe" / f"{metal}_ingot_from_occultism_dust.json"
                    for metal in METALS}
        self.assertEqual(set(data.rglob("*.json")), expected)
        recipes = []
        for metal in METALS:
            path = data / "infinity_occultism_dusts" / "recipe" / f"{metal}_ingot_from_occultism_dust.json"
            raw = json.loads(path.read_bytes())
            self.assertEqual(raw, {
                "type": "minecraft:smelting", "category": "misc",
                "ingredient": f"occultism:{metal}_dust",
                "result": {"id": f"minecraft:{metal}_ingot", "count": 1},
                "experience": 0.0, "cookingtime": 200,
            })
            recipe, status = AUDIT["parse_recipe"](
                "infinity_occultism_dusts:" + path.stem, "infinity_occultism_dusts", raw, {"occultism_horizon"}
            )
            self.assertEqual(status, "active")
            recipes.append(recipe)
        self.assertEqual(AUDIT["input_conflicts"](recipes, {}), [])
        self.assertEqual(AUDIT["conversion_cycles"](recipes, {}), [])


if __name__ == "__main__":
    unittest.main()
