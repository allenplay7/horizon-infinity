"""Exercise the existing-profile repair with a launcher that never starts the game."""

from hashlib import sha256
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
CORE = GLOBALS["CORE"]
CORE_STOCK = (ROOT / "dist" / CORE["FILE"]).read_bytes()
CORE_PATCHED = CORE["payload"](CORE_STOCK)
OLD = "native-0342a42-012345abcdef"
NEW = "native-0342a42-abcdef012345"
CONTROLS_ARCHIVE = b"job controls WASM"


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
        self.core_files = GLOBALS["PAIR"]["core_paths"](self.workshop, self.home, CORE)
        for path in self.core_files:
            path.write_bytes(CORE_STOCK)
        self.combined = self.workshop / "combined.json"
        self.receipt = self.workshop / GLOBALS["PAIR"]["RECEIPT"]
        self.layers = self.home / "resourcepacks" / GLOBALS["LAYERS"]
        self.layers.parent.mkdir()
        self.layers.write_bytes(b"cinnamon layers")
        self.wear = self.home / "horizon-mods" / "durabilityviewer.hmod"
        self.wear.write_bytes(b"fixed wear")
        self.stock_wear_digest = sha256(b"stock wear").hexdigest()
        self.wear_digest = sha256(b"fixed wear").hexdigest()
        self.silver_name = "zz_infinity_regions_recipes.zip"
        self.stock_silver_digest = sha256(b"stock silver").hexdigest()
        self.previous_silver_digest = sha256(b"silver only").hexdigest()
        self.silver_anchors_digest = sha256(b"silver and anchors").hexdigest()
        self.silver_digest = sha256(b"fixed silver").hexdigest()
        world_name = GLOBALS["PAIR"]["WORLD"]
        self.silver = tuple(
            world / "datapacks" / self.silver_name
            for world in (self.workshop / "server" / world_name, self.home / "saves" / world_name)
        )
        for path in self.silver:
            path.parent.mkdir(parents=True)
            path.write_bytes(b"fixed silver")
        self.crystalite_digest = sha256(b"crystalite layers").hexdigest()
        self.cinnamon_digest = sha256(b"cinnamon layers").hexdigest()
        self.old = {"dimstorage": {"version": "0.2.37", "sha256": "old"},
                    "jei_hzn": {"version": "0.10.12+foundry.17", "sha256": "old renderer"},
                    "other": {"version": "1", "sha256": "Reviewed code"}}
        self.new = self.old | {"dimstorage": self.old["dimstorage"] | {"sha256": "new"},
                               "jei_hzn": {"version": "0.10.12+foundry.17.2", "sha256": "new renderer"}}
        previous_jei = {"version": "0.10.12+foundry.17.1", "sha256": "previous renderer"}
        self.revisions = {
            True: self.old,
            "menus": self.old | {"dimstorage": self.old["dimstorage"] | {"sha256": "menus"}},
            "hoppers": self.old | {"dimstorage": self.new["dimstorage"]},
            "terminal": self.new | {"jei_hzn": previous_jei},
            False: self.new,
        }
        self.pins = {
            "pack/workshop-silver.json": {
                "file": self.silver_name, "original": self.stock_silver_digest,
                "silver_only": self.previous_silver_digest, "silver_anchors": self.silver_anchors_digest,
                "sha256": self.silver_digest,
            },
            "pack/tool-wear.json": {
                "id": "durabilityviewer", "file": self.wear.name, "sha256": self.wear_digest,
                "source": {"file": self.wear.name, "sha256": self.stock_wear_digest},
            },
            "pack/workshop-cinnamon.json": {
                "previous_sha256": self.crystalite_digest, "resource_sha256": self.cinnamon_digest,
                "expandeddelight": "reviewed",
            },
            "pack/workshop-dimstorage.json": {"original": "old", "menus": "menus", "source": "new"},
            "pack/workshop-terminal.json": {
                "jei": {
                    "original": "old renderer", "source": "new renderer", "version": self.new["jei_hzn"]["version"],
                    "previous_source": previous_jei["sha256"], "previous_version": previous_jei["version"],
                },
                "ae2": {
                    "original": "old WASM", "sha256": "new WASM", "original_file": archive, "file": archive,
                    "previous_sha256": sha256(b"previous WASM").hexdigest(),
                },
            },
        }
        old_hashes = {name: row["sha256"] for name, row in self.old.items()}
        self.combined.write_text(json.dumps({"native_sources": old_hashes, "profiles": {"client": 119}}))
        self.receipt.write_text(json.dumps({
            "native": old_hashes, "world": {"pack": "hash", self.silver_name: self.silver_digest},
            "resources": {self.layers.name: self.cinnamon_digest},
            "client": {"ae2_horizon": "old WASM", "durabilityviewer": self.wear_digest, CORE["KEY"]: CORE["ORIGINAL"]},
            "server": {"ae2_horizon": "old WASM", CORE["KEY"]: CORE["ORIGINAL"]},
        }))
        self.config = self.workshop / "server/server.toml"
        old_engine = json.dumps((self.versions / OLD / "horizon-client.exe").as_posix())
        self.config.write_bytes(f"[engine]\r\npath = {old_engine}\r\nresources = 'verified'\r\n".encode())
        self.save = self.home / "saves/InfinityHarvest/level.dat"
        self.save.parent.mkdir(parents=True, exist_ok=True)
        self.save.write_bytes(b"existing world")
        self.files = (self.support, self.combined, self.receipt, self.config, self.save, self.entry,
                      self.layers, self.wear, *self.jei_files, *self.archives, *self.silver, *self.core_files)
        self.baseline = tuple(path.read_bytes() for path in self.files)
        self.launcher = Launcher(self.home)

        self.check = Mock()
        self.reuse = Mock(return_value=None)
        self.verify_engine = Mock(return_value=self.engine)
        self.patch_jei = Mock(side_effect=self.install_jei)
        self.render_layers = Mock(return_value=b"cinnamon layers")
        self.patch_wear = Mock(return_value=b"fixed wear")
        self.patch_silver = Mock(return_value=b"fixed silver")
        self.upgrade_jei = Mock(side_effect=self.install_jei)
        self.patch_ae2 = Mock(side_effect=lambda original, _: {
            b"old WASM": b"new WASM"}[original])
        self.stock_ae2 = Mock(return_value=b"old WASM")
        self.enterContext(patch.dict(GLOBALS, stock_ae2=self.stock_ae2))
        self.fix_chest = Mock(side_effect=lambda project, _: (
            (project / "src/support.rs").write_bytes(b"new"),
            (project / "src/lib.rs").write_bytes(b"hook")))
        self.enterContext(patch.dict(GLOBALS["WORKSHOP"], check_home=self.check, reuse_engine=self.reuse,
                                     verify_engine=self.verify_engine,
                                     projects=lambda legacy=False: self.revisions[legacy],
                                     tool=lambda name: {"workshop-layers": {"render": self.render_layers},
                                                        "workshop-terminal": {
                                         "install_jei": self.patch_jei, "upgrade_jei": self.upgrade_jei,
                                         "ae2_payload": self.patch_ae2}}[name]))
        self.enterContext(patch.dict(GLOBALS["PAIR"], read=self.pins.__getitem__))
        self.enterContext(patch.dict(GLOBALS["PAIR"]["wear_payload"].__globals__,
                                     tool=lambda name: {"tool-wear": {"payload": self.patch_wear},
                                                        "workshop-silver": {"payload": self.patch_silver}}[name]))
        self.enterContext(patch.dict(GLOBALS["CHECK"], native_pins=lambda **_: (None, {key: {} for key in self.old}),
                                     source_hash=self.source_hash))
        self.enterContext(patch.dict(GLOBALS["FIX"], install=self.fix_chest))

    @staticmethod
    def install_jei(project, _):
        for name in GLOBALS["JEI_FILES"]:
            (project / name.relative_to(GLOBALS["JEI"])).write_bytes(b"new renderer")

    @staticmethod
    def source_hash(path, pin):
        filename = {"dimstorage": "support.rs", "rftoolsbuilder": "support.rs",
                    "mysticalagriculture": "runtime.rs", "jei_hzn": "render.rs"}.get(path.name, "lib.rs")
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
                         {"native": combined["native_sources"],
                          "world": {"pack": "hash", self.silver_name: self.silver_digest},
                          "resources": {self.layers.name: self.cinnamon_digest},
                          "client": {"ae2_horizon": "new WASM", "durabilityviewer": self.wear_digest,
                                     CORE["KEY"]: CORE["SHA256"]},
                          "server": {"ae2_horizon": "new WASM", CORE["KEY"]: CORE["SHA256"]}})
        self.assertEqual([path.read_bytes() for path in self.archives], [b"new WASM", b"new WASM"])
        self.assertEqual([path.read_bytes() for path in self.core_files], [CORE_PATCHED] * 2)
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

    def set_previous_terminal_revision(self):
        self.set_chest_revision("terminal")
        previous = self.revisions["terminal"]["jei_hzn"]["sha256"]
        for path in self.jei_files:
            path.write_bytes(previous.encode())
        for path in self.archives:
            path.write_bytes(b"previous WASM")
        for path, field in ((self.combined, "native_sources"), (self.receipt, "native")):
            data = json.loads(path.read_bytes())
            data[field]["jei_hzn"] = previous
            if path == self.receipt:
                for side in ("client", "server"):
                    data[side]["ae2_horizon"] = self.pins["pack/workshop-terminal.json"]["ae2"]["previous_sha256"]
            path.write_text(json.dumps(data))
        return tuple(path.read_bytes() for path in self.files)

    def test_upgrade_previous_viewer_and_ae2(self):
        self.set_previous_terminal_revision()
        self.assertTrue(REPAIR(self.launcher, self.versions)[1])
        self.assertEqual(self.check.call_args_list[0].kwargs, {"legacy": "terminal"})
        self.assertEqual(self.check.call_args_list[1].kwargs, {})
        self.assertEqual(self.launcher.rows[1]["version"], NEW)
        self.assertTrue(self.launcher.rows[0]["selected"])
        self.assertEqual(self.launcher.builds, 1)
        self.reuse.assert_called_once_with(self.versions, self.new)
        self.patch_jei.assert_not_called()
        self.fix_chest.assert_not_called()
        self.upgrade_jei.assert_called_once()
        self.patch_ae2.assert_called_once_with(b"old WASM", self.pins["pack/workshop-terminal.json"])
        self.stock_ae2.assert_called_once()
        for path in self.jei_files:
            self.assertEqual(path.read_bytes(), b"new renderer")
        for path in self.archives:
            self.assertEqual(path.read_bytes(), b"new WASM")
        receipt = json.loads(self.receipt.read_bytes())
        self.assertEqual(receipt["native"]["jei_hzn"], "new renderer")
        for side in ("client", "server"):
            self.assertEqual(receipt[side]["ae2_horizon"], "new WASM")
        self.assertEqual(self.save.read_bytes(), b"existing world")
        self.assertFalse(REPAIR(self.launcher, self.versions)[1])

    def test_previous_terminal_precheck_failure_keeps_previous_install(self):
        before = self.set_previous_terminal_revision()
        self.check.side_effect = ValueError("precheck failed")
        with self.assertRaisesRegex(ValueError, "precheck failed"):
            REPAIR(self.launcher, self.versions)
        self.patch_ae2.assert_not_called()
        self.assertEqual(tuple(path.read_bytes() for path in self.files), before)

    def test_previous_terminal_reuses_verified_engine(self):
        self.set_previous_terminal_revision()
        self.reuse.return_value = self.engine
        self.assertTrue(REPAIR(self.launcher, self.versions)[1])
        self.assertEqual(self.launcher.rows[1]["version"], NEW)
        self.assertEqual(self.launcher.builds, 0)
        self.upgrade_jei.assert_called_once()

    def test_previous_terminal_failed_final_check_rolls_back(self):
        before = self.set_previous_terminal_revision()
        self.check.side_effect = [None, ValueError("final check failed")]
        with self.assertRaisesRegex(ValueError, "final check failed"):
            REPAIR(self.launcher, self.versions)
        self.assertEqual(tuple(path.read_bytes() for path in self.files), before)
        self.assertEqual(self.launcher.rows[1]["version"], OLD)
        self.assertTrue(self.launcher.rows[0]["selected"])
        self.assertFalse((self.workshop / ".repair-dimstorage").exists())

    def quarry_case(self, *, atm_seeds, safe_quarry=False):
        self.assertTrue(REPAIR(self.launcher, self.versions)[1])
        self.check.reset_mock()
        self.patch_jei.reset_mock()
        self.patch_ae2.reset_mock()
        self.fix_chest.reset_mock()
        self.launcher.builds = 0
        self.launcher.query("instance", "version", "workshop", OLD)
        self.config.write_bytes(self.config.read_bytes().replace(NEW.encode(), OLD.encode()))
        builder = GLOBALS["WORKSHOP"]["QUARRY"]
        seeds = GLOBALS["WORKSHOP"]["SEEDS"]
        quarry = self.workshop / GLOBALS["QUARRY_SUPPORT"]
        seed = self.workshop / GLOBALS["SEED_RUNTIME"]
        for file in (quarry, seed):
            file.parent.mkdir(parents=True)
        quarry.write_text(builder["CANDIDATE" if safe_quarry else "STOCK"])
        seed.write_text(seeds["CANDIDATE" if atm_seeds else "STOCK"])

        def projects(*, legacy=False, atm_seeds=False, safe_quarry=False, mek_upgrades=False):
            self.assertFalse(mek_upgrades)
            return self.revisions[legacy] | {
                "mysticalagriculture": {"sha256": seeds["CANDIDATE" if atm_seeds else "STOCK"]},
                "rftoolsbuilder": {"sha256": builder["CANDIDATE" if safe_quarry else "STOCK"]},
            }

        pins = projects(atm_seeds=atm_seeds, safe_quarry=safe_quarry)
        for file, key in ((self.combined, "native_sources"), (self.receipt, "native")):
            data = json.loads(file.read_bytes())
            data[key] = {name: pin["sha256"] for name, pin in pins.items()}
            file.write_text(json.dumps(data))
        self.enterContext(patch.dict(GLOBALS["WORKSHOP"], projects=projects))
        self.enterContext(patch.dict(seeds, patch_project=lambda project:
                                     (project / "src/runtime.rs").write_text(seeds["CANDIDATE"])))
        self.enterContext(patch.dict(builder, patch_project=lambda project:
                                    (project / "src/support.rs").write_text(builder["CANDIDATE"])))
        self.enterContext(patch.dict(GLOBALS["CHECK"], native_pins=lambda **_: (None, {k: {} for k in pins})))
        self.files += (quarry, seed)
        self.baseline = tuple(path.read_bytes() for path in self.files)
        return quarry, seed

    def test_quarry_fix_reuses_engine_and_preserves_atm_seeds(self):
        quarry, seed = self.quarry_case(atm_seeds=True)
        self.reuse.return_value = self.engine
        self.assertTrue(REPAIR(self.launcher, self.versions, safe_quarry=True)[1])
        self.assertEqual(quarry.read_text(), GLOBALS["WORKSHOP"]["QUARRY"]["CANDIDATE"])
        self.assertEqual(seed.read_text(), GLOBALS["WORKSHOP"]["SEEDS"]["CANDIDATE"])
        self.assertFalse(REPAIR(self.launcher, self.versions)[1])
        self.assertFalse(REPAIR(self.launcher, self.versions, safe_quarry=True)[1])
        self.assertEqual(self.launcher.builds, 0)
        self.patch_jei.assert_not_called()
        self.patch_ae2.assert_not_called()
        self.fix_chest.assert_not_called()
        self.assertEqual(self.save.read_bytes(), b"existing world")

    def test_seed_repair_preserves_installed_quarry_and_can_be_repeated(self):
        quarry, seed = self.quarry_case(atm_seeds=False, safe_quarry=True)
        initial = quarry.read_bytes(), quarry.stat().st_ino
        self.reuse.return_value = self.engine
        self.assertTrue(REPAIR(self.launcher, self.versions, atm_seeds=True)[1])
        self.assertEqual(seed.read_text(), GLOBALS["WORKSHOP"]["SEEDS"]["CANDIDATE"])
        self.assertEqual((quarry.read_bytes(), quarry.stat().st_ino), initial)
        self.assertFalse(REPAIR(self.launcher, self.versions, atm_seeds=True)[1])
        self.assertFalse(REPAIR(self.launcher, self.versions)[1])
        self.assertEqual(self.launcher.builds, 0)
        self.assertEqual(self.save.read_bytes(), b"existing world")

    def test_both_native_options_share_one_build_and_preserve_original_links(self):
        quarry, seed = self.quarry_case(atm_seeds=False)
        alias = self.home / "original-runtime.rs"
        alias.hardlink_to(seed)
        self.assertTrue(REPAIR(self.launcher, self.versions, atm_seeds=True, safe_quarry=True)[1])
        self.assertEqual(self.launcher.builds, 1)
        self.assertEqual(seed.read_text(), GLOBALS["WORKSHOP"]["SEEDS"]["CANDIDATE"])
        self.assertEqual(quarry.read_text(), GLOBALS["WORKSHOP"]["QUARRY"]["CANDIDATE"])
        self.assertEqual(alias.read_text(), GLOBALS["WORKSHOP"]["SEEDS"]["STOCK"])
        self.assertEqual(self.save.read_bytes(), b"existing world")
        self.assertFalse(REPAIR(self.launcher, self.versions, safe_quarry=True)[1])

    def test_both_options_restore_files_and_launcher_after_final_check_failure(self):
        self.quarry_case(atm_seeds=False)
        self.check.side_effect = [None, ValueError("test failed final check")]
        with self.assertRaisesRegex(ValueError, "test failed final check"):
            REPAIR(self.launcher, self.versions, atm_seeds=True, safe_quarry=True)
        self.check_rollback()

    def test_quarry_fix_failed_check_restores_stock_and_launcher(self):
        self.quarry_case(atm_seeds=False)
        self.check.side_effect = [None, ValueError("test failed final check")]
        with self.assertRaisesRegex(ValueError, "test failed final check"):
            REPAIR(self.launcher, self.versions, safe_quarry=True)
        self.assertEqual(self.launcher.builds, 1)
        self.check_rollback()

    def set_prior_archive_revision(self, previous_key="prior_archive"):
        self.assertTrue(REPAIR(self.launcher, self.versions)[1])
        self.launcher.builds = 0
        self.check.reset_mock()
        self.reuse.reset_mock()
        self.patch_jei.reset_mock()
        self.patch_ae2.reset_mock()
        self.fix_chest.reset_mock()
        pin = self.pins["pack/workshop-terminal.json"]["ae2"]
        pin["prior_archive"] = sha256(b"prior WASM").hexdigest()
        pin["earlier_archive"] = sha256(b"earlier WASM").hexdigest()
        pin["sha256"] = "newer WASM"
        for path in self.archives:
            path.write_bytes(b"prior WASM" if previous_key == "prior_archive" else b"earlier WASM")
        receipt = json.loads(self.receipt.read_bytes())
        for side in ("client", "server"):
            receipt[side]["ae2_horizon"] = pin[previous_key]
        self.receipt.write_text(json.dumps(receipt))
        self.patch_ae2.side_effect = lambda original, _: {b"old WASM": b"newer WASM"}[original]
        return tuple(path.read_bytes() for path in self.files)

    def test_archive_only_repair_skips_native_build(self):
        before = self.set_prior_archive_revision()
        self.assertTrue(REPAIR(self.launcher, self.versions)[1])
        self.assertEqual(self.check.call_args_list[0].kwargs, {"prior_archive": True})
        self.assertEqual(self.check.call_args_list[1].kwargs, {})
        self.assertEqual(self.launcher.rows[1]["version"], NEW)
        self.assertTrue(self.launcher.rows[0]["selected"])
        self.assertEqual(self.launcher.builds, 0)
        self.reuse.assert_not_called()
        self.patch_jei.assert_not_called()
        self.upgrade_jei.assert_not_called()
        self.fix_chest.assert_not_called()
        self.stock_ae2.assert_called_once()
        for path, previous_content in zip(self.files, before, strict=True):
            if path == self.receipt:
                expected = json.loads(previous_content)
                for side in ("client", "server"):
                    expected[side]["ae2_horizon"] = "newer WASM"
                self.assertEqual(json.loads(path.read_bytes()), expected)
            elif path in self.archives:
                self.assertEqual(path.read_bytes(), b"newer WASM")
            else:
                self.assertEqual(path.read_bytes(), previous_content)
        self.assertFalse(REPAIR(self.launcher, self.versions)[1])

    def test_earlier_archive_only_repair_reuses_installed_native_build(self):
        self.set_prior_archive_revision("earlier_archive")
        self.assertTrue(REPAIR(self.launcher, self.versions)[1])
        self.assertEqual(self.check.call_args_list[0].kwargs, {"prior_archive": True})
        self.assertEqual(self.launcher.rows[1]["version"], NEW)
        self.assertEqual(self.launcher.builds, 0)
        self.reuse.assert_not_called()
        self.assertEqual([path.read_bytes() for path in self.archives], [b"newer WASM", b"newer WASM"])

    def test_archive_only_repair_rolls_back_on_failed_final_check(self):
        before = self.set_prior_archive_revision()
        self.check.side_effect = [None, ValueError("final check failed")]
        with self.assertRaisesRegex(ValueError, "final check failed"):
            REPAIR(self.launcher, self.versions)
        self.assertEqual(tuple(path.read_bytes() for path in self.files), before)
        self.assertEqual(self.launcher.rows[1]["version"], NEW)
        self.assertTrue(self.launcher.rows[0]["selected"])
        self.assertFalse((self.workshop / ".repair-dimstorage").exists())

    def test_archive_only_repair_requires_exact_pinned_input(self):
        self.set_prior_archive_revision()
        for path in self.archives:
            path.write_bytes(b"changed during precheck")
        before = tuple(path.read_bytes() for path in self.files)
        with self.assertRaisesRegex(ValueError, "differs from the previous Workshop pin"):
            REPAIR(self.launcher, self.versions)
        self.assertEqual(tuple(path.read_bytes() for path in self.files), before)
        self.stock_ae2.assert_not_called()
        self.patch_ae2.assert_not_called()

    def controls_case(self, *, current=True):
        if current:
            self.assertTrue(REPAIR(self.launcher, self.versions)[1])
        self.launcher.builds = 0
        self.check.reset_mock()
        self.reuse.reset_mock()
        self.stock_ae2.reset_mock()
        self.patch_ae2.reset_mock()
        ae2 = self.pins["pack/workshop-terminal.json"]["ae2"]
        ae2["original"] = sha256(b"old WASM").hexdigest()
        ae2["sha256"] = sha256(b"new WASM").hexdigest()
        self.job_controls_pin = {
            "file": ae2["file"],
            "version": "0.8.7-preview.12.1+infinity.7",
            "original": ae2["original"],
            "patch_base": ae2["sha256"],
            "sha256": sha256(CONTROLS_ARCHIVE).hexdigest(),
        }
        record = json.loads(self.receipt.read_bytes())
        for side in ("client", "server"):
            record[side]["ae2_horizon"] = ae2["sha256" if current else "original"]
        self.receipt.write_text(json.dumps(record))
        self.patch_controls = Mock(return_value=CONTROLS_ARCHIVE)
        self.enterContext(patch.dict(GLOBALS, controls_payload=self.patch_controls))
        self.enterContext(patch.dict(GLOBALS["PAIR"], controls_pin=lambda _: self.job_controls_pin))
        return ae2

    def assert_archive_switch(self, before, payload):
        expected = json.loads(before[self.receipt])
        digest = sha256(payload).hexdigest()
        for side in ("client", "server"):
            expected[side]["ae2_horizon"] = digest
        self.assertEqual(json.loads(self.receipt.read_bytes()), expected)
        for path, original in before.items():
            if path != self.receipt:
                self.assertEqual(path.read_bytes(), payload if path in self.archives else original, path.name)

    def test_job_controls_opt_in_and_restore_change_only_archive_pair_and_receipt(self):
        ae2 = self.controls_case()
        cache = self.home / "retained-ae2.hmod"
        cache.hardlink_to(self.archives[0])
        before = {path: path.read_bytes() for path in self.files}
        self.assertFalse(REPAIR(self.launcher, self.versions)[1])
        self.assertEqual({path: path.read_bytes() for path in self.files}, before)
        self.patch_controls.assert_not_called()

        self.assertTrue(REPAIR(self.launcher, self.versions, job_controls=True)[1])
        self.assert_archive_switch(before, CONTROLS_ARCHIVE)
        self.patch_controls.assert_called_once_with(b"old WASM", ae2)
        self.assertEqual(cache.read_bytes(), b"new WASM")
        selected = {path: path.read_bytes() for path in self.files}
        self.assertFalse(REPAIR(self.launcher, self.versions, job_controls=True)[1])
        self.assertFalse(REPAIR(self.launcher, self.versions)[1])
        self.assertEqual({path: path.read_bytes() for path in self.files}, selected)
        self.patch_controls.assert_called_once()

        self.assertTrue(REPAIR(self.launcher, self.versions, restore_controls=True)[1])
        self.assert_archive_switch(selected, b"new WASM")
        restored = {path: path.read_bytes() for path in self.files}
        self.assertFalse(REPAIR(self.launcher, self.versions, restore_controls=True)[1])
        self.assertEqual({path: path.read_bytes() for path in self.files}, restored)
        self.assertEqual(self.launcher.builds, 0)
        self.assertEqual(self.launcher.rows[1]["version"], NEW)
        self.assertTrue(self.launcher.rows[0]["selected"])
        self.reuse.assert_not_called()

    def test_job_controls_can_be_selected_during_reviewed_legacy_repair(self):
        ae2 = self.controls_case(current=False)
        before = {path: path.read_bytes() for path in self.files}
        with self.assertRaisesRegex(ValueError, "Restore requires a current Workshop AE2 pair"):
            REPAIR(self.launcher, self.versions, restore_controls=True)
        self.assertEqual({path: path.read_bytes() for path in self.files}, before)
        self.assertEqual(self.launcher.builds, 0)
        self.assertTrue(REPAIR(self.launcher, self.versions, job_controls=True)[1])
        self.assertEqual(self.launcher.builds, 1)
        self.assertEqual(self.launcher.rows[1]["version"], NEW)
        self.patch_controls.assert_called_once_with(b"old WASM", ae2)
        self.assertEqual([path.read_bytes() for path in self.archives], [CONTROLS_ARCHIVE] * 2)
        record = json.loads(self.receipt.read_bytes())
        for side in ("client", "server"):
            self.assertEqual(record[side]["ae2_horizon"], self.job_controls_pin["sha256"])
        self.assertEqual(self.save.read_bytes(), b"existing world")

    def test_wear_repair_preserves_installed_job_controls(self):
        self.controls_case()
        self.assertTrue(REPAIR(self.launcher, self.versions, job_controls=True)[1])
        self.set_stock_wear()
        before = {path: path.read_bytes() for path in self.files}
        archive_inodes = [path.stat().st_ino for path in self.archives]
        self.patch_controls.reset_mock()
        self.stock_ae2.reset_mock()

        self.assertTrue(REPAIR(self.launcher, self.versions)[1])
        expected = json.loads(before[self.receipt])
        expected["client"]["durabilityviewer"] = self.wear_digest
        self.assertEqual(json.loads(self.receipt.read_bytes()), expected)
        self.assertEqual(self.wear.read_bytes(), b"fixed wear")
        for path in before.keys() - {self.receipt, self.wear}:
            self.assertEqual(path.read_bytes(), before[path], path.name)
        self.assertEqual([path.stat().st_ino for path in self.archives], archive_inodes)
        self.patch_controls.assert_not_called()
        self.stock_ae2.assert_not_called()
        self.patch_ae2.assert_not_called()
        self.assertEqual(self.launcher.builds, 0)

    def test_job_controls_reject_mixed_and_unreviewed_archives_before_changes(self):
        ae2 = self.controls_case()
        record = json.loads(self.receipt.read_bytes())
        for request, prior in (({"job_controls": True}, ae2["sha256"]),
                               ({"restore_controls": True}, self.job_controls_pin["sha256"])):
            for side in ("client", "server"):
                record[side]["ae2_horizon"] = prior
            self.receipt.write_text(json.dumps(record))
            for payloads in ((b"new WASM", CONTROLS_ARCHIVE), (b"unreviewed WASM",) * 2):
                with self.subTest(request=request, payloads=payloads):
                    for path, payload in zip(self.archives, payloads, strict=True):
                        path.write_bytes(payload)
                    before = {path: path.read_bytes() for path in self.files}
                    with self.assertRaisesRegex(ValueError, "AE2|archive"):
                        REPAIR(self.launcher, self.versions, **request)
                    self.assertEqual({path: path.read_bytes() for path in self.files}, before)
                    self.assertFalse((self.workshop / ".repair-dimstorage").exists())

        record["client"]["ae2_horizon"] = ae2["sha256"]
        self.receipt.write_text(json.dumps(record))
        before = {path: path.read_bytes() for path in self.files}
        with self.assertRaisesRegex(ValueError, "client and server AE2 archives differ"):
            REPAIR(self.launcher, self.versions, job_controls=True)
        self.assertEqual({path: path.read_bytes() for path in self.files}, before)
        self.patch_controls.assert_not_called()
        self.stock_ae2.assert_not_called()
        self.patch_ae2.assert_not_called()
        self.assertEqual(self.launcher.builds, 0)

    def test_job_controls_switch_in_either_direction_rolls_back_after_failed_check(self):
        self.controls_case()

        def check_failure(request, target):
            before = {path: path.read_bytes() for path in self.files}
            checks = 0

            def fail_final_check(*_, **__):
                nonlocal checks
                checks += 1
                if checks == 2:
                    self.assert_archive_switch(before, target)
                    raise ValueError("final controls check failed")

            self.check.side_effect = fail_final_check
            with self.assertRaisesRegex(ValueError, "final controls check failed"):
                REPAIR(self.launcher, self.versions, **request)
            self.assertEqual({path: path.read_bytes() for path in self.files}, before)
            self.assertFalse((self.workshop / ".repair-dimstorage").exists())
            self.check.side_effect = None

        check_failure({"job_controls": True}, CONTROLS_ARCHIVE)
        self.assertTrue(REPAIR(self.launcher, self.versions, job_controls=True)[1])
        check_failure({"restore_controls": True}, b"new WASM")
        self.assertEqual(self.launcher.builds, 0)
        self.assertEqual(self.launcher.rows[1]["version"], NEW)
        self.assertTrue(self.launcher.rows[0]["selected"])

    def test_windows_project_move_retries_only_brief_sharing_failures(self):
        move = GLOBALS["move_project"]
        source, target = self.workshop / "move-from", self.workshop / "move-to"
        source.mkdir()
        denied = PermissionError("busy")
        denied.winerror = 5
        with patch.object(Path, "rename", side_effect=[denied, None]) as rename, patch("time.sleep") as sleep:
            move(source, target)
            self.assertEqual(rename.call_count, 2)
            sleep.assert_called_once()
        with patch.object(Path, "rename", side_effect=denied) as rename, patch("time.sleep"):
            with self.assertRaises(PermissionError):
                move(source, target)
            self.assertEqual(rename.call_count, 5)
        with patch.object(Path, "rename", side_effect=PermissionError("other")) as rename:
            with self.assertRaises(PermissionError):
                move(source, target)
            rename.assert_called_once()
        with patch.object(Path, "rename", side_effect=denied) as rename, patch("time.sleep", side_effect=lambda _: target.mkdir()):
            with self.assertRaisesRegex(ValueError, "changed during repair"):
                move(source, target)
            rename.assert_called_once()

    def mining_case(self):
        self.controls_case()
        self.mining_originals = {"ae2_horizon": b"new WASM", "gearbox_veinminer": b"original Vein Miner",
                                 "autopickup": b"original AutoPickup"}
        self.mining_trial = {key: f"experimental {key}".encode() for key in GLOBALS["MINING"]["KEYS"]}
        pins = {key: pin | {"original": sha256(self.mining_originals[key]).hexdigest(),
                            "sha256": sha256(self.mining_trial[key]).hexdigest()}
                for key, pin in GLOBALS["MINING"]["PINS"].items()}
        self.legacy_pickup = b"previous experimental AutoPickup"
        pins["autopickup"]["legacy"] = pins["autopickup"]["legacy"] | {
            "sha256": sha256(self.legacy_pickup).hexdigest()
        }
        self.enterContext(patch.dict(GLOBALS["MINING"]["PINS"], pins, clear=True))
        self.mining_backup = self.workshop / GLOBALS["MINING"]["BACKUP"]
        self.mining_files = {}
        self.mining_inputs = []
        record = json.loads(self.receipt.read_bytes())
        for key in GLOBALS["MINING"]["KEYS"]:
            pin = pins[key]
            source = self.versions.parent / (key + "-trial.hmod")
            source.write_bytes(self.mining_trial[key])
            self.mining_inputs.append(source)
            for side, home in (("client", self.home), ("server", self.workshop / "server")):
                path = home / "horizon-mods" / pin["file"]
                path.write_bytes(self.mining_originals[key])
                self.mining_files[(side, key)] = path
                record[side][key] = pin["original"]
        self.receipt.write_bytes((json.dumps(record, indent=2, sort_keys=True) + "\n").encode())
        self.files = tuple(dict.fromkeys((*self.files, *self.mining_files.values(), *self.mining_inputs)))

    def mining_snapshot(self):
        backup = ({path.name: path.read_bytes() for path in self.mining_backup.iterdir()}
                  if self.mining_backup.exists() else None)
        return {path: path.read_bytes() for path in self.files}, backup

    def assert_mining_switch(self, before, expected):
        files, _ = self.mining_snapshot()
        receipt = json.loads(before[self.receipt])
        replacements = {}
        for (side, key), path in self.mining_files.items():
            replacements[path] = expected[key]
            receipt[side][key] = sha256(expected[key]).hexdigest()
        self.assertEqual(json.loads(files.pop(self.receipt)), receipt)
        self.assertEqual(files, {path: replacements.get(path, data) for path, data in before.items()
                                 if path != self.receipt})

    def test_mining_trial_restores_exact_standard_and_controls_pairs(self):
        self.mining_case()
        retained = self.versions.parent / "retained-ae2.hmod"
        retained.hardlink_to(self.archives[0])
        for controls in (False, True):
            with self.subTest(controls=controls):
                if controls:
                    self.assertTrue(REPAIR(self.launcher, self.versions, job_controls=True)[1])
                originals = self.mining_originals | {"ae2_horizon": CONTROLS_ARCHIVE if controls else b"new WASM"}
                before = self.mining_snapshot()
                self.assertTrue(REPAIR(self.launcher, self.versions, mining_trial=self.mining_inputs)[1])
                self.assert_mining_switch(before[0], self.mining_trial)
                trial = self.mining_snapshot()
                self.assertEqual(trial[1], {sha256(data).hexdigest() + ".hmod": data for data in originals.values()})
                self.assertEqual(retained.read_bytes(), b"new WASM")
                self.assertFalse(REPAIR(self.launcher, self.versions, mining_trial=self.mining_inputs)[1])
                self.assertEqual(self.mining_snapshot(), trial)
                self.assertTrue(REPAIR(self.launcher, self.versions, restore_mining=True)[1])
                self.assertEqual(self.mining_snapshot(), before)
                self.assertFalse(REPAIR(self.launcher, self.versions, restore_mining=True)[1])
        self.assertEqual(self.launcher.builds, 0)
        self.reuse.assert_not_called()

    def test_legacy_mining_trial_requires_restore_before_migrating(self):
        self.mining_case()
        self.assertTrue(REPAIR(self.launcher, self.versions, job_controls=True)[1])
        pickup = GLOBALS["MINING"]["PINS"]["autopickup"]
        legacy_input = self.versions.parent / "legacy-autopickup.hmod"
        legacy_input.write_bytes(self.legacy_pickup)
        self.files = (*self.files, legacy_input)
        before = self.mining_snapshot()
        with patch.dict(pickup, pickup["legacy"]):
            self.assertTrue(REPAIR(self.launcher, self.versions,
                                   mining_trial=[*self.mining_inputs[:-1], legacy_input])[1])
        self.assert_mining_switch(before[0], self.mining_trial | {"autopickup": self.legacy_pickup})
        legacy = self.mining_snapshot()
        record = json.loads(self.receipt.read_bytes())
        self.assertEqual(GLOBALS["MINING"]["installed_pins"](record)["autopickup"], pickup | pickup["legacy"])
        with self.assertRaisesRegex(ValueError, "--restore-mining before switching"):
            REPAIR(self.launcher, self.versions, mining_trial=self.mining_inputs)
        self.assertEqual(self.mining_snapshot(), legacy)
        self.assertTrue(REPAIR(self.launcher, self.versions, restore_mining=True)[1])
        self.assertEqual(self.mining_snapshot(), before)
        with self.assertRaisesRegex(ValueError, "Unexpected mining archive"):
            REPAIR(self.launcher, self.versions, mining_trial=[*self.mining_inputs[:-1], legacy_input])
        self.assertEqual(self.mining_snapshot(), before)
        self.assertTrue(REPAIR(self.launcher, self.versions, mining_trial=self.mining_inputs)[1])
        self.assert_mining_switch(before[0], self.mining_trial)
        self.assertEqual(self.mining_snapshot()[1], legacy[1])
        self.assertTrue(REPAIR(self.launcher, self.versions, restore_mining=True)[1])
        self.assertEqual(self.mining_snapshot(), before)

    def test_mining_trial_survives_wear_repair_and_refuses_ae2_only_switches(self):
        self.mining_case()
        self.assertTrue(REPAIR(self.launcher, self.versions, mining_trial=self.mining_inputs)[1])
        self.set_stock_wear()
        before, backup = self.mining_snapshot()
        self.assertTrue(REPAIR(self.launcher, self.versions)[1])
        repaired, saved = self.mining_snapshot()
        self.assertEqual(saved, backup)
        expected = json.loads(before[self.receipt])
        expected["client"]["durabilityviewer"] = self.wear_digest
        self.assertEqual(json.loads(repaired[self.receipt]), expected)
        self.assertEqual(repaired[self.wear], b"fixed wear")
        self.assertEqual({p: repaired[p] for p in before.keys() - {self.wear, self.receipt}},
                         {p: before[p] for p in before.keys() - {self.wear, self.receipt}})
        for flag in ("job_controls", "restore_controls"):
            with self.subTest(flag=flag), self.assertRaisesRegex(ValueError, "restore-mining"):
                REPAIR(self.launcher, self.versions, **{flag: True})
            self.assertEqual(self.mining_snapshot(), (repaired, saved))
        self.assertEqual(self.launcher.builds, 0)

    def test_mining_trial_refuses_tampered_archives_and_mismatched_receipts(self):
        self.mining_case()
        for path in (self.mining_inputs[1], self.mining_files[("server", "autopickup")]):
            with self.subTest(file=path.name):
                old = path.read_bytes()
                path.write_bytes(b"unreviewed bytes")
                before = self.mining_snapshot()
                with self.assertRaisesRegex(ValueError, "Unexpected mining archive"):
                    REPAIR(self.launcher, self.versions, mining_trial=self.mining_inputs)
                self.assertEqual(self.mining_snapshot(), before)
                path.write_bytes(old)

        receipt = json.loads(self.receipt.read_bytes())
        receipt["server"]["gearbox_veinminer"] = sha256(self.mining_trial["gearbox_veinminer"]).hexdigest()
        self.receipt.write_text(json.dumps(receipt))
        before = self.mining_snapshot()
        with self.assertRaisesRegex(ValueError, "Unexpected mining trial pair"):
            REPAIR(self.launcher, self.versions, mining_trial=self.mining_inputs)
        self.assertEqual(self.mining_snapshot(), before)
        self.assertFalse((self.workshop / ".repair-dimstorage").exists())

    def test_mining_trial_rolls_back_either_switch_after_a_failed_post_check(self):
        self.mining_case()

        def check_failure(request, expected):
            before, backup = self.mining_snapshot()

            def fail_final_check(*_, **__):
                if self.check.call_count == 2:
                    self.assert_mining_switch(before, expected)
                    self.assertEqual(self.mining_snapshot()[1], backup)
                    raise ValueError("final mining check failed")

            self.check.reset_mock(side_effect=True)
            self.check.side_effect = fail_final_check
            with self.assertRaisesRegex(ValueError, "final mining check failed"):
                REPAIR(self.launcher, self.versions, **request)
            self.assertEqual(self.mining_snapshot(), (before, backup))
            self.assertFalse((self.workshop / ".repair-dimstorage").exists())
            self.check.side_effect = None

        check_failure({"mining_trial": self.mining_inputs}, self.mining_trial)
        self.assertTrue(REPAIR(self.launcher, self.versions, mining_trial=self.mining_inputs)[1])
        check_failure({"restore_mining": True}, self.mining_originals)
        self.assertEqual(self.launcher.builds, 0)
        self.assertEqual(self.launcher.rows[1]["version"], NEW)
        self.assertTrue(self.launcher.rows[0]["selected"])

    def test_mining_trial_requires_complete_verified_originals(self):
        self.mining_case()
        self.assertTrue(REPAIR(self.launcher, self.versions, mining_trial=self.mining_inputs)[1])
        backups = tuple(self.mining_backup.iterdir())
        backups[0].unlink()
        for error in ("Unexpected contents in mining trial originals", "Unexpected mining archive"):
            before = self.mining_snapshot()
            for request in ({"restore_mining": True}, {"mining_trial": self.mining_inputs}):
                with self.subTest(error=error, adding_trial="mining_trial" in request), self.assertRaisesRegex(ValueError, error):
                    REPAIR(self.launcher, self.versions, **request)
                self.assertEqual(self.mining_snapshot(), before)
            backups[0].write_bytes(b"tampered backup contents")
        for path in backups:
            path.unlink()
        self.mining_backup.rmdir()
        before = self.mining_snapshot()
        with self.assertRaisesRegex(ValueError, "Missing mining trial originals"):
            REPAIR(self.launcher, self.versions, restore_mining=True)
        self.assertEqual(self.mining_snapshot(), before)
        self.assertFalse((self.workshop / ".repair-dimstorage").exists())

    def test_mining_trial_refuses_conflicting_options_and_pending_standard_repair(self):
        self.mining_case()
        before = self.mining_snapshot()
        for flag, value in (("restore_mining", True), ("job_controls", True), ("restore_controls", True),
                            ("safe_quarry", True), ("atm_seeds", True), ("mek_upgrades", self.mining_inputs[0])):
            with self.subTest(flag=flag), self.assertRaisesRegex(ValueError, "separately"):
                REPAIR(self.launcher, self.versions, mining_trial=self.mining_inputs, **{flag: value})
        self.check.assert_not_called()
        self.assertEqual(self.mining_snapshot(), before)
        self.set_stock_wear()
        before = self.mining_snapshot()
        with self.assertRaisesRegex(ValueError, "standard Workshop repair"):
            REPAIR(self.launcher, self.versions, mining_trial=self.mining_inputs)
        self.assertEqual(self.mining_snapshot(), before)

    def test_core_only_repair_replaces_links_without_build_or_unrelated_changes(self):
        self.assertTrue(REPAIR(self.launcher, self.versions)[1])
        cache = self.versions.parent / CORE["FILE"]
        cache.write_bytes(CORE_STOCK)
        old_record = json.loads(self.receipt.read_bytes())
        for side, path in zip(("client", "server"), self.core_files, strict=True):
            path.unlink()
            path.hardlink_to(cache)
            old_record[side][CORE["KEY"]] = CORE["ORIGINAL"]
        self.receipt.write_text(json.dumps(old_record))
        before = {path: path.read_bytes() for path in self.files}
        self.reuse.reset_mock()
        self.patch_ae2.reset_mock()
        self.assertTrue(REPAIR(self.launcher, self.versions)[1])
        self.reuse.assert_not_called()
        self.patch_ae2.assert_not_called()
        self.assertEqual(self.launcher.builds, 1)
        self.assertEqual(self.launcher.rows[1]["version"], NEW)
        self.assertEqual(cache.read_bytes(), CORE_STOCK)
        for side, path in zip(("client", "server"), self.core_files, strict=True):
            self.assertEqual(path.read_bytes(), CORE_PATCHED)
            old_record[side][CORE["KEY"]] = CORE["SHA256"]
        self.assertEqual(json.loads(self.receipt.read_bytes()), old_record)
        for path in before.keys() - {*self.core_files, self.receipt}:
            self.assertEqual(path.read_bytes(), before[path], path.name)
        self.assertFalse(REPAIR(self.launcher, self.versions)[1])

    def test_core_repair_refuses_mixed_or_unexpected_bytes_and_receipts(self):
        for client, server, error in (
            (CORE_STOCK, CORE_PATCHED, "Infinity Core archives differ"),
            (CORE_PATCHED, CORE_PATCHED, "Infinity Core archive differs from the Workshop receipt"),
        ):
            for path, data in zip(self.core_files, (client, server), strict=True):
                path.write_bytes(data)
            before = tuple(path.read_bytes() for path in self.files)
            with self.subTest(error=error), self.assertRaisesRegex(ValueError, error):
                REPAIR(self.launcher, self.versions)
            self.assertEqual(tuple(path.read_bytes() for path in self.files), before)
        receipt = json.loads(self.receipt.read_bytes())
        receipt["server"][CORE["KEY"]] = CORE["SHA256"]
        self.receipt.write_text(json.dumps(receipt))
        self.check.reset_mock()
        with self.assertRaisesRegex(ValueError, "matching reviewed Infinity Core pins"):
            REPAIR(self.launcher, self.versions)
        self.check.assert_not_called()
        self.assertEqual(self.launcher.builds, 0)

    def set_crystalite_pack(self):
        self.layers.write_bytes(b"crystalite layers")
        receipt = json.loads(self.receipt.read_bytes())
        receipt["resources"][self.layers.name] = self.crystalite_digest
        self.receipt.write_text(json.dumps(receipt))
        return tuple(path.read_bytes() for path in self.files)

    def test_layers_only_upgrade_leaves_native_and_ae2_unchanged(self):
        self.assertTrue(REPAIR(self.launcher, self.versions)[1])
        before = self.set_crystalite_pack()
        self.reuse.reset_mock()
        self.patch_ae2.reset_mock()
        self.assertTrue(REPAIR(self.launcher, self.versions)[1])
        self.reuse.assert_not_called()
        self.patch_ae2.assert_not_called()
        self.render_layers.assert_called_once_with(crystalite=True, cinnamon=True)
        self.assertEqual(self.launcher.builds, 1)
        for path, content in zip(self.files, before, strict=True):
            if path == self.layers:
                self.assertEqual(path.read_bytes(), b"cinnamon layers")
            elif path == self.receipt:
                self.assertEqual(json.loads(path.read_bytes()), json.loads(content) | {
                    "resources": {self.layers.name: self.cinnamon_digest},
                })
            else:
                self.assertEqual(path.read_bytes(), content)
        self.assertFalse(REPAIR(self.launcher, self.versions)[1])

    def test_upgrade_layers_with_archives_and_unchanged_engine(self):
        self.set_prior_archive_revision()
        self.set_crystalite_pack()
        self.assertTrue(REPAIR(self.launcher, self.versions)[1])
        self.assertEqual(self.launcher.builds, 0)
        self.assertEqual(self.layers.read_bytes(), b"cinnamon layers")
        self.assertEqual([path.read_bytes() for path in self.archives], [b"newer WASM", b"newer WASM"])

    def test_upgrade_layers_with_reused_native_build(self):
        self.set_previous_terminal_revision()
        self.set_crystalite_pack()
        self.reuse.return_value = self.engine
        self.assertTrue(REPAIR(self.launcher, self.versions)[1])
        self.assertEqual(self.launcher.rows[1]["version"], NEW)
        self.assertEqual(self.launcher.builds, 0)
        self.assertEqual(self.layers.read_bytes(), b"cinnamon layers")
        self.upgrade_jei.assert_called_once()

    def test_layers_bad_input_or_output_does_not_write(self):
        for invalid in ("installed", "rendered"):
            with self.subTest(invalid=invalid):
                self.set_crystalite_pack()
                if invalid == "installed":
                    self.layers.write_bytes(b"changed pack")
                else:
                    self.render_layers.return_value = b"unexpected pack"
                before = tuple(path.read_bytes() for path in self.files)
                with self.assertRaisesRegex(ValueError, f"The {invalid} layer resource pack differs"):
                    REPAIR(self.launcher, self.versions)
                self.assertEqual(tuple(path.read_bytes() for path in self.files), before)
                self.assertEqual(self.launcher.builds, 0)

    def set_stock_wear(self):
        self.wear.write_bytes(b"stock wear")
        receipt = json.loads(self.receipt.read_bytes())
        receipt["client"]["durabilityviewer"] = self.stock_wear_digest
        self.receipt.write_text(json.dumps(receipt))

    def test_wear_only_upgrade_changes_only_client_mod_and_receipt(self):
        self.assertTrue(REPAIR(self.launcher, self.versions)[1])
        self.set_stock_wear()
        before = {path: path.read_bytes() for path in self.files}
        self.reuse.reset_mock()
        self.patch_ae2.reset_mock()
        self.assertTrue(REPAIR(self.launcher, self.versions)[1])
        self.assertEqual(self.wear.read_bytes(), b"fixed wear")
        expected = json.loads(before[self.receipt])
        expected["client"]["durabilityviewer"] = self.wear_digest
        self.assertEqual(json.loads(self.receipt.read_bytes()), expected)
        self.assertEqual(self.launcher.rows[1]["version"], NEW)
        self.assertTrue(self.launcher.rows[0]["selected"])
        self.reuse.assert_not_called()
        self.patch_ae2.assert_not_called()
        self.patch_wear.assert_called_once_with(b"stock wear")
        self.assertEqual({path: path.read_bytes() for path in self.files if path not in (self.wear, self.receipt)},
                         {path: data for path, data in before.items() if path not in (self.wear, self.receipt)})
        self.assertFalse(REPAIR(self.launcher, self.versions)[1])

    def test_wear_repair_preserves_the_installed_compact_archives_and_pins(self):
        self.assertTrue(REPAIR(self.launcher, self.versions)[1])
        self.set_stock_wear()
        name = "compact_blocks-0.1.1.hmod"
        cache = self.versions.parent / name
        cache.write_bytes(b"reviewed Compact Blocks fixture")
        archives = [path.with_name(name) for path in self.archives]
        for path in archives:
            path.hardlink_to(cache)
        installed = sha256(cache.read_bytes()).hexdigest()
        recorded = json.loads(self.receipt.read_bytes())
        for side in GLOBALS["PAIR"]["SIDES"]:
            recorded[side]["compact_blocks"] = installed
        self.receipt.write_text(json.dumps(recorded))

        self.assertTrue(REPAIR(self.launcher, self.versions)[1])
        expected = recorded | {"client": recorded["client"] | {"durabilityviewer": self.wear_digest}}
        self.assertEqual(json.loads(self.receipt.read_bytes()), expected)
        self.assertEqual(sha256(cache.read_bytes()).hexdigest(), installed)
        self.assertTrue(all(path.samefile(cache) for path in archives))
        self.assertEqual(self.launcher.builds, 1)

    def test_wear_only_repair_rolls_back_on_failed_final_check(self):
        self.assertTrue(REPAIR(self.launcher, self.versions)[1])
        self.set_stock_wear()
        before = tuple(path.read_bytes() for path in self.files)
        self.check.side_effect = [None, ValueError("final check failed")]
        with self.assertRaisesRegex(ValueError, "final check failed"):
            REPAIR(self.launcher, self.versions)
        self.assertEqual(tuple(path.read_bytes() for path in self.files), before)
        self.assertEqual(self.launcher.rows[1]["version"], NEW)
        self.assertFalse((self.workshop / ".repair-dimstorage").exists())

    def set_silver_revision(self, data=b"stock silver"):
        for path in self.silver:
            path.write_bytes(data)
        receipt = json.loads(self.receipt.read_bytes())
        receipt["world"][self.silver_name] = sha256(data).hexdigest()
        self.receipt.write_text(json.dumps(receipt))

    def test_silver_only_upgrade_needs_no_native_build(self):
        self.assertTrue(REPAIR(self.launcher, self.versions)[1])
        self.set_silver_revision()
        self.reuse.reset_mock()
        self.assertTrue(REPAIR(self.launcher, self.versions)[1])
        self.reuse.assert_not_called()
        self.patch_silver.assert_called_once_with(b"stock silver")
        self.assertEqual(self.launcher.builds, 1)
        self.assertEqual(self.launcher.rows[1]["version"], NEW)
        self.assertEqual(self.save.read_bytes(), b"existing world")
        self.assertEqual([path.read_bytes() for path in self.silver], [b"fixed silver"] * 2)
        self.assertEqual(json.loads(self.receipt.read_bytes())["world"][self.silver_name], self.silver_digest)
        self.assertFalse(REPAIR(self.launcher, self.versions)[1])

    def test_silver_mixed_versions_refuse_to_write(self):
        self.set_silver_revision(b"silver only")
        self.silver[0].write_bytes(b"stock silver")
        before = tuple(path.read_bytes() for path in self.files)
        with self.assertRaisesRegex(ValueError, "Unexpected original Workshop silver datapack"):
            REPAIR(self.launcher, self.versions)
        self.assertEqual(tuple(path.read_bytes() for path in self.files), before)
        self.patch_silver.assert_not_called()
        self.assertEqual(self.launcher.builds, 0)

    def test_previous_silver_only_upgrade_needs_no_native_build(self):
        self.assertTrue(REPAIR(self.launcher, self.versions)[1])
        self.set_silver_revision(b"silver only")
        self.reuse.reset_mock()
        self.assertTrue(REPAIR(self.launcher, self.versions)[1])
        self.reuse.assert_not_called()
        self.patch_silver.assert_called_once_with(b"silver only")
        self.assertEqual(self.launcher.rows[1]["version"], NEW)
        self.assertEqual(self.launcher.builds, 1)
        self.assertEqual([path.read_bytes() for path in self.silver], [b"fixed silver"] * 2)
        self.assertEqual(json.loads(self.receipt.read_bytes())["world"][self.silver_name], self.silver_digest)

    def test_salt_tag_repair_updates_both_worlds_without_a_native_build(self):
        self.assertTrue(REPAIR(self.launcher, self.versions)[1])
        self.set_silver_revision(b"silver and anchors")
        self.reuse.reset_mock()

        self.assertTrue(REPAIR(self.launcher, self.versions)[1])
        self.assertFalse(REPAIR(self.launcher, self.versions)[1])
        self.reuse.assert_not_called()
        self.patch_silver.assert_called_once_with(b"silver and anchors")
        self.assertEqual(self.launcher.builds, 1)
        self.assertEqual([path.read_bytes() for path in self.silver], [b"fixed silver"] * 2)
        self.assertEqual(json.loads(self.receipt.read_bytes())["world"][self.silver_name], self.silver_digest)

    def test_joint_upgrade_rolls_back_layers_and_native_changes(self):
        self.set_crystalite_pack()
        self.set_stock_wear()
        self.set_silver_revision(b"silver only")
        before = tuple(path.read_bytes() for path in self.files)
        self.check.side_effect = [None, ValueError("final check failed")]
        with self.assertRaisesRegex(ValueError, "final check failed"):
            REPAIR(self.launcher, self.versions)
        self.assertEqual(tuple(path.read_bytes() for path in self.files), before)
        self.assertEqual(self.launcher.rows[1]["version"], OLD)
        self.assertTrue(self.launcher.rows[0]["selected"])
        self.assertFalse((self.workshop / ".repair-dimstorage").exists())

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
