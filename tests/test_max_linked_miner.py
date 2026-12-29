"""Recorded linked Miner output, survival core and dedicated persistence checks."""
from hashlib import sha256
import json
from pathlib import Path
import runpy
import unittest


ROOT = Path(__file__).resolve().parents[1]
TRIAL = runpy.run_path(str(ROOT / "tools/max_registry_trial.py"))
PROOF = json.loads(Path(__file__).with_name("max-linked-miner.json").read_bytes())


class LinkedMinerEvidence(unittest.TestCase):
    def test_panels_miner_uses_the_matching_core(self):
        panels = TRIAL["TRIAL"]["panels"]
        pins = TRIAL["panel_pins"]()
        self.assertEqual((PROOF["version"], PROOF["pack_sha256"]), (panels["version"], panels["sha256"]))
        self.assertEqual(PROOF["core_sha256"], pins["infinity_nexus_core"]["sha256"])
        self.assertEqual(PROOF["miner_sha256"], pins["infinity_nexus_miner"]["sha256"])
        self.assertTrue(PROOF["linked_wasm_verified"])
        self.assertEqual((PROOF["transport"], PROOF["server_projects"], PROOF["server_wasm"]),
                         ("loopback", 104, 16))

    def test_linked_export_respects_full_and_partial_chests(self):
        miner = PROOF["regular"]
        self.assertNotEqual(miner["initial_link"], miner["rebound_link"])
        self.assertEqual(miner["ordinary_output_before_export"], 3)
        self.assertTrue(miner["linked_chest_empty_during_ordinary_output"])
        self.assertEqual(miner["first_chest"], {"minecraft:coal": 4, "minecraft:cobblestone": 1})
        self.assertEqual(miner["blocked"], {"filled_slots": 27, "retained_stone": 27 * 64,
                                           "retained_coal_in_miner": 1, "retained_cobblestone_in_miner": 1,
                                           "chest_unchanged": True})
        self.assertEqual(miner["one_free_slot"], {"chest_coal": 2, "retained_stone": 26 * 64,
                                                 "retained_cobblestone_in_miner": 1})
        recovered = miner["recovered_chest"]
        self.assertEqual(recovered, {"minecraft:coal": 3, "minecraft:cobblestone": 1, "minecraft:stone": 25 * 64})
        self.assertEqual(recovered["minecraft:stone"] + miner["stone_taken_by_guest"], 27 * 64)
        self.assertTrue(miner["output_slots_empty"])
        self.assertEqual((miner["energy_fe"], miner["component_damage"]), (6200, 9))

    def test_every_supervised_break_credited_the_earned_core(self):
        core = PROOF["mined_core"]
        prior = json.loads(Path(__file__).with_name("max-miner-multiplayer.json").read_bytes())
        self.assertEqual(core["prior_earned_progress"], prior["core_progress"]["earned"])
        self.assertEqual(core["coordinates"], [166, 110, 152])
        self.assertEqual((core["gamemode"], core["assistance"]), ("survival", ["replacement coal ore", "haste"]))
        self.assertEqual(core["measured_fields"], ["break_count", "core_progress", "pick_damage", "ore_inventory"])
        self.assertEqual(core["first_replacement_progress"], core["prior_earned_progress"] + 1)
        counts = range(core["first_replacement_progress"], core["final_progress"] + 1)
        self.assertEqual((len(counts), core["replacement_breaks"]), (255, 255))
        canonical = json.dumps([[value] * 4 for value in counts], separators=(",", ":")).encode()
        self.assertEqual(sha256(canonical).hexdigest(), core["measurements_sha256"])
        self.assertTrue(core["one_coal_ore_collected_per_break"] and core["no_drops_left_per_break"])
        self.assertEqual((core["final_progress"], core["final_pick_damage"], core["final_coal_ore_inventory"]), (256, 256, 256))

    def test_compact_used_the_earned_core_and_restart_preserved_disk_state(self):
        compact, storage, restart = (PROOF[k] for k in ("compact", "storage", "restart"))
        self.assertEqual((compact["earned_core_player_slot"], compact["assisted_core_player_slot"],
                          compact["core_menu_slot"], compact["core_saved_slot"]), (8, 9, 314, 14))
        self.assertTrue(compact["assisted_core_removed_before_earned_core_inserted"] and compact["cores_moved_by_separate_clicks"])
        self.assertEqual((compact["preexisting_coal_removed"], compact["new_coal_output"],
                          compact["energy_fe"], compact["component_damage"]), (2, 1, 7400, 3))
        self.assertEqual(compact["saved_earned_core_progress"], PROOF["mined_core"]["final_progress"])
        self.assertEqual((storage["assisted_core_saved_slot"], storage["assisted_core_progress"]), (7, 256))
        self.assertEqual(storage["contents"], {"minecraft:coal_ore": 256, "minecraft:stone": 128,
                                              "minecraft:coal": 2, "infinity_nexus_miner:data_core": 1})
        self.assertEqual((restart["first_exit"], restart["reopen_exit"], restart["checked_machines"],
                          restart["checked_chests"], restart["checked_players"]), (0, 0, 2, 3, 2))
        for key in ("ready_and_flushed", "disk_matches_before_restart", "saved_inventory_and_xp_match",
                    "source_dedicated_world_unchanged", "solo_world_unchanged"):
            self.assertTrue(restart[key], key)
        self.assertFalse(restart["guests_reconnected_after_restart"])


if __name__ == "__main__":
    unittest.main()
