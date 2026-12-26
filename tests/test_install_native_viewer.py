"""Test the native viewer opt-in without a launcher, network or native builds."""
from contextlib import redirect_stderr, redirect_stdout
import hashlib
from pathlib import Path
import io
import runpy
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
TOOL = runpy.run_path(str(ROOT / "tools/install.py"))
FLAGS = ("--native-jei", "--trust-native-code")


class InstallNativeViewerTests(unittest.TestCase):
    def test_cli_requires_opt_in_pair_and_full_outlands(self):
        for args in (FLAGS, ("--outlands", FLAGS[0]), ("--outlands", FLAGS[1]),
                     ("--outlands", "--bare", *FLAGS), ("--outlands", "--world-packs", *FLAGS)):
            with self.subTest(args=args), redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                TOOL["parse_args"](args)
        default = TOOL["parse_args"](["--outlands"])
        self.assertFalse(default.native_jei)
        args = TOOL["parse_args"](["--outlands", *FLAGS, "--no-small-structures", "--no-client-extras"])
        self.assertTrue(args.native_jei and args.trust_native_code)
        self.assertFalse(args.small_structures or args.client_extras)
        args = TOOL["parse_args"](["--outlands", "--world-packs", "--atm-structures", "local.jar", *FLAGS])
        self.assertTrue(args.native_jei)

    def test_delegation_and_clear_recovery_status(self):
        adapter = Mock()
        viewer = {
            "INSTALL": {"Launcher": Mock(return_value=adapter), "launcher_data_folder": lambda: Path("data")},
            "STOCK": "nightly",
            "change": Mock(return_value=Path("native")),
            "instance": Mock(return_value={"version": "nightly", "home": "new-profile"}),
            "validate": Mock(),
        }
        switch = TOOL["install_native_viewer"]
        loader = Mock(return_value=viewer)
        with patch.dict(switch.__globals__, {"runpy": SimpleNamespace(run_path=loader)}):
            self.assertEqual(switch("launcher.exe", "new"), Path("native"))
            viewer["INSTALL"]["Launcher"].assert_called_once_with(Path("launcher.exe"))
            viewer["change"].assert_called_once_with(adapter, Path("data/versions"), "new", None, True, True)
            viewer["change"].side_effect = subprocess.CalledProcessError(3, "native-build")
            with self.assertRaisesRegex(ValueError, "retains its verified WASM viewer"):
                switch("launcher.exe", "new")
            viewer["validate"].assert_called_once_with([Path("new-profile")], False)
            viewer["instance"].return_value["version"] = "partial-build"
            with self.assertRaisesRegex(ValueError, "Could not verify WASM recovery"):
                switch("launcher.exe", "new")
        self.assertEqual(Path(loader.call_args.args[0]).name, "outlands-viewer.py")

    def test_install_orders_native_viewer_after_staging_and_always_restores_selection(self):
        for mode in ("stock", "native", "failed"):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as temporary:
                self.exercise_install(Path(temporary), mode)

    def exercise_install(self, scratch, mode):
        events = []
        cache = scratch / "cache"
        cache.mkdir()
        stock_mod = b"fixture"
        (cache / "fixture.hmod").write_bytes(stock_mod)
        digest = lambda data: hashlib.sha256(data).hexdigest()
        paged = cache / "batched.hmod"
        paged.write_bytes(b"batched fixture")

        def stage_patches(args, downloads, pins):
            self.assertEqual(downloads, cache)
            self.assertEqual(pins, pin)
            events.append("verify viewer")
            return {"jei_horizon": (paged, digest(paged.read_bytes()))}

        pin = {"jei_horizon": {"sha256": digest(stock_mod), "url": "https://example.test/fixture.hmod"}}
        dist = scratch / "dist"
        dist.mkdir()
        with ZipFile(dist / "horizon-infinity-0.1.0-experimental.4.hpack", "w") as archive:
            archive.writestr("horizon-modpack.toml", f'[[mods]]\nid="jei_horizon"\nsha256="{digest(stock_mod)}"\n')
        home = scratch / "new-profile"
        existing = {"id": "existing", "name": "Existing", "home": str(scratch / "existing"), "selected": True}
        rows = [existing]

        def cli(_launcher, action, *values):
            events.append(action)
            if action == "list":
                return rows.copy()
            if action == "create":
                existing["selected"] = False
                rows.append({"id": "new", "name": values[0], "home": str(home), "selected": True})
            if action == "select":
                self.assertEqual(values, ("existing",))
                existing["selected"] = True

        def world_prepare(profile, *_args, **_kwargs):
            events.append("stage world")
            self.assertEqual(profile, home)
            self.assertEqual((home / "horizon-mods/batched.hmod").read_bytes(), b"batched fixture")
            self.assertFalse((home / "horizon-mods/fixture.hmod").exists())

        def extra_stage(profile, **_kwargs):
            self.assertEqual(profile, home)
            events.append("stage extras")
            return ["fixture"]

        def switch(launcher, ident):
            self.assertEqual((launcher, ident), ("unused-launcher", "new"))
            events.append("switch")
            if mode == "failed":
                raise ValueError("Native JEI failed; verified stock")
            return scratch / "native-build"

        world = Mock(side_effect=world_prepare)
        extras = Mock(side_effect=extra_stage)
        switcher = Mock(side_effect=switch)
        workers = {
            "outlands-world.py": {"preflight": Mock(return_value=(b"a", b"b")), "prepare": world},
            "outlands-compression.py": {"preflight": Mock(), "stage": Mock(side_effect=lambda *_: events.append("stage compression"))},
            "build-pack.py": {"digest": digest},
            "build-frontier.py": {"build": Mock(return_value=pin)},
            "generate-configs.py": {"seed_outlands": Mock(), "apply": Mock()},
            "stage-client-extras.py": {"read_lock": Mock(return_value={}), "verify_additions": Mock(), "stage": extras},
        }
        install = TOOL["install"]
        args = TOOL["parse_args"](["unused-launcher", "--outlands", *(FLAGS if mode != "stock" else ())])
        globals_ = {
            "root": scratch,
            "runpy": SimpleNamespace(run_path=lambda path: workers[Path(path).name]),
            "instance_cli": cli,
            "OPTIONS": {**TOOL["OPTIONS"], "stage_patches": stage_patches},
            "install_native_viewer": switcher,
        }
        with patch.dict(install.__globals__, globals_), patch.dict("os.environ", {"INFINITY_CACHE": str(cache)}):
            with redirect_stdout(io.StringIO()) as output:
                if mode == "failed":
                    with self.assertRaisesRegex(ValueError, "verified stock"):
                        install(args)
                else:
                    install(args)
        self.assertLess(events.index("verify viewer"), events.index("create"))
        self.assertTrue(existing["selected"])
        self.assertEqual(events[-1], "select")
        self.assertEqual(switcher.call_count, int(mode != "stock"))
        if mode != "stock":
            self.assertLess(events.index("stage world"), events.index("stage extras"))
            self.assertLess(events.index("stage extras"), events.index("stage compression"))
            self.assertLess(events.index("stage compression"), events.index("switch"))
        if mode == "failed":
            self.assertNotIn("installed:", output.getvalue())
            self.assertNotIn(" play ", output.getvalue())
        if mode == "native":
            self.assertIn("Verified native JEI", output.getvalue())


if __name__ == "__main__":
    unittest.main()
