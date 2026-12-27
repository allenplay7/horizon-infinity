import contextlib
import io
import json
import runpy
import tempfile
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1] / "tools"
CHECK = runpy.run_path(str(TOOLS / "check-expedition.py"))
QUESTS = runpy.run_path(str(TOOLS / "quests.py"))
ADVANCEMENTS = QUESTS["build_advancements"](QUESTS["load_catalog"]())


class ExpeditionSaveTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.players = Path(temporary.name) / "private-world" / "players"
        self.advancements = self.players / "advancements" / "private-player.json"
        self.stats = self.players / "stats" / self.advancements.name
        self.advancements.parent.mkdir(parents=True)
        self.stats.parent.mkdir()
        self.saved = {"DataVersion": 5141}

    def record(self, identifier, done=True):
        definition = ADVANCEMENTS.get(identifier, {"criteria": {"matched": {}}})
        criteria = {key: "saved" for key in definition["criteria"]} if done else {}
        self.saved[identifier] = {"done": done, "criteria": criteria}

    def write(self, path, data):
        path.write_text(json.dumps(data), encoding="utf-8")

    def write_stats(self, claims=None, path=None):
        counters = {} if claims is None else {"lootr:looted": claims}
        self.write(path or self.stats, {"DataVersion": 5141, "stats": {"minecraft:custom": counters}})

    def cli(self, *flags):
        stream = io.StringIO()
        with contextlib.redirect_stdout(stream), contextlib.redirect_stderr(stream):
            try:
                result = CHECK["main"]([str(self.advancements), *flags])
            except SystemExit as error:
                result = error.code
        output = stream.getvalue()
        self.assertNotIn("private-world", output)
        self.assertNotIn("private-player", output)
        return result, output

    def test_all_thirteen_base_goals_exclude_root(self):
        base = [
            goal for goal in QUESTS["goals"](QUESTS["load_catalog"]())
            if goal.get("pack", "base") == "base" and goal.get("items")
        ]
        self.assertEqual(len(base), 13)
        for goal in base:
            self.record(QUESTS["advancement_id"](goal))
        self.write(self.advancements, self.saved)
        self.assertEqual(self.cli("--base-complete"), (0, "Base milestones complete: 13/13.\n"))
        self.record("infinity_expedition:root")
        self.record(QUESTS["advancement_id"](base[0]), done=False)
        self.write(self.advancements, self.saved)
        self.assertEqual(self.cli()[0], 0)
        status, output = self.cli("--base-complete")
        self.assertEqual(status, 1)
        self.assertIn(base[0]["id"], output)

    def test_outlands_survival_rewards_match_saved_criteria_and_catalog(self):
        evidence = json.loads(Path(__file__).with_name("outlands-survival.json").read_bytes())
        catalog = {
            QUESTS["advancement_id"](goal): goal for goal in QUESTS["goals"](QUESTS["load_catalog"]())
            if goal.get("pack", "base") in ("base", "core") and goal.get("items")
        }
        for key, criterion in evidence["saved_criteria"].items():
            self.saved[key] = {"done": True, "criteria": {name: "saved" for name in criterion}}
        self.write(self.advancements, self.saved)
        status, output = self.cli("--checklist")
        self.assertEqual(status, 0)
        rewards = evidence["rewards"]
        self.assertEqual(output.count("[Done]"), len(rewards))
        for key, transition in rewards.items():
            with self.subTest(key=key):
                goal = catalog[key]
                self.assertIn(f"[Done] {goal['title']} ({goal['xp']} XP)", output)
                before, after = transition["before"], transition["after"]
                self.assertFalse(all(before["items"].get(item, 0) > 0 for item in goal["items"]))
                self.assertTrue(all(after["items"].get(item, 0) > 0 for item in goal["items"]))
                self.assertEqual(after["xp"] - before["xp"], goal["xp"])
                if "repeat" in transition:
                    self.assertEqual(transition["repeat"], after)

    def test_natural_meteorite_drops_and_compass_target(self):
        evidence = json.loads(Path(__file__).with_name("outlands-survival.json").read_bytes())
        trial = evidence["ae2"]["meteorite"]
        self.assertIsNone(trial["target_before_exploration"])
        self.assertEqual(trial["tracker_target"], trial["mysterious_cube"])
        self.assertIsNone(trial["target_after_break"])
        self.assertEqual(trial["tool"], "minecraft:iron_pickaxe")
        items = trial["before_cube"]["items"]
        presses = {"ae2:" + name + "_press": 1 for name in
                   ("calculation_processor", "engineering_processor", "logic_processor", "silicon")}
        self.assertFalse(presses.keys() & items.keys())
        self.assertEqual(trial["after_cube"]["items"], items | presses)
        self.assertEqual(trial["at_surface_after_cluster"]["items"],
                         items | presses | {"ae2:certus_quartz_crystal": 4})

        stored = evidence["ae2"]["charged_crystal"]
        self.assertEqual(stored["matched_chest_slots"], 27)
        self.assertEqual(stored["ae2_items_in_chest_after_restart"],
                         items | presses | {"ae2:certus_quartz_crystal": 3,
                                            "ae2:charged_certus_quartz_crystal": 1})

    def test_nether_trip_preserved_mined_materials(self):
        evidence = json.loads(Path(__file__).with_name("outlands-survival.json").read_bytes())
        mined, trip = evidence["portal_materials"], evidence["nether"]
        diamonds = sum(mined["ore"].values())
        self.assertEqual(mined["diamonds"]["items"]["minecraft:diamond"], diamonds)
        self.assertEqual(mined["crafted_pick"]["items"],
                         {"minecraft:diamond": diamonds - 3, "minecraft:diamond_pickaxe": 1})
        self.assertEqual(mined["camp"], mined["after_restart"])
        self.assertEqual(mined["obsidian_mined"], mined["obsidian_received"])
        self.assertEqual(mined["camp"]["items"]["minecraft:obsidian"], mined["obsidian_received"])
        self.assertEqual(trip["portal"], {"minecraft:obsidian": 10, "minecraft:nether_portal": 6})
        self.assertTrue(trip["portal_equal_after_restart"])
        self.assertEqual(trip["matched_chest_slots_after_restart"], 54)
        self.assertEqual(trip["dimensions"], ["minecraft:overworld", "minecraft:the_nether",
                                              "minecraft:the_nether", "minecraft:overworld"])
        ore = trip["quartz_ore_mined"]
        self.assertEqual(trip["quartz_carried"], [0, 0, ore, ore])
        start, arrival, mined_xp, back = trip["xp"]
        self.assertEqual(start, arrival)
        self.assertEqual(mined_xp, back)
        self.assertGreater(back, start)

    def test_fluix_inputs_outputs_and_recovered_quartz(self):
        evidence = json.loads(Path(__file__).with_name("outlands-survival.json").read_bytes())
        trial = evidence["ae2"]["fluix"]
        self.assertEqual(trial["before"]["items"]["minecraft:quartz"], evidence["nether"]["quartz_carried"][-1])
        self.assertEqual(trial["after"], trial["after_restart"])
        recovered = trial["before_recovery"]["items"] | {"minecraft:quartz": trial["quartz_at_second_arrival"]}
        self.assertEqual(trial["before_last_recipe"]["items"], recovered)
        for before, after in [(trial["before"], trial["after"]),
                              (trial["two_more_charged"], trial["before_last_recipe"]),
                              (trial["before_last_recipe"], trial["after_last_recipe"])]:
            expected = before["items"].copy()
            for item in ("minecraft:quartz", "minecraft:redstone", "ae2:charged_certus_quartz_crystal"):
                expected[item] -= 1
                if expected[item] == 0:
                    del expected[item]
            expected["ae2:fluix_crystal"] = expected.get("ae2:fluix_crystal", 0) + 2
            self.assertEqual(after, {"items": expected, "xp": before["xp"]})
        self.assertEqual(trial["after_last_recipe"]["items"], trial["after_chest_restart"])

    def test_checklist_shows_partial_progress_and_remaining_items(self):
        for name in ("root", "camp_kit", "workshop"):
            self.record("infinity_expedition:" + name)
        self.record("infinity_expedition:conductors", done=False)
        self.write(self.advancements, self.saved)
        before = self.advancements.read_bytes()
        status, output = self.cli("--checklist")
        self.assertEqual(status, 0)
        self.assertIn("Outlands milestones complete: 2/15.", output)
        self.assertEqual(output.count("[Done]"), 2)
        self.assertEqual(output.count("[Open]"), 13)
        self.assertIn("[Done] Workshop fittings (8 XP)", output)
        self.assertNotIn("minecraft:hopper", output)
        self.assertIn("[Open] Conductors (8 XP) - minecraft:iron_ingot, minecraft:copper_ingot, minecraft:redstone", output)
        self.assertIn("[Open] The Infinity Core (50 XP) - infinity_core:infinity_core", output)
        self.assertEqual(self.advancements.read_bytes(), before)

    def test_workshop_power_from_recovered_crystals_through_restart(self):
        record = json.loads(Path(__file__).with_name("outlands-survival.json").read_bytes())
        dive, power = (record["ae2"][key] for key in ("second_dive", "workshop_power"))
        self.assertEqual(dive["unpacked"]["items"]["ae2:certus_quartz_crystal"], 4)
        self.assertEqual(dive["at_surface"]["items"]["ae2:certus_quartz_crystal"],
                         4 * sum(dive["observed"].values()))
        before = power["before_stonecutting"]["items"]
        after = power["after_stonecutting"]["items"]
        for name, count in [("certus_quartz", 8), ("fluix", 4)]:
            crystal, dust = ("ae2:" + name + suffix for suffix in ("_crystal", "_dust"))
            self.assertEqual(before[crystal] - after[crystal], count)
            self.assertEqual(after[dust] - before.get(dust, 0), count)
        first, restored, end = (power[key] for key in ("before_restart", "after_restart", "after_burn"))
        self.assertTrue(first["chamber_active"])
        self.assertGreater(first["coal_in_slot"], 0)
        self.assertEqual(restored, {key: first[key] for key in restored})
        self.assertLess(0, first["cell_milli_ae"])
        self.assertLess(first["cell_milli_ae"], 50_000_000)
        self.assertEqual(first["indicator"], 0)
        self.assertEqual(end["indicator"], 1)
        self.assertTrue(50_000_000 <= end["cell_milli_ae"] < 100_000_000)
        self.assertFalse(end["chamber_active"])
        self.assertEqual((end["coal_in_slot"], end["remaining_fuel_milli_ae"]), (0, 0))

    def test_inscriber_keeps_output_and_reusable_presses(self):
        ae2 = json.loads(Path(__file__).with_name("outlands-survival.json").read_bytes())["ae2"]
        bench = ae2["inscriber"]
        presses = {"ae2:engineering_processor_press": 1, "ae2:silicon_press": 1}
        self.assertEqual(bench["inputs"], presses | {
            "minecraft:diamond": 2, "ae2:certus_quartz_dust": 2, "minecraft:redstone": 2})
        self.assertEqual(bench["printed"], presses | {
            "ae2:printed_engineering_processor": 2, "ae2:printed_silicon": 2, "minecraft:redstone": 2})
        self.assertEqual(bench["assembly"], {
            "0": ["ae2:printed_engineering_processor", 1],
            "1": ["ae2:printed_silicon", 1],
            "2": ["minecraft:redstone", 1],
        })
        product = "ae2:engineering_processor"
        self.assertEqual(bench["before_reopen"], presses | {product: 1})
        self.assertEqual(bench["first_save"]["slots"], {"3": [product, 1]})
        self.assertEqual(bench["reopened_output"], bench["first_save"]["slots"])
        self.assertEqual(bench["collected"], presses | {product: 2})

    def test_inscriber_batch_resumes_without_recharging_spent_ticks(self):
        ae2 = json.loads(Path(__file__).with_name("outlands-survival.json").read_bytes())["ae2"]
        bench = ae2["inscriber"]
        partial = bench["batch_save"]
        for slots, printed in ((bench["batch_loaded"], 0), (partial["slots"], 1),
                               (bench["first_observation"], 2), (bench["finished"], 4)):
            expected = {"0": ["ae2:logic_processor_press", 1]}
            if printed < 4:
                expected["2"] = ["minecraft:gold_ingot", 4 - printed]
            if printed:
                expected["3"] = ["ae2:printed_logic_processor", printed]
            self.assertEqual(slots, expected)
        self.assertEqual(bench["last_save"]["slots"], {})
        self.assertTrue(0 < partial["ticks"] < 100)
        start = ae2["workshop_power"]["after_burn"]["cell_milli_ae"] + bench["initial_chamber"]
        for name, operations in (("first_save", 6), ("batch_save", 7), ("last_save", 10)):
            snap = bench[name]
            if name != "batch_save":
                self.assertEqual(snap["ticks"], 0)
            self.assertEqual(start - snap["cell"] - snap["chamber"],
                             (100 * operations + snap["ticks"]) * 20_000)

    def test_cell_check_reports_missing_or_corrupt_region_without_player_names(self):
        self.write(self.advancements, self.saved)
        args = ("--energy-cell", "163", "29", "173")
        self.assertEqual(self.cli(*args)[0], 2)
        path = self.players.parent / "dimensions/minecraft/overworld/region/r.0.0.mca"
        path.parent.mkdir(parents=True)
        path.write_bytes(b"truncated")
        self.assertEqual(self.cli(*args)[0], 2)
        self.assertEqual(self.cli("--energy-cell", "163", "29", "private-player")[0], 2)
        self.assertEqual(self.cli("--checklist")[0], 0)

    def test_checklist_preserves_strict_completion_checks(self):
        self.write(self.advancements, self.saved)
        for flag in ("--base-complete", "--core-complete", "--outlands-complete"):
            with self.subTest(flag=flag):
                status, output = self.cli("--checklist", flag)
                self.assertEqual(status, 1)
                self.assertEqual(output.count("[Open]"), 15)
                self.assertEqual(output.count("Outlands milestones complete:"), 1)

    def test_lootr_milestones_match_at_every_boundary(self):
        for claims in (0, 1, 9, 10, 24, 25, 49, 50, 99, 100, 101):
            with self.subTest(claims=claims):
                for threshold in (1, 10, 25, 50, 100):
                    self.record(f"infinity_expedition_frontier:lootr_claim_{threshold}", claims >= threshold)
                self.write(self.advancements, self.saved)
                self.write_stats(claims or None)
                self.assertEqual(self.cli("--lootr")[0], 0)

    def test_core_completion_is_independent_of_base_and_private_records(self):
        self.record("other:private-achievement")
        self.record("infinity_expedition_core:root")
        self.record("infinity_expedition_core:resonance_relay")
        self.record("infinity_expedition_core:infinity_core", done=False)
        self.write(self.advancements, self.saved)
        status, output = self.cli("--core-complete")
        self.assertEqual(status, 1)
        self.assertIn("Core milestones complete: 1/2.", output)
        self.assertIn("Missing Core milestones: infinity_core.", output)
        self.assertNotIn("private-achievement", output)
        self.record("infinity_expedition_core:infinity_core")
        self.write(self.advancements, self.saved)
        self.assertEqual(self.cli("--core-complete"),
                         (0, "Base milestones complete: 0/13.\nCore milestones complete: 2/2.\n"))
        self.assertEqual(self.cli("--outlands-complete")[0], 1)

    def test_outlands_requires_all_fifteen_with_or_without_other_flags(self):
        for goal in QUESTS["goals"](QUESTS["load_catalog"]()):
            if goal.get("pack", "base") == "base" and goal.get("items"):
                self.record(QUESTS["advancement_id"](goal))
        self.record("infinity_expedition_core:resonance_relay")
        self.write(self.advancements, self.saved)
        status, output = self.cli("--outlands-complete")
        self.assertEqual(status, 1)
        self.assertIn("Outlands milestones complete: 14/15.", output)
        self.record("infinity_expedition_core:infinity_core")
        self.write(self.advancements, self.saved)
        result = self.cli("--outlands-complete")
        self.assertEqual(result, (0, "Base milestones complete: 13/13.\nCore milestones complete: 2/2.\n"
                                 "Outlands milestones complete: 15/15.\n"))
        self.assertEqual(self.cli("--outlands-complete", "--base-complete", "--core-complete"), result)

    def test_lootr_detects_missing_and_premature_completion(self):
        self.record("infinity_expedition_frontier:lootr_claim_1")
        self.record("infinity_expedition_frontier:lootr_claim_50")
        self.write(self.advancements, self.saved)
        self.write_stats(10)
        status, output = self.cli("--lootr")
        self.assertEqual(status, 1)
        self.assertIn("Lootr 10: incomplete (mismatch)", output)
        self.assertIn("Lootr 50: complete (mismatch)", output)

    def test_never_uses_another_players_statistics(self):
        self.write(self.advancements, self.saved)
        self.write_stats(100, path=self.stats.with_name("other-private-player.json"))
        status, output = self.cli("--lootr")
        self.assertEqual(status, 2)
        self.assertIn("matching player statistics file", output)
        self.assertNotIn("other-private-player", output)

    def test_rejects_malformed_or_wrong_save_types(self):
        for damaged in (
            '{"DataVersion":5141,"stats":{}}',
            '{"DataVersion":5141,"DataVersion":5141}',
            '{"DataVersion":5141,"infinity_expedition:root":{"done":true,"criteria":{}}}',
            '{"DataVersion":5141,"infinity_expedition:root":{"done":1,"criteria":{"x":"saved"}}}',
            '{"DataVersion":5141,"infinity_expedition:root":{"done":true,"criteria":{"x":null}}}',
        ):
            self.advancements.write_text(damaged, encoding="utf-8")
            self.assertEqual(self.cli()[0], 2)
        self.write(self.advancements, self.saved)
        for claims in (True, "10", -1):
            self.write_stats(claims)
            self.assertEqual(self.cli("--lootr")[0], 2)

    def test_done_flag_requires_the_packaged_criterion(self):
        self.record("infinity_expedition:camp_kit")
        self.saved["infinity_expedition:camp_kit"]["criteria"] = {"private-stale-key": "saved"}
        self.write(self.advancements, self.saved)
        status, output = self.cli()
        self.assertEqual(status, 2)
        self.assertIn("unexpected criteria", output)
        self.assertNotIn("private-stale-key", output)

    def test_cli_suppresses_private_arguments_on_usage_errors(self):
        self.assertEqual(self.cli("--private-player")[0], 2)


if __name__ == "__main__":
    unittest.main()
