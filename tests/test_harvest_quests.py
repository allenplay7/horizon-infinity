"""Verify the optional Harvest chapter and its checked-in package."""
import io
import json
from pathlib import Path
import runpy
import tomllib
import unittest
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
QUESTS = runpy.run_path(str(ROOT / "progression/build-harvest-quests.py"))
CATALOG = QUESTS["load_catalog"]()


class HarvestQuestTests(unittest.TestCase):
    def test_artifact_is_deterministic_and_data_only(self):
        output = io.BytesIO()
        QUESTS["build"](output)
        published = ROOT / "progression/build" / QUESTS["FILENAME"]
        self.assertEqual(output.getvalue(), published.read_bytes())
        with ZipFile(output) as archive:
            self.assertEqual(len(archive.namelist()), 8)
            manifest = tomllib.loads(archive.read("horizon-mod.toml").decode())
            self.assertEqual((manifest["side"], manifest["api"]), ("both", "0.2"))
            self.assertEqual(manifest["dependencies"], {
                key: "=" + value for key, value in QUESTS["dependency_pins"](CATALOG).items()
            })
            self.assertTrue(all(name.startswith("data/") and name.endswith(".json")
                                for name in archive.namelist() if name != "horizon-mod.toml"))

    def test_actual_reviewed_inventory_requirements_and_reward_budget(self):
        docs = QUESTS["advancements"](CATALOG)
        self.assertEqual(docs["quartermaster"]["parent"], "infinity_expedition:root")
        self.assertEqual(docs["quartermaster"]["criteria"]["ready"]["trigger"], "minecraft:tick")
        self.assertNotIn("rewards", docs["quartermaster"])
        reviewed = {
            "pack_the_bench": ["craftingpad:craftingpad", "storagedelight:oak_drawer"],
            "supper_station": ["farmersdelight:cutting_board", "farmersdelight:cooking_pot"],
            "road_rations": ["farmersdelight:cabbage_rolls"],
            "bulk_workshop": ["functionalstorage:storage_controller", "functionalstorage:simple_compacting_drawer"],
            "field_relay": ["enderstorage:ender_chest", "enderstorage:ender_pouch"],
            "frequency_route": ["dimstorage:dimensional_chest", "dimstorage:dimensional_tablet"],
        }
        self.assertEqual(set(docs) - {"quartermaster"}, set(reviewed))
        for key, items in reviewed.items():
            criterion = docs[key]["criteria"]["kit"]
            self.assertEqual(criterion["trigger"], "minecraft:inventory_changed")
            self.assertEqual(criterion["conditions"]["items"], [{"items": item} for item in items])
            self.assertEqual(docs[key]["display"]["icon"]["id"], items[0])
        self.assertEqual(docs["road_rations"]["parent"], "infinity_expedition_harvest:supper_station")
        self.assertEqual(sum(docs[key]["rewards"]["experience"] for key in reviewed), 33)

    def test_only_requires_used_harvest_providers_and_existing_expedition_base(self):
        packages = json.loads((ROOT / "pack/harvest.json").read_bytes())["packages"]
        mods = ("craftingpad", "dimstorage", "enderstorage", "farmersdelight",
                "functionalstorage", "storagedelight")
        self.assertEqual(QUESTS["dependency_pins"](CATALOG), {
            "infinity_expedition": "0.1.0", **{mod: packages[mod]["version"] for mod in mods},
        })


if __name__ == "__main__":
    unittest.main()
