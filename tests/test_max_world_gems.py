"""Regression evidence for the World Registrations pack finder on a397cae."""
import json
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[1]
TAB = runpy.run_path(str(ROOT / "tools/max_tab.py"))
REFS = runpy.run_path(str(ROOT / "tools/max_references.py"))
RESULT = json.loads(Path(__file__).with_name("max-world-gems.json").read_bytes())
TARGET = "world-gems"


class WorldGems(unittest.TestCase):
    def test_only_the_two_reviewed_content_pins_changed(self):
        old = TAB["pins"]("official-five")
        new = TAB["pins"](TARGET)
        self.assertEqual(new.keys(), old.keys())
        self.assertEqual({k for k in old if old[k] != new[k]}, {"silentgems", REFS["PROVIDER"]})
        self.assertEqual(new[REFS["PROVIDER"]]["sha256"], REFS["GEM_PROVIDER"])
        self.assertEqual(TAB["native_sources"](TARGET), TAB["native_sources"]("official-five"))
        self.assertEqual(new["silentgems"]["sha256"], json.loads(
            Path(__file__).with_name("max-loader-control.json").read_bytes()
        )["trial"]["replacements"]["silentgems"]["sha256"])

    def test_stock_import_keeps_native_consent_separate(self):
        observed = RESULT["install"]
        meta = TAB["metadata"](TARGET)
        self.assertEqual((observed["version"], observed["pack_sha256"]), (meta["version"], meta["sha256"]))
        self.assertEqual((observed["verified"], observed["enabled"], len(observed["held_native"])), (119, 86, 33))
        self.assertEqual((observed["official_files"], observed["publisher_signatures"]), (90, 11))
        self.assertTrue(observed["selected"])
        self.assertEqual(observed["embedded_assets_verified"], 15)
        self.assertEqual(observed["registrations"], dict(originals=4, definitions=98, sha256=REFS["DEFINITIONS"]))

    def test_old_manifest_only_provider_is_insufficient(self):
        tool = runpy.run_path(str(ROOT / "tools/max_modules.py"))
        with self.assertRaisesRegex(ValueError, "world-module"):
            tool["verify"](target=TARGET)
        with TemporaryDirectory() as tmp:
            wrong = Path(tmp) / "previous.hmod"
            wrong.write_bytes(b"unreviewed")
            with self.assertRaisesRegex(ValueError, "Unreviewed"):
                tool["verify"](target=TARGET, world_module=wrong)

    def test_missing_signed_release_still_blocks_modpacks(self):
        searches = RESULT["stock_search"]
        for label, row in searches.items():
            with self.subTest(label=label):
                self.assertEqual(row["status"], 0)
                self.assertEqual(set(row["other_editions"]), {"horizon_infinity", "horizon_infinity_plus"})
                visible = row["rc1"] or label == "private-control"
                self.assertEqual(row["max"], [["Works", None]] if visible else [])
        self.assertEqual(searches["except-signed"]["mod_files_added"], 28)
        self.assertEqual(searches["private-control"]["mod_files_added"], 29)

    def test_modpacks_install_and_sidebar_persist_in_both_themes(self):
        ui = RESULT["ui"]
        meta = TAB["metadata"](TARGET)
        self.assertEqual((ui["target"], ui["sha256"]), (meta["version"], meta["sha256"]))
        self.assertEqual(ui["theme_flags"].keys(), {"glass", "blocky"})
        for theme, flags in ui["theme_flags"].items():
            with self.subTest(theme=theme):
                for key in ("single_installable_result", "record_at_100", "home_selected",
                            "sidebar_handler", "selected_in_stock_cli"):
                    self.assertTrue(flags[key], key)
                self.assertEqual((flags["public_downloads"], flags["signed_files"]), (90, 11))
                self.assertEqual((flags["verified"], flags["enabled"], flags["held_native"]), (119, 86, 33))

    def test_saved_solo_terrain_and_viewers(self):
        solo = RESULT["solo"]
        level = solo["inspection"]
        self.assertTrue(solo["identical_after_reopen"] and solo["versions_match"])
        self.assertEqual([s["exit"] for s in solo["sessions"].values()], [0, 0])
        self.assertEqual((level["exact_runtime_ids"], solo["enabled_mods"], solo["wasm"]), (119, 119, 31))
        self.assertEqual(solo["registrations"]["bound"], 98)
        self.assertEqual(set(level["packs"]), set(RESULT["world"]["packs"]))
        for key in ("missing_from_save", "extra", "wasm_failure_diagnostics"):
            self.assertEqual(level[key], [])
        terrain = level["natural_overworld"]
        self.assertEqual(terrain["full_chunks"], 196)
        self.assertEqual(terrain["ore_count"].keys(), terrain["examples"].keys())
        self.assertEqual((len(terrain["ore_count"]), sum(terrain["ore_count"].values())), (18, 11821))
        self.assertEqual((solo["recipe_viewer"], solo["tooltip"]), ("jei_hzn", "jade_horizon"))
        self.assertEqual(solo["jade"]["block"], "ironfurnaces:iron_furnace")
        self.assertEqual(solo["jade"]["toggle_observed_in"], "probe")
        self.assertEqual(solo["jei"]["grid"], 2)
        self.assertEqual(solo["jei"]["slots"], [
            *[dict(slot=i, item="minecraft:oak_planks", count=1) for i in range(100, 104)],
            dict(slot=200, item="minecraft:crafting_table", count=1),
        ])

    def test_server_requires_an_enabled_pack_not_just_the_archive(self):
        pack = "mod/" + REFS["PROVIDER"] + ":" + REFS["GEM_ROOT"].rstrip("/")
        check = runpy.run_path(str(ROOT / "tools/max_registered.py"))["enabled_gem_pack"]
        start = "[Server thread/INFO]: Done (95.899s)!\n"
        end = "[Server thread/INFO]: Saving worlds\n"
        prefix = "[13:28:16] [Server thread/INFO]: System chat: "
        yes = prefix + f"There are 2 data pack(s) enabled: [{pack} (built-in)], [vanilla (built-in)]\n"
        no = prefix + "There is 1 data pack(s) enabled: [vanilla (built-in)]\n"
        self.assertEqual(check(start + yes + end), pack)
        for log in (start + end, yes + start + end, start + end + yes, start + yes + no + end,
                    start + yes.replace("System chat", "<guest> System chat") + end,
                    start + yes.replace(" (built-in)", " (external)") + end):
            with self.assertRaisesRegex(ValueError, "datapack list enabled"):
                check(log)

    def test_world_generation_and_reopen(self):
        server = RESULT["registered"]
        self.assertEqual((server["mods"], server["wasm"], server["registrations"]["bound"]), (104, 16, 98))
        level = RESULT["world"]
        self.assertEqual(level["registered_mod_count"], 104)
        self.assertEqual(set(level["packs"]), {"vanilla", "mod/" + REFS["PROVIDER"] + ":" + REFS["GEM_ROOT"].rstrip("/")})
        self.assertEqual(level["supplied_ore"], 0)
        self.assertFalse(level["added_world_data_packs"])
        dimensions = level["dimension_ore"]
        expected = {"overworld": (81, 4875, 18), "the_nether": (64, 2180, 8), "the_end": (81, 3715, 9)}
        self.assertEqual(dimensions.keys(), expected.keys())
        for key, data in dimensions.items():
            counts = data["ore_counts"]
            self.assertEqual((data["full_chunks"], sum(counts.values()), len(counts)), expected[key])
            self.assertEqual(data["first_coordinate"].keys(), counts.keys())
            self.assertTrue(all(len(xyz) == 3 for xyz in data["first_coordinate"].values()))
        resume = RESULT["resume"]
        self.assertTrue(resume["same_registered_mod_lists"] and resume["embedded_pack_persisted"])
        self.assertTrue(resume["ore_counts_unchanged"])
        self.assertEqual((resume["coordinates_checked"], resume["observed_families"]), (35, 28))
        self.assertEqual(resume["missing_families"], [])
        for phase in ("start", "reopen"):
            self.assertEqual(resume["checks"][phase], dict(clean_exit=True, pack_console=True, unresolved_silent_gems=[]))


if __name__ == "__main__":
    unittest.main()
