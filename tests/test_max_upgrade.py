"""Offline regression cases for the Max post-upgrade report."""
from hashlib import sha256
import json
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
import unittest

TOOL = runpy.run_path(str(Path(__file__).resolve().parents[1] / "tools/max_upgrade.py"))


class LauncherReceipts(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(Path(__file__).with_name("max-atlas.json").read_bytes())
        self.tab = TOOL["TAB"]

    def test_feedback_upgrade_distinguishes_install_warnings_from_switches(self):
        data = json.loads(Path(__file__).with_name("max-feedback.json").read_bytes())
        target = self.tab["metadata"]("feedback")
        self.assertEqual(data["launcher_ui"]["sha256"], target["sha256"])
        self.assertEqual(set(data["launcher_ui"]["theme_flags"]), {"glass", "blocky"})
        for row in data["launcher_ui"]["theme_flags"].values():
            self.assertTrue(row["record_at_100"] and row["home_selected"] and row["selected_in_stock_cli"])
            self.assertEqual((row["verified"], row["enabled"], row["held_native"]), (119, 86, 33))
        for run, enabled, off, warnings in (("fresh", 86, 33, 33), ("stock", 86, 33, 0),
                                            ("activated", 119, 0, 33)):
            sample = data["upgrade"][run]
            self.assertEqual((sample["version"], sample["verified"]), (target["version"], 119))
            self.assertEqual((sample["enabled"], sample["native_disabled"],
                              sample["withheld_at_last_install"]), (enabled, off, warnings))
        self.assertTrue(data["upgrade"]["proposal"]["zip_notice"])
        self.assertEqual(len(data["upgrade"]["proposal"]["inactive"]), 3)
        self.assertEqual(data["player"]["decode_errors"], 0)
        self.assertEqual(data["runtime_check"]["excluded"], [])
        self.assertEqual(data["runtime_check"]["dedicated"]["mods"], 104)
        self.assertEqual(data["jei"]["version"], self.tab["pins"]("feedback")["jei_hzn"]["version"])
        self.assertTrue(data["jei"]["untouched_slots"])
        self.assertEqual(data["jei"]["glass_panes"]["saved"], 17)
        self.assertEqual(data["jei"]["shift_plus"]["crafting_tables_by_output_click"], [1, 2])
        self.assertEqual(data["jei"]["saved_inventory"]["minecraft:netherite_sword"], 1)
        self.assertEqual(data["jade"]["smithing"]["aim"], "minecraft:smithing_table")

    def test_valor_upgrades_verify_bytes_and_the_active_pack_selection(self):
        data = json.loads(Path(__file__).with_name("max-valor.json").read_bytes())
        replay = data["upgrades"]
        self.assertEqual(data["launcher_ui"]["sha256"], self.tab["metadata"]("valor")["sha256"])
        public = replay["stock"]["public"]
        self.assertEqual(public["verified"], 119)
        self.assertFalse(public["defaults"]["resource_packs_match"])
        selection = public["defaults"]["resource_selection"]
        self.assertEqual(selection["inactive"], replay["fresh_selection"]["expected"])
        self.assertEqual(len(selection["inactive"]), 3)
        old = replay["stock"]["nightly"]
        self.assertEqual(old["verified"], 118)
        problem = old["mismatches"]["vaststar"]
        self.assertTrue(problem["version_matches"])
        for key, target in (("installed", "nightly"), ("expected", "valor")):
            self.assertEqual(problem[key], self.tab["pins"](target)["vaststar"]["sha256"])
        for start in ("public", "nightly"):
            row = replay["prototype"][start]
            self.assertEqual((row["verified"], row["enabled"]), (119, 86))
            self.assertTrue(row["defaults"]["resource_packs_match"])
            self.assertEqual(row["defaults"]["resource_selection"], replay["fresh_selection"])
            for flag in ("settings", "save_marker", "custom_file", "progress_after_record", "selected_in_stock"):
                self.assertTrue(row[flag])

    def test_upgrade_does_not_trust_an_updated_version_record(self):
        trial = self.data["upgrade"]
        before = self.tab["pins"]("preflight")
        after = self.tab["pins"]("atlas")
        stock = trial["stock"]
        self.assertTrue(stock["record_matches"])
        self.assertEqual(stock["version"], self.tab["metadata"]("atlas")["version"])
        self.assertEqual(stock["verified"], 116)
        self.assertEqual(set(stock["mismatches"]), self.tab["ATLAS_PROVIDERS"])
        for project, actual in stock["mismatches"].items():
            self.assertEqual(before[project]["version"], after[project]["version"])
            self.assertEqual(actual["installed"], before[project]["sha256"])
            self.assertEqual(actual["expected"], after[project]["sha256"])
            self.assertNotEqual(actual["installed"], actual["expected"])
        self.assertEqual(stock["defaults"]["changed"], ["resourcepacks/infinity-layers.zip"])
        self.assertFalse(stock["defaults"]["resource_packs_match"])
        fix = trial["local_prototype"]
        self.assertEqual((fix["version"], fix["verified"]), (stock["version"], 119))
        self.assertEqual(fix["mismatches"], {})
        self.assertTrue(fix["defaults"]["resource_packs_match"])
        self.assertEqual(trial["disabled_native_after"], 33)

    def test_combined_candidate_uses_the_same_ids_and_profile_after_reimport(self):
        data = json.loads(Path(__file__).with_name("max-unified.json").read_bytes())
        pins = self.tab["pins"]("unified")
        self.assertEqual(pins.keys(), self.tab["pins"]("preflight").keys())
        pack = self.tab["metadata"]("unified")
        for receipt in (data["fresh_cli"], data["launcher_ui"]):
            self.assertEqual(receipt["sha256"], pack["sha256"])
        for theme in ("glass", "blocky"):
            row = data["launcher_ui"]["theme_flags"][theme]
            self.assertTrue(row["record_at_100"] and row["selected_in_stock_cli"] and row["sidebar_handler"])
            self.assertEqual((row["verified"], row["enabled"], row["held_native"]), (119, 86, 33))
        path = data["short_path"]
        self.assertEqual(path["registered_instances"], 1)
        self.assertTrue(path["selected"] and path["reimport_matches"])
        self.assertEqual(path["verified"]["verified"], len(pins))
        self.assertEqual(data["build"]["dedicated"]["tall_flowers"]["provider_sha256"],
                         pins["regions_unexplored"]["sha256"])
        self.assertEqual(data["build"]["dedicated"]["registrations"]["bound"], 98)
        self.assertEqual(data["build"]["excluded"], [])
        self.assertEqual(data["jade"]["tooltip"], "jade_horizon")
        self.assertEqual(data["jade"]["recipe_viewer"], "jei_hzn")
        world = data["world"]
        self.assertEqual(world["decode_errors"], 0)
        self.assertIn("file/infinity-layers.zip", world["overlays"])
        self.assertEqual(world["jei_uses"]["count"], world["jei_recipe"]["filled_grid_slots"])
        self.assertEqual(world["jei_uses"]["input"], world["jei_recipe"]["result"])
        self.assertEqual(world["saved_inventory"], {"farmersdelight:carrot_crate": 2})

    def test_fresh_ui_and_multiplayer_records(self):
        ui = self.data["launcher_ui"]
        self.assertEqual(ui["sha256"], self.tab["metadata"]("preflight")["sha256"])
        self.assertEqual(set(ui["theme_flags"]), {"blocky", "glass"})
        for row in ui["theme_flags"].values():
            self.assertTrue(row["record_at_100"] and row["home_selected"] and row["selected_in_stock_cli"])
            self.assertEqual((row["verified"], row["enabled"], row["held_native"]), (119, 86, 33))
        self.assertEqual(self.data["fresh_cli"]["sha256"], self.tab["metadata"]("atlas")["sha256"])
        build = self.data["build"]
        self.assertEqual((build["enabled"], build["compiled"], build["excluded"]), (119, 33, []))
        self.assertEqual(build["dedicated"]["registrations"]["bound"], 98)
        self.assertEqual(self.data["jade"]["tooltip"], "jade_horizon")
        self.assertEqual(self.data["jade"]["recipe_viewer"], "jei_hzn")
        world = self.data["world"]
        self.assertEqual(world["decode_errors"], [0, 0])
        self.assertEqual(world["emeralds"]["confirm-terminal"], {"storage": 4, "player": 3})
        for counts in world["emeralds"].values():
            self.assertEqual(sum(counts.values()), 7)
        for recipe in world["jei"]:
            self.assertEqual(recipe["filled_grid_slots"], 9)
            self.assertEqual(world["saved_inventory"][recipe["result"]], 2)
        self.assertEqual(world["saved_inventory"][world["cooking_pot"]["result"]], 2)


class AuditTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name).resolve()
        for folder in ("horizon-mods", "horizon-native-mods"):
            (self.home / folder).mkdir()
        self.file = self.home / "horizon-native-mods" / "test.hmod"
        self.file.write_bytes(b"new")
        digest = sha256(b"new").hexdigest()
        self.pins = {"test": {"kind": "native-mod", "sha256": digest, "version": "1.0.0"}}
        self.entry = {"project": "test", "checksum": "SHA-256:" + digest, "version": "1.0.0",
                      "file": "horizon-native-mods/test.hmod", "source": "horizon"}

    def check(self):
        return TOOL["check_files"](self.home, [self.entry], self.pins)

    def test_upgrade_keeps_native_mods_off_without_another_warning(self):
        flags = self.home / "horizon-mods.txt"
        self.pins["data"] = {"kind": "mod"}
        flags.write_text("mod.data:true\n", encoding="utf-8-sig")
        actual = TOOL["activation"](self.home, self.pins, {})
        self.assertEqual(actual, {"enabled": 1, "native_enabled": 0, "native_disabled": ["test"],
                                  "content_disabled": [], "withheld_at_last_install": 0})
        flags.write_text("mod.data:false\nmod.test:true\n")
        actual = TOOL["activation"](self.home, self.pins, {"held_off": ["Test"]})
        self.assertEqual(actual, {"enabled": 1, "native_enabled": 1, "native_disabled": [],
                                  "content_disabled": ["data"], "withheld_at_last_install": 1})

    def test_post_review_checks_current_switches_without_changing_them(self):
        flags = self.home / "horizon-mods.txt"
        pins = {"jei_hzn": {"kind": "native-mod"}, "jade_horizon": {"kind": "mod"}}
        for jei, jade, active in (("true", "true", True), ("false", "true", False),
                                  ("true", "false", False), (None, "true", False)):
            with self.subTest(jei=jei, jade=jade):
                state = f"mod.jade_horizon:{jade}\n"
                if jei:
                    state += f"mod.jei_hzn:{jei}\n"
                flags.write_bytes(state.encode())
                # The receipt continues to say JEI was withheld at install after a later approval.
                switches = TOOL["activation"](self.home, pins, {"held_off": ["JEI"]})
                result = dict(expected=2, mismatches={}, activation=switches,
                              defaults={"resource_packs_match": True})
                self.assertTrue(TOOL["ready"](result))
                self.assertEqual(TOOL["ready"](result, require_enabled=True), active)
                self.assertEqual(flags.read_bytes(), state.encode())

    def test_enabling_everything_cannot_hide_archive_or_resource_mismatches(self):
        result = dict(expected=1, activation=dict(enabled=1, native_disabled=[], content_disabled=[]),
                      defaults={"resource_packs_match": True}, mismatches={"test": {}})
        self.assertFalse(TOOL["ready"](result, require_enabled=True))
        result["mismatches"] = {}
        result["defaults"]["resource_selection"] = {"matches": False}
        self.assertFalse(TOOL["ready"](result, require_enabled=True))

    def test_upgrade_rejects_ambiguous_switches(self):
        for line in ("mod.test:true\nmod.test:false", "mod.unknown:true", "test:true", "mod.test:yes"):
            (self.home / "horizon-mods.txt").write_text(line)
            with self.subTest(line=line), self.assertRaisesRegex(ValueError, "activation flag"):
                TOOL["activation"](self.home, self.pins, {})

    def test_unchanged_version_old_bytes_and_old_ledger(self):
        self.assertEqual(self.check(), {})
        self.file.write_bytes(b"old")
        self.entry["checksum"] = "SHA-256:" + sha256(b"old").hexdigest()
        problem = self.check()["test"]
        self.assertTrue(problem["version_matches"])
        self.assertFalse(problem["ledger_matches"])
        self.assertEqual(problem["installed"], sha256(b"old").hexdigest())
        self.assertEqual(self.file.read_bytes(), b"old")

    def test_missing_or_edited_bytes_with_expected_ledger(self):
        self.file.unlink()
        self.assertIsNone(self.check()["test"]["installed"])
        self.file.write_bytes(b"local edit")
        self.assertTrue(self.check()["test"]["ledger_matches"])
        self.assertEqual(self.file.read_bytes(), b"local edit")

    def test_extra_archives_and_ambiguous_rows_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "one local"):
            TOOL["check_files"](self.home, [self.entry] * 2, self.pins)
        (self.home / "horizon-mods" / "old.hmod").write_bytes(b"unexpected")
        with self.assertRaisesRegex(ValueError, "Unexpected mod archives"):
            self.check()

    def test_do_not_follow_an_unexpected_ledger_path(self):
        self.entry["file"] = "../other.hmod"
        with self.assertRaisesRegex(ValueError, "Unexpected installation"):
            self.check()


class PanelsAuditTests(unittest.TestCase):
    def test_panels_use_the_trial_pair_and_apiary_metadata(self):
        root = Path(__file__).resolve().parents[1]
        trial = json.loads((root / "registry/max-submission.json").read_bytes())
        panels = trial["panels"]
        pins, metadata = TOOL["target_lock"]("panels")
        base = TOOL["TAB"]["metadata"]("apiary")
        self.assertEqual(metadata, base | {key: panels[key] for key in ("version", "sha256")})
        self.assertEqual(len(pins), 119)
        self.assertEqual(sum(pin["kind"] == "native-mod" for pin in pins.values()), 33)
        for project, row in panels["wasm"].items():
            self.assertEqual(pins[project], {"kind": "mod", "version": row["version"], "sha256": row["sha256"]})
            self.assertNotEqual(pins[project]["sha256"], trial["aligned"]["wasm"][project]["sha256"])

    def test_zoom_changes_only_the_zoom_archive_and_pack_identity(self):
        self.assertIn("zoom", TOOL["REVIEW_TARGETS"])
        old_pins, old_meta = TOOL["target_lock"]("inscriber")
        pins, metadata = TOOL["target_lock"]("zoom")
        self.assertEqual(len(pins), 119)
        self.assertEqual(old_pins.keys(), pins.keys())
        self.assertEqual({key for key in pins if pins[key] != old_pins[key]}, {"zoom"})
        self.assertEqual((pins["zoom"]["kind"], pins["zoom"]["version"]), ("mod", "3.1.0"))
        self.assertEqual(metadata["version"], "0.1.0-experimental.119.8.24")
        self.assertNotEqual(metadata["sha256"], old_meta["sha256"])
        self.assertEqual(metadata, old_meta | {key: metadata[key] for key in ("version", "sha256")})

    def test_panels_reject_a_fallback_pack_record_even_with_all_projects(self):
        pins, metadata = TOOL["target_lock"]("panels")
        with TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            home = root / "home"
            home.mkdir()
            record = {"id": TOOL["TAB"]["PACK_ID"], "version": "0.1.0-experimental.119.8.21",
                      "sha256": metadata["sha256"],
                      "mods": [f"{key} {pin['version']}" for key, pin in pins.items()]}
            (root / "pack.json").write_text(json.dumps(record), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, r"119\.8\.21 \(119 mods\), expected .*119\.8\.22"):
                TOOL["audit"](home, "panels")


if __name__ == "__main__":
    unittest.main()
