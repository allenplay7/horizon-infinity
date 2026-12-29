"""Check launcher receipts and the five stock content replacements on Nightly a397cae."""
import json
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch


ROOT = Path(__file__).resolve().parents[1]
IMPORT = runpy.run_path(str(ROOT / "tools/max_import.py"))
TAB = IMPORT["TAB"]
TARGET = "official-five"
TAG = TAB["metadata"](TARGET)["base"]
RUN = json.loads(Path(__file__).with_name("max-official-five.json").read_bytes())
PORTS = {"clickthrough", "clumps", "item_scroller", "nismos_better_double_doors", "right_click_crops"}


class NightlyImport(unittest.TestCase):
    def test_no_install_on_an_unprepared_profile(self):
        command = Mock()
        with self.assertRaisesRegex(ValueError, "--nightly"):
            IMPORT["smoke"]("unused", "index", TARGET, "output", run=command)
        command.assert_not_called()
        error = RUN["cold_no_game"]
        self.assertEqual(error["search"], "Works")
        self.assertIn("ClickThrough", error["error"])
        self.assertNotIn(IMPORT["INSTANCE"], error["instances"])
        retry = RUN["retry_after_nightly"]
        self.assertEqual(retry["game"], TAG)
        self.assertFalse(retry["first_registered"])
        self.assertEqual(retry["after_refresh"], dict(instances=1, verified=119, enabled=86,
                                                       held_native=33, selected=False))

    def test_selection_must_survive_a_new_process(self):
        selected = {"selected_version": TAG}
        for installed, written, retained in [(False, selected, selected), (True, {}, selected),
                                             (True, selected, {}), (True, selected, selected)]:
            command = Mock(side_effect=[[dict(tag=TAG, installed=installed)], written, retained])
            if installed and written and retained:
                IMPORT["select_nightly"](command, TAG)
                self.assertEqual([c.args[1:] for c in command.call_args_list],
                                 [("versions",), ("settings", "selected-version", TAG), ("settings",)])
            else:
                with self.assertRaisesRegex(ValueError, "Nightly"):
                    IMPORT["select_nightly"](command, TAG)

    def test_only_known_game_files_are_staged(self):
        with TemporaryDirectory() as tmp:
            src = Path(tmp) / TAG
            dest = Path(tmp) / "qa"
            src.mkdir()
            (src / ".installed").touch()
            with self.assertRaisesRegex(ValueError, "installed Horizon release"):
                IMPORT["stage_nightly"](src, dest, TAG)
            (src / "horizon-client.exe").write_bytes(b"release")
            (src / "settings.json").touch()
            with self.assertRaisesRegex(ValueError, "installed Horizon release"):
                IMPORT["stage_nightly"](src, dest, "another-version")
            with patch.object(Path, "hardlink_to", side_effect=OSError):
                IMPORT["stage_nightly"](src, dest, TAG)
            files = dest / "versions" / TAG
            self.assertEqual({p.name for p in files.iterdir()}, {".installed", "horizon-client.exe"})
            self.assertEqual((files / "horizon-client.exe").read_bytes(), b"release")
            self.assertFalse((src / ".installed").samefile(files / ".installed"))


class PublicReleases(unittest.TestCase):
    def test_exactly_five_content_archives_change(self):
        old, new = TAB["pins"]("grid"), TAB["pins"](TARGET)
        self.assertEqual(old.keys(), new.keys())
        self.assertEqual(len(new), 119)
        self.assertEqual({k for k in old if old[k] != new[k]}, PORTS)
        self.assertEqual(TAB["native_sources"]("grid"), TAB["native_sources"](TARGET))
        audit = RUN["archive_audit"]
        self.assertTrue(audit["target_loads_by_use"])
        self.assertEqual(audit["ports"].keys(), PORTS)
        for key, port in audit["ports"].items():
            self.assertEqual(port["private_sha256"], old[key]["sha256"])
            self.assertEqual(new[key], dict(sha256=port["sha256"], version=port["version"], kind="mod"))
            self.assertTrue(port["all_denied_imports_reported_unused"])
            self.assertEqual(port["runtime_source_changes"], [])
            self.assertEqual(port["capabilities"], ["registries"])
        self.assertEqual({k for k, v in audit["ports"].items() if v["package_signature_verified"]},
                         {"clickthrough", "item_scroller", "right_click_crops"})

    def test_rejects_unrelated_releases(self):
        delta = TAB["LOCK"][TARGET]["replace"]
        with patch.dict(delta["clickthrough"], version="7.0"):
            with self.assertRaisesRegex(ValueError, "five original WASM"):
                TAB["pins"](TARGET)

    def test_stock_windows_and_persisted_cli_instance(self):
        ui = RUN["stock_ui"]
        self.assertEqual(ui["sha256"], TAB["metadata"](TARGET)["sha256"])
        self.assertFalse(ui["desktop_clicks"])
        self.assertEqual(set(ui["theme_flags"]), {"glass", "blocky"})
        for row in ui["theme_flags"].values():
            for flag in ("record_at_100", "home_selected", "sidebar_handler", "selected_in_stock_cli"):
                self.assertIs(row[flag], True)
            self.assertEqual((row["verified"], row["enabled"], row["held_native"]), (119, 86, 33))
            self.assertEqual((row["public_downloads"], row["publisher_signatures"]), (89, 11))
            self.assertEqual(row["selected_version"], TAG)
        for key in ("stock_cached_cli", "stock_public_cli"):
            cli = RUN[key]
            self.assertEqual(cli["sha256"], ui["sha256"])
            self.assertEqual((cli["selected_version"], cli["selection_checks"]), (TAG, 2))
            self.assertEqual((cli["verified"], cli["enabled"], len(cli["held_native"])), (119, 86, 33))

    def test_disabled_jade_and_saved_state_survive_upgrade(self):
        row = RUN["upgrade"]
        self.assertTrue(row["selected"] and row["jade_disabled"])
        self.assertTrue(row["preserved"]["saves/upgrade-marker/keep.txt"])
        self.assertTrue(all(row["preserved"].values()))
        self.assertFalse(row["native_consent_written"])
        self.assertEqual((row["enabled_after"], row["native_held"]), (85, 33))
        self.assertEqual((row["archive_count"], row["old_active_versions_remaining"]), (119, 0))
        self.assertEqual(row["changed"].keys(), PORTS)
        for key, versions in row["changed"].items():
            self.assertEqual(versions["before"], TAB["pins"]("grid")[key])
            self.assertEqual(versions["after"], TAB["pins"](TARGET)[key])

    def test_controls_and_saved_survival_state(self):
        client = RUN["client"]
        self.assertEqual((client["base"], client["compiled"], client["excluded"]), (TAG, 33, []))
        self.assertEqual(client["runtime"]["enabled_mods"], 119)
        self.assertEqual(client["runtime"]["registrations"]["bound"], 98)
        self.assertEqual(client["runtime"]["recipe_viewer"], "jei_hzn")
        self.assertEqual(client["runtime"]["tooltip"], "jade_horizon")
        solo = RUN["solo"]
        self.assertEqual(solo["exit"], 0)
        self.assertEqual(solo["doors"], dict(control=[True, False], paired=[True, True]))
        self.assertEqual(solo["crops"]["block"], "minecraft:wheat[age=0]")
        self.assertEqual(solo["clickthrough"], dict(sneak="playing", normal="container", title="Chest"))
        full, moved = dict(chest=4, held=0), dict(chest=3, held=1)
        self.assertEqual(solo["scroller"], dict(off=[full, full], on=[full, moved]))
        clumps = solo["clumps"]
        self.assertEqual(clumps["merged"], [sum(clumps["spawned"])])
        self.assertEqual((clumps["xp"], clumps["remaining"]), ([0, 5], 0))
        saved = solo["saved"]
        self.assertEqual(saved["xp_total"], clumps["xp"][1])
        self.assertEqual(saved["chest_items"], {"minecraft:stone": 3})
        self.assertEqual(saved["inventory"], {"minecraft:stone": 1, "minecraft:wheat": 1,
                                              "minecraft:wheat_seeds": 3})


if __name__ == "__main__":
    unittest.main()
