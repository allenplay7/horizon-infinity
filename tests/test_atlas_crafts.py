"""Check the offline Atlas calculator against every illustrated crafting grid."""
from collections import Counter
import json
from pathlib import Path
import shutil
import subprocess
import unittest

SRC = Path(__file__).resolve().parents[1] / "progression"


@unittest.skipUnless(shutil.which("node"), "Node.js required for offline JS checks")
class CraftPlannerTests(unittest.TestCase):
    def test_totals_and_spare_items(self):
        scripts = (SRC / "atlas.js").read_text(encoding="utf8")
        functions = scripts[scripts.index("function craftPlan("):scripts.index("function showRecipes(")]
        groups = json.loads((SRC / "atlas-recipes.json").read_bytes())
        recipes = [item for entries in groups.values() for item in entries]
        self.assertGreaterEqual(len(recipes), 56)
        script = functions + "\nconst recipes=" + json.dumps(recipes) + """
const result = recipes.map(recipe => {
  const {counts,made} = craftPlan(recipe,5)
  const demands = [1,recipe.yield,recipe.yield+1,9999]
  return {made,counts:Object.fromEntries(counts),plans:demands.map(n=>craftsNeeded(recipe,n))}
})
process.stdout.write(JSON.stringify(result))
"""
        output = subprocess.check_output(["node", "-"], input=script.encode())
        for recipe, actual in zip(recipes, json.loads(output), strict=True):
            with self.subTest(recipe=recipe["result"]):
                per_craft = recipe["yield"]
                counts = Counter(filter(None, recipe["grid"]))
                self.assertEqual(actual["counts"], {item: n*5 for item, n in counts.items()})
                self.assertEqual(actual["made"], 5*per_craft)
                for needed, plan in zip((1, per_craft, per_craft+1, 9999), actual["plans"], strict=True):
                    self.assertEqual(plan["runs"]*per_craft, needed+plan["extra"])
                    self.assertTrue(0 <= plan["extra"] < per_craft)
