"""Verify exact recipe gain detection and witnessed tag resolution."""
from pathlib import Path
import runpy
from types import SimpleNamespace
import unittest


ROOT = Path(__file__).resolve().parents[1]
CHECK = runpy.run_path(str(ROOT / "tools/check-conversions.py"))["check"]


def recipe(name, source, target, *, consumed=1, produced=1, kind="crafting_shapeless",
           components=""):
    slots = ((source,),) * consumed
    return SimpleNamespace(id=f"demo:{name}", package="demo", kind=kind, slots=slots,
                           output=target, count=produced, components=components)


class ConversionTests(unittest.TestCase):
    def test_finds_exact_gain_past_four_steps_and_is_deterministic(self):
        items = [f"demo:{index}" for index in range(6)]
        recipes = [
            recipe(f"step{index}", item, items[(index + 1) % len(items)],
                   consumed=2 if index == 0 else 1, produced=3 if index == 5 else 1)
            for index, item in enumerate(items)
        ]
        report = CHECK(recipes, {})
        self.assertEqual(report, CHECK(reversed(recipes), {}))
        self.assertEqual(report["conversion_edges"], 6)
        self.assertEqual(report["cyclic_components"], 1)
        circuit, = report["positive_gain_circuits"]
        self.assertEqual(circuit["ratio"], "3/2")
        self.assertFalse(circuit["fuel_required"])
        self.assertEqual(len(circuit["steps"]), 6)
        for step, following in zip(circuit["steps"], circuit["steps"][1:] + circuit["steps"][:1]):
            self.assertEqual(step["output"], following["input"])

    def test_cooking_is_included_and_labeled(self):
        recipes = [
            recipe("cast", "demo:ingot", "demo:block", consumed=2),
            recipe("melt", "demo:block", "demo:ingot", produced=4, kind="blasting"),
        ]
        report = CHECK(recipes, {})
        self.assertEqual(report["unfueled_cyclic_components"], 0)
        circuit, = report["positive_gain_circuits"]
        self.assertEqual(circuit["ratio"], "2")
        self.assertTrue(circuit["fuel_required"])

        recipes.append(recipe("cut", "demo:block", "demo:ingot", produced=3, kind="stonecutting"))
        report = CHECK(recipes, {})
        self.assertCountEqual([entry["fuel_required"] for entry in report["positive_gain_circuits"]],
                              [True, False])

    def test_uses_only_witnessed_members_and_handles_nested_tag_cycles(self):
        recipes = [
            recipe("pack", "#c:metals", "demo:block", consumed=2),
            recipe("unpack", "demo:block", "demo:ingot", produced=3),
        ]
        tags = {"c:metals": ("#c:ingots",), "c:ingots": ("#c:metals", "demo:ingot", "demo:other")}
        self.assertEqual(len(CHECK(recipes, tags)["positive_gain_circuits"]), 1)
        self.assertEqual(CHECK(recipes, tags, {"c:ingots"})["positive_gain_circuits"], [])
        self.assertEqual(CHECK(recipes, {})["positive_gain_circuits"], [])

    def test_no_gain_from_balanced_compression_or_unmatched_ingredients(self):
        recipes = [
            recipe("compact", "demo:ingot", "demo:block", consumed=9),
            recipe("expand", "demo:block", "demo:ingot", produced=9),
            recipe("irreversible", "demo:block", "demo:plate", produced=16),
            recipe("variant", "demo:block", "demo:ingot", produced=10, components="custom"),
            recipe("identity", "demo:ingot", "demo:ingot"),
        ]
        mixed = recipe("mixed", "demo:plate", "demo:block", produced=2)
        mixed.slots = (("demo:plate",), ("demo:other",))
        report = CHECK([*recipes, mixed], {})
        self.assertEqual(report["conversion_edges"], 4)
        self.assertEqual(report["cyclic_components"], 1)
        self.assertEqual(report["positive_gain_circuits"], [])


if __name__ == "__main__":
    unittest.main()
