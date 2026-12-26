"""Offline tests of portable survival evidence and its fail-closed action audit."""
import json
from pathlib import Path
import runpy
import tempfile
import unittest


TOOL = runpy.run_path(str(Path(__file__).resolve().parents[1] / "tools/journey-report.py"))


class JourneyReportTests(unittest.TestCase):
    def summarize(self, rows, trailing=b""):
        with tempfile.TemporaryDirectory() as scratch:
            path = Path(scratch) / "trace.jsonl"
            path.write_bytes(b"".join((json.dumps(row) + "\n").encode() for row in rows) + trailing)
            return TOOL["report"](path)

    def test_right_mouse_use_in_world(self):
        for event in ("down", "up", "click"):
            args = ["mouse", "right", event]
            self.assertEqual(TOOL["validate_action"](args, {}, 1, "playing"), "mouse")
            for screen in (None, "inventory", "station", "paused", "container"):
                with self.assertRaises(TOOL["TraceError"]):
                    TOOL["validate_action"](args, {}, 1, screen)
        for extra in ([], ["middle", "click"], ["left", "down"], ["right", "drag"],
                      ["right", "up", "extra"]):
            with self.assertRaises(TOOL["TraceError"]):
                TOOL["validate_action"](["mouse", *extra], {}, 1, "playing")

    def test_delayed_hopper_screen(self):
        use = [["interact", "2", "8", "-1"],
               {"ok": True, "screen": "playing",
                "block": {"block": "minecraft:hopper", "loaded": True, "pos": [2, 8, -1]}}]
        take = [["click-slot", "300", "shift"], {"ok": True}]
        self.summarize([use, take])
        for rows in ([use, take, take], [use, [["wait", "4"], {"ok": True}], take],
                     [use, [["click-slot", "305", "shift"], {"ok": True}]],
                     [use, [["click-slot", "300"], {"ok": True}]],
                     [[["interact", "2", "9", "-1"], use[1]], take]):
            with self.assertRaises(TOOL["TraceError"]):
                self.summarize(rows)

    def test_recorded_workshop_survival(self):
        trace = Path(__file__).with_name("workshop-survival.jsonl.gz")
        result = TOOL["report"](trace)
        self.assertTrue(result["first_inventory_snapshot_empty"])
        self.assertEqual(result["mode_observations"]["explicit_survival"], 6)
        self.assertEqual(result["last_inventory"]["mekanism:alloy_infused"], 1)
        self.assertEqual(result["last_inventory"]["silentgems:sapphire"], 14)
        self.assertEqual([r["matches_last_pre_quit_inventory"] for r in
                          result["quit_reopen_observations"]], [True, True])
        # Check the observed block inventories separately from the player's items.
        station = None
        snapshots = []
        quits = 0
        for _, (args, reply) in TOOL["read_trace"](trace):
            if args[0] == "quit":
                quits += 1
            if args[0] in {"quit", "close"}:
                station = None
            if args[0] == "interact" and TOOL["succeeded"](reply):
                station = tuple(map(int, args[1:]))
            if args[0] == "screen" and station and reply.get("slots"):
                stack = TOOL["visible_slots"](reply).get(300, {})
                snapshots.append((quits, station, stack.get("item"), stack.get("count")))
        for y in (49, 48):
            self.assertIn((1, (60, y, -11), "minecraft:raw_iron", 3), snapshots)
        self.assertIn((1, (60, 47, -11), "mekanism:dust_iron", 4), snapshots)
        self.assertIn((1, (60, 46, -11), None, None), snapshots)
        for cycle in (1, 2):
            self.assertIn((cycle, (60, 46, -11), "minecraft:iron_ingot", 4), snapshots)

    def test_real_observation_shapes_produce_conservative_evidence(self):
        output = self.summarize([
            [["status"], {"position": [1, 62, 1], "creative": False, "screen": "playing"}],
            [["inventory"], {"counts": {}}],
            [["goto", "4", "62", "5"], {"ok": True}],
            [["status"], {"position": [4, 62, 5], "creative": False, "screen": "playing"}],
            [["break", "4", "62", "6"], {"ok": True, "block_before": "minecraft:stone",
                                         "block": "minecraft:air", "picked_up": {"minecraft:cobblestone": 1}}],
            [["break", "4", "62", "7"], {"error": "blocked", "picked_up": {"minecraft:diamond": 64}}],
            [["open-inventory"], {"ok": True, "screen": "inventory"}],
            [["inventory"], {"counts": {"minecraft:oak_log": 1}}],
            [["click-slot", "9"], {"ok": True}],
            [["click-slot", "100"], {"ok": True}],
            [["screen"], {"screen": "inventory", "craft_size": 2,
                          "slots": [{"slot": 200, "item": "minecraft:oak_planks", "count": 4}]}],
            [["click-slot", "200", "shift"], {"ok": True}],
            [["inventory"], {"counts": {"minecraft:oak_planks": 4}}],
        ])
        self.assertTrue(output["first_inventory_snapshot_empty"])
        self.assertEqual(output["movement"]["sampled_displacement_blocks"], 5)
        self.assertEqual(output["mining"]["pickups_reported_by_break"], {"minecraft:cobblestone": 1})
        self.assertEqual(output["mode_observations"], {"creative_false": 2, "explicit_survival": 0})
        craft, = output["inventory_output_windows"]
        self.assertEqual(craft["added"], {"minecraft:oak_planks": 4})
        self.assertEqual(craft["removed"], {"minecraft:oak_log": 1})
        self.assertTrue(craft["result_slot_ids_confirm_added_items"])

    def test_sanitizes_paths_and_reopen_inventories_without_claiming_world_identity(self):
        path = "C:/Users/secret-name/screenshot.png"
        output = self.summarize([
            [["status"], {"creative": False, "screen": "playing", "token": path}],
            [["inventory"], {"counts": {"minecraft:stone": 1}}],
            [["screenshot", path], {"ok": True, "path": path}],
            [["milestone", "pre_reopen"], {}],
            [["quit"], {"ok": True}],
            [["open", "Private Save 123", "456"], {"ok": True}],
            [["status"], {"screen": "playing", "creative": False, "position": [0, 64, 0]}],
            [["inventory"], {"counts": {"minecraft:stone": 1}}],
            [["milestone", "post_reopen"], {}],
            [["ui"], {"screen": "playing", "widgets": [{"label": path}]}],
        ])
        self.assertTrue(output["quit_reopen_observations"][0]["matches_last_pre_quit_inventory"])
        self.assertEqual(output["milestones"][-1]["latest_inventory"], {"minecraft:stone": 1})
        text = json.dumps(output)
        self.assertNotIn(path, text)
        self.assertNotIn("Private Save 123", text)

    def test_rejects_cheats_even_if_the_command_failed(self):
        bad = [
            [["give", "minecraft:diamond"], {"ok": False}],
            [["command", "gamemode creative"], {}],
            [["open", "Save", "5", "creative"], {"ok": False}],
            [["open", "C:/Users/private"], {}],
            [["key", "f3", "down"], {}],
            [["goto", "1", "2", "3", "--direct"], {}],
            [["status"], {"creative": True}],
            [["status"], {"gamemode": "spectator"}],
        ]
        for row in bad:
            with self.subTest(row=row):
                with self.assertRaises(TOOL["TraceError"]):
                    self.summarize([row])

    def test_partial_append_and_bad_complete_record_are_distinguished(self):
        self.assertTrue(self.summarize([[["status"], {}]], b'[["inventory"')[
            "ignored_incomplete_final_line"])
        with self.assertRaisesRegex(TOOL["TraceError"], "invalid JSON record"):
            self.summarize([[["status"], {}]], b'[["inventory"\n')

    def test_click_without_observed_inventory_screen_is_rejected(self):
        with self.assertRaises(TOOL["TraceError"]):
            self.summarize([[["status"], {"screen": "title"}], [["click-gui", "22", "10"], {}]])

    def test_result_click_without_inventory_gain_is_not_a_craft(self):
        output = self.summarize([
            [["open-inventory"], {"screen": "inventory"}],
            [["inventory"], {"counts": {}}],
            [["click-slot", "200", "shift"], {"ok": True}],
            [["inventory"], {"counts": {}}],
        ])
        self.assertEqual(output["inventory_output_windows"], [])


if __name__ == "__main__":
    unittest.main()
