"""Modpacks registration, native builds and public registry drift are separate gates."""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
from unittest.mock import patch
import unittest
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
CHECK = runpy.run_path(str(ROOT / "tools/max_registered.py"))
WATCH = runpy.run_path(str(ROOT / "tools/watch-max.py"))
TAB = CHECK["TAB"]
ROW = CHECK["LOCK"]["registered"]
PINS = TAB["pins"]("registered")
SOURCES = TAB["native_sources"]("registered")
NATIVE = {k: (PINS[k]["version"], digest) for k, digest in SOURCES.items()}


class RegisteredTests(unittest.TestCase):
    def test_things_layer_moves_to_the_mod_and_both_models_survive(self):
        layers = CHECK["check_layer_sources"]
        with TemporaryDirectory() as scratch:
            home = Path(scratch)
            native = home / "horizon-native-mods"
            native.mkdir()
            overlay = home / "resourcepacks/infinity-layers.zip"
            overlay.parent.mkdir()
            prefix = "assets/minecraft/atlases/"

            def declaration(name):
                return json.dumps({"sources": [{"type": name + ":layers"}]})

            for name in ("things", "farmersdelight", "expandeddelight", "toms_storage"):
                with ZipFile(native / (name + ".hmod"), "w") as z:
                    z.writestr(prefix + "blocks.json", declaration(name))
                    if name in ("farmersdelight", "expandeddelight"):
                        z.writestr(prefix + "items.json", declaration(name))
            with ZipFile(overlay, "w") as z:
                z.writestr("assets/regions_unexplored/models/block/blue_crystalite.json", "{}")
            with self.assertRaisesRegex(ValueError, "cinnamon_sapling"):
                layers(home, "", "nightly")
            with ZipFile(overlay, "a") as z:
                z.writestr("assets/expandeddelight/models/block/cinnamon_sapling.json", "{}")
            result = layers(home, "", "nightly")
            self.assertFalse(result["fallback"])
            self.assertEqual(result["declarations"], 6)
            with self.assertRaisesRegex(ValueError, "Missing the fallback"):
                layers(home, "", "unified")
            with self.assertRaisesRegex(ValueError, "skipped"):
                layers(home, "unknown sprite source type things:layers", "nightly")
            with ZipFile(overlay, "a") as z:
                z.writestr(prefix + "blocks.json", declaration("things"))
            self.assertTrue(layers(home, "", "unified")["fallback"])
            with self.assertRaisesRegex(ValueError, "Duplicate atlas"):
                layers(home, "", "nightly")

    def test_hyacinth_and_references_retain_the_viewers_and_native_build(self):
        sources = TAB["native_sources"]("art")
        previous = TAB["pins"]("art")
        for target, changed in (("hyacinth", "regions_unexplored"),
                                ("references", "infinity_local_world_registrations")):
            pins = TAB["pins"](target)
            self.assertEqual(len(pins), 119)
            self.assertEqual(pins.keys(), previous.keys())
            self.assertEqual({k for k in pins if pins[k] != previous[k]}, {changed})
            self.assertEqual(TAB["native_sources"](target), sources)
            self.assertEqual(TAB["metadata"](target)["sdk"], ROW["sdk"])
            self.assertEqual(TAB["metadata"](target)["sha256"], CHECK["LOCK"][target]["sha256"])
            previous = pins
        tool = runpy.run_path(str(ROOT / "tools/max_hyacinth.py"))
        self.assertEqual(CHECK["LOCK"]["hyacinth"]["sha256"], tool["NEW_PACK_SHA"])
        self.assertEqual(previous["regions_unexplored"]["sha256"], tool["NEW_PROVIDER_SHA"])

    def test_hyacinth_requires_the_live_config_placement_and_clean_log(self):
        trial = runpy.run_path(str(ROOT / "tools/max_hyacinth.py"))
        key = trial["KEY"]
        configured = {"type": "minecraft:multiface_growth", **trial["SETTINGS"]}
        placed = {"feature": key, "placement": []}
        with TemporaryDirectory() as scratch:
            home = Path(scratch)
            (home / "horizon-mods").mkdir()
            with ZipFile(home / "horizon-mods/regions_unexplored.hmod", "w") as archive:
                archive.writestr(trial["FEATURE"], json.dumps(configured))
                archive.writestr(trial["PLACED"], json.dumps(placed))
            cache = home / "cache"
            world = cache / "worldgen"
            world.mkdir(parents=True)
            (world / "features.json").write_text(json.dumps({key: json.dumps(configured)}))
            (world / "placed_features.json").write_text(json.dumps({key: placed}))
            check = CHECK["check_hyacinth"]
            self.assertTrue(check(home, cache, ""))
            for prefix in ("feature", "placed feature"):
                with self.assertRaisesRegex(ValueError, "missing or rejected"):
                    check(home, cache, f"{prefix} {key} cannot be placed: broken")
            (world / "placed_features.json").write_text("{}")
            with self.assertRaisesRegex(ValueError, "missing or rejected"):
                check(home, cache, "")

    def test_registered_keeps_all_ids_and_only_nine_hook_ports_change(self):
        previous = TAB["pins"]("cold")
        self.assertEqual(previous.keys(), PINS.keys())
        self.assertEqual(len(PINS), 119)
        self.assertEqual({k for k, v in PINS.items() if v != previous[k]}, ROW["ports"].keys())
        self.assertEqual({k for k, v in SOURCES.items() if v != CHECK["LOCK"]["native_sources"][k]},
                         ROW["ports"].keys())
        self.assertEqual(len(NATIVE), 33)
        self.assertTrue(all(PINS[k]["kind"] == "native-mod" for k in ROW["ports"]))
        self.assertEqual(PINS["jei_hzn"], previous["jei_hzn"])
        self.assertEqual(PINS["jade_horizon"], previous["jade_horizon"])

    def test_repaired_profile_keeps_119_and_rebuilds_only_powah_native(self):
        updated = TAB["pins"]("repaired")
        self.assertEqual(updated.keys(), PINS.keys())
        self.assertEqual({k for k in PINS if PINS[k] != updated[k]},
                         {"chunkmap", "repurposed_structures", "powah"})
        sources = TAB["native_sources"]("repaired")
        self.assertEqual({k for k in SOURCES if SOURCES[k] != sources[k]}, {"powah"})
        self.assertEqual(TAB["metadata"]("repaired")["base"], ROW["base"])
        self.assertEqual(TAB["pins"]("registered"), PINS)
        self.assertEqual(TAB["native_sources"]("registered"), SOURCES)
        record = json.loads((ROOT / "tests/max-repaired.json").read_bytes())
        self.assertEqual(record["sha256"], TAB["metadata"]("repaired")["sha256"])
        self.assertEqual(record["changes"], CHECK["LOCK"]["repaired"]["replace"])
        self.assertEqual(record["build"]["enabled"], len(updated))
        self.assertEqual(record["build"]["compiled"], len(sources))
        self.assertEqual(record["build"]["excluded"], [])

    def test_upgraded_defaults_do_not_conflate_player_options_and_resource_zips(self):
        with TemporaryDirectory() as scratch:
            home = Path(scratch) / "home"
            resources = home / "resourcepacks"
            resources.mkdir(parents=True)
            archive = home.parent / "horizon_infinity_max-fixture.hpack"
            with ZipFile(archive, "w") as z:
                z.writestr("overrides/resourcepacks/test.zip", b"pinned resources")
                z.writestr("overrides/options.txt", b"defaults")
            row = dict(version="fixture", sha256=sha256(archive.read_bytes()).hexdigest())
            settings = home / "options.txt"
            settings.write_bytes(b"custom settings")
            check = CHECK["check_overrides"]
            self.assertEqual(check(home, row), dict(missing=["resourcepacks/test.zip"],
                                                    changed=["options.txt"], resource_packs_match=False))
            with self.assertRaisesRegex(ValueError, "test.zip"):
                check(home, row, require_resources=True)
            self.assertFalse((resources / "test.zip").exists())
            (resources / "test.zip").write_bytes(b"player's version")
            with self.assertRaisesRegex(ValueError, "test.zip"):
                check(home, row, require_resources=True)
            (resources / "test.zip").write_bytes(b"pinned resources")
            self.assertTrue(check(home, row, require_resources=True)["resource_packs_match"])
            self.assertEqual(settings.read_bytes(), b"custom settings")
            archive.write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "reviewed Max version"):
                check(home, row)

    def test_upgrade_detects_inactive_resource_packs_without_changing_options(self):
        with TemporaryDirectory() as scratch:
            home = Path(scratch) / "home"
            resources = home / "resourcepacks"
            resources.mkdir(parents=True)
            archive = home.parent / "horizon_infinity_max-fixture.hpack"
            with ZipFile(archive, "w") as z:
                for name in ("first.zip", "second.zip"):
                    z.writestr("overrides/resourcepacks/" + name, b"pinned")
                    (resources / name).write_bytes(b"pinned")
                z.writestr("overrides/options.txt", b'resourcePacks:["file/first.zip","file/second.zip"]\n')
            row = dict(version="fixture", sha256=sha256(archive.read_bytes()).hexdigest())
            settings = home / "options.txt"
            check = CHECK["check_overrides"]
            report = check(home, row)
            self.assertTrue(report["resource_packs_match"])
            self.assertEqual(report["resource_selection"]["inactive"], ["file/first.zip", "file/second.zip"])
            self.assertFalse(settings.exists())
            for raw in (b"resourcePacks:[]", b"resourcePacks:null", b"resourcePacks:bad",
                        b"resourcePacks:[]\nresourcePacks:[]", b"resourcePacks:[1]", b"sound:0.5",
                        b'resourcePacks:["file/first.zip","file/first.zip","file/second.zip"]',
                        b'resourcePacks:["file/second.zip","file/first.zip"]'):
                with self.subTest(raw=raw):
                    settings.write_bytes(raw)
                    self.assertFalse(check(home, row)["resource_selection"]["matches"])
                    with self.assertRaisesRegex(ValueError, "resource pack selection"):
                        check(home, row, require_resources=True)
                    self.assertEqual(settings.read_bytes(), raw)
            custom = (b'sound:0.6\r\nresourcePacks:["vanilla","file/first.zip","file/mine.zip",'
                      b'"file/second.zip"]\r\nincompatibleResourcePacks:[]\r\n')
            settings.write_bytes(custom)
            result = check(home, row, require_resources=True)
            self.assertTrue(result["resource_selection"]["matches"])
            self.assertEqual(result["changed"], ["options.txt"])
            self.assertEqual(settings.read_bytes(), custom)

    def test_two_active_players_keep_independent_claims_and_one_payout(self):
        run = json.loads((ROOT / "tests/max-together.json").read_bytes())
        self.assertTrue(run["shutdown_seen"])
        self.assertEqual(run["build"]["version"], TAB["metadata"]("art")["version"])
        self.assertEqual(run["build"]["runtime"]["enabled_mods"], 119)
        self.assertEqual(run["build"]["dedicated"]["mods"], 104)
        self.assertEqual(run["chest"]["claims"], 2)
        self.assertEqual(set(run["clients"]), {"MaxFresh", "MaxUpgrade"})
        furnace = run["furnace"]
        self.assertFalse(furnace["saved_items"] or furnace["saved_recipes_used"])
        self.assertEqual(sum(row["gold"] for row in furnace["observed_payouts"].values()), 8)
        self.assertEqual(sum(row["xp"] for row in furnace["observed_payouts"].values()), 8)
        for name, client in run["clients"].items():
            player = run["players"][name]
            self.assertEqual(player["looted"], 1)
            self.assertTrue(all(player["advancements"].values()))
            self.assertEqual(len(player["remaining_personal_slots"]), int(name == "MaxUpgrade"))
            self.assertEqual(client["gold_output_at_open"], 8)
            self.assertTrue(client["unchanged_after_retry"])
            self.assertEqual(client["decode_errors"], 0)
            payout = furnace["observed_payouts"][name]
            self.assertEqual(payout["gold"], payout["xp"])
            self.assertEqual(player["xp_total"], payout["starting_xp"] + payout["xp"])
        self.assertTrue(run["upgrade"]["preserved_marker"])
        self.assertEqual(run["players"]["MaxUpgrade"]["inventory"]["cratedelight:apple_crate"], 1)

    def test_multiplayer_two_visits_and_empty_output_checks(self):
        evidence = json.loads((ROOT / "tests/max-repaired.json").read_bytes())["multiplayer"]
        self.assertEqual(evidence["clients"], 2)
        self.assertEqual(evidence["decode_errors"], 0)
        self.assertEqual(evidence["server"], dict(mods=104, archives=71, wasm=15, saved=True))
        self.assertTrue(evidence["offline_nbt_checked"])
        self.assertEqual(evidence["jei_apples_transferred"], 9)
        self.assertGreater(evidence["jade_toggle"]["title_pixels"], 0)
        expected = {}
        stations = evidence["furnaces"]
        for name, ingot, xp in (("foundry", "iron", 1), ("vanilla", "gold", 2)):
            station = stations[name]
            self.assertEqual(station["output"], "minecraft:" + ingot + "_ingot")
            self.assertEqual(station["ingots"], 2)
            self.assertEqual(station["xp"], xp)
            self.assertEqual(station["empty_click_xp"], 0)
            self.assertTrue(station["empty_after_save"])
            expected[station["output"]] = 2
        self.assertEqual(evidence["saved_players"]["OreMaker"],
                         dict(inventory={"cratedelight:apple_crate": 2}, xp=0))
        self.assertEqual(evidence["saved_players"]["OreTester"],
                         dict(inventory=expected, xp=sum(row["xp"] for row in stations.values())))

    def test_terrain_reuses_identical_native_inputs_and_viewers(self):
        original, updated = TAB["pins"]("repaired"), TAB["pins"]("terrain")
        self.assertEqual(original.keys(), updated.keys())
        self.assertEqual({k for k in original if updated[k] != original[k]},
                         {"regions_unexplored", "silentgems"})
        self.assertEqual(TAB["native_sources"]("terrain"), TAB["native_sources"]("repaired"))
        self.assertEqual(TAB["metadata"]("terrain")["base"], ROW["base"])

    def test_terrain_record_covers_28_families_in_sampled_dimensions(self):
        record = json.loads((ROOT / "tests/max-terrain.json").read_bytes())
        self.assertEqual(record["sha256"], TAB["metadata"]("terrain")["sha256"])
        self.assertEqual(record["build"]["compiled"], 33)
        self.assertFalse(record["build"]["excluded"])
        self.assertEqual(record["fresh_enabled"] + record["native_held"], record["imported"])
        self.assertEqual(record["build"]["runtime"]["enabled_mods"], 119)
        self.assertTrue(record["selection_persisted"])
        self.assertEqual(record["jei"], dict(transferred=9, supplied=1, crates_after_reopen=2))
        self.assertGreater(record["jade"]["title_pixels"], 0)
        for dim, count in (("overworld", 11), ("the_nether", 8), ("the_end", 9)):
            scan = record["scans"][dim]
            self.assertEqual(record["worldgen"]["silent_gems"][dim]["ore_features"], count)
            self.assertEqual(len({k.replace("deepslate_", "") for k in scan["found"]}), count)
            for ore, data in scan["found"].items():
                self.assertTrue(ore.startswith("silentgems:"))
                self.assertGreater(data["count"], 0)
                self.assertEqual(len(data["at"]), 3)
                self.assertTrue(all(abs(x - int(y)) <= scan["radius"]
                                    for x, y in zip(data["at"], scan["center"])))
        self.assertEqual(record["positions_verified_after_reopen"], len(record["scans"]["overworld"]["found"]))

    def test_repaired_save_keeps_both_crates_and_all_six_silk_touch_drops(self):
        record = json.loads((ROOT / "tests/max-repaired.json").read_bytes())
        client = record["client"]
        self.assertEqual(client["runtime"]["enabled_mods"], 119)
        self.assertEqual(client["runtime"]["tooltip"], "jade_horizon")
        self.assertEqual(client["runtime"]["recipe_viewer"], "jei_hzn")
        self.assertEqual(client["jade"]["target"], "minecraft:crafting_table")
        self.assertGreater(client["jade"]["toggle"]["title_pixels"], 0)
        self.assertEqual(client["jei"], dict(grid_slots=9, ingredient="minecraft:apple",
                                            output="cratedelight:apple_crate",
                                            supplied_crates=1, retained_crates=2))
        ores = client["powah"]
        expected = {"powah:" + rock + "uraninite_ore" + grade: amount
                    for rock in ("", "deepslate_")
                    for grade, amount in (("_poor", 1), ("", 2), ("_dense", 4))}
        self.assertEqual(ores["ordinary"], expected)
        self.assertCountEqual(ores["silk_touch"], list(expected))
        self.assertEqual(ores["total_raw"], sum(expected.values()))
        self.assertTrue(ores["inventory_equal_after_reload"])
        self.assertEqual(client["invalid_powah_loot"], 0)
        self.assertEqual(client["invalid_repurposed_pools"], 0)

    def test_split_pool_weights_preserve_each_element_and_all_metadata(self):
        compare = runpy.run_path(str(ROOT / "tools/max_repaired.py"))["compare_pool"]
        big = dict(element={"kind": "tunnel"}, weight=1000)
        small = dict(element={"kind": "exit"}, weight=2)
        source = dict(elements=[big, small], fallback="empty")
        split = [dict(big, weight=150)] * 6 + [dict(big, weight=100), small]
        fixed = dict(source, elements=split)
        compare(source, fixed)
        for bad in (source, dict(fixed, fallback="wrong"), dict(fixed, elements=split[:-1]),
                    dict(fixed, elements=split + [small]),
                    dict(fixed, elements=split[:-1] + [dict(small, weight=True)]),
                    dict(fixed, elements=split[:-1] + [dict(big, weight=2)])):
            with self.assertRaises(ValueError):
                compare(source, bad)

    def test_world_variant_only_changes_pack_metadata_and_overrides(self):
        variant = TAB["metadata"]("seeded")
        self.assertNotEqual(ROW["version"], variant["version"])
        self.assertNotEqual(ROW["sha256"], variant["sha256"])
        self.assertEqual(ROW["sdk"], variant["sdk"])
        self.assertEqual(PINS, TAB["pins"]("seeded"))
        self.assertEqual(SOURCES, TAB["native_sources"]("seeded"))
        defaults = [path for path in CHECK["LOCK"]["full"]["overrides"]
                    if path.startswith(TAB["WORLD_PREFIX"])]
        self.assertEqual(len(defaults), 14)

    def test_instance_list_requires_the_right_home_and_a_native_version(self):
        with TemporaryDirectory() as temp:
            path = Path(temp)
            tag = "native-0ee5716-123456abcdef"
            row = dict(id="pack:horizon_infinity_max", kind="pack", home=str(path), version=tag, pinned=tag)
            self.assertEqual(CHECK["selected"]([row], path, ROW["sdk"]), tag)
            for rows in ([], [row, row], [dict(row, home=str(path.parent))],
                         [dict(row, pinned=None)], [dict(row, version=None)], [dict(row, pinned=ROW["base"])],
                         [dict(row, version=ROW["base"], pinned=ROW["base"])],
                         [dict(row, version="native-0342a42-123456abcdef")],
                         [dict(row, id="horizon_infinity_max")]):
                with self.assertRaises(ValueError):
                    CHECK["selected"](rows, path, ROW["sdk"])

    def test_24_of_33_is_an_incomplete_build_even_if_enabled(self):
        mods = [dict(id=k, version=v, sha256=h) for k, (v, h) in NATIVE.items()]
        receipt = dict(mods=mods, left_out=[], profile="optimized", target="client", route="prebuilt",
                       external_source=False, horizon=ROW["sdk"], horizon_mixins=ROW["mixins"], base=ROW["base"])
        CHECK["check_receipt"](receipt, ROW, NATIVE)
        for patch in (dict(mods=[m for m in mods if m["id"] not in ROW["ports"]]),
                      dict(mods=mods + mods[:1]), dict(left_out=["jei_hzn"]), dict(external_source=True),
                      dict(target="server"), dict(horizon="0" * 40), dict(base="other"),
                      dict(mods=mods[:-1] + [dict(mods[-1], sha256="1" * 64)])):
            with self.assertRaises(ValueError):
                CHECK["check_receipt"](receipt | patch, ROW, NATIVE)

    def test_live_flags_and_bytes_after_enabling_previously_held_mods(self):
        with TemporaryDirectory() as tmp:
            home = Path(tmp)
            expected = {}
            for key, kind, folder in (("jei_hzn", "native-mod", "horizon-native-mods"),
                                      ("jade_horizon", "mod", "horizon-mods")):
                expected[key] = dict(kind=kind, version="1", sha256=sha256(key.encode()).hexdigest())
                (home / folder).mkdir()
                (home / folder / (key + ".hmod")).write_bytes(key.encode())
            record = dict(id=CHECK["PACK"], version=ROW["version"], sha256=ROW["sha256"],
                          mods=["jei_hzn 1", "jade_horizon 1"], held_off=["JEI"])
            flags = home / "horizon-mods.txt"
            good = b"mod.jei_hzn:true\nmod.jade_horizon:true\n"
            flags.write_bytes(good)
            CHECK["check_profile"](home, expected, record, ROW)
            for bad in (good.replace(b"true", b"false", 1), good + b"mod.jei_hzn:true\n", b""):
                flags.write_bytes(bad)
                with self.assertRaisesRegex(ValueError, "enabled"):
                    CHECK["check_profile"](home, expected, record, ROW)
            flags.write_bytes(good)
            (home / "horizon-native-mods/jei_hzn.hmod").write_bytes(b"different")
            with self.assertRaisesRegex(ValueError, "Changed package"):
                CHECK["check_profile"](home, expected, record, ROW)

    def test_watch_checks_ranges_against_the_locked_edition_and_legacy_requirements(self):
        pins = TAB["pins"]("feedback")
        addon = "ends_delight"
        dep = dict(id="farmersdelight", version="^0.5", sha256="")
        row = dict(version=pins[addon]["version"], game="26.4.1", file=dict(sha256=pins[addon]["sha256"]),
                   dependencies=[dep])
        project = dict(id=addon, kind="mod", versions=[row])
        index = dict(projects=[project], schema=1, revoked=[])

        def gaps():
            return WATCH["compare"](index, "feedback")["gaps"]

        self.assertNotIn(addon, gaps())
        dep["version"] = "^0.6"
        self.assertEqual(gaps()[addon]["reason"], "dependency")
        row["requires"], row["dependencies"] = row["dependencies"], []
        self.assertEqual(gaps()[addon]["reason"], "dependency")
        row["dependencies"] = [dict(dep, version=">=0.5, <0.6")]
        self.assertNotIn(addon, gaps())
        row["dependencies"] = []
        for rule in ("", "*"):
            dep["version"] = rule
            self.assertNotIn(addon, gaps())
            dep["id"] = "not_in_max"
            self.assertEqual(gaps()[addon]["reason"], "dependency")
            dep["id"] = "farmersdelight"

    def test_registry_preserves_jade_game_fallback_and_rejects_incompatible_metadata(self):
        key = "jade_horizon"
        pin = TAB["pins"]("feedback")[key]
        row = dict(version=pin["version"], file=dict(sha256=pin["sha256"]), api="0.2")
        index = dict(schema=1, projects=[dict(id=key, kind="mod", versions=[row])], revoked=[])
        for game in ("26.3", "26.4", "26.4.1"):
            row["game"] = game
            self.assertNotIn(key, WATCH["compare"](index, "feedback")["gaps"])
        for game, api in (("26.5", "0.2"), ("26.2", "0.2"), ("26.3", "0.1"), (None, "0.2")):
            row.update(game=game, api=api)
            self.assertEqual(WATCH["compare"](index, "feedback")["gaps"][key]["reason"], "game")
        self.assertTrue(TAB["targets_game"]("native-mod", dict(game="26.3")))
        self.assertFalse(TAB["targets_game"]("modpack", dict(game="26.4")))

    def test_import_check_identifies_a_registered_older_max_fallback(self):
        with TemporaryDirectory() as tmp:
            home = Path(tmp) / "home"
            home.mkdir()
            record = dict(id=TAB["PACK_ID"], version="0.1.0-rc.1", mods=["old"] * 56)
            (home.parent / "pack.json").write_text(json.dumps(record), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, r"rc\.1 \(56 mods\).*119\.8\.9 \(119 mods\)"):
                WATCH["verify_import"](home, "feedback")

    def test_dependency_file_requires_the_same_build_and_digest(self):
        pins = TAB["pins"]("feedback")
        key = "jei_hzn"
        pin = pins[key]
        match = TAB["dependency_fits"]
        dep = dict(id=key, version=pin["version"], sha256=pin["sha256"])
        self.assertTrue(match(dep, pins))
        self.assertFalse(match(dict(dep, sha256="0" * 64), pins))
        self.assertFalse(match(dict(dep, version="0.10.12"), pins))
        self.assertTrue(match(dict(dep, sha256="", version="=0.10.12+foundry.17.4"), pins))
        self.assertFalse(match(dict(dep, version="0.10.12+foundry.17.4"), pins))
        self.assertFalse(match(dict(dep, sha256=None), pins))
        self.assertFalse(match(dict(id=key, version="*"), pins))
        self.assertTrue(match(dict(dep, sha256="", version="=0.10.12"), pins))
        self.assertFalse(match(dict(dep, sha256="", version="bad rule"), pins))

    def test_loot_catalog_rejects_a_stale_frontier_dependency(self):
        pins = TAB["pins"]("loot")
        frontier = "infinity_expedition_frontier"
        terrain = TAB["pins"]("terrain")
        self.assertEqual({k for k in pins if pins[k] != terrain[k]}, {"lootr", frontier})
        self.assertEqual({k for k, v in TAB["native_sources"]("loot").items()
                          if TAB["native_sources"]("terrain")[k] != v}, {"lootr"})
        project = dict(id=frontier, kind="mod", versions=[dict(
            version=pins[frontier]["version"], game="26.4.1", file=dict(sha256=pins[frontier]["sha256"]))])
        row = project["versions"][0]
        index = dict(projects=[project], schema=1, revoked=[])
        row["dependencies"] = [dict(id="lootr", version="=" + terrain["lootr"]["version"], sha256="")]
        self.assertEqual(WATCH["compare"](index, "loot")["gaps"][frontier]["reason"], "dependency")
        dep = row["dependencies"][0]
        dep["version"] = "=" + pins["lootr"]["version"]
        self.assertNotIn(frontier, WATCH["compare"](index, "loot")["gaps"])
        dep["sha256"] = "0" * 64
        self.assertIn(frontier, WATCH["compare"](index, "loot")["gaps"])
        row["dependencies"] = [dict(id="ironfurnaces_foundry", version="=0.3.5-dev.17", sha256="")]
        self.assertNotIn(frontier, WATCH["compare"](index, "loot")["gaps"])

    def test_placement_changes_only_two_data_packages_after_loot(self):
        loot = TAB["pins"]("loot")
        placement = TAB["pins"]("placement")
        self.assertEqual(loot.keys(), placement.keys())
        self.assertEqual({key for key in loot if loot[key] != placement[key]}, TAB["PLACEMENT_FEATURES"].keys())
        self.assertEqual(TAB["native_sources"]("loot"), TAB["native_sources"]("placement"))
        self.assertEqual(TAB["metadata"]("loot")["version"], "0.1.0-experimental.119.7")
        self.assertEqual(TAB["metadata"]("placement")["version"], "0.1.0-experimental.119.7.1")

    def test_station_changes_only_jei_and_retains_placement_gate(self):
        previous = TAB["pins"]("placement")
        station = TAB["pins"]("station")
        self.assertEqual(previous.keys(), station.keys())
        self.assertEqual({key for key in previous if previous[key] != station[key]}, {"jei_hzn"})
        self.assertEqual(station["jei_hzn"]["version"], "0.10.12+foundry.17.3")
        self.assertEqual(TAB["metadata"]("station")["version"], "0.1.0-experimental.119.8")
        self.assertEqual(TAB["metadata"]("placement")["version"], "0.1.0-experimental.119.7.1")
        self.assertIn("station", TAB["PLACEMENT_TARGETS"])
        previous_sources = TAB["native_sources"]("placement")
        station_sources = TAB["native_sources"]("station")
        self.assertEqual({key for key in previous_sources if previous_sources[key] != station_sources[key]},
                         {"jei_hzn"})
        self.assertEqual(station_sources["jei_hzn"],
                         "b713d85e9fb2080632083ff4c254b0c150653bfe89dd48e588f75f3199319ee5")

    def test_art_changes_only_five_content_pins_and_keeps_station_checks(self):
        station, art = TAB["pins"]("station"), TAB["pins"]("art")
        self.assertEqual(station.keys(), art.keys())
        changed = {key for key in art if art[key] != station[key]}
        self.assertEqual(changed, TAB["ART_PROVIDERS"])
        self.assertTrue(all(art[key]["kind"] == "mod" for key in changed))
        self.assertEqual(TAB["native_sources"]("station"), TAB["native_sources"]("art"))
        self.assertEqual(TAB["metadata"]("art")["version"], "0.1.0-experimental.119.8.1")
        self.assertEqual(TAB["metadata"]("station")["version"], "0.1.0-experimental.119.8")
        self.assertIn("art", TAB["PLACEMENT_TARGETS"])

    def test_art_gate_validates_every_locked_embedded_asset(self):
        assets = CHECK["LOCK"]["art"]["assets"]
        valid = b"fixture asset bytes"
        fixture_lock = {name: {**row, "sha256": sha256(valid).hexdigest()} for name, row in assets.items()}
        damaged = next(iter(assets))

        def fixtures(change=False):
            result = {}
            for provider in TAB["ART_PROVIDERS"]:
                buffer = BytesIO()
                with ZipFile(buffer, "w") as archive:
                    for name, row in fixture_lock.items():
                        if row["provider"] == provider:
                            archive.writestr(name, b"corrupt" if change and name == damaged else valid)
                result[provider] = buffer
            return result

        with patch.dict(CHECK["LOCK"]["art"], assets=fixture_lock):
            self.assertEqual(TAB["verify_art"](fixtures()), 15)
            with self.assertRaisesRegex(ValueError, "Missing or changed embedded Infinity asset"):
                TAB["verify_art"](fixtures(change=True))

    def test_placement_gate_rejects_a_legacy_offset_or_fungus_predicate(self):
        def archives(broken=None):
            result = {}
            for provider, names in TAB["PLACEMENT_FEATURES"].items():
                buffer = BytesIO()
                with ZipFile(buffer, "w") as zip_file:
                    for name in names:
                        if provider == "repurposed_structures":
                            block = "minecraft:" + name.removeprefix("huge_")
                            predicate = {"type": "minecraft:would_survive", "state": block}
                            if name == broken:
                                predicate["state"] = {"Name": block}
                            doc = {"feature": block, "placement": [
                                {"type": "minecraft:block_predicate_filter", "predicate": predicate}]}
                        else:
                            feature = name if name == "mineral_pool" else "moss_patch_with_water"
                            offset = {"type": "minecraft:offset", "x": 0, "y": 1, "z": 0}
                            if name == broken:
                                offset = {"type": "minecraft:random_offset", "xz_spread": 0, "y_spread": 1}
                            doc = {"feature": f"{provider}:{feature}", "placement": [
                                {"type": "minecraft:environment_scan"}, offset, {"type": "minecraft:biome"}]}
                        path = f"data/{provider}/worldgen/placed_feature/{name}.json"
                        zip_file.writestr(path, json.dumps(doc))
                result[provider] = buffer
            return result

        self.assertEqual(len(TAB["placement_records"](archives())), 6)
        for broken in ("mineral_pool", "huge_warped_fungus"):
            with self.subTest(broken=broken), self.assertRaisesRegex(ValueError, broken):
                TAB["placement_records"](archives(broken))

    def test_original_frontier_is_stable_after_generating_the_lootr_preview(self):
        modules = runpy.run_path(str(ROOT / "tools/max_modules.py"))
        before = modules["verify"]()
        revised = modules["verify"](target="loot")
        self.assertEqual({k for k in before if before[k] != revised[k]}, {"infinity_expedition_frontier"})
        self.assertEqual(modules["verify"](), before)

    def test_lootr_keeps_one_claim_and_the_same_rewards_over_restart(self):
        record = json.loads((ROOT / "tests/max-loot.json").read_bytes())
        self.assertEqual(record["sha256"], TAB["metadata"]("loot")["sha256"])
        self.assertEqual(record["imported"], 119)
        self.assertEqual(record["build"]["runtime"]["enabled_mods"], 119)
        self.assertEqual(record["build"]["excluded"], [])
        self.assertEqual(record["build"]["compiled"], 33)
        self.assertEqual(record["jei_apples_transferred"], 9)
        self.assertGreater(record["jade"]["title_pixels"], 0)
        self.assertTrue(record["terrain_cache_verified"])
        loot = record["loot"]
        self.assertTrue(loot["empty_before_restart"] and loot["empty_after_restart"])
        self.assertEqual(loot["claims_after_reopen"], 1)
        self.assertEqual(loot["statistic"], 1)
        self.assertEqual(loot["advancements"], {"lootr:root": True, "lootr:1chest": True,
                                                 "infinity_expedition_frontier:lootr_claim_1": True})
        self.assertEqual(loot["stacks"], 6)
        self.assertEqual(sum(loot["gained"].values()), 10)
        self.assertEqual(loot["inventory_after_restart"], loot["gained"] | {"cratedelight:apple_crate": 2})

    def test_lootr_personal_inventories_persist_on_the_dedicated_server(self):
        record = json.loads((ROOT / "tests/max-loot.json").read_bytes())
        test = record["multiplayer"]
        self.assertEqual(test["dedicated"], dict(mods=104, archives=71, wasm=15, saved=True))
        self.assertEqual(test["block"], "lootr:lootr_chest")
        self.assertEqual([(v["player"], v["opening_stacks"], v["claims"], v["decode_errors"])
                          for v in test["visits"]],
                         [("LootEast", 6, 1, 0), ("LootWest", 11, 2, 0), ("LootEast", 1, 2, 0)])
        before, after = (test[key] for key in ("before_restart", "after_restart"))
        for snapshot in (before, after):
            self.assertTrue(snapshot["saved"])
            self.assertEqual(snapshot["claims"], 2)
            self.assertEqual(set(snapshot["players"]), {"LootEast", "LootWest"})
            for player in snapshot["players"].values():
                self.assertEqual(player["looted"], 1)
                self.assertEqual(player["advancements"], record["loot"]["advancements"])
        east, west = before["players"]["LootEast"], before["players"]["LootWest"]
        self.assertEqual(east["remaining_personal_slots"], [dict(slot=5, item="minecraft:gunpowder", count=2)])
        self.assertEqual(west["remaining_personal_slots"], [])
        self.assertEqual(sum(west["inventory"].values()), 44)
        self.assertEqual(after["players"]["LootWest"], west)
        self.assertNotIn("minecraft:gunpowder", east["inventory"])
        self.assertEqual(after["players"]["LootEast"]["inventory"],
                         east["inventory"] | {"minecraft:gunpowder": 2})
        self.assertEqual(after["players"]["LootEast"]["remaining_personal_slots"], [])

    def test_solo_matches_the_dedicated_viewers_and_recipe(self):
        solo = json.loads((ROOT / "tests/max-solo.json").read_bytes())
        multiplayer = json.loads((ROOT / "tests/max-feedback.json").read_bytes())
        runtime = multiplayer["runtime_check"]
        pins = TAB["pins"]("feedback")
        self.assertEqual(solo["version"], TAB["metadata"]("feedback")["version"])
        self.assertEqual((solo["version"], solo["engine"]), (runtime["version"], runtime["engine"]))
        self.assertEqual((solo["mods"], solo["native"], solo["excluded"]), (119, 33, []))
        self.assertEqual(solo["jei"], pins["jei_hzn"]["version"])
        self.assertEqual(solo["jade"], pins["jade_horizon"]["version"])
        for stage in ("first", "reopened"):
            for field in ("title_pixels", "mod_name_pixels", "panel_pixels"):
                self.assertGreater(solo[stage]["jade"][field], 0)
        craft = solo["crafting"]
        for field in ("missing", "grid_by_slot"):
            self.assertEqual(craft[field], multiplayer["jei"][field])
        self.assertTrue(craft["unchanged"])
        self.assertEqual(craft["after_valor"], {"minecraft:iron_ingot": 9, "minecraft:glass_bottle": 1,
                                              "vaststar:valor_core": 1})
        self.assertEqual(craft["shift_plus_per_cell"], multiplayer["jei"]["shift_plus"]["per_slot"])
        self.assertEqual(craft["blocks_by_click"], [0, 1, 2])

    def test_foundry_inventory_and_xp_across_a_solo_restart(self):
        solo = json.loads((ROOT / "tests/max-solo.json").read_bytes())
        iron, gold = solo["foundry"], solo["restart"]
        self.assertEqual(iron["input_after_reopen"], [1, iron["initial"]["minecraft:raw_iron"]])
        self.assertEqual(iron["smelted"], iron["input_after_reopen"][-1])
        self.assertEqual(iron["xp_before_taken_empty"], [0, 6, 6])
        partial = gold["saved_furnace"]
        self.assertGreater(partial["CookTime"], 0)
        self.assertGreater(partial["BurnTime"], 0)
        self.assertEqual(partial["items"], {"0": ["minecraft:raw_gold", 4]})
        self.assertEqual(gold["resumed_raw"] + gold["resumed_output"], 4)
        self.assertEqual(gold["after"], gold["before"] | {"minecraft:gold_ingot": 4})
        self.assertEqual(gold["xp_saved_resumed_taken_empty_before_exit_saved"], [39, 39, 43, 43, 43, 43])
        self.assertFalse(gold["final_furnace"]["credit_present"])
        self.assertEqual(gold["final_furnace"]["items"], {})
        self.assertEqual(gold["final_furnace"]["CookTime"], 0)

    def test_catalog_requires_exact_pack_and_dependency_rows(self):
        pins = [dict(id=k, version=p["version"], sha256=p["sha256"]) for k, p in PINS.items()]
        projects = [dict(id=k, kind=p["kind"], versions=[
            dict(version=p["version"], game="26.4.1", file=dict(sha256=p["sha256"]))]) for k, p in PINS.items()]
        index = dict(projects=projects, schema=1, revoked=[])
        report = WATCH["compare"](index)
        self.assertEqual(report["matched"], 119)
        self.assertFalse(report["listed"])
        pack = dict(version=ROW["version"], game="26.4.1", file=dict(sha256=ROW["sha256"]), requires=pins)
        projects.append(dict(id=CHECK["PACK"], kind="modpack", versions=[pack]))
        self.assertTrue(WATCH["compare"](index)["listed"])
        pack["game"] = "26.3"
        with self.assertRaisesRegex(ValueError, "does not target"):
            WATCH["compare"](index)
        pack["game"] = "26.4.1"
        with self.assertRaisesRegex(ValueError, "duplicate project"):
            WATCH["compare"](index | dict(projects=projects + [projects[-1]]))
        with self.assertRaisesRegex(ValueError, "Listed Max"):
            WATCH["compare"](index | dict(projects=projects[:-1] + [
                dict(projects[-1], versions=[pack, pack])]))
        with self.assertRaisesRegex(ValueError, "Listed Max"):
            incorrect = pack | dict(file=dict(sha256="a" * 64))
            WATCH["compare"](index | dict(projects=projects[:-1] + [
                dict(projects[-1], versions=[incorrect])]))
        missing = projects.pop(0)
        self.assertEqual(WATCH["compare"](index)["gaps"][missing["id"]]["reason"], "unlisted")
        projects[0]["versions"][0]["file"]["sha256"] = "0" * 64
        self.assertEqual(WATCH["compare"](index)["gaps"][projects[0]["id"]]["reason"], "sha256")
        index["revoked"] = [dict(id=CHECK["PACK"])]
        with self.assertRaisesRegex(ValueError, "Revoked"):
            WATCH["compare"](index)
        index["revoked"] = []
        pack["requires"] = pins[:-1]
        with self.assertRaisesRegex(ValueError, "Listed Max"):
            WATCH["compare"](index)

    def test_original_module_verifier_rejects_missing_duplicate_and_changed_archives(self):
        verifier = runpy.run_path(str(ROOT / "tools/max_modules.py"))
        verify = verifier["verify"]
        with TemporaryDirectory() as root:
            first = next(verifier["build_modules"](Path(root)))
        for copies, message in (([first], "Missing"), ([first, first], "duplicate"),
                                ([first + b"changed"], "does not match")):
            with patch.dict(verify.__globals__, build_modules=lambda path, **options: iter(copies)):
                with self.assertRaisesRegex(ValueError, message):
                    verify()

    def test_dedicated_log_requires_one_run_and_saved_worlds(self):
        rows = ["Horizon: wasm mods loaded (15): initialized",
                "Horizon: content from 105 mod(s) in lab/mod-content/1234567890abcdef",
                "[Server thread/INFO]: Done (88s)!",
                "[Server thread/INFO]: Saving worlds"]
        log = "\n".join(rows)
        self.assertEqual(CHECK["server_cache"](log), "1234567890abcdef")
        for invalid in (log.replace("1234567890abcdef", "../bad"), log.replace("(15)", "(14)"),
                        log + "\n" + log, log + "\nwasm trapped", log + "\n[Server thread/ERROR]",
                        "\n".join(rows[:3]), "\n".join(rows[:2] + rows[2:][::-1])):
            with self.assertRaises(ValueError):
                CHECK["server_cache"](invalid)

    def test_launch_evidence_covers_the_rejected_control_and_replacement(self):
        evidence = json.loads((ROOT / "tests/max-registered.json").read_bytes())
        old = evidence["previous"]
        self.assertEqual(old["compiled"] + len(old["excluded"]), len(NATIVE))
        self.assertEqual(sorted(ROW["ports"]), sorted(old["excluded"]))
        self.assertFalse(old["played"])
        self.assertEqual(evidence["install"]["sha256"], ROW["sha256"])
        self.assertEqual(evidence["install"]["native_held"], len(NATIVE))
        built = evidence["installed_build"]
        self.assertEqual(built["enabled"], len(PINS))
        self.assertEqual(built["compiled"], len(NATIVE))
        self.assertEqual(built["excluded"], [])
        self.assertEqual(built["libraries"], len(NATIVE) + 2)
        self.assertEqual(evidence["dedicated"]["server_mods"], 104)
        self.assertEqual(built["runtime"]["recipe_viewer"], "jei_hzn")
        self.assertEqual(built["runtime"]["tooltip"], "jade_horizon")
        self.assertEqual(evidence["tested_world_defaults"]["audit_after_restart"]["world_packs"], 14)
        for world in ("MaxShelf", "MaxFoundry"):
            record = evidence["viewer_tests"][world]
            self.assertEqual(record["jei_filled"], 9)
            self.assertEqual(record["first"]["items"], {"cratedelight:apple_crate": 2})
            self.assertEqual(record["reopen"]["items"], record["first"]["items"])
        self.assertEqual(evidence["world_override_proposal"]["sha256"], TAB["metadata"]("seeded")["sha256"])
        start = evidence["interactions"]["setup"]
        after = evidence["interactions"]["reopened"]
        self.assertEqual(start["world"], after["world"])
        self.assertEqual(start["blocks"], after["blocks"])
        self.assertEqual(start["inventory"] | {"minecraft:iron_ingot": 2}, after["inventory"])
        self.assertGreater(after["verified"]["foundry"]["xp_gained"], 0)
        self.assertEqual(start["verified"]["easymagic"], after["verified"]["easymagic"])
        self.assertEqual(start["verified"]["trinkets"]["worn_slot"],
                         after["verified"]["trinkets"]["reopened_worn_slot"])

    def test_same_blocked_id_can_need_a_different_version(self):
        prior = dict(gaps={"jei_hzn": dict(reason="version", required="old"),
                           "resolved": dict(reason="sha256")})
        gaps = {"jei_hzn": dict(reason="version", required="current"), "new": dict(reason="unlisted")}
        trial = dict(candidate="test", listed=False, matched=117, gaps=gaps)
        detail = WATCH["summarize_trial"](prior, trial)
        self.assertEqual(detail["additional_gaps"], ["new"])
        self.assertEqual(detail["resolved_gaps"], ["resolved"])
        self.assertEqual(detail["changed_gaps"], gaps)
        self.assertEqual(detail["reasons"], {"version": 1, "unlisted": 1})

    def test_committed_report_accounts_for_every_project(self):
        report = json.loads((ROOT / "database/max-registry.json").read_bytes())
        self.assertEqual(report["candidate"], ROW["version"])
        comparison = report["experimental"]
        self.assertEqual(comparison["candidate"], TAB["metadata"]("repaired")["version"])
        self.assertEqual(comparison["matched"], report["matched"] - len(comparison["additional_gaps"])
                         + len(comparison["resolved_gaps"]))
        self.assertLessEqual(set(comparison["additional_gaps"]) | set(comparison["resolved_gaps"]),
                             set(CHECK["LOCK"]["repaired"]["replace"]))
        terrain = report["terrain"]
        self.assertEqual(terrain["candidate"], TAB["metadata"]("terrain")["version"])
        self.assertEqual(terrain["matched"], report["matched"] - len(terrain["additional_gaps"])
                         + len(terrain["resolved_gaps"]))
        for target in ("loot", *TAB["PLACEMENT_TARGETS"]):
            detail = report[target]
            self.assertEqual(detail["candidate"], TAB["metadata"](target)["version"])
            self.assertEqual(detail["matched"], report["matched"] - len(detail["additional_gaps"])
                             + len(detail["resolved_gaps"]))
            self.assertTrue(set(detail["resolved_gaps"]).issubset(report["gaps"]))
            self.assertFalse(set(detail["additional_gaps"]) & report["gaps"].keys())
            if target in TAB["PREFLIGHT_TARGETS"]:
                pins = TAB["pins"](target)
                gaps = {k: v for k, v in report["gaps"].items() if k not in detail["resolved_gaps"]}
                gaps.update(detail["changed_gaps"])
                self.assertEqual(detail["matched"] + len(gaps), len(pins))
                self.assertEqual({k: row["required"] for k, row in gaps.items()},
                                 {k: pins[k]["version"] for k in gaps})
                actual = [row["reason"] for row in gaps.values()]
                self.assertEqual(detail["reasons"], {reason: actual.count(reason) for reason in set(actual)})
        self.assertEqual(report["matched"] + len(report["gaps"]), len(PINS))
        for kind, info in report["counts"].items():
            keys = {k for k, p in PINS.items() if p["kind"] == kind}
            self.assertEqual(info, dict(expected=len(keys), matched=len(keys - report["gaps"].keys())))
        for key, item in report["gaps"].items():
            self.assertEqual(item["required"], PINS[key]["version"])
