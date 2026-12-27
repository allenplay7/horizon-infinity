import hashlib
import importlib.util
import json
import tempfile
import tomllib
import unittest
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("quests", ROOT / "tools" / "quests.py")
quests = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(quests)


class QuestTests(unittest.TestCase):
    def setUp(self):
        self.chapters = quests.load_catalog()

    def test_installed_goals_match_gameplay_record(self):
        record = json.loads((ROOT / "tests/expedition-gameplay.json").read_bytes())
        pins = json.loads((ROOT / "pack/content.lock.json").read_bytes())
        for key, group, field in (("infinity_expedition", "outlands", "baseSha256"),
                                  ("infinity_expedition_frontier", "workshop", "frontierSha256")):
            payload = (ROOT / "progression/build" / pins[key]["file"]).read_bytes()
            self.assertEqual(hashlib.sha256(payload).hexdigest(), record[group][field])
        base = {g["id"]: g["xp"] for g in quests.goals(self.chapters)
                if g.get("pack", "base") == "base" and g.get("items")}
        self.assertEqual(base, record["outlands"]["goals"])
        for side in ("solo", "dedicated"):
            run = record["outlands"]["results"][side]
            self.assertEqual(run["completedAfterReopen"], len(base))
            self.assertEqual(run["xpAfterReopen"] - run["xpBefore"], sum(base.values()))
        counts = sorted(g["lootr_claims"] for g in quests.goals(self.chapters) if "lootr_claims" in g)
        for player in record["workshop"]["players"]:
            self.assertEqual(player["completed"], [n for n in counts if n <= player["savedClaims"]])

    def test_legacy_log_migrates_same_milestones(self):
        expected = [
            ("shelter", "First shelter"),
            ("measured_cut", "A measured cut"),
            ("steady_supply", "A steady supply"),
            ("quartz_survey", "Quartz survey"),
            ("first_signal", "First signal"),
            ("routing_test", "Routing test"),
            ("shift_change", "Shift change"),
        ]
        migrated = sorted(
            (goal["legacy"], goal["id"], goal["title"])
            for goal in quests.goals(self.chapters)
            if "legacy" in goal
        )
        self.assertEqual([(identifier, title) for _, identifier, title in migrated], expected)

    def test_log_contains_current_catalog_and_all_chapters(self):
        generated = quests.render_log(self.chapters)
        published = (ROOT / "docs" / "quests.html").read_bytes().decode("utf-8")
        self.assertEqual(generated, published)
        self.assertEqual(len(self.chapters), 15)
        self.assertTrue(all(chapter["goals"] for chapter in self.chapters))
        self.assertEqual(len({chapter["title"] for chapter in self.chapters}), 15)

    def test_each_addon_contains_only_compatible_advancements_and_dependencies(self):
        allowed_namespaces = {
            "base": {"minecraft", "ae2"},
            "mechanical": {"mekanism", "mekanismgenerators"},
            "core": {"infinity_core"},
            "frontier": {"ironfurnaces"},
        }
        with tempfile.TemporaryDirectory() as temp:
            archives = quests.build_addons(self.chapters, Path(temp))
            for (profile, (mod, _, required)), archive in zip(quests.MODS.items(), archives, strict=True):
                with self.subTest(profile=profile), ZipFile(archive) as package:
                    self.assertIsNone(package.testzip())
                    metadata = tomllib.loads(package.read("horizon-mod.toml").decode())
                    self.assertEqual(metadata["id"], mod)
                    version = "0.1.1" if profile == "frontier" else "0.1.0"
                    self.assertEqual(metadata["version"], version)
                    self.assertEqual(archive.name, f"{mod}-{version}.hmod")
                    self.assertEqual(metadata["dependencies"], required)
                    if profile != "base":
                        self.assertEqual(required["infinity_expedition"], "=0.1.0")
                    expected = {
                        goal["id"]: goal
                        for goal in quests.goals(self.chapters)
                        if goal.get("pack", "base") == profile and (goal.get("items") or "lootr_claims" in goal)
                    }
                    paths = {"horizon-mod.toml"}
                    if profile == "base":
                        path = f"data/{mod}/advancement/root.json"
                        root = json.loads(package.read(path))
                        self.assertIn("background", root["display"])
                        self.assertNotIn("rewards", root)
                        paths.add(path)
                    for identifier, goal in expected.items():
                        path = f"data/{mod}/advancement/{identifier}.json"
                        paths.add(path)
                        document = json.loads(package.read(path))
                        self.assertEqual(document["parent"], quests.ROOT_ADVANCEMENT)
                        if "lootr_claims" in goal:
                            self.assertEqual(document["criteria"], {
                                "personal_claims": {
                                    "trigger": "minecraft:tick",
                                    "conditions": {"player": {
                                        "type": "minecraft:entity_properties",
                                        "entity": "this",
                                        "predicate": {"minecraft:type_specific/player": {
                                            "stats": [{
                                                "type": "minecraft:custom",
                                                "stat": "lootr:looted",
                                                "value": {"min": goal["lootr_claims"]},
                                            }],
                                        }},
                                    }},
                                },
                            })
                            self.assertNotIn("rewards", document)
                            continue
                        criterion = document["criteria"]["collected_kit"]
                        self.assertEqual(criterion["trigger"], "minecraft:inventory_changed")
                        items = [predicate["items"] for predicate in criterion["conditions"]["items"]]
                        self.assertEqual(items, goal["items"])
                        self.assertTrue(all(item.split(":")[0] in allowed_namespaces[profile] for item in items))
                        self.assertEqual(document["rewards"], {"experience": goal["xp"]})
                    self.assertEqual(set(package.namelist()), paths)

    def test_frontier_uses_a_real_furnace_and_keeps_the_lootr_trial_manual(self):
        frontier = {
            goal["id"]: goal
            for goal in quests.goals(self.chapters)
            if goal.get("pack") == "frontier"
        }
        self.assertEqual(frontier["foundry_upgrade"]["items"], ["ironfurnaces:iron_furnace"])
        self.assertNotIn("items", frontier["shared_survey"])
        self.assertNotIn("xp", frontier["shared_survey"])
        self.assertNotIn("lootr_claims", frontier["shared_survey"])
        self.assertEqual(
            sorted(goal["lootr_claims"] for goal in frontier.values() if "lootr_claims" in goal),
            [1, 10, 25, 50, 100],
        )
        rendered = quests.render_log(self.chapters)
        for count in (1, 10, 25, 50, 100):
            self.assertIn(f'"advancement": "infinity_expedition_frontier:lootr_claim_{count}"', rendered)
        self.assertNotIn('"advancement": "infinity_expedition_frontier:shared_survey"', rendered)

    def test_occultism_is_opt_in_and_browser_only(self):
        milestones = list(quests.goals(self.chapters))
        magic = next(goal for goal in milestones if goal["id"] == "arcane_network")
        self.assertEqual(len(milestones), 39)
        self.assertEqual(magic["pack"], "occultism")
        self.assertNotIn("occultism", quests.MODS)
        self.assertNotIn("xp", magic)
        self.assertNotIn("items", magic)
        self.assertNotIn("gate", magic)
        self.assertFalse(any(key.endswith(":arcane_network") for key in quests.build_advancements(self.chapters)))

    def test_guides_keep_the_same_game_rewards(self):
        rendered = quests.render_log(self.chapters)
        guides = {g["id"]: g for g in quests.goals(self.chapters) if g.get("steps")}
        self.assertEqual(guides["arcane_network"]["guide"], "Ritual steps")
        expedition = guides["end_expedition"]
        self.assertIn("End gateway", expedition["guide"])
        self.assertIn("trapdoor", " ".join(expedition["steps"]))
        self.assertIn('node("summary", goal.guide)', rendered)
        with_guides = quests.build_advancements(self.chapters)
        for goal in guides.values():
            goal.pop("steps")
            goal.pop("guide")
        self.assertEqual(quests.build_advancements(self.chapters), with_guides)

    def test_addons_are_reproducible(self):
        with tempfile.TemporaryDirectory() as temp:
            first = quests.build_addons(self.chapters, Path(temp) / "first")
            second = quests.build_addons(self.chapters, Path(temp) / "second")
            self.assertEqual([path.read_bytes() for path in first], [path.read_bytes() for path in second])


if __name__ == "__main__":
    unittest.main()
