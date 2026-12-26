import json
from pathlib import Path
import runpy
import tempfile
import unittest
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
E = runpy.run_path(str(ROOT / "tools" / "check-economy.py"))


def craft(id, ingredients, result, count=1):
    recipe, status = E["parse_recipe"](id, "fixture", {
        "type": "minecraft:crafting_shapeless", "ingredients": ingredients,
        "result": {"id": result, "count": count},
    }, set())
    if status != "active":
        raise AssertionError(status)
    return recipe


class EconomyTests(unittest.TestCase):
    def test_balanced_compression_is_safe_and_positive_three_step_cycle_is_reported(self):
        compressed = craft("test:pack", ["test:dust"] * 9, "test:block")
        decompressed = craft("test:unpack", ["test:block"], "test:dust", 9)
        self.assertEqual(E["conversion_cycles"]([compressed, decompressed], {}), [])
        polish = craft("test:polish", ["test:block"], "test:polished")
        broken_return = craft("test:over-return", ["test:polished"], "test:dust", 10)
        cycles = E["conversion_cycles"]([compressed, polish, broken_return], {})
        self.assertEqual(len(cycles), 1)
        self.assertEqual(cycles[0]["ratio"], "10/9")
        self.assertEqual(set(cycles[0]["recipes"]), {"test:pack", "test:polish", "test:over-return"})

    def test_quantities_and_additional_inputs_prevent_false_cycles(self):
        cost = craft("test:cost", ["test:ingot", "test:powder"], "test:part")
        returned = craft("test:return", ["test:part"], "test:ingot", 2)
        self.assertEqual(E["conversion_cycles"]([cost, returned], {}), [])

    def test_ambiguous_or_incomplete_tags_do_not_identify_a_single_item(self):
        packed = craft("test:pack", ["#c:input"], "test:block", 2)
        returned = craft("test:return", ["test:block"], "test:dust")
        for tags, uncertain in (
            ({"c:input": ("test:dust", "test:alternate")}, ()),
            ({"c:input": ("test:dust", "#c:unknown")}, ()),
            ({"c:input": ("test:dust",)}, {"c:input"}),
        ):
            self.assertEqual(E["conversion_cycles"]([packed, returned], tags, uncertain), [])
        self.assertEqual(E["conversion_cycles"]([packed, returned], {"c:input": ("test:dust",)})[0]["ratio"], "2")

    def test_shaped_collision_uses_both_mirroring_and_singleton_tags(self):
        def shaped(id, pattern, key, output):
            recipe, status = E["parse_recipe"](id, "fixture", {
                "type": "minecraft:crafting_shaped", "pattern": pattern,
                "key": key, "result": {"id": output},
            }, set())
            self.assertEqual(status, "active")
            return recipe

        left = shaped("test:left", [" A ", " A ", " B "], {"A": "#c:wire", "B": "test:handle"}, "test:meter")
        right = shaped("test:right", ["A", "A", "B"], {"A": "test:wire", "B": "test:handle"}, "test:finder")
        swapped = shaped("test:mirror-left", ["AB"], {"A": "test:wire", "B": "test:handle"}, "test:a")
        opposite = shaped("test:mirror-right", ["BA"], {"A": "test:wire", "B": "test:handle"}, "test:b")
        findings = E["input_conflicts"]([left, right, swapped, opposite], {"c:wire": ("test:wire",)})
        self.assertEqual([{r["recipe"] for r in finding["recipes"]} for finding in findings],
                         [{"test:mirror-left", "test:mirror-right"}, {"test:left", "test:right"}])

    def test_stonecutter_choices_are_not_input_collisions(self):
        rows = [
            E["parse_recipe"](f"test:choice{index}", "fixture", {
                "type": "minecraft:stonecutting", "ingredient": "minecraft:stone",
                "result": {"id": "test:" + name, "count": 1},
            }, set())[0]
            for index, name in enumerate(("wall", "slab"))
        ]
        self.assertEqual(E["input_conflicts"](rows, {}), [])

    def test_conditional_inactive_recipe_is_not_an_override_conflict(self):
        base = {"type": "minecraft:crafting_shapeless", "ingredients": ["test:material"], "result": "test:default"}
        inactive = {**base, "result": "test:other",
                    "neoforge:conditions": [{"type": "neoforge:mod_loaded", "modid": "missing"}]}
        docs = [("one", "data/test/recipe/example.json", base), ("two", "data/test/recipe/example.json", inactive)]
        recipes, conflicts, _ = E["collect_recipes"](docs, {"one", "two"})
        self.assertEqual(conflicts, [])
        self.assertEqual([recipe.output for recipe in recipes], ["test:default"])
        recipes, conflicts, _ = E["collect_recipes"](docs, {"one", "two", "missing"})
        self.assertEqual(recipes, [])
        self.assertEqual(conflicts[0]["recipe"], "test:example")

    def test_material_merges_distinguish_aliases_and_replace(self):
        documents = [
            ("one", "data/c/tags/item/ingots/silver.json", {"values": ["one:silver_ingot"]}),
            ("two", "data/c/tags/item/ingots/silver.json", {"values": ["two:silver_ingot"]}),
            ("two", "data/c/tags/item/ingots/gold.json", {"values": ["two:silver_ingot"]}),
            ("one", "data/c/tags/item/dusts/tin.json", {"values": ["one:tin_dust"]}),
            ("two", "data/c/tags/item/dusts/tin.json", {"replace": True, "values": ["two:tin_dust"]}),
        ]
        layers, additive, _ = E["tagged_data"](documents, {}, {"one", "two"})
        review = E["material_review"](layers, additive, [craft("test:literal", ["one:silver_ingot"], "test:gear")])
        self.assertEqual(review["replacement_tags"][0]["tag"], "c:dusts/tin")
        self.assertEqual(review["multiple_material_claims"][0]["item"], "two:silver_ingot")
        self.assertEqual(review["cross_namespace_aliases"][0]["literal_members"]["one:silver_ingot"]["literal_consumers"],
                         ["test:literal"])
        self.assertNotIn("c:dusts/tin", additive["item"])

    def test_only_active_server_data_contributes_and_duplicate_archive_is_counted_once(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            paths = []
            for side in ("client", "server"):
                file = root / f"{side}.hmod"
                with ZipFile(file, "w") as package:
                    package.writestr("horizon-mod.toml", f'id = "{side}"\nversion = "1.0.0"\nside = "{side}"\n')
                    package.writestr(f"data/{side}/recipe/example.json", json.dumps({
                        "type": "minecraft:crafting_shapeless", "ingredients": ["minecraft:stone"],
                        "result": {"id": f"{side}:part"},
                    }))
                paths.append(file)
            report = E["audit"]([*paths, paths[1]], None, None, None)
            self.assertEqual(report["profile_package_count"], 2)
            self.assertEqual(report["server_package_count"], 1)
            self.assertEqual(report["supported_active_recipes"], 1)


if __name__ == "__main__":
    unittest.main()
