"""Verify the scoped launcher index, clean install and read-only checks offline."""
from hashlib import sha256
import json
import os
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
TOOL = runpy.run_path(str(ROOT / "tools/install-registry.py"))
BUILD = TOOL["BUILD"]


class PreviewInstallerTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory(prefix="Outlands preview ")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.pack, self.data = BUILD["archive"]()
        self.name = self.pack["id"]
        self.profile = self.root / "horizon-packs" / self.name
        self.asset = self.root / (self.name + "-" + self.pack["version"] + ".hpack")
        self.asset.write_bytes(self.data)
        self.index = {"schema": 1, "revoked": [], "projects": [
            {"id": pin["id"], "kind": "mod", "versions": [
                {"version": pin["version"], "api": "0.2", "game": self.pack["game"],
                 "file": {"sha256": pin["sha256"], "signature": "example", "url":
                          "https://github.com/horizon-rust/horizon-mods/releases/download/v1/a.hmod"}}]}
            for pin in self.pack["mods"]]}

    def preview(self):
        return TOOL["preview_index"](self.index, self.pack, self.asset, self.data)

    def test_unchanged_official_versions_and_one_local_pack(self):
        self.index["projects"].append({"id": "unused"})
        result = self.preview()
        self.assertEqual(result["projects"][:-1], self.index["projects"][:-1])
        version = result["projects"][-1]["versions"][0]
        self.assertEqual(version["requires"], self.pack["mods"])
        self.assertEqual(version["file"]["sha256"], sha256(self.data).hexdigest())
        self.assertTrue(version["file"]["url"].startswith("file:///"))
        self.assertIn("Outlands preview ", version["file"]["url"])

    def test_refuses_another_host_or_local_mod_substitution(self):
        for bad in ("file:///somewhere/mod.hmod",
                    "https://github.com/other/project/releases/download/tag/file.hmod"):
            self.index["projects"][0]["versions"][0]["file"]["url"] = bad
            with self.assertRaisesRegex(ValueError, "host or path"):
                self.preview()

    def test_revocation_duplicate_or_official_listing_stops_preview(self):
        self.index["revoked"].append({"id": self.name})
        with self.assertRaisesRegex(ValueError, "withdrawn"):
            self.preview()
        self.index["revoked"].clear()
        self.index["projects"].append(self.index["projects"][0])
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            self.preview()
        self.index["projects"].pop()
        self.index["projects"].append(self.preview()["projects"][-1])
        with self.assertRaisesRegex(ValueError, "now listed"):
            self.preview()
        self.index["projects"][-1]["versions"][0]["file"]["sha256"] = "d" * 64
        with self.assertRaisesRegex(ValueError, "Different release"):
            self.preview()

    def test_existing_profile_refused_before_network_or_launcher(self):
        self.profile.mkdir(parents=True)
        save = self.profile / "world.dat"
        save.write_bytes(b"keep")
        with patch.dict(TOOL["install"].__globals__, read_index=lambda: self.fail("index requested")):
            with self.assertRaisesRegex(ValueError, "left untouched"):
                TOOL["install"]("unused", self.root, self.pack, self.asset, self.data)
        self.assertEqual(save.read_bytes(), b"keep")

    def test_launcher_environment_and_temporary_index_are_scoped(self):
        paths = []

        def launcher(command, **kwargs):
            self.assertEqual(command[1:5], ["mods", "install", self.name, "--source"])
            self.assertEqual(command[5], "horizon")
            path = Path(kwargs["env"]["HORIZON_MOD_INDEX"])
            self.assertEqual(json.loads(path.read_bytes()), self.preview())
            self.assertEqual(kwargs["env"]["HORIZON_HOME"], str(self.root))
            paths.append(path)

        with patch.dict(os.environ, HORIZON_MOD_INDEX="user setting"), \
                patch.dict(TOOL["install"].__globals__, read_index=lambda: self.index,
                           verify=lambda *args, **kw: self.assertTrue(kw["fresh"])), \
                patch.object(TOOL["subprocess"], "run", launcher):
            TOOL["install"]("test", self.root, self.pack, self.asset, self.data)
            self.assertEqual(os.environ["HORIZON_MOD_INDEX"], "user setting")
        self.assertEqual(len(paths), 1)
        self.assertFalse(paths[0].exists())

    def test_custom_game_root_and_real_launcher_location(self):
        location = self.root / "loc.json"
        game = self.root / "game"
        game.mkdir()
        location.write_text(json.dumps({"version": 1, "roots": {"game": str(game)}}))
        with patch.dict(os.environ, HORIZON_HOME="", APPDATA=str(self.root),
                        HORIZON_LAUNCHER_LOCATION_FILE=str(location)):
            self.assertEqual(TOOL["game_home"](), game)
            os.environ["HORIZON_HOME"] = str(self.root)
            self.assertEqual(TOOL["game_home"](), self.root)

    def test_offline_check_ignores_changed_preferences_but_not_disabled_or_changed_mods(self):
        home = self.profile / "home"
        mods = home / "horizon-mods"
        mods.mkdir(parents=True)
        file = mods / "example.hmod"
        file.write_bytes(b"mod")
        pin = {"id": "example", "version": "1", "sha256": sha256(b"mod").hexdigest()}
        pack = {**self.pack, "mods": [pin]}
        (self.profile / "pack.json").write_text(json.dumps({
            "id": self.name, "version": pack["version"], "mods": ["example 1"],
            "sha256": sha256(self.data).hexdigest()}))
        (self.profile / self.asset.name).write_bytes(self.data)
        flags = home / "horizon-mods.txt"
        flags.write_text("mod.example:true\n")
        TOOL["verify"](self.profile, pack, self.data)
        with self.assertRaises(FileNotFoundError):
            TOOL["verify"](self.profile, pack, self.data, fresh=True)
        flags.write_text("mod.example:false\n")
        with self.assertRaisesRegex(ValueError, "disabled"):
            TOOL["verify"](self.profile, pack, self.data)
        file.write_bytes(b"altered")
        with self.assertRaisesRegex(ValueError, "pin"):
            TOOL["verify"](self.profile, pack, self.data)
