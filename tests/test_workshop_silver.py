"""Check the Workshop silver crafting and furnace runs, including the stopped dedicated world."""
from collections import Counter
import json
import os
from pathlib import Path
import runpy
import unittest

ROOT = Path(__file__).resolve().parents[1]
DATA = json.loads((ROOT / "tests/workshop-silver.json").read_bytes())
AUDIT = json.loads((ROOT / "tests/workshop-economy.json").read_bytes())
SILVER = runpy.run_path(str(ROOT / "tools/workshop-silver.py"))
WORLD = os.getenv("INFINITY_PAIR_WORLD")


class SilverTests(unittest.TestCase):
    def test_both_furnace_types(self):
        materials = {f"{mod}:{item}" for mod in ("occultism", "vastores")
                     for item in ("silver_dust", "raw_silver", "silver_ore")}
        materials.update({"occultism:silver_ore_deepslate", "vastores:deepslate_silver_ore"})
        self.assertEqual(len(DATA["furnaces"]), 16)
        for station in ("furnace", "blast_furnace"):
            self.assertEqual({v["input"] for v in DATA["furnaces"] if v["station"] == station}, materials)
        for row in DATA["furnaces"]:
            self.assertEqual(row["result"], row["input"].split(":")[0] + ":silver_ingot")

    def test_all_shared_inputs_have_a_live_result(self):
        outcomes = {}
        for row in DATA["furnaces"]:
            station = "smelting" if row["station"] == "furnace" else "blasting"
            outcomes[station, row["input"], 1] = [row["result"], 1]
        for row in DATA["storage"]:
            outcomes["crafting", row["input"], 9] = [row["packed"], 1]
        for row in DATA["other"].values():
            items = Counter(x for x in row["grid"] if x)
            if len(items) == 1:
                (item, n), = items.items()
                outcomes["crafting", item, n] = row["output"]
        for entry in AUDIT["shared_inputs"]:
            (item, n), = entry["items"].items()
            result = outcomes[entry["station"], item, n]
            self.assertIn(result, [[v["item"], v["count"]] for v in entry["recipes"].values()])

    def test_storage_quantities_and_providers(self):
        self.assertEqual(len({row["input"] for row in DATA["storage"]}), 13)
        for row in DATA["storage"]:
            item = row["input"].split(":")[1]
            provider = "occultism" if "silver" in item else "vastores"
            self.assertEqual(row["returned"], [provider + ":" + item, 9])
        self.assertEqual(DATA["other"]["soloSingle"]["output"], ["occultism:silver_nugget", 9])
        self.assertEqual(DATA["other"]["soloIngots"]["output"], ["occultism:silver_ingot", 1])
        self.assertEqual(DATA["other"]["blackstone"]["output"], ["nethersdelight:blackstone_furnace", 1])
        self.assertEqual(DATA["other"]["cobblestone"]["output"], ["minecraft:furnace", 1])

    def test_repaired_grids_and_yields(self):
        rows = DATA["silver"]
        self.assertEqual(len(rows), 7)
        expected = Counter((r["result"]["id"], r["result"].get("count", 1))
                           for r in SILVER["recipes"]().values())
        self.assertEqual(Counter(tuple(r["after"]["output"]) for r in rows.values()), expected)
        for name, row in rows.items():
            with self.subTest(recipe=name):
                self.assertIsNone(row["before"]["output"])
                self.assertEqual(row["before"]["grid"], row["after"]["grid"])
                self.assertEqual(row["control"], row["repeat"])
                self.assertEqual(row["after"]["output"], row["control"]["output"])
                self.assertEqual([v.replace("occultism:", "vastores:") if v else None
                                  for v in row["after"]["grid"]], row["control"]["grid"])
        for name in ("infinityRods", "mixedRods", "soloRod"):
            self.assertEqual(DATA["other"][name]["output"], rows["rod"]["control"]["output"])
        for name in ("plate", "gear"):
            self.assertEqual(DATA["other"]["infinity" + name]["output"], rows[name]["control"]["output"])

    @unittest.skipUnless(WORLD, "requires the stopped Workshop dedicated test world")
    def test_persisted_smelting_output_and_recipe(self):
        reader = runpy.run_path(str(ROOT / "integrations/materials/horizon_chunks.py"))
        region = reader["chunks"](Path(WORLD), "minecraft:overworld")
        blocks = reader["block_entities"](next(raw for pos, raw in region if pos == (27, 18)))
        for row in DATA["furnaces"]:
            block = blocks[tuple(row["position"])]
            self.assertEqual(block["id"], "minecraft:" + row["station"])
            self.assertEqual(block["Items"], [{"Slot": 2, "id": row["result"], "count": 1}])
            self.assertEqual(block["RecipesUsed"], {row["recipe"]: 1})


if __name__ == "__main__":
    unittest.main()
