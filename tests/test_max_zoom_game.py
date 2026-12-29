"""Compare the two launchers, solo controls and the dedicated reconnect with the exact Max locks."""
import json
from pathlib import Path
import runpy
import unittest


CAT = runpy.run_path(str(Path(__file__).resolve().parents[1] / "tools/max_catalog.py"))
TAB = CAT["TAB"]
RESULTS = json.loads(Path(__file__).with_name("max-zoom.json").read_bytes())


class TestZoomGame(unittest.TestCase):
    def test_fresh_158_cli_selects_max_twice_and_keeps_the_nightly_pin_separate(self):
        data = RESULTS["launcher_158"]
        self.assertEqual(data["launcher"], "0.2.158")
        self.assertEqual(data["import_snapshot"], CAT["snapshot_for"]("zoom"))
        self.assertRegex(data["verification_snapshot"], r"^[0-9a-f]{64}$")
        self.assertNotEqual(data["import_snapshot"], data["verification_snapshot"])
        self.assertFalse(data["gui"] or data["game_launched"])
        self.assertEqual(data["cli"], RESULTS["fresh_cli"])
        self.assertTrue(data["before_import_pin_rejected"])
        self.assertIsNone(data["default_pin"])
        self.assertEqual(data["after_pin"], TAB["metadata"]("zoom")["base"])
        self.assertEqual((data["verified_after_pin"], data["native_enabled_after_pin"]), (119, 0))
        pin = data["pin_check"]
        self.assertEqual((pin["initial_instance_pin"], pin["instance_pin"]), (None, RESULTS["nightly"]))
        for key in ("selection_checks", "verified", "enabled", "public_signatures_verified"):
            self.assertEqual(pin[key], data["cli"]["cached"][key])

    def test_zoom_import_and_reopen_evidence(self):
        evidence = RESULTS
        meta = TAB["metadata"]("zoom")
        self.assertEqual(evidence["sha256"], meta["sha256"])
        self.assertEqual(evidence["version"], meta["version"])
        self.assertEqual(evidence["checked_public_snapshot"], CAT["snapshot_for"]("zoom"))
        self.assertFalse(evidence["published"])
        self.assertEqual(evidence["public_files"] + sum(evidence["gaps"].values()), 119)
        self.assertEqual(set(evidence["editions"]), {p["id"] for p, _ in TAB["EDITIONS"]["editions"]()})
        for name, cli in evidence["fresh_cli"].items():
            self.assertEqual(cli["public_downloads"], 0 if name == "cached" else evidence["public_files"])
            self.assertEqual((cli["verified"], cli["enabled"], cli["selection_checks"]), (119, 86, 2))
        upgraded = evidence["upgrade"]
        self.assertEqual(upgraded["previous"], TAB["metadata"]("inscriber")["version"])
        self.assertEqual(upgraded["changed"], ["zoom"])
        self.assertEqual((upgraded["archives"], upgraded["instances"], upgraded["verified"]), (2, 1, 119))
        self.assertTrue(upgraded["selected"] and upgraded["all_overrides_match"])
        self.assertTrue(evidence["window"]["home_populated_after_reopen"])
        self.assertFalse(upgraded["trust_changes"])
        self.assertEqual((upgraded["held"], upgraded["disabled"]), (0, 33))
        client = evidence["client"]
        self.assertEqual((client["mods_saved"], client["native_reused"]), (119, 33))
        for name, size in (("defaults", 1), ("compact", .5), ("reopen", .5)):
            view = client["checks"][name]
            self.assertEqual(view["size"], size)
            self.assertEqual(view["fov"], [1, .25, .16, 1])
            self.assertEqual(view["jade_toggle_checks"], 5)
            self.assertTrue(view["returned_inventory"])
            self.assertEqual(len(view["screenshots"]), 8)
            self.assertGreater(view["minimum_title_pixels"], 25)
            self.assertGreater(view["minimum_provider_pixels"], 25)

    def test_rechecked_launcher_uses_same_private_max_and_all_mods(self):
        evidence = RESULTS
        result = evidence["launcher_recheck"]
        self.assertEqual(result["tag"], "launcher@0.2.157")
        self.assertNotEqual(result["launcher_sha256"], evidence["launcher_sha256"])
        self.assertNotEqual(result["second_check_snapshot"], evidence["checked_public_snapshot"])
        self.assertEqual(result["fresh_cli"], evidence["fresh_cli"])
        self.assertEqual(result["public_matches"], evidence["public_files"])
        self.assertTrue(result["home_after_restart"])
        self.assertFalse(result["owner_play"])
        fresh = result["fresh_window"]
        for key in ("instances", "selected", "enabled", "verified", "disabled", "signatures", "selectors",
                    "originals", "all_overrides_match", "trust_changes", "old_pack_unchanged"):
            self.assertEqual(fresh[key], evidence["upgrade"][key], key)
        self.assertEqual(fresh["held"], 33)
        self.assertIsNone(fresh["pin"])

    def test_competing_clicks_produced_one_output_and_kept_the_press(self):
        pair = RESULTS["two_guest_claim"]
        self.assertEqual(pair["launcher"], RESULTS["dedicated"]["launcher"])
        self.assertEqual((pair["client"], pair["server"], pair["guests"]), (119, 104, 2))
        self.assertEqual((pair["press_slot"], pair["input_slot"], pair["output_slot"]), (300, 302, 303))
        self.assertTrue(pair["both_menus_open"])
        self.assertEqual(pair["clicks_dispatched"], [True, True])
        self.assertEqual(sorted(pair["output_gain"]), [0, 1])
        self.assertEqual((pair["retry_delta"], pair["decode_errors"]), (0, 0))
        self.assertEqual((pair["clean_saves"], pair["originals_unchanged"]), (2, 2))
        self.assertTrue(pair["press_returned"] and pair["empty_machine_after_restart"])
        self.assertTrue(pair["unchanged_inventories_after_rejoin"])
        self.assertTrue(pair["hud_session"]["jade_restored"])
        self.assertEqual(pair["hud_session"]["jei"], {"r-engineering_processor": 1, "u-silicon_press": 2})

    def test_dedicated_sessions_kept_real_production_outputs(self):
        produced = json.loads(Path(__file__).with_name("max-inscriber-cycles.json").read_bytes())
        session = RESULTS["dedicated"]
        self.assertEqual(RESULTS["launcher_recheck"]["tag"], "launcher@" + session["launcher"])
        self.assertEqual(produced["pack_sha256"], TAB["metadata"]("inscriber")["sha256"])
        pins = TAB["pins"]("zoom")
        self.assertEqual(produced["jei_sha256"], pins["jei_hzn"]["sha256"])
        self.assertEqual(produced["ae2_sha256"], pins["ae2_horizon"]["sha256"])
        self.assertEqual(session["inventory"], produced["resaved"])
        self.assertEqual((session["client"], session["server"], session["guests"]), (119, 104, 1))
        self.assertEqual(session["original_worlds_unchanged"], 2)
        self.assertTrue(session["server_matches_previous"])
        self.assertEqual(session["clean_saves"], 2)
        expected_views = {"r-engineering_processor": 1, "r-calculation_processor_press": 1,
                          "u-silicon_press": 2, "r-sky_dust": 1, "r-fluix_dust": 1}
        for name in ("first", "reload"):
            check = session["checks"][name]
            self.assertEqual(check["decode_errors"], 0)
            self.assertEqual(check["jei_matches"], expected_views)
            self.assertTrue(check["jade_visible_during_zoom"])
            self.assertGreater(check["restored_jade_provider_pixels"], 25)
            self.assertEqual(check["fov"], RESULTS["client"]["checks"]["reopen"]["fov"])
            self.assertEqual(len(check["screenshots"]), 12)
            self.assertTrue(expected_views.keys() <= check["screenshots"].keys())

    def test_personal_loot_did_not_cross_players_or_refresh_on_restart(self):
        loot = RESULTS["personal_loot"]
        self.assertEqual(loot["launcher"], RESULTS["dedicated"]["launcher"])
        pin = TAB["pins"]("zoom")["lootr"]
        self.assertEqual((loot["version"], loot["sha256"]), (pin["version"], pin["sha256"]))
        self.assertEqual((loot["clean_saves"], loot["unchanged_source_worlds"]), (2, 2))
        self.assertEqual((loot["claims"], loot["decode_errors"]), ([2, 2], 0))
        self.assertTrue(loot["both_open_before_withdrawal"])
        a, b = loot["players"]
        self.assertEqual((a["stacks"], b["stacks"]), (6, 11))
        self.assertEqual(a["after_save"], [{"slot": 5, "item": "minecraft:gunpowder", "count": 2}])
        self.assertFalse(b["after_save"])
        for player in (a, b):
            self.assertEqual(player["looted"], [1, 1])
            self.assertEqual(player["after_recovery"], [])
            self.assertEqual(set(player["advancements"]), {
                "lootr:root", "lootr:1chest", "infinity_expedition_frontier:lootr_claim_1"})
        self.assertEqual(len(set(a["screenshots"] + b["screenshots"])), 4)

    def test_modpacks_upgrade_keeps_one_selected_instance_and_native_choices(self):
        proof = json.loads(Path(__file__).with_name("max-jade-scale.json").read_bytes())
        gui = proof["modpacks_upgrade"]
        self.assertEqual((gui["before"], gui["after"]), (RESULTS["version"], proof["version"]))
        self.assertEqual((gui["via"], gui["action"], gui["returned_to"]), ("Modpacks", "Import", "Home"))
        self.assertEqual((gui["instances"], gui["archives"], gui["verified"]), (1, 2, 119))
        self.assertTrue(gui["selected"] and gui["settings_and_marker_preserved"])
        self.assertEqual((gui["pin"], gui["scale"]), (proof["private_cli"]["instance_pin"], "1.2"))
        self.assertEqual((gui["enabled"], gui["native_enabled"]), (86, 0))
        self.assertEqual((gui["native_disabled"], gui["newly_held"]), (33, 0))

    def test_compact_jade_defaults_only_on_a_new_install(self):
        proof = json.loads(Path(__file__).with_name("max-jade-scale.json").read_bytes())
        meta = TAB["metadata"]("jade")
        self.assertEqual((proof["version"], proof["pack_sha256"]), (meta["version"], meta["sha256"]))
        self.assertEqual(proof["parent_sha256"], RESULTS["sha256"])
        self.assertEqual(proof["import_index_sha256"], CAT["snapshot_for"]("jade"))
        self.assertNotEqual(proof["verification_index_sha256"], proof["import_index_sha256"])
        imported = proof["private_cli"]
        self.assertEqual((imported["verified"], imported["cached_mods"], imported["enabled"]), (119, 119, 86))
        self.assertEqual((imported["public_matches"], imported["public_signatures_verified"]), (93, 11))
        self.assertEqual(imported["instance_pin"], meta["base"])
        window = proof["window"]
        self.assertTrue(window["after_cli_import"])
        self.assertFalse(window["clicked_import"] or window["manual_sign_in"])
        self.assertEqual((window["installed"], window["resource_packs"], window["pin"]), (119, 3, meta["base"]))
        for case, scale, position in (("fresh", "0.5", None), ("unset", None, None), ("custom", "1.3", "1")):
            row = proof["cases"][case]
            self.assertTrue(row["settings_preserved"])
            self.assertEqual(row["before"], meta["version"] if case == "fresh" else RESULTS["version"])
            self.assertEqual((row["scale"], row["position"]), (scale, position))
            self.assertEqual(row["checks"], 1 if case == "fresh" else 2)
        for phase in ("fresh", "reopen"):
            session = proof["sessions"][phase]
            self.assertEqual((session["enabled"], session["saved"], session["native_reused"]), (119, 119, 33))
            self.assertEqual((session["tooltip"], session["scale"]), ("jade_horizon", 0.5))
            self.assertEqual(session["jade_restored"]["size"], [1280, 720])
            self.assertGreater(session["jade_restored"]["mod_name_pixels"], 25)
            self.assertEqual((session["recipe_viewer"], session["recipes"]), ("jei_hzn", 15))
            self.assertEqual(session["actions"]["r"]["item"], "ae2:logic_processor")
            self.assertEqual(session["actions"]["u"]["item"], "ae2:printed_logic_processor")
            self.assertTrue(session["inventory_restored"])
            self.assertEqual(session["fov"], [1.0, 0.25, 0.16, 1.0])
            self.assertEqual(len(set(session["screenshots"].values())), 4)
