"""Check that the combined trial cannot silently fall back to stock game files."""
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
import tomllib
import unittest
from unittest.mock import Mock, patch

BIND = runpy.run_path(str(Path(__file__).resolve().parents[1] / "tools/bind-combined.py"))


class BindTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.world = self.root / "server/InfinityHarvest"
        (self.world / "datapacks").mkdir(parents=True)
        (self.root / "native-source").mkdir()
        self.config = self.root / "server/server.toml"
        self.config.write_text('[server]\nbind = "127.0.0.1"\n[world]\nname = "InfinityHarvest"\n'
                               '[engine]\npath = "REQUIRES_VERIFIED_NATIVE_BUILD.exe"\n', "utf8")
        self.original = self.config.read_bytes()
        self.build = self.root / "build"
        self.build.mkdir()
        (self.build / "horizon-client.exe").touch()
        self.res = self.root / "resources"
        for key in ("assets", "data", "worldgen"):
            (self.res / key).mkdir(parents=True)
        self.verify = Mock()
        for target, updates in (
            (BIND["COMBINED"], {"read": lambda _: {"world": {}}, "verify_profiles": Mock()}),
            (BIND["CHECK"], {"native_pins": Mock(return_value=({}, {})), "verify": self.verify}),
        ):
            active = patch.dict(target, updates)
            active.start()
            self.addCleanup(active.stop)

    def bind(self, **args):
        return BIND["bind"](self.root, self.build, self.res, **args)

    def stage_workshop_worlds(self):
        combined = BIND["COMBINED"]
        name = combined["FEATURE_ZIP"]
        server_pack = self.world / "datapacks" / name
        solo_pack = self.root / "client" / "saves" / combined["WORLD"] / "datapacks" / name
        solo_pack.parent.mkdir(parents=True)
        server_pack.write_bytes(b"original bound baseline")
        baseline = combined["digest"](server_pack)
        server_pack.write_bytes(b"reviewed Certus update")
        solo_pack.write_bytes(server_pack.read_bytes())
        patched = combined["digest"](server_pack)
        read = patch.dict(combined, {"read": lambda _: {"world": {name: baseline}}})
        prep = patch.dict(combined["expected_world_hashes"].__globals__, {"WORKSHOP_FEATURE_SHA256": patched})
        for context in (read, prep):
            context.start()
            self.addCleanup(context.stop)
        return server_pack, solo_pack

    def test_workshop_binding_checks_both_worlds_against_reviewed_zip(self):
        server_pack, solo_pack = self.stage_workshop_worlds()
        self.bind(workshop=True)
        solo_pack.write_bytes(b"tampered")
        with self.assertRaisesRegex(ValueError, "differ from verified inputs"):
            self.bind(workshop=True, apply=True)
        self.assertEqual(self.config.read_bytes(), self.original)

        solo_pack.write_bytes(b"original bound baseline")
        server_pack.write_bytes(solo_pack.read_bytes())
        with self.assertRaisesRegex(ValueError, "differ from verified inputs"):
            self.bind(workshop=True, apply=True)
        self.assertEqual(self.config.read_bytes(), self.original)

    def test_workshop_rechecks_solo_world_while_build_verification_runs(self):
        _, solo_pack = self.stage_workshop_worlds()
        self.verify.side_effect = lambda *_: solo_pack.write_bytes(b"changed during verification")
        with self.assertRaisesRegex(ValueError, "differ from verified inputs"):
            self.bind(workshop=True, apply=True)
        self.assertEqual(self.config.read_bytes(), self.original)

    def test_outlands_binding_requires_native_viewer_and_all_nine_additions(self):
        self.stage_workshop_worlds()
        # Exercise the stock Mekanism pin even in this minimal binding fixture.
        (self.root / "native-source/mekanism").mkdir()
        check = BIND["CHECK"]
        check["native_pins"].return_value = ({}, {"mekanism": {"version": "test"}})
        with patch.dict(check, source_hash=Mock(return_value="fixture")):
            self.bind(outlands=True)
            self.assertIn("source_sha256", check["source_hash"].call_args.args[1])
        BIND["CHECK"]["native_pins"].assert_called_once_with(
            automation=True, workshop=True, foundry_jei=True)
        kwargs = BIND["COMBINED"]["verify_profiles"].call_args.kwargs
        self.assertTrue(kwargs["workshop"] and kwargs["foundry_jei"])
        pins = kwargs["outlands"]
        self.assertEqual(len(pins), 9)
        self.assertIn("librarian_filter", pins)
        self.assertEqual(pins["infinity_workshop_capstone"]["sha256"],
                         BIND["COMBINED"]["CAPSTONE_HASH"])
        self.assertEqual(self.config.read_bytes(), self.original)

    def test_verify_and_bind(self):
        paths = self.bind()
        self.assertEqual(self.config.read_bytes(), self.original)
        self.assertEqual(self.bind(apply=True), paths)
        self.assertEqual(tomllib.loads(self.config.read_text("utf8"))["engine"], paths)
        self.assertEqual(self.verify.call_count, 2)
        with self.assertRaises(ValueError):
            self.bind(apply=True)

    def test_fails_before_changing_existing_world(self):
        (self.world / "level.dat").touch()
        with self.assertRaises(ValueError):
            self.bind(apply=True)
        self.assertEqual(self.config.read_bytes(), self.original)
        self.verify.assert_not_called()

    def test_build_mismatch_leaves_placeholder(self):
        self.verify.side_effect = ValueError("different build")
        with self.assertRaisesRegex(ValueError, "different build"):
            self.bind(apply=True)
        self.assertEqual(self.config.read_bytes(), self.original)
