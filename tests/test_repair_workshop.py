"""Exercise the existing-profile repair with a launcher that never starts the game."""

import json
from pathlib import Path
import runpy
import tempfile
import tomllib
import unittest
from unittest.mock import Mock, patch


ROOT = Path(__file__).resolve().parents[1]
REPAIR = runpy.run_path(str(ROOT / "tools/repair-workshop.py"))["repair"]
GLOBALS = REPAIR.__globals__
OLD = "native-0342a42-012345abcdef"
NEW = "native-0342a42-abcdef012345"


class Launcher:
    def __init__(self, home):
        self.rows = [
            dict(id="previous", selected=True, name="Previous", version="other"),
            dict(id="workshop", selected=False, name="Horizon Infinity Workshop", home=str(home), version=OLD),
        ]
        self.builds = 0
        self.fail_build = False

    def query(self, command, action, *args):
        assert command == "instance"
        if action == "list":
            return [row.copy() for row in self.rows]
        if action == "select":
            for row in self.rows:
                row["selected"] = row["id"] == args[0]
        elif action == "version":
            assert args[0] == "workshop"
            self.rows[1]["version"] = args[1]
        else:
            raise AssertionError(action)

    def build(self, source, ident):
        assert ident == "workshop"
        assert (source / "dimstorage/src/support.rs").read_bytes() == b"new"
        assert (source / "other/src/lib.rs").read_bytes() == b"Reviewed code"
        assert (source / "jei_hzn/src/render.rs").read_bytes() == b"new renderer"
        self.builds += 1
        self.query("instance", "select", ident)
        self.query("instance", "version", ident, NEW)
        if self.fail_build:
            raise ValueError("launcher build failed")


class TestWorkshopRepair(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name).resolve()
        self.home = root / "workshop-home"
        self.workshop = self.home / "Workshop"
        self.versions = root / "versions"
        self.engine = self.versions / NEW
        self.support = self.workshop / GLOBALS["SUPPORT"]
        self.support.parent.mkdir(parents=True)
        self.support.write_bytes(b"old")
        self.entry = self.support.with_name("lib.rs")
        self.entry.write_bytes(b"base")
        self.other = self.workshop / "native-source/other/src/lib.rs"
        self.other.parent.mkdir(parents=True)
        self.other.write_bytes(b"Reviewed code")
        self.jei_files = tuple(self.workshop / name for name in GLOBALS["JEI_FILES"])
        self.jei_files[0].parent.mkdir(parents=True)
        for path in self.jei_files:
            path.write_bytes(b"old renderer")
        archive = "ae2_horizon-0.8.7-preview.12.1.hmod"
        self.archives = tuple(side / "horizon-mods" / archive for side in (self.home, self.workshop / "server"))
        for path in self.archives:
            path.parent.mkdir(parents=True)
            path.write_bytes(b"old WASM")
        self.combined = self.workshop / "combined.json"
        self.receipt = self.workshop / GLOBALS["PAIR"]["RECEIPT"]
        self.old = {"dimstorage": {"version": "0.2.37", "sha256": "old"},
                    "jei_hzn": {"version": "0.10.12+foundry.17", "sha256": "old renderer"},
                    "other": {"version": "1", "sha256": "Reviewed code"}}
        self.new = self.old | {"dimstorage": self.old["dimstorage"] | {"sha256": "new"},
                               "jei_hzn": {"version": "0.10.12+foundry.17.1", "sha256": "new renderer"}}
        self.revisions = {
            True: self.old,
            "menus": self.old | {"dimstorage": self.old["dimstorage"] | {"sha256": "menus"}},
            "hoppers": self.old | {"dimstorage": self.new["dimstorage"]},
            False: self.new,
        }
        self.pins = {
            "pack/workshop-dimstorage.json": {"original": "old", "menus": "menus", "source": "new"},
            "pack/workshop-terminal.json": {
                "jei": {"original": "old renderer", "source": "new renderer", "version": self.new["jei_hzn"]["version"]},
                "ae2": {"original": "old WASM", "sha256": "new WASM", "original_file": archive, "file": archive},
            },
        }
        old_hashes = {name: row["sha256"] for name, row in self.old.items()}
        self.combined.write_text(json.dumps({"native_sources": old_hashes, "profiles": {"client": 119}}))
        self.receipt.write_text(json.dumps({
            "native": old_hashes, "world": {"pack": "hash"},
            "client": {"ae2_horizon": "old WASM"}, "server": {"ae2_horizon": "old WASM"},
        }))
        self.config = self.workshop / "server/server.toml"
        old_engine = json.dumps((self.versions / OLD / "horizon-client.exe").as_posix())
        self.config.write_bytes(f"[engine]\r\npath = {old_engine}\r\nresources = 'verified'\r\n".encode())
        self.save = self.home / "saves/InfinityHarvest/level.dat"
        self.save.parent.mkdir(parents=True)
        self.save.write_bytes(b"existing world")
        self.files = (self.support, self.combined, self.receipt, self.config, self.save, self.entry,
                      *self.jei_files, *self.archives)
        self.baseline = tuple(path.read_bytes() for path in self.files)
        self.launcher = Launcher(self.home)

        self.check = Mock()
        self.reuse = Mock(return_value=None)
        self.verify_engine = Mock(return_value=self.engine)
        self.patch_jei = Mock(side_effect=self.install_jei)
        self.patch_ae2 = Mock(side_effect=lambda original, _: {
            b"old WASM": b"new WASM"}[original])
        self.fix_chest = Mock(side_effect=lambda project, _: (
            (project / "src/support.rs").write_bytes(b"new"),
            (project / "src/lib.rs").write_bytes(b"hook")))
        self.enterContext(patch.dict(GLOBALS["WORKSHOP"], check_home=self.check, reuse_engine=self.reuse,
                                     verify_engine=self.verify_engine,
                                     projects=lambda legacy=False: self.revisions[legacy],
                                     tool=lambda name: {"workshop-terminal": {
                                         "install_jei": self.patch_jei, "ae2_payload": self.patch_ae2}}[name]))
        self.enterContext(patch.dict(GLOBALS["PAIR"], read=self.pins.__getitem__))
        self.enterContext(patch.dict(GLOBALS["CHECK"], native_pins=lambda **_: (None, {key: {} for key in self.old}),
                                     source_hash=self.source_hash))
        self.enterContext(patch.dict(GLOBALS["FIX"], install=self.fix_chest))

    @staticmethod
    def install_jei(project, _):
        for name in GLOBALS["JEI_FILES"]:
            (project / name.relative_to(GLOBALS["JEI"])).write_bytes(b"new renderer")

    @staticmethod
    def source_hash(path, pin):
        filename = {"dimstorage": "support.rs", "jei_hzn": "render.rs"}.get(path.name, "lib.rs")
        return (path / "src" / filename).read_text()

    def check_rollback(self):
        self.assertEqual(tuple(path.read_bytes() for path in self.files), self.baseline)
        self.assertEqual(self.launcher.rows[1]["version"], OLD)
        self.assertTrue(self.launcher.rows[0]["selected"])
        self.assertFalse((self.workshop / ".repair-dimstorage").exists())

    def test_repair_existing_and_recheck_without_a_second_build(self):
        self.assertEqual(REPAIR(self.launcher, self.versions)[0]["version"], NEW)
        self.assertEqual(self.launcher.builds, 1)
        self.assertTrue(self.launcher.rows[0]["selected"])
        self.assertEqual(self.support.read_bytes(), b"new")
        self.assertEqual(self.entry.read_bytes(), b"hook")
        combined = json.loads(self.combined.read_bytes())
        self.assertEqual(combined["native_sources"],
                         {"dimstorage": "new", "other": "Reviewed code", "jei_hzn": "new renderer"})
        self.assertEqual(combined["profiles"], {"client": 119})
        self.assertEqual(json.loads(self.receipt.read_bytes()),
                         {"native": combined["native_sources"], "world": {"pack": "hash"},
                          "client": {"ae2_horizon": "new WASM"}, "server": {"ae2_horizon": "new WASM"}})
        self.assertEqual([path.read_bytes() for path in self.archives], [b"new WASM", b"new WASM"])
        self.assertEqual(tomllib.loads(self.config.read_text())["engine"],
                         {"path": (self.engine / "horizon-client.exe").as_posix(), "resources": "verified"})
        self.assertIn(b"\r\nresources", self.config.read_bytes())
        self.assertEqual(self.save.read_bytes(), b"existing world")
        self.assertFalse(REPAIR(self.launcher, self.versions)[1])
        self.assertEqual(self.launcher.builds, 1)

    def set_chest_revision(self, revision):
        digest = self.revisions[revision]["dimstorage"]["sha256"]
        self.support.write_bytes(digest.encode())
        self.entry.write_bytes(b"hook")
        for path, field in [(self.combined, "native_sources"), (self.receipt, "native")]:
            receipt = json.loads(path.read_bytes())
            receipt[field]["dimstorage"] = digest
            path.write_text(json.dumps(receipt))

    def test_repair_previous_click_fix(self):
        self.set_chest_revision("menus")
        self.assertTrue(REPAIR(self.launcher, self.versions)[1])
        self.assertEqual(self.check.call_args_list[0].kwargs, {"legacy": "menus"})
        self.assertEqual(self.support.read_bytes(), b"new")
        self.assertEqual(self.launcher.builds, 1)
        self.assertEqual(self.save.read_bytes(), b"existing world")

    def test_upgrade_previous_hopper_fix_without_repatching_dimstorage(self):
        self.set_chest_revision("hoppers")
        self.assertTrue(REPAIR(self.launcher, self.versions)[1])
        self.assertEqual(self.check.call_args_list[0].kwargs, {"legacy": "hoppers"})
        self.fix_chest.assert_not_called()
        self.patch_jei.assert_called_once()
        self.patch_ae2.assert_called_once()
        self.assertEqual(self.launcher.builds, 1)
        self.assertEqual(self.save.read_bytes(), b"existing world")

    def test_mismatched_ae2_archives_never_build(self):
        self.archives[1].write_bytes(b"unexpected")
        self.baseline = tuple(path.read_bytes() for path in self.files)
        with self.assertRaisesRegex(ValueError, "AE2 archives differ"):
            REPAIR(self.launcher, self.versions)
        self.patch_ae2.assert_not_called()
        self.assertEqual(self.launcher.builds, 0)
        self.check_rollback()

    def test_reuse_cached_engine(self):
        self.reuse.return_value = self.engine
        self.assertTrue(REPAIR(self.launcher, self.versions)[1])
        self.assertEqual(self.launcher.rows[1]["version"], NEW)
        self.assertEqual(self.launcher.builds, 0)

    def test_failure_after_all_writes_rolls_back_files_and_launcher(self):
        self.check.side_effect = [None, ValueError("final check failed")]
        with self.assertRaisesRegex(ValueError, "final check failed"):
            REPAIR(self.launcher, self.versions)
        self.check_rollback()

    def test_build_failure_restores_prior_version_and_selection(self):
        self.launcher.fail_build = True
        with self.assertRaisesRegex(ValueError, "launcher build failed"):
            REPAIR(self.launcher, self.versions)
        self.check_rollback()

    def test_unreviewed_non_dimstorage_source_never_builds(self):
        self.other.write_bytes(b"unexpected")
        with self.assertRaisesRegex(ValueError, "Changed source for other"):
            REPAIR(self.launcher, self.versions)
        self.assertEqual(self.launcher.builds, 0)
        self.check_rollback()

    def test_unrecognized_receipt_never_builds(self):
        self.combined.write_text('{"native_sources": {"dimstorage": "unknown"}}')
        with self.assertRaisesRegex(ValueError, "Unrecognized Workshop source receipt"):
            REPAIR(self.launcher, self.versions)
        self.check.assert_not_called()
        self.assertEqual(self.launcher.builds, 0)
        self.assertEqual(self.launcher.rows[1]["version"], OLD)


if __name__ == "__main__":
    unittest.main()
