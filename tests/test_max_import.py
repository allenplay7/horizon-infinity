"""Exercise the Max maintainer smoke workflow without running a launcher."""
from hashlib import sha256, sha512
from io import BytesIO
import json
from pathlib import Path, PureWindowsPath
import runpy
from subprocess import CompletedProcess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch
from zipfile import ZipFile

TOOL = runpy.run_path(str(Path(__file__).resolve().parents[1] / "tools/max_import.py"))


class MaxDownloadPathTests(unittest.TestCase):
    def setUp(self):
        self.leaf = "infinity_expedition_mechanical-0.1.1-ae2qa.3.hmod"
        self.index = {"projects": [{"kind": "mod", "versions": [{"file": {"name": self.leaf}}]}]}

    def test_long_path_retry_and_new_install_match_the_current_trial(self):
        report = json.loads((Path(__file__).parent / "max-import-windows.json").read_bytes())
        candidate = TOOL["TAB"]["metadata"]("atlas-crusher")
        for key in ("version", "sha256", "base"):
            self.assertEqual(report[key], candidate[key])
        self.assertEqual((report["catalog"], report["interface"]), ("private", "CLI"))
        failure = report["observation"]
        self.assertEqual(failure["archive"], self.leaf)
        self.assertFalse(failure["registered_after_failure"])
        self.assertEqual((failure["stage"], failure["final_units"], failure["temporary_units"]), (46, 247, 260))
        self.assertEqual([(r["mode"], r["launcher"]) for r in report["runs"]],
                         [("retry", "0.2.179"), ("fresh", "0.2.180")])
        for row in report["runs"]:
            self.assertEqual((row["game_units"], row["verified"], row["enabled"], row["native_held"]),
                             (116, 119, 86, 33))
            self.assertFalse(row["selected_after_import"])
            self.assertTrue(row["selected_after_restart"] and row["pin_retained"])

    def test_temporary_file_can_exceed_the_limit_when_destination_fits(self):
        game = PureWindowsPath("C:/" + "a" * 108 + "/game")
        folder = game / "horizon-packs" / TOOL["PACK"] / "home/mod-browser/downloads/.tmpXXXXXX/step-46"
        self.assertEqual(len(str(folder / self.leaf)), 247)
        self.assertEqual(len(str(folder / f".{self.leaf}.XXXXXX.part")), 260)
        extended = TOOL["windows_game_path"](game, self.index)
        self.assertEqual(extended, "\\\\?\\" + str(game))
        self.assertEqual(TOOL["windows_game_path"](PureWindowsPath(extended), self.index), extended)

    def test_count_windows_code_units_and_allow_three_digit_steps(self):
        plain = PureWindowsPath("C:/" + "a" * 106 + "/game")
        pair = PureWindowsPath("C:/" + "a" * 105 + "\U0001f320/game")
        self.assertEqual(len(str(plain)), len(str(pair)))
        self.assertEqual(TOOL["windows_game_path"](plain, self.index), str(plain))
        self.assertEqual(TOOL["windows_game_path"](pair, self.index), "\\\\?\\" + str(pair))

    def test_short_game_and_network_paths_keep_their_spelling(self):
        for path in ("C:/Players/Max1838/game", "//test/share/" + "a" * 115):
            root = PureWindowsPath(path)
            self.assertEqual(TOOL["windows_game_path"](root, self.index), str(root))

    def test_same_folder_accepts_the_launcher_path_without_accepting_missing_locations(self):
        with TemporaryDirectory() as tmp:
            home = Path(tmp)
            other = Mock()
            other.resolve.return_value = Path(tmp) / "other-spelling"
            other.is_dir.return_value = True
            other.samefile.return_value = True
            self.assertTrue(TOOL["same_home"](other, home))
            other.samefile.assert_called_once_with(home)
            other.samefile.side_effect = FileNotFoundError()
            self.assertFalse(TOOL["same_home"](other, home))

    def test_reject_directory_mismatch_even_if_final_component_matches(self):
        with TemporaryDirectory() as tmp:
            left, right = (Path(tmp) / part / "home" for part in ("one", "two"))
            left.mkdir(parents=True)
            right.mkdir(parents=True)
            row = {"id": TOOL["INSTANCE"], "kind": "pack", "home": str(left)}
            with self.assertRaisesRegex(ValueError, "unexpected directory"):
                TOOL["installed_instance"]([row], right)


class MaxNightlyPinTests(unittest.TestCase):
    def test_pin_requires_a_new_reviewed_trial(self):
        for target, public, game in (("loot", "supplied", "supplied"), ("zoom", None, "supplied"),
                                     ("zoom", "supplied", None)):
            with self.assertRaisesRegex(ValueError, "--pin-nightly"):
                TOOL["smoke"](None, None, target, None, public_index=public, nightly=game, pin_nightly=True)

    def test_global_selection_cannot_stand_in_for_instance_pin(self):
        tag = TOOL["TAB"]["metadata"]("zoom")["base"]
        with TemporaryDirectory() as tmp:
            home = Path(tmp)
            instance = dict(id=TOOL["INSTANCE"], kind="pack", home=str(home), version=tag, selected=True)
            for pin in (None, "latest", "nightly-other"):
                with self.subTest(pin=pin), self.assertRaisesRegex(ValueError, "did not keep"):
                    TOOL["pin_import"](Mock(side_effect=[None, [dict(instance, pinned=pin)]]), home, tag)
            runner = Mock(side_effect=[None, [dict(instance, pinned=tag)]])
            self.assertEqual(TOOL["pin_import"](runner, home, tag), tag)
            self.assertEqual(runner.call_args_list[0].args, ("pin", "instance", "version", TOOL["INSTANCE"], tag))
            self.assertEqual(runner.call_args_list[1].args, ("pinned", "instance", "list"))


class NamespaceTests(unittest.TestCase):
    def test_aliases_do_not_override_a_mod_or_another_alias(self):
        check = TOOL["check_namespaces"]
        owners = {"functionalstorage": "functionalstorage", "harvest": "harvest"}
        with self.assertRaisesRegex(ValueError, "Namespace functionalstorage"):
            check(owners, "harvest", ["functionalstorage"])
        check(owners, "harvest", ["linked_kitchen"])
        with self.assertRaisesRegex(ValueError, "Namespace linked_kitchen"):
            check(owners, "functionalstorage", ["linked_kitchen"])
        self.assertEqual(owners["linked_kitchen"], "harvest")

    def test_malformed_aliases_fail(self):
        for extra in ("alias", [None], [""], {"name": "alias"}):
            with self.subTest(extra=extra), self.assertRaisesRegex(ValueError, "namespace list"):
                TOOL["check_namespaces"]({"one": "one"}, "one", extra)


class LocalArchiveFormatTests(unittest.TestCase):
    def setUp(self):
        self.fields = dict(horizon="a" * 40, mixins="b" * 40, game="26.4.1")
        self.row = dict(api="native-1/" + "a" * 40 + "/" + "b" * 40, game="26.4.1", version="1.0.0")

    def package(self, native=True):
        doc = 'id = "viewer"\nversion = "1.0.0"\napi = "0.2"\n'
        if native:
            doc += "[native]\n" + "".join(f'{k} = "{v}"\n' for k, v in self.fields.items())
        output = BytesIO()
        with ZipFile(output, "w") as archive:
            archive.writestr("horizon-mod.toml", doc)
        return output.getvalue()

    def wasm_package(self, *, made_for="a" * 40, body=b"sample"):
        output = BytesIO()
        with ZipFile(output, "w") as archive:
            archive.writestr("horizon-mod.toml", (
                'id = "viewer"\nversion = "1.0.0"\napi = "0.2"\n'
                f'[wasm]\nsha512 = "{sha512(b"sample").hexdigest()}"\n'
            ))
            archive.writestr("mod.wasm", body)
            if made_for is not None:
                archive.writestr("uses.json", json.dumps({"made_for": made_for}))
        return output.getvalue()

    def test_wasm_sdk_is_checked_against_build_not_selected_engine(self):
        check = TOOL["check_local_format"]
        row = dict(self.row, api="0.2", wasm={"sdk": "a" * 40})
        check("viewer", "mod", row, self.wasm_package())
        with self.assertRaisesRegex(ValueError, "WASM SDK differs"):
            check("viewer", "mod", row, self.wasm_package(made_for="b" * 40))
        # The same archive may have a legacy listing without an SDK.
        del row["wasm"]
        check("viewer", "mod", row, self.wasm_package())

    def test_wasm_row_needs_a_verifiable_guest(self):
        check = TOOL["check_local_format"]
        row = dict(self.row, api="0.2", wasm={"sdk": "a" * 40})
        for body in (self.package(False), self.wasm_package(made_for=None)):
            with self.assertRaisesRegex(ValueError, "WASM metadata"):
                check("viewer", "mod", row, body)
        with self.assertRaisesRegex(ValueError, "WASM payload"):
            check("viewer", "mod", row, self.wasm_package(body=b"changed"))
        for bad in (None, [], {}, {"sdk": "a397cae"}, {"sdk": "x" * 40}):
            with self.assertRaisesRegex(ValueError, "Invalid catalog WASM SDK"):
                check("viewer", "mod", dict(row, wasm=bad), self.wasm_package())

    def test_linked_guest_with_no_sdk_record_still_checks_the_wasm(self):
        check = TOOL["check_local_format"]
        row = dict(self.row, api="0.2", wasm={})
        check("viewer", "mod", row, self.wasm_package(made_for=None))
        with self.assertRaisesRegex(ValueError, "WASM metadata"):
            check("viewer", "mod", row, self.package(False))
        with self.assertRaisesRegex(ValueError, "WASM payload"):
            check("viewer", "mod", row, self.wasm_package(made_for=None, body=b"changed"))
        with self.assertRaisesRegex(ValueError, "Invalid catalog WASM SDK"):
            check("viewer", "mod", dict(row, wasm={"sdk": None}), self.wasm_package(made_for=None))

    def test_matching_native_and_data_rows(self):
        TOOL["check_local_format"]("viewer", "native-mod", self.row, self.package())
        TOOL["check_local_format"]("viewer", "mod", dict(self.row, api="0.2"), self.package(False))

    def test_same_archive_hash_cannot_hide_a_stale_native_api(self):
        for old in ("a", "b"):
            api = self.row["api"].replace(old * 40, "c" * 40)
            with self.subTest(api=api), self.assertRaisesRegex(ValueError, "format differs.*viewer"):
                TOOL["check_local_format"]("viewer", "native-mod", dict(self.row, api=api), self.package())

    def test_bad_kind_game_identity_and_incomplete_pins(self):
        for changes in (dict(version="1.0.1"), dict(game="26.3")):
            with self.assertRaises(ValueError):
                TOOL["check_local_format"]("viewer", "native-mod", dict(self.row, **changes), self.package())
        with self.assertRaisesRegex(ValueError, "kind"):
            TOOL["check_local_format"]("viewer", "mod", self.row, self.package())
        with self.assertRaisesRegex(ValueError, "ID or version"):
            TOOL["check_local_format"]("other", "native-mod", self.row, self.package())
        del self.fields["mixins"]
        with self.assertRaisesRegex(ValueError, "native format"):
            TOOL["check_local_format"]("viewer", "native-mod", self.row, self.package())


class ImportSmokeTests(unittest.TestCase):
    def test_launcher_receipts_separate_fresh_installs_from_pack_updates(self):
        report = json.loads((Path(__file__).parent / "max-launcher.json").read_bytes())
        self.assertEqual(report["public_listing"]["count"], 56)
        self.assertEqual({r["target"] for r in report["fresh"]}, {"loot", "placement", "station", "art"})
        for row in report["fresh"]:
            self.assertEqual(row["sha256"], TOOL["TAB"]["LOCK"][row["target"]]["sha256"])
            self.assertEqual(row["verified"], 119)
            self.assertEqual(row["enabled"], 86)
            self.assertEqual(row["held_native"], 33)
            self.assertEqual(row["verified_overrides_at_install"], 10 if row["target"] == "art" else 11)
            self.assertEqual(row["selection_checks"], 2)
            self.assertFalse(row["initially_selected"])
        upgraded = report["upgrade"]
        self.assertTrue(upgraded["same_instance"] and upgraded["save_marker_preserved"])
        self.assertEqual(upgraded["verified"], 119)
        self.assertEqual(sum(v == "matched" for v in upgraded["overrides"].values()), 6)
        self.assertEqual({k for k, v in upgraded["overrides"].items() if v == "absent"}, {
            "options.txt", "resourcepacks/elevator-chunkmap.zip", "resourcepacks/infinity-layers.zip",
            "resourcepacks/infinity-xnet.zip", "resourcepacks/infinity-items-0.1.0-rc.3.zip",
        })

    def test_art_survival_retains_the_five_items_and_two_crates(self):
        report = json.loads((Path(__file__).parent / "max-launcher.json").read_bytes())
        play = report["art_survival"]
        build = play["build"]
        self.assertEqual(build["version"], report["embedded_items"]["pack"])
        self.assertEqual(build["runtime"]["enabled_mods"], 119)
        self.assertEqual(build["embedded_assets_verified"], 15)
        self.assertFalse(play["legacy_item_zip"])
        self.assertEqual(play["world_zips"], 0)
        self.assertGreater(play["jade"]["title_pixels"], 0)
        self.assertEqual(play["jei_apples_transferred"], 9)
        items = {name.split("/")[1] + ":" + Path(name).stem: 1
                 for name in TOOL["TAB"]["LOCK"]["art"]["assets"] if name.endswith(".png")}
        self.assertEqual(len(items), 5)
        self.assertEqual(play["inventory_after_restart"], items | {"cratedelight:apple_crate": 2})

    def test_upgraded_max_gets_infinity_art_without_overwriting_options(self):
        report = json.loads((Path(__file__).parent / "max-launcher.json").read_bytes())
        test = report["embedded_items"]
        self.assertTrue(test["same_home"] and test["marker_ok"])
        self.assertEqual(test["sha256"], TOOL["TAB"]["LOCK"]["art"]["sha256"])
        self.assertEqual(test["verified"], 119)
        self.assertEqual(test["verified_art_files"], 15)
        self.assertEqual(test["preserved_hud"], 6)
        self.assertEqual(test["resource_zips"], 0)
        self.assertFalse(test["options"])
        self.assertFalse(test["native_build_started"])

    def test_station_transfer_feedback_matches_server_side_counts_after_fix(self):
        evidence = json.loads((Path(__file__).parent / "max-stations.json").read_bytes())
        baseline, fixed = evidence["trials"]
        self.assertEqual([baseline["target"], fixed["target"]], ["placement", "station"])
        self.assertNotEqual(baseline["build"]["engine"], fixed["build"]["engine"])
        self.assertEqual(len(evidence["cleared_placements"]), 6)
        for trial in (baseline, fixed):
            lock = TOOL["TAB"]
            build = trial["build"]
            self.assertEqual(trial["pack_sha256"], lock["LOCK"][trial["target"]]["sha256"])
            self.assertEqual(build["runtime"]["enabled_mods"], 119)
            self.assertEqual((build["compiled"], build["libraries"], build["excluded"]), (33, 35, []))
            self.assertTrue(build["dedicated"]["saved"])
            self.assertEqual(build["dedicated"]["mods"], 104)
            self.assertEqual(build["runtime"]["placements_verified"], 6)
            self.assertEqual(build["dedicated"]["placements_verified"], 6)
            self.assertEqual(trial["unresolved_placements"], evidence["prior_placement_warnings"] - 6)
            self.assertEqual(trial["jade_emerald_counts"], [0, 7])
            self.assertEqual(trial["decode_errors"], 0)
            self.assertEqual([(e["before"], e["after"], e["moved"]) for e in trial["transfers"]],
                             [(0, 8, 8), (64, 64, 0)])
        self.assertEqual([e["reported_success"] for e in baseline["transfers"]], [True, True])
        self.assertEqual([e["reported_success"] for e in fixed["transfers"]], [True, False])

    def test_override_audit_reports_every_gap_and_preserves_settings(self):
        archive = self.root / "defaults.hpack"
        with ZipFile(archive, "w") as pack:
            pack.writestr("horizon-modpack.toml", "id = 'example'")
            pack.writestr("overrides/options.txt", "pack")
            pack.writestr("overrides/resourcepacks/art.zip", b"art")
            pack.writestr("overrides/resourcepacks/models.zip", b"models")
        options = self.root / "options.txt"
        options.write_bytes(b"my settings")
        result = TOOL["TAB"]["override_differences"](self.root, archive.read_bytes())
        self.assertEqual(result, {"missing": ["resourcepacks/art.zip", "resourcepacks/models.zip"],
                                  "changed": ["options.txt"]})
        self.assertEqual(options.read_bytes(), b"my settings")
        with ZipFile(archive, "a") as pack:
            pack.writestr("overrides/../options.txt", "escape")
        with self.assertRaisesRegex(ValueError, "Unsafe Max override"):
            TOOL["TAB"]["override_differences"](self.root, archive.read_bytes())

    def setUp(self):
        workspace = TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        self.root = Path(workspace.name)
        self.launcher = self.root / "launcher"
        self.launcher.touch()
        self.output = self.root / "run"
        self.index = self.root / "registry.json"
        self.version = "0.1.0-experimental.119.7"
        self.pins = {}
        for kind, count in TOOL["COUNTS"].items():
            for number in range(count):
                self.pins[f"{kind.replace('-', '_')}_{number}"] = {
                    "version": "1.0.0", "sha256": "a" * 64, "kind": kind,
                }
        self.requires = [{"id": key, "version": pin["version"], "sha256": pin["sha256"]}
                         for key, pin in self.pins.items()]
        pack = self.root / "max.hpack"
        text = f'id = "{TOOL["PACK"]}"\nversion = "{self.version}"\n'
        for row in self.requires:
            text += "\n[[mods]]\n" + "".join(f'{key} = "{value}"\n' for key, value in row.items())
        with ZipFile(pack, "w") as archive:
            archive.writestr("horizon-modpack.toml", text)
        self.meta = {"version": self.version, "sha256": sha256(pack.read_bytes()).hexdigest()}
        projects = [{"id": key, "kind": pin["kind"], "versions": [
            {"version": pin["version"], "game": "26.4.1", "file": {"sha256": pin["sha256"]}},
        ]} for key, pin in self.pins.items()]
        projects.append({"id": TOOL["PACK"], "kind": "modpack", "versions": [{
            "version": self.version, "game": "26.4.1", "requires": self.requires,
            "file": {"sha256": self.meta["sha256"], "size": pack.stat().st_size, "url": pack.as_uri()},
        }]})
        self.catalog = {"schema": 1, "projects": projects, "revoked": []}
        self.index.write_text(json.dumps(self.catalog), encoding="utf-8")
        self.native = [key for key in self.pins if self.pins[key]["kind"] == "native-mod"]
        context = patch.dict(TOOL["TAB"], {
            "pins": lambda target: self.pins,
            "metadata": lambda target: self.meta,
            "verify_install": Mock(return_value={"verified": 119, "enabled": 86, "held_native": self.native}),
        })
        context.start()
        self.addCleanup(context.stop)

    def smoke(self, run):
        return TOOL["smoke"](self.launcher, self.index, "loot", self.output, run=run)

    def launcher_mock(self, *, appears=True, select=True, conflict=False):
        default = {"id": "horizon", "home": str(self.output / "game"), "kind": "default"}
        home = self.output / "game" / "horizon-packs" / TOOL["PACK"] / "home"
        pack = {"id": TOOL["INSTANCE"], "home": str(home), "kind": "pack"}
        installed = selected = False

        def execute(args, **kwargs):
            nonlocal installed, selected
            cmd = tuple(args[1:-1])
            self.assertEqual(args[-1], "--json")
            self.assertEqual(Path(kwargs["env"]["HORIZON_HOME"]), self.output / "game")
            self.assertEqual(Path(kwargs["env"]["HORIZON_MOD_INDEX"]), self.output / "index.json")
            self.assertEqual(Path(kwargs["env"]["HORIZON_LAUNCHER_HOME"]), self.output / "launcher")
            self.assertEqual(Path(kwargs["env"]["HORIZON_LAUNCHER_LOCATION_FILE"]), self.output / "location.json")
            if cmd == ("instance", "list"):
                rows = [dict(default, selected=not selected)]
                if installed:
                    rows.append(dict(pack, selected=selected))
            elif cmd == ("mods", "search", "--source", "horizon", "--kind", "modpack", "Horizon Infinity Max"):
                rows = [{"id": TOOL["PACK"]}]
            elif cmd == ("mods", "install", TOOL["PACK"], "--source", "horizon"):
                installed = appears
                if installed:
                    for key, pin in self.pins.items():
                        folder = home / ("horizon-mods" if pin["kind"] == "mod" else "horizon-native-mods")
                        folder.mkdir(parents=True, exist_ok=True)
                        manifest = f'id = "{key}"\n'
                        if key == "mod_0":
                            alias = "native_mod_0" if conflict else "related"
                            manifest += f'namespaces = ["{alias}"]\n'
                        with ZipFile(folder / f"{key}.hmod", "w") as archive:
                            archive.writestr("horizon-mod.toml", manifest)
                return CompletedProcess(args, 0, "100%", "")
            elif cmd == ("instance", "select", TOOL["INSTANCE"]):
                selected = select
                return CompletedProcess(args, 0, "", "")
            else:
                self.fail(f"Unexpected launcher call {cmd}")
            return CompletedProcess(args, 0, json.dumps(rows), "")

        return Mock(side_effect=execute)

    def test_current_trials_reject_changed_mod_bytes_and_wrong_sizes_before_install(self):
        project = self.catalog["projects"][0]
        key = project["id"]
        path = self.root / (key + ".hmod")
        payload = b"reviewed"
        digest = sha256(payload).hexdigest()
        self.pins[key]["sha256"] = digest
        next(row for row in self.requires if row["id"] == key)["sha256"] = digest
        file = project["versions"][0]["file"]
        file.update(url=path.as_uri(), sha256=digest)
        for target in TOOL["TAB"]["PREFLIGHT_TARGETS"]:
            for actual, size in ((b"modified", len(payload)), (payload, len(payload) + 1)):
                with self.subTest(target=target, actual=actual):
                    path.write_bytes(actual)
                    file["size"] = size
                    with self.assertRaisesRegex(ValueError, f"archive differs from the reviewed lock: {key}"):
                        TOOL["preflight"](self.catalog, target)

    def test_invalid_dependency_rules_fail_before_any_launcher_call(self):
        for rule in ("=2.0.0", "^2"):
            with self.subTest(rule=rule):
                row = self.catalog["projects"][0]["versions"][0]
                row["dependencies"] = [{"id": "mod_1", "version": rule, "sha256": ""}]
                self.index.write_text(json.dumps(self.catalog), encoding="utf-8")
                launch = Mock()
                with self.assertRaisesRegex(ValueError, "[Dd]ependency"):
                    self.smoke(launch)
                launch.assert_not_called()
                self.assertFalse(self.output.exists())

    def test_wrong_pack_archive_fails_before_any_launcher_call(self):
        (self.root / "max.hpack").write_bytes(b"unexpected")
        run = Mock()
        with self.assertRaisesRegex(ValueError, "Pack archive differs"):
            self.smoke(run)
        run.assert_not_called()

    def test_progress_100_is_not_an_install_receipt(self):
        launch = self.launcher_mock(appears=False)
        with self.assertRaisesRegex(ValueError, "newly registered"):
            self.smoke(launch)
        self.assertEqual((self.output / "install.stdout").read_text(), "100%")
        self.assertFalse(json.loads((self.output / "report.json").read_bytes())["ok"])

    def test_successful_exit_without_selection_fails(self):
        launch = self.launcher_mock(select=False)
        with self.assertRaisesRegex(ValueError, "select Max on attempt 1"):
            self.smoke(launch)

    def test_installed_namespace_collision_stops_before_selection(self):
        launch = self.launcher_mock(conflict=True)
        with self.assertRaisesRegex(ValueError, "Namespace native_mod_0"):
            self.smoke(launch)
        self.assertFalse(any(call.args[0][1:3] == ["instance", "select"] for call in launch.call_args_list))
        self.assertFalse(json.loads((self.output / "report.json").read_bytes())["ok"])

    def test_success_checks_two_selection_round_trips(self):
        launch = self.launcher_mock()
        result = self.smoke(launch)
        self.assertEqual((result["verified"], result["enabled"], len(result["held_native"])), (119, 86, 33))
        self.assertEqual(result["selection_checks"], 2)
        self.assertEqual(result["namespaces_verified"], 120)
        self.assertEqual(sum(call.args[0][1:3] == ["instance", "select"] for call in launch.call_args_list), 2)
        self.assertEqual(json.loads((self.output / "report.json").read_bytes()), result)


if __name__ == "__main__":
    unittest.main()
