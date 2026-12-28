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


class RegistryInstallerTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory(prefix="Outlands registry ")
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

        self.listing = {"version": self.pack["version"], "game": self.pack["game"], "api": "1",
                        "requires": self.pack["mods"], "file": {
                            "sha256": sha256(self.data).hexdigest(), "size": len(self.data),
                            "name": self.asset.name,
                            "url": "https://github.com/horizon-rust/horizon-mods/releases/download/"
                                   f"{self.asset.stem}/{self.asset.name}"}}
        self.index["projects"].append({"id": self.name, "kind": "modpack", "versions": [self.listing]})

    def pinned(self):
        return TOOL["pinned_index"](self.index, self.pack, self.data)

    def test_keeps_official_download_records_and_filters_unrelated_versions(self):
        expected = self.pinned()
        for project in self.index["projects"]:
            project["versions"].insert(0, {"version": "next"})
        self.index["projects"].append({"id": "unused"})
        self.assertEqual(self.pinned(), expected)
        self.assertEqual(expected["projects"][-1]["versions"], [self.listing])
        self.assertEqual(expected["projects"][0]["versions"][0]["file"]["signature"], "example")

    def test_refuses_another_host_or_local_mod_substitution(self):
        for bad in ("file:///somewhere/mod.hmod",
                    "https://github.com/other/project/releases/download/tag/file.hmod"):
            self.index["projects"][0]["versions"][0]["file"]["url"] = bad
            with self.assertRaisesRegex(ValueError, "host or path"):
                self.pinned()

    def test_revoked_ambiguous_changed_and_missing_listing_stop_install(self):
        self.index["revoked"].append({"id": self.name})
        with self.assertRaisesRegex(ValueError, "revoked"):
            self.pinned()
        self.index["revoked"].clear()
        self.index["projects"].append(self.index["projects"][0])
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            self.pinned()
        self.index["projects"].pop()
        self.listing["file"]["sha256"] = "d" * 64
        with self.assertRaisesRegex(ValueError, "different checksum"):
            self.pinned()
        self.index["projects"].pop()
        with self.assertRaisesRegex(ValueError, "missing from"):
            self.pinned()

    def registry_row(self):
        home = self.profile / "home"
        home.mkdir(parents=True)
        return {"id": "pack:" + self.name, "kind": "pack", "home": str(home), "selected": False}

    def test_selects_exact_registry_instance_and_checks_the_result(self):
        row = self.registry_row()
        with patch("subprocess.run") as run, patch("subprocess.check_output") as output:
            output.side_effect = [json.dumps([row]), json.dumps([dict(row, selected=True)])]
            TOOL["select_instance"]("launcher", self.pack, self.profile)
            self.assertEqual(run.call_args.args[0], ["launcher", "instance", "select", row["id"], "--json"])
            output.side_effect = [json.dumps([row])] * 2
            with self.assertRaisesRegex(ValueError, "did not select"):
                TOOL["select_instance"]("launcher", self.pack, self.profile)

    def test_wrong_or_duplicate_pack_stops_before_changing_selection(self):
        row = self.registry_row()
        for rows in ([], [row, row], [dict(row, kind="port")], [dict(row, home=str(self.root))]):
            with self.subTest(rows=rows), patch("subprocess.run") as run, \
                    patch("subprocess.check_output", return_value=json.dumps(rows)):
                with self.assertRaises(ValueError):
                    TOOL["select_instance"]("launcher", self.pack, self.profile)
                run.assert_not_called()

    def test_copy_appearing_during_selection_cannot_pass_as_the_verified_pack(self):
        row = self.registry_row()
        copy = dict(row, home=str(self.root), selected=True)
        with patch("subprocess.run"), patch("subprocess.check_output") as output:
            output.side_effect = [json.dumps([row]), json.dumps([copy])]
            with self.assertRaisesRegex(ValueError, "folder"):
                TOOL["select_instance"]("launcher", self.pack, self.profile)

    def test_existing_profile_refused_before_network_or_launcher(self):
        self.profile.mkdir(parents=True)
        save = self.profile / "world.dat"
        save.write_bytes(b"keep")
        with patch.dict(TOOL["install"].__globals__, read_index=lambda: self.fail("index requested")):
            with self.assertRaisesRegex(ValueError, "left untouched"):
                TOOL["install"]("unused", self.root, self.pack, self.data)
        self.assertEqual(save.read_bytes(), b"keep")

    def test_launcher_environment_and_temporary_index_are_scoped(self):
        paths = []

        def launcher(command, **kwargs):
            self.assertEqual(command[1:5], ["mods", "install", self.name, "--source"])
            self.assertEqual(command[5], "horizon")
            path = Path(kwargs["env"]["HORIZON_MOD_INDEX"])
            self.assertEqual(json.loads(path.read_bytes()), self.pinned())
            self.assertEqual(kwargs["env"]["HORIZON_HOME"], str(self.root))
            paths.append(path)

        with patch.dict(os.environ, HORIZON_MOD_INDEX="user setting"), \
                patch.dict(TOOL["install"].__globals__, read_index=lambda: self.index,
                           verify=lambda *args, **kw: self.assertTrue(kw["fresh"])), \
                patch.object(TOOL["subprocess"], "run", launcher):
            TOOL["install"]("test", self.root, self.pack, self.data)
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
