import gzip
from hashlib import sha256
import json
from pathlib import Path
import runpy
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch


TOOLS = Path(__file__).resolve().parents[1] / "tools"
TOOL = runpy.run_path(str(TOOLS / "smoke-outlands.py"))
MAP_JOIN = b"wasm mod libchunkmap.so: chunkmap: map client joined (fixture)\n"
MAP_LOAD = b"wasm mod libchunkmap.so: chunkmap: map data folder worlds/sp_fixture\n"
MAP_READY = b"chunkmap: folder scan ready: 71 entries, 21 pages, longest 3 ms, 2 loose files left\n"
MAP_SAVE = b"chunkmap: saved 4 map regions on leaving in 68 ms (0 left in the journal)\n"


class OutlandsSmokeTests(unittest.TestCase):
    def test_recorded_terminal_install_and_reopen(self):
        report = json.loads((TOOLS.parent / "tests/outlands-ae2-smoke.json").read_bytes())
        self.assertTrue(report["ae2_terminal"])
        self.check_recorded_runs(report)

    def test_recorded_controls_upgrade_and_undo(self):
        for suffix in ("-v6", ""):
            with self.subTest(suffix=suffix):
                name = f"outlands-controls{suffix}"
                report = json.loads((TOOLS.parent / f"tests/{name}-smoke.json").read_bytes())
                self.assertTrue(report["ae2_controls"])
                self.check_recorded_runs(report)
                for field, path in (("ae2", name), ("jei", "jei-batches"), ("ae2_controls_undo", "workshop-terminal")):
                    pin = json.loads((TOOLS.parent / f"pack/{path}.json").read_bytes())
                    if field == "ae2_controls_undo":
                        pin = pin["ae2"]
                    self.assertEqual(report[field], {key: pin[key] for key in ("version", "sha256")})

    def check_recorded_runs(self, report):
        self.assertEqual(report["file_errors"], 0)
        self.assertEqual(report["build"], TOOL["BUILD"])
        self.assertEqual(report["world"], TOOL["WORLD"])
        self.assertEqual([run["stage"] for run in report["runs"]], ["fresh", "reopen"])
        for run in report["runs"]:
            self.assertFalse(run["failures"])
            self.assertTrue(run["saved"] and run["map_joined"])
            self.assertEqual(run["map_journal_left"], 0)
            self.assertEqual(run["wasm_counts"], [TOOL["WASM_COUNT"]])
            self.assertEqual(run["crafting"]["recipes"], 5588)
            self.assertEqual(run["crafting"]["slices"], 23)

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.game = self.root / TOOL["BUILD"]
        for resource in ("assets", "data", "worldgen"):
            (self.game / ".local/horizon-client/26.4.1" / resource).mkdir(parents=True)
        for file in ("horizon-client.exe", "horizon-wasm-std.wasm"):
            (self.game / file).touch()
        self.launch = self.game
        self.output = self.root / "results"
        self.check = Mock(return_value=[])
        self.install = Mock(side_effect=lambda home: home.mkdir())
        self.client = Mock(side_effect=self.fake_client)
        self.ready = b"JEI crafting ready: 5588 recipes, 23 slices, longest 4 ms\n"
        self.trap = False
        self.valid_save = True
        self.stage_names = []
        self.logs = None
        self.ae2_filename = "ae2_horizon-0.8.7-preview.12.1.hmod"
        self.terminal = {"file": self.ae2_filename, "version": "0.8.7-preview.12.1+infinity.4",
                         "sha256": sha256(b"terminal edition").hexdigest()}
        self.controls = {"file": self.ae2_filename, "version": "0.8.7-preview.12.1+infinity.7",
                         "sha256": sha256(b"controls edition").hexdigest()}
        self.jei = {"file": "jei_horizon-0.5.0+infinity.5.hmod", "version": "0.5.0+infinity.5",
                    "sha256": sha256(b"current viewer").hexdigest()}
        self.stock = {"version": "0.8.7-preview.12.1"}
        pins = {"pack/workshop-terminal.json": {"ae2": self.terminal},
                "pack/jei-batches.json": self.jei, "pack/pack.lock.json": {"ae2_horizon": self.stock}}
        self.repair = Mock(side_effect=self.repair_fixture)
        workers = {
            "outlands-viewer.py": runpy.run_path(str(TOOLS / "outlands-viewer.py")),
            "check-outlands.py": {"check": self.check, "read": pins.__getitem__},
            "check-session.py": runpy.run_path(str(TOOLS / "check-session.py")),
            "outlands-ae2.py": {"repair": self.repair, "_controls": self.controls_fixture},
        }
        patcher = patch.dict(TOOL["smoke"].__globals__, {
            "install_profile": self.install,
            "runpy": SimpleNamespace(run_path=lambda path: workers[Path(path).name]),
            "subprocess": SimpleNamespace(run=self.client, STDOUT=-2, TimeoutExpired=TimeoutError),
        })
        patcher.start()
        self.addCleanup(patcher.stop)

    def install_terminal_fixture(self, home, *, ae2_terminal):
        self.assertTrue(ae2_terminal)
        mods = home / "horizon-mods"
        mods.mkdir(parents=True)
        (mods / self.ae2_filename).write_bytes(b"terminal edition")
        (mods / self.jei["file"]).write_bytes(b"current viewer")

    def controls_fixture(self, stock):
        self.assertEqual(stock, self.stock)
        return self.controls

    def repair_fixture(self, homes, _cache, stock, *, controls, restore=False):
        self.assertTrue(controls)
        self.assertEqual(stock, self.stock)
        home, = homes
        active = home / "horizon-mods" / self.ae2_filename
        self.assertEqual(active.read_bytes(), b"controls edition" if restore else b"terminal edition")
        active.write_bytes(b"terminal edition" if restore else b"controls edition")
        return 1

    def fake_client(self, command, cwd, stdout, **_kwargs):
        stage = command[command.index("--smoke-report") + 1]
        self.stage_names.append(stage)
        self.assertEqual(command[0], str(self.launch.resolve() / "horizon-client.exe"))
        for key, expected in (("--world", "InfinityOutlandsPlus"), ("--world-frames", "1800"),
                              ("--seed", "4242"), ("--width", "960"), ("--height", "600"),
                              ("--render-distance", "4")):
            self.assertEqual(command[command.index(key) + 1], expected)
        save = cwd / "saves" / "InfinityOutlandsPlus" / "level.dat"
        if stage == "fresh.json":
            self.assertFalse(save.exists())
        else:
            self.assertTrue(save.exists())
        save.parent.mkdir(parents=True, exist_ok=True)
        # Unnamed root compound containing an empty Data compound.
        save.write_bytes(gzip.compress(b"\x0a\x00\x00\x0a\x00\x04Data\x00\x00")
                         if self.valid_save else b"invalid gzip")
        (cwd / stage).write_text(json.dumps({
            "chunks": 81, "meshed_sections": 1730, "frames": 1800, "generated": 81,
            "elapsed_seconds": 3.5, "error": None, "private_field": "not exported",
        }), encoding="utf-8")
        stdout.write(self.logs or (b"Horizon: wasm mods loaded (31): modules\n"
                                  + MAP_LOAD + MAP_JOIN + MAP_READY + MAP_SAVE))
        stdout.write(b"JEI crafting host read starting\n"
                     b"JEI crafting read: 5588 recipes, 8695998 bytes, host 44 ms, snapshot 3 ms\n")
        stdout.write(self.ready)
        if self.trap and stage == "fresh.json":
            stdout.write(b"wasm mod libjei_horizon.so stopped its group: Hook, epoch deadline: budget\n")
        return SimpleNamespace(returncode=0)

    def test_full_smoke_uses_same_temporary_profile_and_exports_only_evidence(self):
        self.assertEqual(TOOL["smoke"](self.game, self.output, self.root), 0)
        self.assertEqual(self.stage_names, ["fresh.json", "reopen.json"])
        home = self.install.call_args.args[0]
        self.assertFalse(home.exists())
        self.assertEqual([event.args for event in self.check.call_args_list], [(home,), (home,)])
        self.assertTrue(all(event.kwargs == {"require_defaults": True, "hud": True} for event in self.check.call_args_list))
        self.assertEqual({path.name for path in self.output.iterdir()}, {"fresh.log", "reopen.log", "results.json"})
        report = (self.output / "results.json").read_text(encoding="utf-8")
        self.assertNotIn("private_field", report)
        self.assertNotIn(str(self.root), report)
        self.assertNotIn("ae2_terminal", json.loads(report))
        for run in json.loads(report)["runs"]:
            self.assertTrue(run["saved"])
            self.assertEqual(run["map_scan"], {"entries": 71, "pages": 21, "peak_ms": 3, "loose_files": 2})
            self.assertEqual(run["map_journal_left"], 0)

    def test_ae2_terminal_staging_checks_both_runs_and_records_the_variant(self):
        self.install.side_effect = self.install_terminal_fixture
        self.assertEqual(TOOL["smoke"](self.game, self.output, self.root, ae2_terminal=True), 0)
        home = self.install.call_args.args[0]
        self.install.assert_called_once_with(home, ae2_terminal=True)
        self.assertEqual(self.stage_names, ["fresh.json", "reopen.json"])
        self.assertEqual([call.args for call in self.check.call_args_list], [(home,), (home,)])
        self.assertTrue(all(call.kwargs == {"require_defaults": True, "hud": True, "ae2_terminal": True}
                            for call in self.check.call_args_list))
        report = json.loads((self.output / "results.json").read_bytes())
        self.assertIs(report["ae2_terminal"], True)
        self.assertEqual(report["ae2"], {key: self.terminal[key] for key in ("version", "sha256")})
        self.repair.assert_not_called()

    def test_controls_stage_exact_editions_and_undo_on_the_same_profile(self):
        self.install.side_effect = self.install_terminal_fixture

        def launch(command, cwd, stdout, **kwargs):
            self.assertEqual((cwd / "horizon-mods" / self.ae2_filename).read_bytes(), b"controls edition")
            self.assertEqual((cwd / "horizon-mods" / self.jei["file"]).read_bytes(), b"current viewer")
            return self.fake_client(command, cwd, stdout, **kwargs)

        self.client.side_effect = launch
        with patch.dict("os.environ", INFINITY_CACHE=str(self.root / "cache")):
            self.assertEqual(TOOL["smoke"](self.game, self.output, self.root, ae2_controls=True), 0)
        home = self.install.call_args.args[0]
        self.install.assert_called_once_with(home, ae2_terminal=True)
        self.assertEqual(self.stage_names, ["fresh.json", "reopen.json"])
        self.assertEqual(self.repair.call_count, 2)
        for call in self.repair.call_args_list:
            self.assertEqual(call.args, ([home], self.root / "cache", self.stock))
            self.assertTrue(call.kwargs["controls"])
        self.assertFalse(self.repair.call_args_list[0].kwargs.get("restore", False))
        self.assertTrue(self.repair.call_args_list[1].kwargs["restore"])
        self.assertFalse(home.exists())
        for call in self.check.call_args_list:
            self.assertEqual(call.args, (home,))
            self.assertEqual(call.kwargs, {"require_defaults": True, "hud": True, "ae2_controls": True})
        report = json.loads((self.output / "results.json").read_bytes())
        self.assertIs(report["ae2_controls"], True)
        for key, pin in (("ae2", self.controls), ("jei", self.jei), ("ae2_controls_undo", self.terminal)):
            self.assertEqual(report[key], {field: pin[field] for field in ("version", "sha256")})

    def test_terminal_mode_rejects_the_same_filename_controls_build(self):
        def install(home, *, ae2_terminal):
            self.install_terminal_fixture(home, ae2_terminal=ae2_terminal)
            (home / "horizon-mods" / self.ae2_filename).write_bytes(b"controls edition")

        self.install.side_effect = install
        with self.assertRaisesRegex(ValueError, r"AE2 .*\+infinity\.4"):
            TOOL["smoke"](self.game, self.output, self.root, ae2_terminal=True)
        self.client.assert_not_called()
        self.repair.assert_not_called()

    def test_controls_rejects_changed_viewer_before_reopen_and_undoes_trial(self):
        self.install.side_effect = self.install_terminal_fixture

        def launch(command, cwd, stdout, **kwargs):
            result = self.fake_client(command, cwd, stdout, **kwargs)
            (cwd / "horizon-mods" / self.jei["file"]).write_bytes(b"unexpected viewer bytes")
            return result

        self.client.side_effect = launch
        with self.assertRaisesRegex(ValueError, r"JEI 0\.5\.0\+infinity\.5"):
            TOOL["smoke"](self.game, self.output, self.root, ae2_controls=True)
        self.assertEqual(self.stage_names, ["fresh.json"])
        self.assertTrue(self.repair.call_args.kwargs["restore"])

    def test_controls_rejects_an_undo_that_leaves_the_trial_installed(self):
        self.install.side_effect = self.install_terminal_fixture

        def repair(homes, cache, stock, *, controls, restore=False):
            if restore:
                return 1
            return self.repair_fixture(homes, cache, stock, controls=controls)

        self.repair.side_effect = repair
        with self.assertRaisesRegex(ValueError, r"AE2 .*\+infinity\.4"):
            TOOL["smoke"](self.game, self.output, self.root, ae2_controls=True)
        self.assertEqual(self.stage_names, ["fresh.json", "reopen.json"])
        self.assertFalse((self.output / "results.json").exists())

    def test_controls_refuses_native_viewer_before_staging(self):
        with self.assertRaisesRegex(ValueError, "WASM viewer trial"):
            TOOL["smoke"](self.game, self.output, self.root, native_tag="native-example", trust=True, ae2_controls=True)
        self.install.assert_not_called()
        self.client.assert_not_called()

    def test_ae2_terminal_preflight_failure_prevents_launch(self):
        self.install.side_effect = lambda home, *, ae2_terminal: home.mkdir()
        self.check.side_effect = ValueError("Expected the AE2 terminal patch, found registry AE2")
        with self.assertRaisesRegex(ValueError, "Expected the AE2 terminal patch"):
            TOOL["smoke"](self.game, self.output, self.root, ae2_terminal=True)
        self.client.assert_not_called()

    def test_main_passes_each_optional_ae2_flag_to_smoke(self):
        for name in ("ae2-terminal", "ae2-controls"):
            worker = Mock(return_value=0)
            with self.subTest(name=name), patch.object(sys, "argv", [
                "smoke-outlands.py", str(self.game), str(self.output), "--work-dir", str(self.root), "--" + name,
            ]), patch.dict(TOOL["main"].__globals__, smoke=worker):
                self.assertEqual(TOOL["main"](), 0)
            worker.assert_called_once_with(self.game, self.output, self.root, native_tag=None, trust=False,
                                           ae2_terminal=name == "ae2-terminal", ae2_controls=name == "ae2-controls")

    def test_solo_stage_detects_a_duplicate_read_even_when_the_index_finishes(self):
        self.ready = (b"JEI crafting host read starting\n"
                      b"JEI crafting read: 5588 recipes, 8695998 bytes, host 38 ms, snapshot 2 ms\n"
                      + self.ready)
        self.assertEqual(TOOL["smoke"](self.game, self.output, self.root), 1)
        for row in json.loads((self.output / "results.json").read_bytes())["runs"]:
            self.assertEqual(row["crafting"]["recipes"], 5588)
            self.assertIn("one JEI host read", row["failures"][0])

    def test_unfinished_reload_after_success_fails(self):
        self.ready += b"JEI crafting read: 5588 recipes, 8694504 bytes, host 55 ms, snapshot 3 ms\n"
        self.assertEqual(TOOL["smoke"](self.game, self.output, self.root), 1)
        for row in json.loads((self.output / "results.json").read_bytes())["runs"]:
            self.assertIsNone(row["crafting"])
            self.assertIn("5,588-recipe", row["failures"][0])

    def test_new_crafting_acquisition_invalidates_an_earlier_ready_message(self):
        log = self.root / "viewer.log"
        for tail in (b"JEI crafting host read starting\n",
                     b"JEI crafting unavailable until the next recipe update: Decode\n"):
            log.write_bytes(self.ready + tail)
            self.assertIsNone(TOOL["check_crafting"](log))
            log.write_bytes(self.ready + tail + self.ready)
            self.assertEqual(TOOL["check_crafting"](log)["recipes"], 5588)

    def test_incomplete_recipe_set_fails_even_if_the_client_saved(self):
        self.ready = self.ready.replace(b"5588", b"5586")
        self.assertEqual(TOOL["smoke"](self.game, self.output, self.root), 1)
        for row in json.loads((self.output / "results.json").read_bytes())["runs"]:
            self.assertEqual(row["crafting"], {"recipes": 5586, "slices": 23, "longest_ms": 4})
            self.assertIn("5,588-recipe", row["failures"][0])

    def test_zero_exit_trap_fails_but_preserves_reopen(self):
        self.trap = True
        self.assertEqual(TOOL["smoke"](self.game, self.output, self.root), 1)
        first, second = json.loads((self.output / "results.json").read_bytes())["runs"]
        self.assertIn("runtime diagnostic", first["failures"][0])
        self.assertEqual(second["failures"], [])

    def test_missing_map_wrong_count_and_logged_error(self):
        self.logs = b"Horizon: wasm mods loaded (30)\n[10:00:00] [Render thread/ERROR]: unexpected\n"
        self.assertEqual(TOOL["smoke"](self.game, self.output, self.root), 1)
        first, second = json.loads((self.output / "results.json").read_bytes())["runs"]
        self.assertEqual(first["failures"], second["failures"])
        self.assertEqual(len(first["failures"]), 5)

    def test_last_map_load_must_complete_and_save_on_leaving(self):
        start = b"Horizon: wasm mods loaded (31)\n" + MAP_LOAD + MAP_JOIN
        cases = (
            ("missing-scan", MAP_LOAD + MAP_JOIN + MAP_SAVE, "complete folder scan", None, 0),
            ("missing-save", MAP_LOAD + MAP_JOIN + MAP_READY, "save on leaving", 21, None),
            ("pending-save", MAP_LOAD + MAP_JOIN + MAP_READY + MAP_SAVE.replace(b"(0 ", b"(3 "),
             "3 region(s) left in the journal", 21, 3),
        )
        for name, ending, message, pages, left in cases:
            with self.subTest(name=name):
                self.logs = start + MAP_READY + MAP_SAVE + ending
                output = self.root / name
                self.assertEqual(TOOL["smoke"](self.game, output, self.root), 1)
                for row in json.loads((output / "results.json").read_bytes())["runs"]:
                    self.assertEqual(row["map_journal_left"], left)
                    self.assertEqual(row["map_scan"] and row["map_scan"]["pages"], pages)
                    self.assertTrue(any(message in failure for failure in row["failures"]))

    def test_terminal_map_scan_or_save_warnings_fail_even_after_clean_counters(self):
        log = self.root / "scan.log"
        for warning in (
            b"chunkmap: folder scan incomplete: 1 pages skipped\n",
            b'chunkmap: incomplete folder scan after retries: Other("fixture")\n',
            b"chunkmap: 1 map regions could not be saved\n",
        ):
            with self.subTest(warning=warning):
                log.write_bytes(MAP_LOAD + MAP_JOIN + warning + MAP_READY + MAP_SAVE)
                scan, left, failures = TOOL["check_map_scan"](log)
                self.assertEqual(scan["pages"], 21)
                self.assertEqual(left, 0)
                self.assertEqual(failures, ["Chunk Map reported an incomplete scan or save at line(s) 3"])

    def test_historical_audit_does_not_require_scan_telemetry(self):
        log = self.root / "historical.log"
        log.write_bytes(b"Horizon: wasm mods loaded (31)\n" + MAP_LOAD + MAP_JOIN + MAP_SAVE)
        classifier = runpy.run_path(str(TOOLS / "check-session.py"))
        self.assertEqual(TOOL["audit_log"](log, classifier["classify"], classifier["PREFIX"], 31),
                         ([31], True, [], {}))

    def test_native_checks_receipt_and_uses_base_resources(self):
        self.ready = b""
        self.launch = self.root / "native-0342a42-0123456789ab"
        self.launch.mkdir()
        (self.launch / "horizon-client.exe").touch()
        worker = {"verify": Mock(return_value=self.launch)}
        self.install.side_effect = lambda home, viewer, native: home.mkdir()
        self.logs = b"Horizon: wasm mods loaded (30): modules\n" + MAP_LOAD + MAP_JOIN + MAP_READY + MAP_SAVE
        original = TOOL["smoke"].__globals__["runpy"].run_path
        loader = lambda p: worker if Path(p).name == "outlands-viewer.py" else original(p)
        with patch.object(TOOL["smoke"].__globals__["runpy"], "run_path", loader):
            result = TOOL["smoke"](self.game, self.output, self.root, native_tag=self.launch.name, trust=True)
        self.assertEqual(result, 0)
        worker["verify"].assert_called_once_with(self.game.parent, self.launch.name)
        self.assertEqual(self.install.call_args.args[1:], (worker, self.launch))
        for call in self.client.call_args_list:
            cmd = call.args[0]
            self.assertEqual(Path(cmd[cmd.index("--resources") + 1]), self.game / ".local/horizon-client/26.4.1")
        self.assertTrue(all(c.kwargs.get("native_jei") for c in self.check.call_args_list))

    def test_native_requires_both_settings_and_valid_receipt(self):
        for tag, trust in [("invalid", False), (None, True), ("invalid", True)]:
            with self.assertRaises(ValueError):
                TOOL["smoke"](self.game, self.output, self.root, native_tag=tag, trust=trust)
        self.assertFalse(self.output.exists())
        self.client.assert_not_called()

    def test_reports_reviewed_notices_and_fails_on_unresolved_feature(self):
        self.logs = (b"Horizon: wasm mods loaded (31): modules\n"
                     b"wasm mod libchunkmap.so: chunkmap: map client joined (fixture)\n"
                     b"Horizon: mod silentgems: data/silentgems/worldgen/configured_feature/overworld/ruby_ore.json: "
                     b"not read: the world generator does not read this file from mods\n"
                     b"Horizon: silentgems:overworld/ruby_ore: unknown feature reference silentgems:overworld/ruby_ore\n")
        self.assertEqual(TOOL["smoke"](self.game, self.output, self.root), 1)
        for row in json.loads((self.output / "results.json").read_bytes())["runs"]:
            self.assertEqual(row["notices"], {"silentgems-source": 1})
            self.assertIn("line(s) 4", row["failures"][0])

    def test_dropped_leave_is_only_a_notice_after_clean_map_shutdown(self):
        start = b"Horizon: wasm mods loaded (31)\n" + MAP_LOAD + MAP_JOIN + MAP_READY
        leave = b"Horizon: conn 1's leave was dropped; the hub keeps its guest until a duplicate login replaces it\n"
        self.logs = start + leave
        self.assertEqual(TOOL["smoke"](self.game, self.output, self.root), 1)
        self.logs = start + MAP_SAVE + leave
        done = self.root / "shutdown"
        self.assertEqual(TOOL["smoke"](self.game, done, self.root), 0)
        for row in json.loads((done / "results.json").read_bytes())["runs"]:
            self.assertEqual(row["notices"], {"late-leave-on-shutdown": 1})

    def test_changed_worldgen_counts_fail_but_repeated_loads_are_not_summed(self):
        msg = b"Horizon: data pack worldgen: file/nullscape.zip: worldgen: 2 files the generator does not read\n"
        self.logs = (b"Horizon: wasm mods loaded (31): modules\n"
                     b"wasm mod libchunkmap.so: chunkmap: map client joined (fixture)\n"
                     + msg * 2 + msg.replace(b"2 files", b"3 files"))
        self.assertEqual(TOOL["smoke"](self.game, self.output, self.root), 1)
        for row in json.loads((self.output / "results.json").read_bytes())["runs"]:
            self.assertEqual(row["notices"], {"unread:nullscape/worldgen": 2})
            self.assertIn("line(s) 5", row["failures"][0])

    def test_invalid_save_or_install_prevents_further_launch(self):
        self.valid_save = False
        self.assertEqual(TOOL["smoke"](self.game, self.output, self.root), 1)
        self.assertEqual(self.stage_names, ["fresh.json"])
        self.check.return_value = ["Corrupt pin"]
        with self.assertRaisesRegex(ValueError, "failed verification"):
            TOOL["smoke"](self.game, self.root / "new-output", self.root)
        self.client.assert_called_once()

    def test_requires_new_results_directory(self):
        self.output.mkdir()
        with self.assertRaises(FileExistsError):
            TOOL["smoke"](self.game, self.output, self.root)
        self.install.assert_not_called()
        self.client.assert_not_called()

    def test_installer_injects_launcher_into_actual_function_globals(self):
        module = runpy.run_path(str(TOOLS / "install.py"))
        calls = []
        home = self.root / "unused-home"

        def install(args):
            calls.append(args)
            cli = install.__globals__["instance_cli"]
            self.assertEqual(cli("unused-launcher", "list")[0]["selected"], True)
            cli("unused-launcher", "create", "Outlands")
            cli("unused-launcher", "version", "smoke", TOOL["BUILD"])
            self.assertEqual(cli("unused-launcher", "list")[1]["home"], str(home))
            cli("unused-launcher", "select", "original")
            self.assertTrue(cli("unused-launcher", "list")[0]["selected"])

        with patch.dict(TOOL["install_profile"].__globals__, {
            "runpy": SimpleNamespace(run_path=lambda _: {**module, "install": install}),
        }):
            TOOL["install_profile"](home)
            TOOL["install_profile"](home, ae2_terminal=True)
        args = calls[0]
        self.assertEqual(args.launcher, "unused-launcher")
        self.assertTrue(args.small_structures and args.client_extras and args.outlands)
        self.assertFalse(args.ae2_terminal)
        self.assertTrue(calls[1].ae2_terminal)


if __name__ == "__main__":
    unittest.main()
