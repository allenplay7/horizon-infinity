"""Check the audited recipe swaps against the pinned rules and engine behavior."""
import hashlib
import json
from pathlib import Path
import runpy
import unittest
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
APPLY = runpy.run_path(str(ROOT / "tools/recipe-filters.py"))["apply"]


def filter_document(namespace, *rules):
    return namespace, f"data/{namespace}/recipe_filter/tweaks.json", {"filters": list(rules)}


def swap(side, source, target):
    return {f"replace_{side}": {"from": source, "to": target}}


class RecipeFilterTests(unittest.TestCase):
    def test_sorted_files_chain_swaps_on_their_own_sides(self):
        recipe = ("test", "data/test/recipe/alloy.json", {
            "type": "test:machine",
            "group": "test:copper",
            "inputs": [{"tag": "c:raw"}, "test:copper"],
            "outputs": [{"id": "test:copper", "count": 2}],
            "neoforge:conditions": [{"type": "test:copper"}],
        })
        documents = [
            recipe,
            filter_document("z", swap("output", "test:dust", "test:ingot")),
            filter_document("a", swap("input", "#c:raw", "#c:metal"),
                            swap("output", "test:copper", "test:dust")),
        ]
        updated, summary = APPLY(documents, {"test", "a", "z"})
        self.assertEqual(updated[0][2], {
            "type": "test:machine",
            "group": "test:copper",
            "inputs": [{"tag": "c:metal"}, "test:copper"],
            "outputs": [{"id": "test:ingot", "count": 2}],
            "neoforge:conditions": [{"type": "test:copper"}],
        })
        self.assertEqual(recipe[2]["inputs"][0], {"tag": "c:raw"})
        self.assertEqual(summary, {"filter_files": 2, "swap_rules": 3, "changed_recipes": 1,
                                   "deleted_recipes": 0, "skipped_rules": []})

    def test_valor_swaps_preserve_exact_recipe_id_grid_and_output(self):
        capstone = "infinity_workshop_capstone"
        source = ["gem_solar", "seal_of_sockets", "gem_lunar", "seal_of_extraction", "titan_pearl",
                  "seal_of_erasure", "gem_royalty", "starsand", "gem_warlord"]
        old = {"type": "minecraft:crafting_shaped", "category": "misc", "pattern": ["123", "456", "789"],
               "key": {str(i): "vastadventures:" + name for i, name in enumerate(source, 1)},
               "result": {"id": "vaststar:valor_core", "count": 1}}
        correct = runpy.run_path(str(ROOT / "integrations/recipes/compact.py"))["VALOR"]
        tweaks = json.loads((ROOT / "integrations/recipes/valor_core.json").read_bytes())
        recipe = ("vaststar", "data/vaststar/recipe/valor_core.json", old)
        other = ("vaststar", "data/vaststar/recipe/vast_star.json", old)
        docs = [other, recipe, filter_document(capstone, *tweaks["filters"])]
        revised, stats = APPLY(docs, {capstone, "vaststar"})
        self.assertEqual(revised[0], other)
        self.assertEqual(revised[1][:2], recipe[:2])
        self.assertEqual(stats["changed_recipes"], 1)
        self.assertEqual(stats["swap_rules"], 9)
        self.assertEqual(stats["skipped_rules"], [])
        actual = revised[1][2]
        self.assertEqual(actual["result"], correct["result"])
        self.assertEqual([actual["key"][c] for c in "123456789"],
                         [correct["key"][c] for c in "".join(correct["pattern"])])
        changed_kind = (*recipe[:2], dict(old, type="minecraft:crafting_shapeless"))
        result, stats = APPLY([docs[2], changed_kind], {capstone, "vaststar"})
        self.assertEqual(result[1], changed_kind)
        self.assertEqual(stats["changed_recipes"], 0)

    def test_winning_resources_are_required_and_unknown_rules_are_reported(self):
        recipe = ("test", "data/test/recipe/example.json", {"ingredient": "test:copper"})
        filters = filter_document("test", {"remove": True}, {"replace_input": {"from": "a"}},
                                  {"type": "*", **swap("input", "test:copper", "test:gold")})
        output, summary = APPLY([recipe, filters], {"test"})
        self.assertEqual(output, [recipe, filters])
        self.assertEqual([rule["index"] for rule in summary["skipped_rules"]], [0, 1, 2])
        for duplicate in (recipe, filters):
            with self.subTest(path=duplicate[1]), self.assertRaisesRegex(ValueError, "one winning"):
                APPLY([recipe, filters, duplicate], {"test"})

    def test_pinned_vast_unify_has_only_supported_operations(self):
        archive = ROOT / ".cache/vastunify-0.1.0.hmod"
        if not archive.is_file():
            self.skipTest("Vast Unify is not cached")
        pin = json.loads((ROOT / "pack/workshop-outlands.json").read_bytes())["client"]["vastunify"]
        self.assertEqual(hashlib.sha256(archive.read_bytes()).hexdigest(), pin)
        with ZipFile(archive) as package:
            path = "data/vastunify/recipe_filter/tweaks.json"
            filter_file = ("vastunify", path, json.loads(package.read(path)))
        recipe = ("test", "data/test/recipe/copper.json", {
            "ingredient": "enderio:powdered_copper", "result": {"id": "enderio:powdered_copper"},
        })
        documents = [recipe, filter_file]
        output, summary = APPLY(documents, {"test", "vastunify"})
        self.assertEqual(output[0][2], {"ingredient": "#c:dusts/copper", "result": {"id": "vastores:copper_dust"}})
        self.assertEqual(summary["swap_rules"], 260)
        self.assertEqual(summary["skipped_rules"], [])
        inactive, summary = APPLY(documents, {"test"})
        self.assertEqual(inactive, documents)
        self.assertEqual(summary["filter_files"], 0)


if __name__ == "__main__":
    unittest.main()
