"""Cross-check the archived gameplay evidence against the release inputs and stock imports."""
import json
from pathlib import Path
import runpy
import unittest


ROOT = Path(__file__).resolve().parents[1]
TRIAL = runpy.run_path(str(ROOT / "tools/max_registry_trial.py"))
GAME = json.loads((ROOT / "tests/max-inscriber-game.json").read_bytes())
CLI = json.loads((ROOT / "tests/max-inscriber-import.json").read_bytes())


class TestInscriberGame(unittest.TestCase):
    def test_same_pack_in_both_graphical_imports_and_stock_cli(self):
        tab = GAME["window"]
        fresh = CLI["fresh"]["cached"]
        self.assertTrue(GAME["private"] and tab["max_details_on_open"])
        self.assertEqual((tab["stock"], tab["editions"]), (CLI["launcher"], len(fresh["editions"])))
        self.assertTrue(tab["home_after_import"] and tab["installed_list_populated"])
        self.assertTrue(tab["selected_on_fresh_restart"])
        for mode in ("fresh", "upgrade"):
            with self.subTest(mode=mode):
                row = tab[mode]
                for name in ("version", "pack_sha256", "stock_sha256"):
                    self.assertEqual(row[name], CLI[name])
                self.assertEqual(row["catalog_sha256"], fresh["catalog_sha256"])
                self.assertEqual((row["instances"], row["verified"], row["signatures"]), (1, 119, 11))
                self.assertEqual((row["originals"], row["selectors"]), (4, 98))
                self.assertTrue(row["old_pack_unchanged"] and row["all_overrides_match"])
                self.assertTrue(row["selected"])
                self.assertFalse(row["trust_changes"])
                self.assertEqual((row["enabled"], row["disabled"]), (86, 33))
        self.assertEqual((tab["fresh"]["held"], tab["upgrade"]["held"]), (33, 0))
        self.assertIsNone(tab["fresh"]["pin"])
        self.assertEqual(tab["upgrade"]["pin"], TRIAL["TAB"]["metadata"]("inscriber")["base"])

    def test_next_stock_launcher_used_the_same_three_edition_indexes(self):
        result = GAME["launcher_recheck"]
        self.assertEqual(result["tag"], "launcher@0.2.156")
        self.assertEqual(result["ui_fresh_matches"], GAME["window"]["stock"])
        self.assertNotEqual(result["exe_sha256"], CLI["stock_sha256"])
        self.assertTrue(result["home_after_import"] and result["installed_list_populated"])
        self.assertTrue(result["selected_on_restart"])
        for label in ("cached", "mixed"):
            new, prior = result["cli"][label], CLI["fresh"][label]
            self.assertEqual(new["public_downloads"], prior["public_archives"])
            self.assertEqual((new["verified"], new["held"]), (prior["archives"], prior["native_held"]))
            self.assertEqual(new["public_signatures_verified"], prior["signature_verdicts"])
            self.assertEqual((new["enabled"], new["selection_checks"]), (86, 2))
        self.assertEqual(result["public_matches"], CLI["fresh"]["mixed"]["public_archives"])

    def test_reviewed_build_and_version_lock(self):
        meta = TRIAL["TAB"]["metadata"]("inscriber")
        pins = TRIAL["inscriber_pins"]()
        self.assertEqual((GAME["version"], GAME["pack_sha256"]), (meta["version"], meta["sha256"]))
        self.assertEqual(set(GAME["mods"]), {"ae2_horizon", "jei_hzn", "jade_horizon", "repurposed_structures"})
        for key, version in GAME["mods"].items():
            self.assertEqual(pins[key]["version"], version)
        build = GAME["build"]
        self.assertEqual(build["jei_source"], TRIAL["TAB"]["native_sources"]("inscriber")["jei_hzn"])
        self.assertEqual(build["jei_archive"], pins["jei_hzn"]["sha256"])
        self.assertEqual((build["verified"], build["enabled"]), (len(pins), 119))
        self.assertEqual((build["native_enabled"], build["compiled"], build["excluded"]), (33, 33, []))
        self.assertTrue(build["qa_only"])

    def test_fixed_outputs_and_crafting_control(self):
        kinds = ("logic_processor", "engineering_processor", "calculation_processor")
        expected = {f"ae2:{kind}" for kind in kinds}
        expected.update(f"ae2:printed_{kind}" for kind in (*kinds, "silicon"))
        expected.update(f"ae2:{kind}_press" for kind in (*kinds, "silicon"))
        expected.update(f"ae2:{kind}_dust" for kind in ("certus_quartz", "fluix", "ender", "sky"))
        self.assertCountEqual(GAME["reviewed_outputs"], expected)
        self.assertEqual(GAME["observed_layout"]["retained_press_text"], 8)
        self.assertEqual(GAME["observed_layout"]["transfer_controls_visible"], 0)
        craft = GAME["table_transfer"]
        iron, piston, copper = "minecraft:iron_ingot", "minecraft:piston", "minecraft:copper_ingot"
        self.assertEqual(craft["grid"], [iron, piston, iron, copper, None, iron, iron, piston, iron])
        self.assertEqual((craft["output"], craft["collected"]), ("ae2:inscriber", 1))

    def test_recipe_and_hud_checks_on_either_side_of_save(self):
        for mode, count in (("solo", 119), ("dedicated", 104)):
            for phase in ("first", "reload"):
                with self.subTest(mode=mode, phase=phase):
                    row = GAME[mode][phase]
                    self.assertTrue(row["source_unchanged"])
                    self.assertEqual((row["exit"], row["saved_versions"]), (0, count))
                    self.assertTrue(row["category"].endswith("type=ae2:inscriber recipes=15"))
                    self.assertEqual(row["lookups_preserved_slots"], [
                        "r ae2:logic_processor", "u ae2:printed_logic_processor", "r ae2:logic_processor",
                    ])
                    shown, restored = row["jade_vs_off"]
                    self.assertEqual(shown, restored)
                    self.assertGreater(min(shown), 0)
        self.assertEqual(GAME["solo"]["first"]["backup_members"], 34)
        self.assertEqual(GAME["solo"]["reload"]["backup_members"], 0)

    def test_one_output_survives_retry_and_reconnect(self):
        run = GAME["dedicated"]
        before = run["first"]["joined_processors"]
        ready = GAME["production"]
        self.assertEqual((ready["item"], ready["offered"]), ("ae2:logic_processor", 1))
        self.assertTrue(ready["inputs_cleared"])
        self.assertEqual(ready["after_retry"], before + 1)
        self.assertEqual(run["reload"]["joined_processors"], ready["after_retry"])
        for row in run.values():
            self.assertEqual((row["decode_errors"], row["server_exit"]), (0, 0))
            self.assertTrue(row["empty_machine"])
            self.assertEqual(row["saved_processors"], ready["after_retry"])
