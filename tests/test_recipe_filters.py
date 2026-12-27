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
