"""Evidence for stock imports and the paired world-generation control, Max 119.8.13."""
import json
from pathlib import Path
import runpy
import unittest

ROOT = Path(__file__).resolve().parents[1]
TAB = runpy.run_path(str(ROOT / "tools/max_tab.py"))
REFS = runpy.run_path(str(ROOT / "tools/max_references.py"))
RESULT = json.loads(Path(__file__).with_name("max-kitchen.json").read_bytes())
TARGET = "kitchen"


class Kitchen(unittest.TestCase):
    def test_preserved_project_ids_and_replacement_scope(self):
        current = TAB["pins"](TARGET)
        old = TAB["pins"]("world-gems")
        self.assertEqual(current.keys(), old.keys())
        self.assertEqual({k for k in current if current[k] != old[k]}, {
            "jei_hzn", REFS["STRUCTURES"], REFS["PROVIDER"]})
        self.assertEqual(current[REFS["STRUCTURES"]]["sha256"], REFS["SIGNED_STRUCTURES"])
        self.assertEqual(current[REFS["PROVIDER"]]["sha256"], REFS["STRUCTURE_PROVIDER"])
        self.assertEqual(current["jei_hzn"]["version"], "0.10.15")
        self.assertEqual(RESULT["jei"]["archive"], current["jei_hzn"]["sha256"])
        previous = TAB["native_sources"]("world-gems")
        self.assertNotEqual(previous["jei_hzn"], RESULT["jei"]["source"])
        self.assertEqual(TAB["native_sources"](TARGET), previous | {"jei_hzn": RESULT["jei"]["source"]})

    def test_import_from_three_edition_catalog(self):
        verified = RESULT["install"]
        meta = TAB["metadata"](TARGET)
        self.assertTrue(verified["ok"])
        self.assertEqual(verified["target"], TARGET)
        self.assertEqual((verified["version"], verified["sha256"]), (meta["version"], meta["sha256"]))
        self.assertEqual(verified["selected_version"], meta["base"])
        self.assertEqual(set(verified["discovered_editions"]),
                         {"horizon_infinity", "horizon_infinity_plus", "horizon_infinity_max"})
        self.assertEqual((verified["selection_checks"], verified["verified"], verified["enabled"]), (2, 119, 86))
        self.assertEqual(set(verified["held_native"]), TAB["native_sources"](TARGET).keys())
        self.assertEqual((verified["public_downloads"], verified["public_signatures_verified"]), (91, 11))
        self.assertEqual(verified["registrations"], dict(originals=4, definitions=98, sha256=REFS["DEFINITIONS"]))

    def test_both_modpacks_themes_and_a_separate_launcher(self):
        ui = RESULT["ui"]
        self.assertEqual(ui["target"], RESULT["install"]["version"])
        self.assertEqual(ui["sha256"], RESULT["install"]["sha256"])
        self.assertEqual(set(ui["theme_flags"]), {"glass", "blocky"})
        for name, flow in ui["theme_flags"].items():
            with self.subTest(theme=name):
                self.assertEqual((flow["public_downloads"], flow["signed_files"]), (91, 11))
                self.assertEqual((flow["verified"], flow["enabled"], flow["held_native"]), (119, 86, 33))
                for key in ("single_installable_result", "record_at_100", "home_selected",
                            "sidebar_handler", "selected_in_stock_cli"):
                    self.assertTrue(flow[key], key)

    def test_upgrade_preserves_opt_outs_and_player_files(self):
        upgrade = RESULT["upgrade"]
        for phase, target in (("before", "world-gems"), ("after", TARGET)):
            self.assertEqual(upgrade[phase]["version"], TAB["metadata"](target)["version"])
            self.assertEqual(upgrade[phase]["verified"], 119)
            self.assertEqual(upgrade[phase]["jei_sha256"], TAB["pins"](target)["jei_hzn"]["sha256"])
        self.assertEqual(upgrade["preserved"], {name: True for name in (
            "marker.txt", "player-test.txt", "options.txt", "horizon-mods.txt")})
        self.assertTrue(upgrade["jade_disabled"] and upgrade["selected"])
        self.assertEqual(upgrade["native_enabled"], 0)

    def test_structure_control_and_saved_samples(self):
        control = RESULT["structures_control"]
        self.assertEqual(control["different_project"], "jei_hzn")
        self.assertEqual(control["signed_release"], REFS["SIGNED_STRUCTURES"])
        self.assertEqual(control["provider"], REFS["STRUCTURE_PROVIDER"])
        self.assertEqual((control["registered"], control["wasm"]), (104, 16))
        comparison = control["comparison"]
        self.assertTrue(comparison["same_natural_locate_results"] and comparison["equal_structure_markers"])
        self.assertTrue(comparison["same_gem_families"])
        self.assertEqual(comparison["gem_families"], 28)
        for name, observations in (("placements", 2), ("substrate", 4)):
            rows = list(comparison[name].values())
            self.assertEqual(rows, [[True, True]] * observations)
        # The two generated worlds differed in some Nether chunks. Separate
        # that observation from persistence of the exact same world on reboot.
        self.assertFalse(comparison["exact_gem_counts"])
        chunks = control["ore_chunks"]
        for key, common, equal in (("overworld", 196, 196), ("the_nether", 224, 182), ("the_end", 81, 81)):
            self.assertEqual((chunks[key]["common"], chunks[key]["identical_common"]), (common, equal))
        reopen = control["reopen"]
        for key in ("clean_exit", "exact_pack_list", "exact_registrations", "pack_visible_in_console",
                    "ore_counts_unchanged", "fungus_counts_unchanged", "structure_markers_unchanged"):
            self.assertTrue(reopen[key], key)
        for group, count in (("ore", 35), ("structure", 5), ("fungus", 4)):
            rows = reopen["coordinates"][group]
            self.assertEqual(len(rows), count)
            self.assertTrue(all(x["actual"] == x["expected"] and len(x["xyz"]) == 3 for x in rows))

    def test_live_build_and_saved_mod_versions(self):
        build, game = RESULT["build"], RESULT["solo"]
        self.assertEqual(build["version"], RESULT["install"]["version"])
        self.assertEqual(build["base"], TAB["metadata"](TARGET)["base"])
        self.assertEqual((build["enabled"], build["compiled"], build["excluded"]), (119, 33, []))
        self.assertEqual(build["libraries"], 35)
        self.assertTrue(build["defaults"]["resource_packs_match"])
        runtime = build["runtime"]
        self.assertEqual(runtime["enabled_mods"], game["exact_saved_versions"])
        self.assertEqual((game["exact_saved_versions"], game["wasm"]), (119, 31))
        self.assertTrue(game["same_ore_counts_on_reopen"])
        self.assertGreater(game["ore"], 0)
        self.assertEqual(game["ore_types"], 18)
        self.assertEqual(runtime["recipe_viewer"], "jei_hzn")
        self.assertEqual(runtime["tooltip"], "jade_horizon")
        self.assertEqual(runtime["toggle"], "key.keyboard.keypad.0")
        self.assertEqual(runtime["verified_wasm_archives"]["jade_horizon"], "0.1.4")
        self.assertEqual(game["jade"]["farmersdelight:cooking_pot"]["pos"], [162, 110, 160])
        self.assertEqual(game["jade"]["ironfurnaces:iron_furnace"]["pos"], [160, 110, 162])
        self.assertEqual(game["viewer"]["food_types"], RESULT["jei"]["food_types"])
        self.assertEqual(game["viewer"]["food_types"], {
            "farmersdelight:cooking": 59, "expandeddelight:juicing": 4})

    def test_both_survival_grids_and_crafted_inventory_after_reload(self):
        game = RESULT["solo"]
        self.assertTrue(game["lookups_preserved_inventory"])
        self.assertTrue(game["crafts_persisted"])
        for n, source, result in ((2, "oak_planks", "crafting_table"), (3, "iron_ingot", "iron_block")):
            with self.subTest(grid=n):
                row = game["crafts"]["minecraft:" + result]
                self.assertEqual((row["grid"], row["input"]), (n, "minecraft:" + source))
                self.assertEqual(row["filled"], list(range(100, 100 + n * n)))
                self.assertEqual(row["result_slot"], 200)
                self.assertEqual(row["after"] - row["before"], 1)

    def test_kitchen_server_matches_structures_control(self):
        server, report = RESULT["dedicated"], RESULT["build"]["dedicated"]
        self.assertTrue(server["clean_stop"] and report["saved"])
        self.assertEqual(server["jei"], RESULT["jei"]["version"])
        self.assertEqual((server["mods"], server["wasm"], server["ore_families"]), (104, 16, 28))
        self.assertEqual(report["mods"], server["mods"])
        self.assertEqual(report["registrations"]["bound"], 98)
        self.assertTrue(server["blocks"]["structure_markers_match"])
        self.assertTrue(server["blocks"]["wrong_substrate_clean"])
        self.assertEqual(server["blocks"]["unresolved_gems"], [])
        for dim, count, ores in (("overworld", 196, 11494), ("the_nether", 224, 7720), ("the_end", 81, 3715)):
            sample = server["ore_parity"][dim]
            self.assertEqual((sample["common"], sample["identical_common"]), (count, count))
            self.assertEqual(sample["ore_counts"], [ores, ores])

    def test_station_outputs_reached_the_saved_survival_inventory(self):
        stations = RESULT["solo"]["stations"]
        for block, output, slot, vessel, container in (
                ("farmersdelight:cooking_pot", "cinnamon_apples", 308, "307", "bowl"),
                ("expandeddelight:juicer", "apple_juice", 304, "302", "glass_bottle")):
            row = stations[block]
            self.assertEqual(row["input_slots"][vessel], "minecraft:" + container)
            self.assertEqual(row["result_slot"], slot)
            self.assertEqual(row["output"], "expandeddelight:" + output)
            self.assertEqual(row["collected"], row["initial"] + 1)
            self.assertEqual(row["saved"], row["collected"])
        self.assertTrue(stations["farmersdelight:cooking_pot"]["background_visible"])
        self.assertFalse(stations["expandeddelight:juicer"]["background_visible"])


if __name__ == "__main__":
    unittest.main()
