"""Regression evidence from the Max dedicated restarts with two successive players."""
from hashlib import sha256
import json
import math
from pathlib import Path
import runpy
import unittest

ROOT = Path(__file__).resolve().parents[1]
TAB = runpy.run_path(str(ROOT / "tools/max_tab.py"))
TABLE = "minecraft:crafting_table"
IRON = "minecraft:iron_ingot"
RAW = "minecraft:raw_iron"
BLOCK = "minecraft:iron_block"


def digest(value):
    return sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


class RelayChecks:
    jei_version = "0.10.14"
    expected_wasm = {}

    def test_both_sessions_loaded_the_exact_sided_lock(self):
        target = self.record["target"]
        self.assertEqual(target, self.target)
        meta = TAB["metadata"](target)
        self.assertEqual((self.record["version"], self.record["pack_sha256"]), (meta["version"], meta["sha256"]))
        self.assertRegex(self.record["engine"], f"^native-{meta['sdk'][:7]}-[0-9a-f]{{12}}$")
        self.assertEqual(self.record["transport"], "loopback")
        self.assertIs(self.record["sequential_guests"], True)
        self.assertIs(self.record["shared_launcher_unchanged"], True)

        pins = TAB["pins"](target)
        runtime = self.record["runtime"]
        native = TAB["native_sources"](target)
        self.assertEqual(native.keys(), {k for k, pin in pins.items() if pin["kind"] == "native-mod"})
        self.assertEqual((runtime["compiled"], runtime["libraries"], runtime["excluded"]), (33, 35, []))
        self.assertEqual(runtime["native_sources_sha256"], digest(native))

        client_only = set(runtime["client_only"])
        self.assertEqual(len(runtime["client_only"]), 15)
        self.assertEqual(len(client_only), 15)
        self.assertTrue(client_only <= pins.keys() - native.keys())
        server = pins.keys() - client_only
        self.assertTrue({"ironfurnaces_foundry", "jei_hzn", "jade_horizon"} <= server)
        self.assertEqual(runtime["jei"]["version"], self.jei_version)
        self.assertEqual(runtime["jei"], {"version": pins["jei_hzn"]["version"],
                                          "archive_sha256": pins["jei_hzn"]["sha256"]})
        self.assertEqual([(r["phase"], r["guest_role"]) for r in runtime["runs"]],
                         [("start", "smelter"), ("reopen", "collector")])
        for run in runtime["runs"]:
            for role, ids, count in (("server", server, 104), ("guest", pins.keys(), 119)):
                with self.subTest(phase=run["phase"], role=role):
                    lock = {k: {f: pins[k][f] for f in ("version", "sha256")} for k in ids}
                    self.assertEqual(run[role], {
                        "loaded": count,
                        "loaded_ids_sha256": digest(sorted(ids)),
                        "resolved_pins_sha256": digest(lock),
                        "exit": 0,
                        **self.expected_wasm.get(role, {}),
                    })

    def test_closed_mid_smelt_resumed_and_paid_the_other_player_once(self):
        foundry = self.record["foundry"]
        mid = foundry["mid_smelt"]
        self.assertEqual(foundry["block"], "ironfurnaces:iron_furnace")
        self.assertEqual(foundry["recipe"], "minecraft:iron_ingot_from_smelting_raw_iron")
        self.assertEqual(mid["input"], {RAW: 8})
        self.assertEqual(mid["output"], {})
        self.assertTrue(0 < mid["cook_time"] < mid["cook_total"])
        self.assertTrue(0 < mid["burn_time"] < mid["burn_total"])
        self.assertEqual(foundry["cooked_slots"], {"302": [IRON, 8]})
        payout = foundry["payout"]
        self.assertEqual((payout["before"], payout["iron"]), (0, mid["input"][RAW]))
        self.assertEqual(foundry["xp_per_item"], 0.7)
        expected_xp = payout["iron"] * foundry["xp_per_item"]
        self.assertIn(payout["after"] - payout["before"], {math.floor(expected_xp), math.ceil(expected_xp)})
        self.assertEqual(foundry["empty_retry"], {"slots": {}, "xp": payout["after"], "carried_iron": 8})
        self.assertIs(foundry["saved_empty"], True)
        self.assertEqual(foundry["saved_recipe_credit"], {})

        smelter = self.record["saved_players"]["smelter"]
        collector = self.record["saved_players"]["collector"]
        self.assertEqual((smelter["gamemode"], smelter["xp"], smelter["inventory"]), (0, 0, {}))
        self.assertEqual((collector["gamemode"], collector["xp"]), (0, payout["after"]))
        for player in (smelter, collector):
            self.assertEqual(player["position"], self.record["fixture"]["stand"])

    def test_jei_normal_take_and_jade_on_the_reopened_dedicated_server(self):
        jei = self.record["jei"]
        self.assertEqual(jei["station_size"], 3)
        self.assertEqual(jei["transfer_slots"], {
            **{str(slot): [IRON, 1] for slot in range(100, 109)},
            "200": [BLOCK, 1],
        })
        self.assertIs(jei["normal_take"], True)
        self.assertEqual(jei["after_craft_slots"], {})
        self.assertEqual(jei["after_craft_inventory"], self.expected_inventory)
        self.assertEqual(self.record["saved_players"]["collector"]["inventory"], jei["after_craft_inventory"])
        jade = self.record["jade"]
        self.assertEqual((jade["project"], jade["toggle"]), ("jade_horizon", "key.keyboard.keypad.0"))
        self.assertEqual(jade["version"], TAB["pins"](self.target)["jade_horizon"]["version"])
        self.assertEqual(jade["target"], self.record["fixture"]["furnace"])
        self.assertNotEqual(jade["target"], self.record["fixture"]["table"])
        self.assertEqual(jade["pixels"]["size"], [1280, 720])
        for key, minimum in (("title_pixels", 25), ("mod_name_pixels", 25), ("panel_pixels", 350)):
            with self.subTest(pixel_kind=key):
                self.assertGreaterEqual(jade["pixels"][key], minimum)


class MaxRelay(RelayChecks, unittest.TestCase):
    target = "grid"
    record = json.loads(Path(__file__).with_name("max-relay.json").read_bytes())
    expected_inventory = {BLOCK: 2}


class PersonalGridChecks:
    def test_uses_and_personal_grid(self):
        uses = self.record["jei_uses"]
        self.assertEqual((uses["key"], uses["item"]), ("u", "minecraft:oak_planks"))
        self.assertRegex(uses["screenshot_sha256"], r"^[0-9a-f]{64}$")
        craft = self.record["jei_2x2"]
        self.assertEqual(craft["station_size"], 2)
        self.assertEqual(craft["transfer_slots"], {
            **{str(slot): [uses["item"], 1] for slot in range(100, 104)},
            "200": [TABLE, 1],
        })
        self.assertIs(craft["normal_take"], True)
        self.assertEqual(craft["after_craft_slots"], {})
        self.assertEqual(craft["after_craft_inventory"], {TABLE: 2, BLOCK: 1, IRON: 8})


class MaxRelayFive(RelayChecks, PersonalGridChecks, unittest.TestCase):
    target = "official-five"
    record = json.loads(Path(__file__).with_name("max-relay-five.json").read_bytes())
    expected_inventory = {BLOCK: 2, TABLE: 2}

    def test_previous_world_and_official_archives(self):
        source = self.record["copy"]
        self.assertEqual(source["from_version"], MaxRelay.record["version"])
        self.assertTrue(source["original_unchanged"] and source["prior_saved_players_untouched"])
        self.assertEqual(source["original_files"], 37)
        self.assertNotEqual(self.record["fixture"]["furnace"], MaxRelay.record["fixture"]["furnace"])
        self.assertEqual(self.record["runtime"]["five_official_wasm"], TAB["LOCK"][self.target]["replace"])


class MaxRelayOrchard(RelayChecks, PersonalGridChecks, unittest.TestCase):
    target = "orchard"
    record = json.loads(Path(__file__).with_name("max-relay-orchard.json").read_bytes())
    expected_inventory = {BLOCK: 2, TABLE: 2}
    jei_version = "0.10.15"
    expected_wasm = {"server": {"wasm": 16}, "guest": {"wasm": 31}}


if __name__ == "__main__":
    unittest.main()
