"""Compare the two guides with the ritual used for the saved delivery test."""
from collections import Counter
import json
import math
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

    def assert_dedicated_session(self, server, solo):
        for field in ("version", "sha256", "engine"):
            self.assertEqual(server[field], solo[field])
        self.assertEqual(server["deposit"], self.run_data["deposit"])
        for flag in ("owner_offline", "owner_data_unchanged", "original_foliot", "saved"):
            self.assertIs(server[flag], True)
        self.assertEqual(server["server_mods"], 104)
        self.assertEqual(len(server["guests"]), 2)
        self.assertEqual(len({peer["guest"] for peer in server["guests"]}), 2)
        for peer in server["guests"]:
            self.assertEqual((peer["mods"], peer["mode"], peer["decode_errors"]), (119, 0, 0))
            self.assertTrue(peer["matched_map"])
        self.assertEqual(server["dropped"], "minecraft:prismarine_shard")
        self.assertNotIn(server["dropped"], server["before"])
        self.assertEqual(server["after"], server["before"] | {server["dropped"]: 1})

    def test_guests_reuse_the_bound_worker_with_the_owner_offline(self):
        server = load("tests/max-foliot-guests.json")
        self.assert_dedicated_session(server, self.run_data)
        self.assertEqual(server["before"], self.run_data["delivery"][-1]["chest"])

    def test_guest_feeds_crusher_and_another_collects_its_dust(self):
        server = load("tests/max-crusher-guests.json")
        self.assert_dedicated_session(server, load("tests/max-crusher-atlas.json"))
        action = server["crusher"]
        self.assertEqual({action["feeder"], action["collector"]}, {peer["guest"] for peer in server["guests"]})
        self.assertIs(action["item_relocated"], False)
        self.assertEqual(action["input"], {"minecraft:raw_iron": 1})
        self.assertEqual(action["output"], {"mekanism:dust_iron": 2})
        earlier = self.run_data["delivery"][-1]["chest"]
        self.assertEqual(server["before"], earlier | {"minecraft:wheat_seeds": 2, "occultism:otherworld_sapling": 1})

    def test_janitor_delivers_while_another_guest_processes_iron(self):
        server = load("tests/max-crusher-concurrent.json")
        self.assert_dedicated_session(server, load("tests/max-crusher-atlas.json"))
        earlier = load("tests/max-crusher-guests.json")
        for field in ("before", "after"):
            self.assertEqual(server[field], earlier[field])
        action = server["crusher"]
        self.assertEqual(action["feeder"], action["collector"])
        self.assertEqual({action["feeder"], server["janitor_guest"]}, {peer["guest"] for peer in server["guests"]})
        for field in ("input", "output"):
            self.assertEqual(action[field], earlier["crusher"][field])
        times = server["seconds"]
        events = ("threw_iron", "iron_taken", "threw_shard", "both_spirits_seen",
                  "delivered_shard", "crusher_still_processing", "two_dust", "collected")
        for first, second in zip(events, events[1:]):
            self.assertLess(times[first], times[second])

    def test_guests_return_to_both_stations_after_chunk_unload_and_rejoin(self):
        trial = load("tests/max-crusher-rejoin.json")
        prior = load("tests/max-crusher-concurrent.json")
        for key in ("version", "sha256", "engine", "server_mods", "after"):
            self.assertEqual(trial[key], prior[key])
        self.assertEqual(trial["observed"], ["01-initial-load", "02-unloaded", "03-unloaded-after-disconnect",
                                              "04-unloaded-after-rejoin", "05-reloaded"])
        self.assertEqual((trial["client_mods"], trial["decode_errors"]), (119, 0))
        self.assertTrue(trial["owner_offline"] and trial["owner_data_unchanged"] and trial["all_exits_clean"])
        crusher_guest = prior["crusher"]["feeder"]
        self.assertEqual(trial["connected_after_quit"], [crusher_guest])
        self.assertEqual(trial["rejoined"], prior["janitor_guest"])
        self.assertEqual(trial["saved_inventories"], {crusher_guest: prior["crusher"]["output"], trial["rejoined"]: {}})
        times = trial["seconds"]
        self.assertLess(times["iron_taken"], times["delivered_shard"])
        self.assertLess(times["delivered_shard"], times["two_dust"])

    def test_reconnect_replay_checks_live_pickup_and_save(self):
        first = load("tests/max-crusher-rejoin.json")
        replay = load("tests/max-crusher-rejoin-live.json")
        for key in ("version", "sha256", "engine", "server_mods", "client_mods", "guests",
                    "connected_after_quit", "rejoined", "restored_location", "observed", "after", "saved_inventories"):
            self.assertEqual(replay[key], first[key], key)
        for key in ("owner_offline", "owner_data_unchanged", "previous_worlds_preserved",
                    "all_exits_clean", "config_restored"):
            self.assertIs(replay[key], True, key)
        self.assertEqual(replay["decode_errors"], 0)
        times = replay["seconds"]
        events = ("threw_iron", "iron_taken", "threw_shard", "both_spirits_seen", "delivered_shard",
                  "crusher_still_processing", "two_dust", "collected")
        for first_event, second in zip(events, events[1:]):
            self.assertLess(times[first_event], times[second])
        target, live, saved = (replay["pickup"][key] for key in ("target", "observed", "saved"))
        self.assertLessEqual(math.hypot(target[0] - live[0], target[2] - live[2]), 0.75)
        self.assertLessEqual(abs(target[1] - live[1]), 0.75)
        self.assertLess(math.dist(live, saved), 0.75)

    def test_guest_owned_offerings_reject_then_recover_without_spending_book(self):
        trial = load("tests/max-foliot-summon-guests.json")
        solo = load("tests/max-crusher-atlas.json")
        for field in ("version", "sha256", "engine"):
            self.assertEqual(trial[field], solo[field])
        self.assertEqual((trial["server_mods"], trial["client_mods"]), (104, 119))
        accounts = {guest["guest"]: guest for guest in trial["guests"]}
        ritual = trial["ritual"]
        summoner, witness = ritual["summoner"], ritual["witness"]
        self.assertEqual(set(accounts), {summoner, witness})
        self.assertNotEqual(summoner, witness)
        self.assertEqual(ritual["bowls_placed_by"], witness)
        self.assertEqual(ritual["verified_positions"], 33)
        self.assertEqual(ritual["pattern"], self.run_data["pattern"])
        crusher = load("tests/max-foliot-crusher.json")
        self.assertEqual((ritual["recipe"], ritual["offerings"]), (crusher["recipe"], crusher["offerings"]))
        offers = dict.fromkeys(ritual["offerings"], summoner)
        split = ritual["split_attempt"]
        self.assertEqual(split["offered_by"], offers | {"B": witness})
        self.assertIs(split["refused"], True)
        self.assertIs(split["offerings_unchanged"], True)
        self.assertEqual((split["book_retained"], split["spirits_spawned"]), (1, 0))
        self.assertEqual(ritual["recovery"], {
            "guest": summoner, "slot": "B", "recovered": {ritual["offerings"]["B"]: 1}, "bowl_emptied": True,
        })
        success = ritual["successful_attempt"]
        self.assertEqual(success["offered_by"], offers)
        self.assertEqual((success["book_consumed"], success["empty_saved_bowls"]), (1, 5))
        self.assertTrue(success["new_spirit"] and success["witnessed_by_both"])

    def test_witness_collects_dust_from_the_new_guest_summon(self):
        trial = load("tests/max-foliot-summon-guests.json")
        ritual, crusher = trial["ritual"], trial["crusher"]
        witness = ritual["witness"]
        self.assertEqual((crusher["feeder"], crusher["collector"]), (witness, witness))
        self.assertEqual(crusher["input"], {"minecraft:raw_iron": 1})
        self.assertEqual(crusher["output"], {"mekanism:dust_iron": 2})
        self.assertIs(crusher["witnessed_by_both"], True)
        self.assertIs(crusher["item_relocated"], False)
        self.assertEqual(trial["saved_inventories"], {ritual["summoner"]: {}, witness: crusher["output"]})
        events = [crusher["seconds"][name] for name in ("thrown", "taken", "dust", "collected")]
        for first, second in zip(events, events[1:]):
            self.assertLess(first, second)
        self.assertEqual(trial["deposit"], self.run_data["deposit"])
        self.assertEqual(trial["before"], trial["after"])
        for field in ("owner_offline", "owner_data_unchanged", "original_spirits_preserved",
                      "calling_book_unchanged", "previous_worlds_preserved", "config_restored", "all_exits_clean", "saved"):
            self.assertIs(trial[field], True)
        for guest in trial["guests"]:
            self.assertEqual((guest["mods"], guest["mode"], guest["decode_errors"]), (119, 0, 0))
            self.assertIs(guest["matched_map"], True)

    def test_crusher_consumes_the_listed_offerings_and_doubles_three_metals(self):
        guide = load("tests/max-foliot-crusher.json")
        for key in ("engine", "version", "sha256", "pattern"):
            self.assertEqual(guide[key], self.run_data[key])
        self.assertTrue(guide["same_worker_after_restart"])
        self.assertEqual(guide["recipe"], "occultism:ritual/summon_foliot_crusher")
        self.assertEqual(guide["offerings"], {
            "B": "minecraft:iron_ingot", "T": "minecraft:gold_ingot",
            "D": "minecraft:copper_ingot", "H": "occultism:silver_ingot",
        })
        totals = Counter()
        self.assertEqual([b["after_restart"] for b in guide["batches"]], [False, False, False, True])
        for batch in guide["batches"]:
            metal = batch["input"].removeprefix("minecraft:raw_")
            self.assertIn(metal, ("iron", "copper", "gold"))
            self.assertEqual(batch["dust"], f"mekanism:dust_{metal}")
            if not batch["after_restart"]:
                self.assertEqual(batch["smelting"], f"mekanism:processing/{metal}/ingot/from_dust_smelting")
            self.assertEqual(batch["output"], f"minecraft:{metal}_ingot")
            self.assertEqual((batch["count"], batch["dust_count"], batch["ingots"]), (1, 2, 2))
            totals[batch["output"]] += batch["ingots"]
        self.assertEqual(totals, guide["stored"])
        self.assertEqual(totals, {"minecraft:iron_ingot": 4, "minecraft:copper_ingot": 2, "minecraft:gold_ingot": 2})

    def test_crusher_survives_the_atlas_upgrade_and_restart(self):
        preview = load("tests/max-crusher-atlas.json")
        lock = load("registry/max-atlas-crusher-trial.json")
        self.assertEqual(preview["parent"], self.run_data["sha256"])
        self.assertEqual(preview["parent"], lock["parent_sha256"])
        for key in ("version", "sha256"):
            self.assertEqual(preview[key], lock[key])
        self.assertEqual(preview["world_registrations"], lock["world_registrations"]["version"])
        self.assertEqual(preview["engine"], self.run_data["engine"])
        self.assertEqual((preview["catalog"], preview["interface"]), ("private", "CLI"))
        self.assertEqual((preview["verified"], preview["enabled_at_import"], preview["held_native"]), (119, 86, 33))
        self.assertEqual(preview["enabled_in_game"], 119)
        self.assertTrue(preview["same_worker"] and preview["backup_verified"])
        self.assertEqual(preview["runs"], [
            dict(screen=[width, 720], raw_iron=1, iron_dust=2, iron_ingots=2, exit=0) for width in (1280, 960)
        ])

    def test_spirit_fire_supplies_five_bowls_and_one_chalk(self):
        run = load("tests/max-foliot-crusher.json")
        products = {item["output"]: item["count"] for item in run["conversions"]}
        self.assertEqual(products["occultism:otherstone"], 5 * 5 + 3)
        self.assertEqual(products["occultism:otherworld_ashes"], 3)
        for name in ("chalk_white", "taboo_book", "purified_ink", "awakened_feather", "otherworld_sapling"):
            self.assertEqual(products["occultism:" + name], 1)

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
