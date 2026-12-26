"""Test deterministic batch accounting and the reviewed Outlands shopping list."""

from collections import Counter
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
        leaves, _, spare = AUDIT["cost"](recipes, targets[1])
        self.assertEqual(leaves, {"#minecraft:planks": 4, **{f"minecraft:{key}": value for key, value in {
            "amethyst_shard": 1, "barrel": 1, "coal": 1, "copper_block": 3, "ender_pearl": 2,
            "netherite_pickaxe": 2, "polished_deepslate": 4,
        }.items()}})
        self.assertFalse(spare)
        self.assertEqual(AUDIT["REPORT"].read_text(encoding="utf-8"), AUDIT["render"](recipes, versions))


if __name__ == "__main__":
    unittest.main()
