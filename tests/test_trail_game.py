import json
import re
import sys
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from build_atlas_game import render, read


class TrailGameTests(unittest.TestCase):
    def test_saved_enchantment_checklist_and_imports(self):
        report = json.loads((ROOT / "tests/max-trail-guide.json").read_bytes())
        lock = json.loads((ROOT / "registry/max-atlas-trail-trial.json").read_bytes())
        self.assertEqual((report["version"], report["sha256"]), (lock["version"], lock["sha256"]))
        self.assertEqual((report["unchanged_pins"], report["saved_mods"]), (118, 119))
        cli = report["stock_launcher"]
        self.assertEqual((cli["verified"], cli["reimported"], cli["native_held"]), (119, 119, 33))
        self.assertEqual(len(set(cli["editions"])), 3)
        milestone = read("atlas-advancements.json")["infinity_expedition:enchanting_basics"]
        self.assertEqual(milestone["items"], report["requirements"])
        rows = report["checkpoints"]
        self.assertEqual([r["step"] for r in rows], [
            "start", "books", "lapis", "full", "placed", "enchanted", "sword", "restart", "after"
        ])
        self.assertEqual([sum(v > 0 for v in r["bag"]) for r in rows], [0, 1, 2, 3, 2, 1, 1, 1, 1])
        self.assertEqual([r["milestones"] for r in rows], [21] * 3 + [22] * 6)
        self.assertEqual([r["xp"] for r in rows], [187] * 3 + [187 + milestone["xp"]] * 6)
        self.assertEqual(report["personal_claims"], 100)
        self.assertEqual(report["sword"], {"minecraft:smite": 1})
        self.assertEqual(report["level_after_restart"], 9)
        self.assertEqual(report["fuel_slot"]["returned"], 2)
        book, table = read("atlas-recipes.json")["enchanting_basics"]
        self.assertTrue(book["shapeless"])
        self.assertCountEqual([k for k in book["grid"] if k], ["minecraft:paper"] * 3 + ["minecraft:leather"])
        self.assertEqual(table["result"], milestone["items"][0])
        self.assertEqual(table["grid"], [
            None, "minecraft:book", None, "minecraft:diamond", "minecraft:obsidian",
            "minecraft:diamond", "minecraft:obsidian", "minecraft:obsidian", "minecraft:obsidian",
        ])

    def test_generated_checklist_uses_exact_installed_item_keys_and_minimums(self):
        installed = read("atlas-advancements.json")
        quest_blocks = re.findall(r"(?ms)^            Quest \{\n(.*?)^            },$", render(trail=True).decode())
        self.assertTrue(quest_blocks)
        checked = set()
        for block in quest_blocks:
            quest = re.search(r'id: "([^"]+)"', block)[1]
            with self.subTest(quest=quest):
                supplies = re.search(r"supplies: &\[(.*)\],", block)[1]
                tuples = re.findall(r'\("([a-z0-9_.:/]+)", "([^"]+)", ([1-9][0-9]*)\)', supplies)
                self.assertEqual(", ".join(f'("{key}", "{label}", {count})' for key, label, count in tuples), supplies)
                advancement = installed.get(quest, {"items": [], "item_counts": {}})
                expected = [(key, advancement["item_counts"][key]["min"]) for key in advancement["items"]]
                self.assertEqual([(key, int(count)) for key, _, count in tuples], expected)
                if tuples:
                    checked.add(quest)
        self.assertEqual(checked, {
            quest for quest, advancement in installed.items() if advancement["items"]
        })

    def test_treasure_sprites_are_distinct_and_legacy_table_is_compatible(self):
        ordinary = render().decode()
        trail = render(trail=True).decode()
        icons = {
            "infinity_expedition_frontier:lootr_claim_1": "minecraft:chest",
            "manual:shared_survey": "minecraft:spyglass",
            "infinity_expedition_frontier:lootr_claim_10": "minecraft:copper_ingot",
            "infinity_expedition_frontier:lootr_claim_25": "minecraft:iron_ingot",
            "infinity_expedition_frontier:lootr_claim_50": "minecraft:gold_ingot",
            "infinity_expedition_frontier:lootr_claim_100": "minecraft:golden_helmet",
        }
        self.assertEqual(len(set(icons.values())), len(icons))
        for quest, icon in icons.items():
            with self.subTest(quest=quest):
                entry = rf'id: "{re.escape(quest)}",\n\s+title: "[^"]+",\n\s+icon: "'
                trail, count = re.subn(rf'({entry}){re.escape(icon)}(")', r'\g<1>minecraft:chest\2', trail)
                self.assertEqual(count, 1)
        self.assertNotIn("supplies:", ordinary)
        self.assertEqual(re.sub(r"(?m)^                supplies: .*\n", "", trail), ordinary)


if __name__ == "__main__":
    unittest.main()
