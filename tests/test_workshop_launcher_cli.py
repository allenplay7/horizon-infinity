"""Offline CLI and file publication checks for the Workshop launcher path."""

from contextlib import redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch


ROOT = Path(__file__).resolve().parents[1]
PARSE = runpy.run_path(str(ROOT / "tools/install.py"))["parse_args"]
WORKSHOP = runpy.run_path(str(ROOT / "tools/install-workshop.py"))


class WorkshopLauncherCliTests(unittest.TestCase):
    def test_check_identifies_installed_job_controls_even_with_native_options(self):
        pair = WORKSHOP["PAIR"]
        stock = pair["read"]("pack/workshop-terminal.json")["ae2"]
        with TemporaryDirectory() as directory:
            home = Path(directory)
            root = home / "Workshop"
            root.mkdir()
            sources = {rule["MOD"]: rule["CANDIDATE"] for rule in (WORKSHOP["SEEDS"], WORKSHOP["QUARRY"])}
            (root / "combined.json").write_text(json.dumps({"native_sources": sources}))
            native = {"launcher_data_folder": lambda: home, "Launcher": Mock()}
            installed = {"home": str(home), "version": "temporary"}
            for pin, label, mode, name in (
                (stock, "standard", "--check-workshop", WORKSHOP["NAME"]),
                (pair["controls_pin"](stock), "job controls", "--check-workshop", WORKSHOP["NAME"]),
                (stock, "standard", "--check-max", WORKSHOP["MAX_NAME"]),
            ):
                options = PARSE(["fixture-launcher.exe", mode])
                record = {side: {"ae2_horizon": pin["sha256"]} for side in pair["SIDES"]}
                silver = pair["read"]("pack/workshop-silver.json")
                current = label == "standard"
                record["world"] = {silver["file"]: silver["sha256" if current else "silver_anchors"]}
                (root / pair["RECEIPT"]).write_text(json.dumps(record))
                out = io.StringIO()
                with patch.dict(WORKSHOP["main"].__globals__, NATIVE=native, install=Mock(return_value=installed)):
                    with redirect_stdout(out):
                        WORKSHOP["main"](options)
                self.assertIn(f"Workshop AE2 {pin['version']} ({label})", out.getvalue())
                expected = "installed." if current else "missing. Run the Workshop repair"
                self.assertIn("Workshop salt ore tag " + expected, out.getvalue())
                self.assertIn("extra seeds disabled", out.getvalue())
                self.assertIn("verified output rollback", out.getvalue())
                self.assertIn(f'play --instance "{name}" --version "temporary"', out.getvalue())

    def test_max_installs_reviewed_variants_and_check_needs_no_trust_or_build_inputs(self):
        args = PARSE(["fixture-launcher.exe", "--max", "--trust-native-code",
                      "--sdk", "sdk folder", "--reuse-structures", "world packs"])
        self.assertTrue(args.max and args.workshop and args.outlands and args.trust_native_code)
        self.assertTrue(args.atm_seeds and args.safe_quarry)
        self.assertFalse(args.check_max or args.check_workshop)
        self.assertIsNone(args.mek_upgrades)
        self.assertEqual(args.sdk, Path("sdk folder"))
        self.assertEqual(args.reuse_structures, Path("world packs"))
        args = PARSE(["--check-max"])
        self.assertTrue(args.check_max and args.check_workshop and args.outlands)
        self.assertFalse(args.max or args.workshop or args.trust_native_code or args.atm_seeds or args.safe_quarry)

    def test_max_rejects_conflicting_modes_and_variant_overrides(self):
        install = ("--max", "--trust-native-code")
        cases = (
            ("--max",), (*install, "--check-max"), (*install, "--workshop"), (*install, "--check-workshop"),
            ("--check-max", "--workshop"), ("--check-max", "--check-workshop"),
            (*install, "--mek-upgrades", "other.zip"), ("--check-max", "--mek-upgrades", "other.zip"),
            (*install, "--frontier"), (*install, "--no-expedition"), ("--check-max", "--sdk", "sdk"),
            ("--check-max", "--trust-native-code"), ("--check-max", "--safe-quarry"), ("--check-max", "--atm-seeds"),
        )
        for flags in cases:
            with self.subTest(flags=flags), redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as error:
                PARSE(flags)
            self.assertEqual(error.exception.code, 2)

    def test_workshop_install_and_check_are_distinct_explicit_modes(self):
        for prefix in ([], ["--outlands"]):
            with self.subTest(prefix=prefix):
                args = PARSE(["fixture-launcher.exe", *prefix, "--workshop", "--trust-native-code",
                              "--sdk", "sdk folder", "--reuse-structures", "world packs"])
                self.assertTrue(args.outlands and args.workshop and args.trust_native_code)
                self.assertFalse(args.check_workshop or args.native_jei)
                self.assertEqual(args.launcher, "fixture-launcher.exe")
                self.assertEqual(args.sdk, Path("sdk folder"))
                self.assertEqual(args.reuse_structures, Path("world packs"))
        args = PARSE(["--workshop", "--trust-native-code", "--atm-structures", "local.jar"])
        self.assertEqual(args.atm_structures, Path("local.jar"))
        args = PARSE(["--check-workshop"])
        self.assertTrue(args.outlands and args.check_workshop)
        self.assertFalse(args.workshop or args.native_jei or args.trust_native_code)

    def test_refuses_invalid_workshop_flag_combinations(self):
        install = ("--workshop", "--trust-native-code")
        cases = (
            ("--workshop",), ("--check-workshop", "--trust-native-code"), (*install, "--check-workshop"),
            ("--sdk", "sdk"), ("--outlands", "--reuse-structures", "packs"),
            ("--check-workshop", "--sdk", "sdk"), ("--check-workshop", "--reuse-structures", "packs"),
            ("--check-workshop", "--atm-structures", "local.jar"),
            (*install, "--reuse-structures", "packs", "--atm-structures", "local.jar"),
            *((*install, flag) for flag in ("--frontier", "--expanded", "--bare", "--world-packs", "--native-jei",
                                           "--stock-jei", "--stock-storage", "--stock-waila", "--stock-map",
                                           "--no-expedition", "--no-compression", "--small-structures",
                                           "--client-extras")),
        )
        for flags in cases:
            with self.subTest(flags=flags), redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as error:
                PARSE(flags)
            self.assertEqual(error.exception.code, 2)

    def test_regular_outlands_and_native_jei_stay_separate(self):
        args = PARSE(["--outlands", "--stock-jei", "--no-expedition"])
        self.assertTrue(args.outlands and args.stock_jei)
        self.assertFalse(args.expedition or args.workshop or args.check_workshop)
        args = PARSE(["--outlands", "--native-jei", "--trust-native-code"])
        self.assertTrue(args.native_jei and args.trust_native_code)
        self.assertFalse(args.workshop or args.check_workshop)


class WorkshopPublisherTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.home = self.root / "new-instance"
        self.home.mkdir()
        self.previous = self.root / "previous"
        self.previous.mkdir()
        self.before = [{"name": "Previous", "id": "previous", "home": str(self.previous)}]
        self.instance = {"name": WORKSHOP["NAME"], "id": "new", "home": str(self.home)}
        self.stage = self.root / "stage"
        self.client = self.stage / "client"
        self.server = self.stage / "server"
        for path in (self.client / "horizon-mods", self.server):
            path.mkdir(parents=True)
        self.options = b'\xef\xbb\xbfsoundCategory_master:0.4\r\nresourcePacks:["old"]\r\nchatOpacity:0.7\r\n'
        self.client_options = b'resourcePacks:["workshop"]\nshowSubtitles:true\n'
        self.merged = b'soundCategory_master:0.4\nchatOpacity:0.7\n' + self.client_options
        (self.home / "options.txt").write_bytes(self.options)
        (self.home / "horizon-player.txt").write_bytes(b"Private player fixture")
        (self.client / "options.txt").write_bytes(self.client_options)
        (self.client / "horizon-mods/example.hmod").write_bytes(b"client file")
        (self.server / "server.toml").write_bytes(b"server settings")
        (self.stage / "workshop-outlands.json").write_bytes(b"receipt")
        self.extra = self.home / WORKSHOP["EXTRA"]

    def test_fresh_home_allows_preferences_but_refuses_old_identity_or_files(self):
        check = WORKSHOP["fresh_home"]
        self.assertEqual(check(self.instance, self.before), self.home)
        for changed in ({"id": "previous"}, {"home": str(self.previous)}, {"name": "wrong"}):
            with self.subTest(changed=changed), self.assertRaisesRegex(ValueError, "new Workshop instance"):
                check(self.instance | changed, self.before)
        for name in ("horizon-mods", "Workshop", "untouched.txt"):
            path = self.home / name
            path.touch()
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "Unexpected existing Workshop file"):
                check(self.instance, self.before)
            path.unlink()

    def test_fresh_home_refuses_redirected_home_or_preferences(self):
        check = WORKSHOP["fresh_home"]
        alias = self.root / "alias"
        try:
            alias.symlink_to(self.home, target_is_directory=True)
        except OSError as error:
            self.skipTest(f"Directory symlinks unavailable: {error}")
        with self.assertRaisesRegex(ValueError, "redirected path"):
            check(self.instance | {"home": str(alias)}, self.before)
        options = self.home / "options.txt"
        options.unlink()
        options.symlink_to(self.client / "options.txt")
        with self.assertRaisesRegex(ValueError, "Unexpected existing Workshop file"):
            check(self.instance, self.before)

    def test_publish_keeps_launcher_options_and_uses_workshop_resource_packs(self):
        def verify():
            self.assertFalse(self.stage.exists())
            self.assertEqual((self.home / "options.txt").read_bytes(), self.merged)
            self.assertEqual((self.extra / "launcher-options.txt").read_bytes(), self.options)
            self.assertEqual((self.extra / "server/server.toml").read_bytes(), b"server settings")
            self.assertEqual((self.extra / "workshop-outlands.json").read_bytes(), b"receipt")
            self.assertEqual((self.home / "horizon-mods/example.hmod").read_bytes(), b"client file")

        verify = Mock(side_effect=verify)
        WORKSHOP["publish"](self.stage, self.home, verify)
        verify.assert_called_once_with()
        self.assertEqual((self.home / "horizon-player.txt").read_bytes(), b"Private player fixture")
        self.assertEqual(list(self.previous.iterdir()), [])

    def assert_restored(self):
        self.assertEqual((self.home / "options.txt").read_bytes(), self.options)
        self.assertEqual((self.home / "horizon-player.txt").read_bytes(), b"Private player fixture")
        self.assertFalse((self.home / "horizon-mods").exists())
        self.assertEqual((self.client / "horizon-mods/example.hmod").read_bytes(), b"client file")
        self.assertEqual((self.server / "server.toml").read_bytes(), b"server settings")
        self.assertFalse((self.stage / "launcher-options.txt").exists())

    def test_verification_failure_rolls_back_the_published_pair(self):
        verify = Mock(side_effect=ValueError("injected verification failure"))
        with self.assertRaisesRegex(ValueError, "injected verification"):
            WORKSHOP["publish"](self.stage, self.home, verify)
        verify.assert_called_once_with()
        self.assertFalse(self.extra.exists())
        self.assert_restored()

    def test_publish_will_not_replace_occupied_workshop_destination(self):
        self.extra.mkdir()
        marker = self.extra / "keep.txt"
        marker.write_bytes(b"existing installation")
        verify = Mock()
        with self.assertRaises(FileExistsError):
            WORKSHOP["publish"](self.stage, self.home, verify)
        verify.assert_not_called()
        self.assertEqual(marker.read_bytes(), b"existing installation")
        self.assert_restored()

    def test_publish_will_not_follow_a_redirected_destination(self):
        try:
            self.extra.symlink_to(self.root / "missing", target_is_directory=True)
        except OSError as error:
            self.skipTest(f"Directory symlinks unavailable: {error}")
        verify = Mock()
        with self.assertRaises(FileExistsError):
            WORKSHOP["publish"](self.stage, self.home, verify)
        verify.assert_not_called()
        self.assertTrue(self.extra.is_symlink())
        self.assertFalse((self.root / "missing").exists())
        self.assert_restored()


if __name__ == "__main__":
    unittest.main()
