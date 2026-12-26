"""Test deterministic batch accounting and the reviewed Outlands shopping list."""

from collections import Counter
import json
import os
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
import unittest


ROOT = Path(__file__).resolve().parents[1]
AUDIT = runpy.run_path(str(ROOT / "tools/outlands-power-cost.py"))


class PowerCostTests(unittest.TestCase):
    def test_reuse_batches_between_targets_and_keep_vanilla_leaves(self):
        parts = (
            AUDIT["recipe"]({"type": "minecraft:crafting_shaped", "pattern": ["AA", " B"],
                             "key": {"A": "minecraft:iron_ingot", "B": "#minecraft:planks"},
                             "result": {"id": "test:part", "count": 4}}),
            AUDIT["recipe"]({"type": "minecraft:crafting_shapeless",
                             "ingredients": ["test:part"] * 3 + ["minecraft:chest"],
                             "result": {"id": "test:machine"}}),
        )
        recipes = {part.output: part for part in parts}
        leaves, produced, spare = AUDIT["cost"](recipes, ["test:machine", "test:part"])
        self.assertEqual(leaves, Counter({"minecraft:iron_ingot": 2, "#minecraft:planks": 1,
                                         "minecraft:chest": 1}))
        self.assertEqual(produced, Counter({"test:part": 4, "test:machine": 1}))
        self.assertEqual(spare, Counter())

    def test_furnace_rounds_coal_once_across_batches(self):
        parse, load = AUDIT["recipe"], AUDIT["furnace_load"]
        entry = {"type": "minecraft:smelting", "ingredient": "minecraft:quartz",
                 "result": {"id": "test:a", "count": 2}}
        a = parse(entry)
        b = parse({**entry, "cookingtime": 100, "result": {"id": "test:b"}})
        recipes = {i.output: i for i in (a, b)}
        self.assertEqual(load(recipes, {"test:a": 14, "test:b": 2}), (9, 1600, 1))
        self.assertEqual(load(recipes, {"test:a": 14, "test:b": 3}), (10, 1700, 2))
        with self.assertRaisesRegex(ValueError, "Partial smelting batch"):
            load(recipes, {"test:a": 3})
        with self.assertRaisesRegex(ValueError, "Invalid cooking time"):
            parse({**entry, "cookingtime": 0})

    def test_archive_hash_drift_is_rejected_before_reading_recipes(self):
        with TemporaryDirectory() as temporary:
            cache = Path(temporary)
            (cache / "bad.hmod").write_bytes(b"changed archive")
            with self.assertRaisesRegex(ValueError, "Archive differs from pin"):
                AUDIT["read_pinned"](cache, "test", {"file": "bad.hmod", "sha256": "0" * 64}, ())

    def test_pinned_archives_match_shopping_list_when_cached(self):
        cache = Path(os.getenv("INFINITY_CACHE", ROOT / ".cache"))
        try:
            recipes, versions = AUDIT["load"](cache)
        except FileNotFoundError:
            self.skipTest("Review cache does not contain both pinned HMODs")
        targets = tuple(AUDIT["TARGETS"].values())
        leaves, produced, spare = AUDIT["cost"](recipes, targets[0])
        self.assertEqual(leaves, {f"minecraft:{key}": value for key, value in {
            "chest": 1, "diamond": 2, "glass": 8, "glowstone_dust": 1, "gold_ingot": 2,
            "iron_ingot": 32, "quartz": 24, "redstone": 10, "slime_ball": 1,
            "stone": 3, "string": 2,
        }.items()})
        self.assertEqual(spare, {"refined_storage_horizon:aglutinante_procesador": 2,
                                 "refined_storage_horizon:hierro_enriquecido": 1})
        self.assertEqual(produced["refined_storage_horizon:silicio"], 13)
        self.assertEqual(AUDIT["furnace_load"](recipes, produced), (19, 3800, 3))
        leaves, _, spare = AUDIT["cost"](recipes, targets[1])
        self.assertEqual(leaves, {"#minecraft:planks": 4, **{f"minecraft:{key}": value for key, value in {
            "amethyst_shard": 1, "barrel": 1, "coal": 1, "copper_block": 3, "ender_pearl": 2,
            "netherite_pickaxe": 2, "polished_deepslate": 4,
        }.items()}})
        self.assertFalse(spare)
        self.assertEqual(AUDIT["REPORT"].read_text(encoding="utf-8"), AUDIT["render"](recipes, versions))

        receipt = json.loads(AUDIT["RECEIPT"].read_bytes())
        both = [item for group in targets for item in group]
        leaves, produced, spare = AUDIT["cost"](recipes, both)
        self.assertEqual(receipt["recipe_outputs"], produced)
        self.assertEqual(len(receipt["recipe_outputs"]), 20)
        self.assertEqual(receipt["smelting"], {"operations": 19, "coal_used": 3})
        self.assertEqual(receipt["power"]["miner_coal_used"], leaves["minecraft:coal"])
        leaves["minecraft:oak_planks"] = leaves.pop("#minecraft:planks")
        disk = receipt["disk"]
        self.assertIn(disk["id"], both)
        self.assertEqual(disk["deposited"], disk["recovered_by_shift_click"])
        self.assertEqual(sum(disk["deposited"].values()), 6)
        self.assertEqual(disk["inventory_before_withdrawal"], [])
        self.assertEqual(disk["disk_after_withdrawal"], [])
        self.assertTrue(disk["reopened_client_and_server"])
        spare["minecraft:coal"] = disk["deposited"]["minecraft:coal"]
        self.assertEqual(disk["deposited"], spare)
        leaves["minecraft:coal"] += receipt["smelting"]["coal_used"] + spare["minecraft:coal"]
        self.assertEqual(receipt["supplied"], leaves)


if __name__ == "__main__":
    unittest.main()
