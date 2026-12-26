import gzip
import json
from pathlib import Path
import runpy
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch


TOOLS = Path(__file__).resolve().parents[1] / "tools"
TOOL = runpy.run_path(str(TOOLS / "smoke-outlands.py"))


class OutlandsSmokeTests(unittest.TestCase):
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
        workers = {
            "outlands-viewer.py": runpy.run_path(str(TOOLS / "outlands-viewer.py")),
            "check-outlands.py": {"check": self.check},
            "check-session.py": runpy.run_path(str(TOOLS / "check-session.py")),
        }
        patcher = patch.dict(TOOL["smoke"].__globals__, {
            "install_profile": self.install,
            "runpy": SimpleNamespace(run_path=lambda path: workers[Path(path).name]),
            "subprocess": SimpleNamespace(run=self.client, STDOUT=-2, TimeoutExpired=TimeoutError),
        })
        patcher.start()
        self.addCleanup(patcher.stop)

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
        stdout.write(self.logs or (
            b"Horizon: wasm mods loaded (31): modules\n"
            b"wasm mod libchunkmap.so: chunkmap: map client joined (fixture)\n"
        ))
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
        self.assertTrue(all(run["saved"] for run in json.loads(report)["runs"]))

    def test_unfinished_reload_after_success_fails(self):
        self.ready += b"JEI crafting read: 5588 recipes, 8694504 bytes, host 55 ms, snapshot 3 ms\n"
        self.assertEqual(TOOL["smoke"](self.game, self.output, self.root), 1)
        for row in json.loads((self.output / "results.json").read_bytes())["runs"]:
            self.assertIsNone(row["crafting"])
            self.assertIn("5,588-recipe", row["failures"][0])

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
        self.assertEqual(len(first["failures"]), 3)

    def test_native_checks_receipt_and_uses_base_resources(self):
        self.ready = b""
        self.launch = self.root / "native-0342a42-0123456789ab"
        self.launch.mkdir()
        (self.launch / "horizon-client.exe").touch()
        worker = {"verify": Mock(return_value=self.launch)}
        self.install.side_effect = lambda home, viewer, native: home.mkdir()
        self.logs = (b"Horizon: wasm mods loaded (30): modules\n"
                     b"wasm mod libchunkmap.so: chunkmap: map client joined (fixture)\n")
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
        start = b"Horizon: wasm mods loaded (31)\nchunkmap: map client joined (fixture)\n"
        leave = b"Horizon: conn 1's leave was dropped; the hub keeps its guest until a duplicate login replaces it\n"
        saved = b"chunkmap: saved 4 map regions on leaving in 68 ms (0 left in the journal)\n"
        self.logs = start + leave
        self.assertEqual(TOOL["smoke"](self.game, self.output, self.root), 1)
        self.logs = start + saved + leave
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
        args = calls[0]
        self.assertEqual(args.launcher, "unused-launcher")
        self.assertTrue(args.small_structures and args.client_extras and args.outlands)


if __name__ == "__main__":
    unittest.main()
