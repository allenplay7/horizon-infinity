"""Compare the two guides with the ritual used for the saved delivery test."""
from collections import Counter
import json
from pathlib import Path
import re
import unittest


ROOT = Path(__file__).resolve().parents[1]


def load(path):
    return json.loads((ROOT / path).read_bytes())


class FoliotDeliveryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.run_data = load("tests/max-foliot.json")

    def test_shared_native_build_and_workshop(self):
        run = self.run_data
        parent = load("tests/max-spirit-hall.json")
        lock = load("registry/max-atlas-ritual-trial.json")
        self.assertEqual((run["version"], run["sha256"]), (lock["version"], lock["sha256"]))
        self.assertEqual(lock["parent_sha256"], parent["sha256"])
        self.assertEqual(run["engine"], parent["engine"])
        self.assertEqual((run["verified"], run["native_held"]), (119, 33))
        self.assertEqual((run["enabled"], run["native"], run["excluded"]), (119, 33, []))
        self.assertEqual(run["retained_xp"], parent["player"][-1]["xp"])
        for field in ("advancements", "claims"):
            self.assertEqual(run[field], parent[field])

    def test_guests_reuse_the_bound_worker_with_the_owner_offline(self):
        run = self.run_data
        server = load("tests/max-foliot-guests.json")
        for field in ("version", "sha256", "engine", "deposit"):
            self.assertEqual(server[field], run[field])
        for flag in ("owner_offline", "owner_data_unchanged", "original_foliot", "saved"):
            self.assertIs(server[flag], True)
        self.assertEqual(server["server_mods"], 104)
        self.assertEqual(len(server["guests"]), 2)
        self.assertEqual(len({peer["guest"] for peer in server["guests"]}), 2)
        for peer in server["guests"]:
            self.assertEqual((peer["mods"], peer["mode"], peer["decode_errors"]), (119, 0, 0))
            self.assertTrue(peer["matched_map"])
        self.assertEqual(server["before"], run["delivery"][-1]["chest"])
        self.assertEqual(server["dropped"], "minecraft:prismarine_shard")
        self.assertNotIn(server["dropped"], server["before"])
        self.assertEqual(server["after"], server["before"] | {server["dropped"]: 1})

    def test_two_maps_match_the_played_layout(self):
        run = self.run_data
        web = (ROOT / "progression/atlas-foliot.js").read_text(encoding="utf8")
        game = (ROOT / "progression/game/src/ritual.rs").read_text(encoding="utf8")
        chapter = load("progression/atlas-routes.json")[5]
        self.assertEqual(chapter["nodes"][2]["id"], "arcane_network")
        self.assertIn('quest == "manual:arcane_network"', game)
        for code in (web, game):
            with self.subTest(guide=code[:20]):
                self.assertEqual(re.findall(r"""['"]([.WCGTHDB]{9})['"]""", code), run["pattern"])
        floor = run["pattern"]
        self.assertEqual(len(floor), 9)
        self.assertEqual(floor[4][4], "G")
        self.assertEqual(run["chalk_used"], 24)
        self.assertEqual(Counter("".join(floor)), Counter({".": 48, "G": 1, "W": run["chalk_used"],
                                                           "C": 4, "B": 1, "H": 1, "D": 1, "T": 1}))

    def test_the_same_chest_gained_exactly_one_of_each_item(self):
        run = self.run_data
        chest = Counter()
        self.assertNotEqual(run["base"], run["deposit"])
        self.assertEqual([item["phase"] for item in run["delivery"]], ["craft", "reopen"])
        for item in run["delivery"]:
            chest[item["dropped"]] += 1
            self.assertEqual(item["chest"], dict(chest))
        self.assertEqual(chest, {"minecraft:amethyst_shard": 1, "minecraft:emerald": 1})
