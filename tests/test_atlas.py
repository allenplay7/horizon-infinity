import contextlib
import io
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import build_atlas
import build_atlas_game


class AtlasTests(unittest.TestCase):
    def test_treasure_milestones_at_the_saved_claim_boundaries(self):
        report = json.loads((ROOT / "tests/max-treasure-trail.json").read_bytes())
        lock = json.loads((ROOT / "registry/max-atlas-terminal-trial.json").read_bytes())
        self.assertEqual((report["sha256"], report["version"]), (lock["sha256"], lock["version"]))
        self.assertEqual(report["saved_mods"], 119)
        self.assertEqual(report["natural"]["table"], "minecraft:chests/village/village_plains_house")
        self.assertEqual(report["fixtures"], {"table": "minecraft:chests/simple_dungeon", "count": 99})
        nodes = [node for chapter in build_atlas.catalog() for node in chapter["nodes"] if "claims" in node]
        tiers = [node["claims"] for node in nodes]
        self.assertEqual(tiers, report["thresholds"])
        self.assertEqual([1, 10, 25, 50, 100], tiers)
        self.assertEqual(report["repeat_before_restart"], [1, 9, 24, 49, 99])
        self.assertEqual(report["repeat_after_restart"], sorted(tiers + [2, 9, 24, 49, 99]))
        rows = {label: (stat, earned) for label, stat, earned in report["checkpoints"]}
        self.assertEqual(rows["before"], (0, 0))
        self.assertEqual(rows["one"], rows["repeat-one"])
        self.assertEqual(rows["one"], (1, 1))
        for index, threshold in enumerate(tiers[1:], 1):
            for label in [f"total-{threshold-1}", f"repeat-{threshold-1}", f"prepared-{threshold}"]:
                self.assertEqual(rows[label], (threshold - 1, index))
            self.assertEqual(rows[f"total-{threshold}"], (threshold, index + 1))
        start, end = report["before"], report["after_restart"]
        self.assertEqual((start["claims"], end["claims"]), (0, 100))
        self.assertEqual(end["milestones"] - start["milestones"], len(nodes))
        self.assertEqual(end["milestone_xp"] - start["milestone_xp"], sum(n["xp"] for n in nodes))

    def test_two_player_handoff_and_personal_claims_survive_restart(self):
        report = json.loads((ROOT / "tests/max-shift-change.json").read_bytes())
        lock = json.loads((ROOT / "registry/max-atlas-terminal-trial.json").read_bytes())
        self.assertEqual((report["sha256"], report["version"]), (lock["sha256"], lock["version"]))
        self.assertEqual((report["client_mods"], report["saved_server_mods"]), (119, 104))
        self.assertEqual(report["stock_after_restart"], {
            "minecraft:diamond": 11, "minecraft:gold_ingot": 8, "minecraft:oak_planks": 56,
            "minecraft:crafting_table": 2,
        })
        for phase in ("shared", "reload"):
            rows = report["checks"][phase]
            self.assertEqual([row["step"] for row in rows], ["before", "withdrawn", "received", "returned"])
            self.assertEqual([row["me_terminal"] for row in rows], [11, 10, 10, 11])
            self.assertEqual([(row["first"], row["second"]) for row in rows], [(0, 0), (1, 0), (0, 1), (0, 0)])
            for row in rows:
                self.assertEqual(row["me_terminal"], row["crafting_terminal"])
                self.assertEqual(row["first"] + row["second"] + row["me_terminal"], 11)
        self.assertEqual(len(report["personal_loot"]), 2)
        for profile in report["personal_loot"]:
            self.assertTrue(profile["first_claim"])
            self.assertGreater(profile["withdrawn"]["count"], 0)
            self.assertEqual(profile["after_restart"], profile["stacks"] - 1)

    def test_terminal_recipe_transfers_spend_real_ingredients_only_when_crafting(self):
        report = json.loads((ROOT / "tests/max-terminal-transfer.json").read_bytes())
        lock = json.loads((ROOT / "registry/max-atlas-terminal-trial.json").read_bytes())
        self.assertEqual((report["sha256"], report["version"]), (lock["sha256"], lock["version"]))
        self.assertEqual(report["upgrade"]["changed_pins"], {"ae2_horizon": lock["ae2"]} | lock["consumers"])
        self.assertTrue(report["upgrade"]["defaults_match"])
        self.assertEqual(report["stock_cli"]["verified"], 119)
        self.assertEqual(report["stock_cli"]["native_held"], 33)
        self.assertEqual(report["before"], report["after"])
        self.assertEqual(report["after"]["saved_mods"], 119)
        self.assertEqual(report["patterns"], ["minecraft:oak_planks", "minecraft:crafting_table"])
        grid, stock = report["grid"], report["stock"]
        table = {i: ["minecraft:oak_planks", 1] for i in ("336", "337", "339", "340")}
        table["345"] = ["minecraft:crafting_table", 1]
        for name in ("ghost-filled", "table-filled", "repeat-transfer", "cold-reload"):
            self.assertEqual(grid[name], table)
        self.assertEqual(grid["pattern-complete"], table | {"348": ["ae2:crafting_pattern", 1]})
        self.assertEqual(grid["oak-jei"], {"336": ["minecraft:oak_log", 1], "345": ["minecraft:oak_planks", 4]})
        self.assertEqual(grid["storage-filled"], {"336": ["ae2:crafting_unit", 1],
                                                 "337": ["ae2:cell_component_1k", 1],
                                                 "345": ["ae2:1k_crafting_storage", 1]})
        self.assertEqual(report["final_counts"]["ae2:1k_crafting_storage"], 2)
        self.assertEqual(report["final_counts"]["minecraft:crafting_table"], 1)
        self.assertEqual(grid["no-log"], {})
        self.assertEqual(grid["returned"], {})
        for key, count in (("ghost-filled", 64), ("table-filled", 60), ("table-made", 56),
                           ("grid-cleared", 60), ("oak-done", 60), ("repeat-transfer", 52)):
            self.assertEqual(stock[key]["minecraft:oak_planks"], count)
        final = {"minecraft:crafting_table": 2, "minecraft:diamond": 11,
                 "minecraft:gold_ingot": 8, "minecraft:oak_planks": 56}
        for key in ("tables-done", "storage-made", "after-reload", "no-log", "returned"):
            self.assertEqual(stock[key], final)

    def test_digital_storage_crafting_routing_and_recovery(self):
        report = json.loads((ROOT / "tests/max-digital-storage.json").read_bytes())
        lock = json.loads((ROOT / "registry/max-atlas-storage-trial.json").read_bytes())
        self.assertEqual((report["sha256"], report["version"]), (lock["sha256"], lock["version"]))
        self.assertEqual(report["upgrade"]["changed_pin"], lock["world_registrations"])
        self.assertTrue(report["upgrade"]["defaults_match"])
        self.assertEqual(report["stock_cli"]["verified"], 119)
        self.assertEqual(report["stock_cli"]["native_held"], 33)
        start, network, end = (report[k] for k in ("engines", "network", "after_reload"))
        self.assertEqual([s["saved_mods"] for s in (start, network, end)], [119] * 3)
        self.assertEqual(end["registrations"], lock["world_registrations"]["version"])
        chapter = build_atlas.catalog()[3]["nodes"]
        awards = {g["advancement"]: g["xp"] for g in chapter if "advancement" in g}
        self.assertEqual(set(network["completed"]) - set(start["completed"]), set(awards))
        self.assertEqual(len(awards), 3)
        self.assertEqual(end["completed"], network["completed"])
        self.assertEqual(network["xp"], start["xp"] + sum(awards.values()))
        self.assertEqual(end["xp"], network["xp"])
        recipes = [recipe for node in chapter for recipe in node.get("recipes", [])
                   if recipe["result"].startswith("ae2:")]
        self.assertEqual([r["result"] for r in recipes], report["crafting"])
        self.assertEqual(len(recipes), 14)
        self.assertEqual({r["result"].split(":")[1] for r in recipes if r.get("shapeless")},
                         {"fluix_glass_cable", "terminal", "crafting_terminal", "pattern_encoding_terminal",
                          "1k_crafting_storage", "4k_crafting_storage"})
        stored = report["terminal"]
        self.assertEqual(stored["signal"], {"minecraft:diamond": 11})
        self.assertEqual(stored["routed"], stored["signal"] | {"minecraft:gold_ingot": 8})
        self.assertEqual(stored["stock"], stored["routed"] | {"minecraft:oak_log": 16})
        self.assertEqual(stored["crafted"], stored["routed"] | {"minecraft:oak_planks": 64})
        for step in ("stored", "redeposit", "persisted"):
            self.assertEqual(stored[step], stored["crafted"])
        self.assertEqual(stored["withdraw-one"], stored["stored"] | {"minecraft:diamond": 10})
        self.assertEqual(report["inventory_diamonds"], [11, 12, 11])
        self.assertEqual(len(set(report["drop_tables_checked_twice"])), 90)
        for item in ("ae2:me_chest", "ae2:pattern_encoding_terminal"):
            self.assertEqual(report["old_pickaxe_test"][item], {})
        for item in ("me_chest", "pattern_encoding_terminal", "drive", "red_glass_cable", "storage_bus"):
            self.assertEqual(report["new_pickaxe_test"]["ae2:" + item], {"ae2:" + item: 1})

    def test_engine_works_upgrade_power_line_and_infuser_recovery(self):
        report = json.loads((ROOT / "tests/max-engine-works.json").read_bytes())
        lock = json.loads((ROOT / "registry/max-atlas-drops-trial.json").read_bytes())
        self.assertEqual(report["sha256"], lock["sha256"])
        self.assertEqual(report["version"], lock["version"])
        self.assertEqual(report["upgrade"]["changed_pin"], lock["world_registrations"])
        self.assertTrue(report["upgrade"]["defaults_match"])
        self.assertEqual(report["stock_cli"]["verified"], 119)
        self.assertEqual(report["stock_cli"]["native_held"], 33)
        start, workshop, final = (report[k] for k in ("harvest", "workshop", "after_reload"))
        self.assertEqual([s["saved_mods"] for s in (start, workshop, final)], [119] * 3)
        self.assertEqual(final["registrations"], lock["world_registrations"]["version"])
        chapter = build_atlas.catalog()[2]["nodes"]
        awards = {g["advancement"]: g["xp"] for g in chapter if "advancement" in g}
        self.assertEqual(len(awards), 5)
        self.assertTrue(awards.keys() <= set(final["completed"]))
        self.assertEqual(set(final["completed"]) - set(workshop["completed"]),
                         {"infinity_expedition_mechanical:first_alloy"})
        for before, after in ((start, workshop), (workshop, final)):
            additions = set(after["completed"]) - set(before["completed"])
            self.assertTrue(set(before["completed"]) < set(after["completed"]))
            self.assertEqual(after["xp"] - before["xp"], sum(awards[k] for k in additions))
        recipes = {r["result"] for g in chapter for r in g.get("recipes", ())}
        self.assertTrue(set(report["crafting"]) <= recipes)
        self.assertEqual(len(set(report["crafting"])), 10)
        ore = report["processing"]
        self.assertGreater(ore["cube_sample_before_load"], 0)
        self.assertEqual(ore["raw_iron"], 3)
        for k in ("chamber_output", "smelter_input"):
            self.assertEqual((ore[k]["item"], ore[k]["count"]), ("mekanism:dust_iron", 4))
        self.assertEqual(ore["smelter_output"], dict(count=4, item="minecraft:iron_ingot", slot=301))
        self.assertEqual(report["steady_supply"]["output"], dict(count=64, item="minecraft:glass", slot=300))
        self.assertEqual(report["old_pickaxe_test"]["mekanism:metallurgic_infuser"], {})
        self.assertEqual(len(report["drop_tables_checked_twice"]), 12)
        for block in ("mekanism:metallurgic_infuser", "mekanism:basic_universal_cable",
                      "mekanismgenerators:heat_generator"):
            self.assertEqual(report["new_pickaxe_test"][block], {block: 1})
            self.assertIn(block.replace(":", ":blocks/"), report["drop_tables_checked_twice"])

    def test_route_coverage_and_rewards(self):
        chapters = build_atlas.catalog()
        self.assertEqual([len(chapter["nodes"]) for chapter in chapters], [6] * 8)
        nodes = [node for chapter in chapters for node in chapter["nodes"]]
        self.assertEqual(len({node["id"] for node in nodes}), 48)
        installed = build_atlas.read("atlas-advancements.json")
        actual = {node["advancement"]: node for node in nodes if "advancement" in node}
        roots = {"infinity_expedition:root", "infinity_expedition_harvest:quartermaster"}
        self.assertEqual(set(actual), set(installed) - roots)
        self.assertEqual(sum(node["xp"] for node in nodes), 439)
        for identifier, node in actual.items():
            self.assertEqual(node["xp"], installed[identifier]["xp"], identifier)
            self.assertEqual(node["items"], installed[identifier]["items"], identifier)
            self.assertEqual(node["counts"], installed[identifier]["item_counts"], identifier)
        manual = [node for node in nodes if "manual" in node]
        self.assertEqual(len(manual), 12)
        self.assertTrue(all(node["xp"] == 0 and not node["items"] for node in manual))
        self.assertEqual([node["id"] for node in manual if node.get("gate")], ["closed_fuel_cycle"])
        self.assertEqual(sorted(node["claims"] for node in nodes if "claims" in node), [1, 10, 25, 50, 100])
        self.assertEqual(sorted(node["legacy"] for node in nodes if "legacy" in node), list(range(7)))

    def test_duplicate_route_ids_are_rejected(self):
        read = build_atlas.read

        def with_duplicate(path):
            result = read(path)
            if path == "atlas-routes.json":
                result[0]["nodes"][1]["id"] = result[0]["nodes"][0]["id"]
            return result

        with patch.object(build_atlas, "read", side_effect=with_duplicate), self.assertRaisesRegex(
            ValueError, "Invalid route"
        ):
            build_atlas.catalog()

    def test_saved_game_receipt_matches_both_catalogs(self):
        receipt = json.loads((ROOT / "tests/max-quest-atlas.json").read_bytes())
        lock = json.loads((ROOT / "registry/max-quest-atlas-trial.json").read_bytes())
        self.assertEqual(receipt["sha256"], lock["sha256"])
        self.assertEqual(receipt["version"], lock["version"])
        quests = [node for chapter in build_atlas.catalog() for node in chapter["nodes"]]
        auto = {node["advancement"] for node in quests if "advancement" in node}
        guest = receipt["guest"]
        self.assertEqual(set(guest["completed"]), auto)
        import open_atlas
        self.assertEqual(set(open_atlas.ADVANCEMENTS), auto)
        self.assertEqual(guest["total_xp"], sum(node["xp"] for node in quests))
        self.assertEqual(guest["quest_cards_opened"], len(quests))
        self.assertEqual(guest["saved_lootr_goals"], sum("claims" in node for node in quests))

    def test_multiplayer_receipt_matches_catalog_and_scope(self):
        receipt = json.loads((ROOT / "tests/max-atlas-multiplayer.json").read_bytes())
        solo = json.loads((ROOT / "tests/max-quest-atlas.json").read_bytes())
        for field in ("version", "sha256", "engine", "game"):
            self.assertEqual(receipt[field], solo[field])
        cli = receipt["stock_cli"]
        server = receipt["dedicated"]
        self.assertEqual(cli["enabled"] + cli["native_held"], cli["verified"])
        self.assertEqual(cli["verified"], server["guest_mods"])
        self.assertEqual(cli["pin"], solo["stock_cli"]["instance_pin"])
        self.assertEqual(server["saved_server_mods"], 104)
        self.assertEqual(server["decode_errors"], 0)
        self.assertEqual(server["clean_exits"], (1 + len(server["guests"])) * server["sessions"])
        goals = {g["advancement"]: g for chapter in build_atlas.catalog()
                 for g in chapter["nodes"] if "advancement" in g}
        pairs = []
        for guest in server["guests"]:
            before, after = guest["before"], guest["after_reload"]
            earned = set(after["completed"]) - set(before["completed"])
            self.assertEqual(len(earned), 1)
            goal = goals[earned.pop()]
            self.assertIn(guest["repeated_item"], goal["items"])
            self.assertEqual(after["xp"] - before["xp"], goal["xp"])
            self.assertEqual(guest["repeated_xp_gain"], 0)
            self.assertEqual(after["claims"], before["claims"] + 1)
            chest = guest["personal_chest"]
            self.assertEqual(chest["stacks_after_reload"], chest["stacks_before"] - 1)
            self.assertTrue(set(before["completed"]) < set(after["completed"]) <= goals.keys())
            pairs.append(set(after["completed"]))
        a, b = pairs
        self.assertEqual(receipt["browser"]["earned_by_one"], len(a ^ b))
        self.assertEqual(receipt["browser"]["earned_by_both"], len(a & b))
        self.assertEqual(receipt["browser"]["earned_by_neither"], len(goals.keys() - (a | b)))

    def test_survival_route_matches_quest_ingredients_and_rewards(self):
        receipt = json.loads((ROOT / "tests/max-first-light.json").read_bytes())
        lock = json.loads((ROOT / "registry/max-quest-atlas-trial.json").read_bytes())
        self.assertEqual(receipt["version"], lock["version"])
        self.assertEqual(receipt["mode"], "survival")
        self.assertEqual(receipt["saved_mods"], 119)
        chapters = build_atlas.catalog()
        goals = {g["advancement"]: g for chapter in chapters for g in chapter["nodes"] if "advancement" in g}
        route = {g["advancement"] for g in chapters[0]["nodes"] if "advancement" in g}
        route.add("infinity_expedition_frontier:foundry_upgrade")
        self.assertEqual(route, {a["advancement"] for a in receipt["achievements"]})
        for record in receipt["achievements"]:
            goal = goals[record["advancement"]]
            self.assertEqual(record["xp"], goal["xp"])
            self.assertTrue(goal["extra"]["steps"])
            for item in goal["items"]:
                self.assertNotIn(item, receipt["supplies"])
                self.assertGreaterEqual(record["inventory"][item], goal["counts"][item]["min"])
        self.assertEqual(receipt["milestone_xp"], sum(goals[key]["xp"] for key in route))
        self.assertGreaterEqual(receipt["total_xp_after_restart"], receipt["milestone_xp"])
        self.assertEqual(receipt["inventory_after_restart"]["ironfurnaces:iron_furnace"], 1)

    def test_harvest_quest_route_reload_and_locked_trial(self):
        report = json.loads((ROOT / "tests/max-harvest.json").read_bytes())
        lock = json.loads((ROOT / "registry/max-drawer-trial.json").read_bytes())
        for key in lock:
            self.assertEqual(report[key], lock[key], key)
        cli = report["stock_cli"]
        self.assertEqual(cli["verified"], cli["enabled"] + cli["native_held"])
        self.assertEqual(cli["verified"], 119)
        goals = {g["advancement"]: g for g in build_atlas.catalog()[1]["nodes"] if "advancement" in g}
        start, saved = report["before"], report["after_reload"]
        self.assertEqual(start["saved_mods"], saved["saved_mods"])
        self.assertEqual(saved["saved_mods"], cli["verified"])
        self.assertEqual(set(start["completed"]) | goals.keys(), set(saved["completed"]))
        self.assertEqual(len(goals), len(report["achievements"]))
        self.assertEqual({step["advancement"] for step in report["achievements"]}, goals.keys())
        for step in report["achievements"]:
            goal = goals[step["advancement"]]
            self.assertEqual(step["xp"], goal["xp"])
            self.assertEqual(set(goal["items"]), step["inventory"].keys())
            for item in goal["items"]:
                self.assertGreaterEqual(step["inventory"][item], goal["counts"][item]["min"])
        self.assertEqual(saved["xp"] - start["xp"], sum(g["xp"] for g in goals.values()))
        drawer = report["compaction"]
        self.assertEqual(drawer["quartz_remaining"] + 4 * drawer["blocks_withdrawn"], drawer["quartz_deposited"])
        icons = report["models"]
        self.assertEqual(sum(icons["missing_before"]), 39)
        self.assertEqual(icons["unchanged_controls"] + 39, sum(icons["chest_sizes"]))
        self.assertEqual(sum(icons["missing_after"]), 0)

    def test_recipes_are_shared_and_drawer_variants_keep_separate_layouts(self):
        quests = {g["id"]: g for chapter in build_atlas.catalog() for g in chapter["nodes"]}
        recipes = {k: {c["result"]: c for c in q.get("recipes", [])} for k, q in quests.items()}
        self.assertEqual(recipes["workshop"]["minecraft:hopper"], recipes["compost_loop"]["minecraft:hopper"])
        kitchen = recipes["pack_the_bench"]["storagedelight:oak_drawer"]
        drawer = recipes["bulk_workshop"]["functionalstorage:oak_1"]
        self.assertEqual(kitchen["grid"].count("minecraft:oak_trapdoor"), 3)
        self.assertEqual(drawer["grid"][4], "minecraft:chest")
        pot = recipes["supper_station"]["farmersdelight:cooking_pot"]
        self.assertEqual(pot["grid"][4], "minecraft:water_bucket")
        self.assertEqual(pot["grid"].count("minecraft:iron_ingot"), 5)
        self.assertEqual(recipes["camp_kit"]["minecraft:torch"]["yield"], 4)
        self.assertEqual(len(set().union(*recipes.values())), 74)

    def test_endgame_cards_keep_the_pinned_max_crafting_slots(self):
        quests = {goal["id"]: goal for chapter in build_atlas.catalog() for goal in chapter["nodes"]}
        expected = {
            "resonance_relay": ("infinity_core:relay", [
                None, "minecraft:copper_ingot", None,
                "minecraft:redstone", "infinity_nexus_core:advanced_component", "minecraft:redstone",
                None, "minecraft:copper_ingot", None,
            ]),
            "beacon_core": ("infinity_workshop_capstone:frontier_beacon_core", [
                None, "computercraft:computer_advanced", None,
                "toms_storage:ts.crafting_terminal", "minecraft:netherite_ingot", "elevatorid:elevator_white",
                None, "mekanismtools:refined_glowstone_pickaxe", None,
            ]),
            "infinity_core": ("infinity_core:infinity_core", [
                "minecraft:echo_shard", "ae2:engineering_processor", "minecraft:echo_shard",
                "infinity_core:relay", "minecraft:nether_star", "infinity_core:relay",
                "minecraft:echo_shard", "ae2:engineering_processor", "minecraft:echo_shard",
            ]),
        }
        for quest, (result, grid) in expected.items():
            with self.subTest(quest=quest):
                recipe = quests[quest]["recipes"][0]
                self.assertEqual((recipe["result"], recipe["yield"], recipe["grid"]), (result, 1, grid))
                self.assertNotIn("shapeless", recipe)

    def test_item_routing_keeps_import_bus_and_exact_xnet_recipes(self):
        card = next(node for chapter in build_atlas.catalog() for node in chapter["nodes"]
                    if node["id"] == "routing_test")
        recipes = {recipe["result"]: recipe for recipe in card["recipes"]}
        self.assertEqual(list(recipes)[0], "ae2:import_bus")
        self.assertEqual(len(recipes), 5)
        iron, dye = "minecraft:iron_ingot", "minecraft:blue_dye"
        nugget, gold = "minecraft:gold_nugget", "minecraft:gold_ingot"
        redstone, string = "minecraft:redstone", "minecraft:string"
        repeater, comparator = "minecraft:repeater", "minecraft:comparator"
        frame = "rftoolsbase:machine_frame"
        expected = {
            frame: (1, [
                iron, dye, iron,
                nugget, None, nugget,
                iron, dye, iron,
            ]),
            "xnet:controller": (1, [
                repeater, comparator, repeater,
                redstone, frame, redstone,
                iron, gold, iron,
            ]),
            "xnet:connector_blue": (1, [
                dye, "minecraft:chest", dye,
                redstone, gold, redstone,
                dye, redstone, dye,
            ]),
            "xnet:netcable_blue": (16, [
                string, dye, string,
                redstone, nugget, redstone,
                string, redstone, string,
            ]),
        }
        for result, (count, grid) in expected.items():
            with self.subTest(result=result):
                self.assertEqual(recipes[result]["yield"], count)
                self.assertEqual(recipes[result]["grid"], grid)
                self.assertNotIn("shapeless", recipes[result])

    def test_power_recipes_keep_exact_results_yields_and_slots(self):
        iron = "minecraft:iron_ingot"
        copper = "minecraft:copper_ingot"
        furnace = "minecraft:furnace"
        redstone = "minecraft:redstone"
        glass = "minecraft:glass"
        planks = "minecraft:oak_planks"
        gold = "minecraft:gold_ingot"
        certus = "ae2:certus_quartz_crystal"
        fluix_dust = "ae2:fluix_dust"
        osmium = "mekanism:ingot_osmium"
        steel = "mekanism:ingot_steel"
        alloy = "mekanism:alloy_infused"
        tablet = "mekanism:energy_tablet"
        casing = "mekanism:steel_casing"
        circuit = "mekanism:basic_control_circuit"
        expected = {
            "local_power": {
                "ae2:vibration_chamber": (1, [
                    copper, "ae2:fluix_crystal", copper,
                    iron, furnace, iron,
                    iron, "ae2:energy_acceptor", iron,
                ]),
                "ae2:energy_cell": (1, [
                    certus, fluix_dust, certus,
                    fluix_dust, "ae2:quartz_glass", fluix_dust,
                    certus, fluix_dust, certus,
                ]),
            },
            "first_alloy": {
                "mekanism:metallurgic_infuser": (1, [
                    iron, furnace, iron,
                    redstone, osmium, redstone,
                    iron, furnace, iron,
                ]),
            },
            "heat_power": {
                "mekanismgenerators:heat_generator": (1, [
                    iron, iron, iron,
                    planks, osmium, planks,
                    copper, furnace, copper,
                ]),
                "mekanism:basic_universal_cable": (8, [
                    steel, redstone, steel,
                    None, None, None,
                    None, None, None,
                ]),
                casing: (1, [
                    steel, glass, steel,
                    glass, osmium, glass,
                    steel, glass, steel,
                ]),
                tablet: (1, [
                    redstone, gold, redstone,
                    alloy, gold, alloy,
                    redstone, gold, redstone,
                ]),
                "mekanism:basic_energy_cube": (1, [
                    redstone, tablet, redstone,
                    iron, casing, iron,
                    redstone, tablet, redstone,
                ]),
            },
            "enrich_and_smelter": {
                "mekanism:enrichment_chamber": (1, [
                    redstone, circuit, redstone,
                    iron, casing, iron,
                    redstone, circuit, redstone,
                ]),
                "mekanism:energized_smelter": (1, [
                    redstone, circuit, redstone,
                    glass, casing, glass,
                    redstone, circuit, redstone,
                ]),
            },
        }
        quests = {node["id"]: node for chapter in build_atlas.catalog() for node in chapter["nodes"]}
        for quest, recipes in expected.items():
            with self.subTest(quest=quest):
                actual = {r["result"]: (r["yield"], r["grid"]) for r in quests[quest]["recipes"]}
                self.assertEqual(actual, recipes)

    def test_power_storage_and_endgame_crafting_cards_have_atlas_icons(self):
        page = build_atlas.render().decode("utf-8")
        item_map = re.search(r"const items\s*=\s*\{(.*?)\n\}", page, re.DOTALL)[1]
        aliases = dict(re.findall(r"""['"]?([a-z0-9_.]+)['"]?\s*:\s*['"]([a-z0-9_.]+)['"]""", item_map))
        sprite_keys = set(re.findall(r"""^\s*['"]?([a-z0-9_.]+)['"]?\s*:\s*\[""", page, re.MULTILINE))
        quests = {node["id"]: node for chapter in build_atlas.catalog() for node in chapter["nodes"]}
        groups = ("local_power", "first_alloy", "heat_power", "enrich_and_smelter",
                  "storage_kit", "routing_test", "pattern_workshop", "bulk_grid",
                  "signal_cabinet", "deep_access", "engineering_stock", "beacon_core",
                  "resonance_relay", "infinity_core")
        results = set()
        for quest in groups:
            for recipe in quests[quest]["recipes"]:
                result = recipe["result"].split(":", 1)[1]
                results.add(aliases.get(result, result))
                for item in (recipe["result"], *filter(None, recipe["grid"])):
                    with self.subTest(recipe=recipe["result"], item=item):
                        name = item.split(":", 1)[1]
                        self.assertIn(aliases.get(name, name), sprite_keys)
        self.assertEqual(len(results), 46)
        self.assertFalse(results & {"bolt", "circuit", "fire", "furnace", "gear"})

    def test_bad_recipe_or_unreachable_group_is_rejected(self):
        recipe = build_atlas.read("atlas-recipes.json")["camp_kit"][0]
        bad = [dict(grid=[None] * 9), dict(grid=["a:b"]), dict(grid=["b"] * 9),
               dict(title=" "), dict(result="unqualified"), {"yield": True}, {"yield": 0},
               dict(provider=[]), dict(provider=""), dict(provider="bad name"), dict(provider="mod:path"),
               {"shapeless": False}, {"shapeless": 1}, {"shapeless": "yes"}, {"shaped": True}]
        groups = [{"camp_kit": [recipe | fields]} for fields in bad]
        groups += [{"camp_kit": [recipe, recipe]}, {"missing": [recipe]}, {"camp_kit": []}]
        for sample in groups:
            with self.subTest(sample=sample), patch.object(build_atlas, "read", return_value=sample):
                with self.assertRaises(ValueError):
                    build_atlas.recipes_for({"camp_kit"})

    def test_browser_output_matches_catalog(self):
        rendered = build_atlas.render()
        self.assertEqual(build_atlas.PAGE.read_bytes(), rendered)
        payloads = re.findall(
            r'<script\b[^>]*\btype=["\']application/json["\'][^>]*>(.*?)</script>',
            rendered.decode("utf-8"),
            re.DOTALL,
        )
        self.assertIn(build_atlas.catalog(), [json.loads(payload) for payload in payloads])
        for marker in ("DATA", "atlas.css", "atlas-icons.js", "atlas-machines.js", "atlas-farm-icons.js",
                       "atlas-arcane-icons.js", "atlas-xnet.js", "atlas-foliot.js", "atlas.js"):
            self.assertNotIn(f"<!-- {marker} -->".encode(), rendered)

    def test_rust_table_uses_same_catalog_and_links(self):
        source = build_atlas_game.render().decode("utf-8")
        blocks = source.split("            Quest {\n")[1:]
        chapters = build_atlas.catalog()
        routes = [(node, chapter["nodes"]) for chapter in chapters for node in chapter["nodes"]]
        self.assertEqual(source.count("    Chapter {\n"), 8)
        self.assertEqual(len(blocks), len(routes))
        identifiers = re.findall(r'^\s+id: "([^"]+)",$', source, re.MULTILINE)
        self.assertEqual(len(set(identifiers)), len(routes))
        field_icons = []
        for block, (node, chapter_nodes) in zip(blocks, routes, strict=True):
            self.assertIn(f"reward_xp: {node['xp']},", block)
            if "advancement" in node:
                self.assertIn(f'id: "{node["advancement"]}",', block)
            else:
                icon = re.search(r'^\s+icon: "([^"]+)",$', block, re.MULTILINE).group(1)
                self.assertTrue(icon.startswith("minecraft:"), node["id"])
                self.assertNotEqual(icon, "minecraft:book")
                field_icons.append(icon)
            if node["from"]:
                parent = chapter_nodes[node["from"][0]]
                self.assertIn(f'previous: Some("{build_atlas_game.quest_id(parent)}")', block)
            else:
                self.assertIn("previous: None", block)
            for item in node["items"]:
                self.assertIn(build_atlas_game.item_requirement(item, node["counts"][item]), block)
        self.assertEqual(len(set(field_icons)), 12)
        self.assertIn('id: "manual:shelter"', source)
        self.assertIn('id: "planned:closed_fuel_cycle"', source)
        self.assertIn('previous: Some("infinity_workshop_capstone:deep_access")', source)
        self.assertEqual(source.count("previous: None"), 8)

    def test_rust_generator_writes_and_detects_stale_table(self):
        with TemporaryDirectory() as directory:
            output = Path(directory) / "quests.rs"
            argv = ["build_atlas_game.py", str(output)]
            with patch.object(sys, "argv", argv):
                build_atlas_game.main()
            self.assertEqual(output.read_bytes(), build_atlas_game.render())
            with patch.object(sys, "argv", [*argv, "--check"]):
                build_atlas_game.main()
                output.write_text("stale", encoding="utf-8")
                with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as failure:
                    build_atlas_game.main()
            self.assertEqual(failure.exception.code, 1)


if __name__ == "__main__":
    unittest.main()
