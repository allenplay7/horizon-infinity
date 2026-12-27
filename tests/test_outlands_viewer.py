"""The two viewer editions share one world and one launcher instance."""
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
VIEW = runpy.run_path(str(ROOT / "tools/outlands-viewer.py"))
CHANGE = VIEW["change"]
SCOPE = CHANGE.__globals__
STOCK = VIEW["STOCK"]


class Launcher:
    def __init__(self, home):
        self.row = dict(id="t", name="Test", home=str(home), version=STOCK, selected=False)
        self.other = dict(id="d", name="Default", selected=True)
        self.builds = 0
        self.fail = False

    def query(self, group, op, *args):
        assert group == "instance"
        if op == "list":
            return [dict(self.row), dict(self.other)]
        if op == "version":
            assert args[0] == self.row["id"]
            self.row["version"] = args[1]
        elif op == "select":
            self.other["selected"] = args[0] == "d"
            self.row["selected"] = not self.other["selected"]
        else:
            raise AssertionError(op)

    def build(self, folder, ident):
        self.query("instance", "select", ident)
        self.builds += 1
        self.row["version"] = "native"
        if self.fail:
            raise ValueError("Build failed")


class ViewerTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.client, self.server = self.root / "client", self.root / "server"
        self.client.mkdir()
        self.server.mkdir()
        self.launcher = Launcher(self.client)
        self.current = {self.client: False, self.server: False}

    def profile_files(self):
        worlds = {self.client: self.client / "saves", self.server: self.server}
        for home, worlds_dir in worlds.items():
            (home / "horizon-mods").mkdir()
            (home / "horizon-mods.txt").touch()
            (worlds_dir / "InfinityOutlandsPlus/datapacks").mkdir(parents=True)

    def archive(self, home, mod, version, filename=None):
        path = home / "horizon-mods" / (filename or f"{mod}-{version}.hmod")
        with ZipFile(path, "w") as archive:
            archive.writestr("horizon-mod.toml", f'id = "{mod}"\nversion = "{version}"\n')
        return path

    def validate(self, homes, target):
        for home in homes:
            self.assertEqual(self.current[home], target)

    def swap(self, home, target):
        self.assertNotEqual(self.current[home], target)
        self.current[home] = target

    def change(self, target, trust=True, fail_second=False):
        def switch(home, native):
            if fail_second and home == self.server:
                raise ValueError("Server changed")
            self.swap(home, native)

        with patch.dict(SCOPE, {"source": lambda root, cache: root, "validate": self.validate,
                                "FILES": {"switch": switch},
                                "verify": lambda folder, version: folder / version}):
            return CHANGE(self.launcher, self.root, "Test", self.server, target, trust)

    def assert_clean(self):
        self.assertTrue(self.launcher.other["selected"])
        for home in self.current:
            self.assertFalse((home / ".infinity-viewer.lock").exists())

    def test_pair_switch_inspect_restore(self):
        self.assertIsNone(self.change(None))
        self.assertEqual(self.change(True), self.root / "native")
        self.assertEqual(self.change(None), self.root / "native")
        self.assert_clean()
        self.assertTrue(all(self.current.values()))
        self.assertIsNone(self.change(False))
        self.assert_clean()
        self.assertEqual(self.launcher.builds, 1)
        self.assertEqual(self.launcher.row["version"], STOCK)
        self.assertFalse(any(self.current.values()))

    def test_requires_explicit_native_trust(self):
        with self.assertRaisesRegex(ValueError, "trust-native-code"):
            self.change(True, trust=False)
        self.assertEqual(self.launcher.builds, 0)
        self.assert_clean()

    def test_failed_build_restores_launcher_and_both_profiles(self):
        self.launcher.fail = True
        with self.assertRaisesRegex(ValueError, "Build failed"):
            self.change(True)
        self.assertEqual(self.launcher.row["version"], STOCK)
        self.assertFalse(any(self.current.values()))
        self.assert_clean()

    def test_second_swap_failure_undoes_first(self):
        with self.assertRaisesRegex(ValueError, "Server changed"):
            self.change(True, fail_second=True)
        self.assertEqual(self.launcher.builds, 0)
        self.assertFalse(any(self.current.values()))
        self.assert_clean()

    def test_lock_conflict_keeps_other_lock(self):
        marker = self.server / ".infinity-viewer.lock"
        marker.touch()
        with self.assertRaises(FileExistsError):
            self.change(True)
        self.assertTrue(marker.exists())
        self.assertFalse((self.client / marker.name).exists())
        self.assertEqual(self.launcher.builds, 0)

    def test_mismatch_of_world_packs_is_refused(self):
        self.profile_files()
        for home, root in ((self.client, self.client / "saves"), (self.server, self.server)):
            (root / "InfinityOutlandsPlus/datapacks/pack.zip").write_bytes(home.name.encode())
        with patch.dict(SCOPE["FILES"], {"check": lambda *_: None}), patch.dict(
            SCOPE["CHECK"], {"check": lambda *a, **kw: []}
        ):
            with self.assertRaisesRegex(ValueError, "World pack pack.zip differs"):
                VIEW["validate"]([self.client, self.server], False)

    def test_mismatched_active_or_parked_wasm_editions_block_switch(self):
        versions = {self.client: "0.5.0", self.server: "0.5.0+infinity.3"}
        with patch.dict(SCOPE["FILES"], {"check": lambda home, _: versions[home]}), patch.dict(
            SCOPE["CHECK"], {"check": lambda *a, **kw: [], "has_small_structures": lambda *a: True}
        ):
            for native in (False, True):
                with self.subTest(native=native), self.assertRaisesRegex(ValueError, "same WASM JEI edition"):
                    VIEW["validate"]([self.client, self.server], native)

    def test_mismatched_shared_editions_block_stock_and_native_viewer_changes(self):
        self.profile_files()
        self.archive(self.client, "fps_overlay", "0.1.0")   # Client-only packages are allowed.
        cases = (
            ("compact_blocks", "0.1.0", "0.1.1", None),
            ("ae2_horizon", "0.8.7-preview.12.1", "0.8.7-preview.12.1+infinity.4", "ae2.hmod"),
            ("refined_storage_horizon", "2.1.9", "2.1.9+infinity.3", None),
            ("infinity_core", "0.1.0", "0.1.0+infinity.1", "infinity_core-0.1.0.hmod"),
            ("infinity_nexus_core", "1.0.1", "1.0.1+infinity.1", None),
            ("chunkmap", "0.3.0", "0.3.0+infinity.1", None),
            ("gearbox_waila", "0.3.0", "0.3.0+infinity.1", None),
        )
        with patch.dict(SCOPE["FILES"], {"check": lambda *a: "0.5.0"}), patch.dict(SCOPE["CHECK"], {
            "check": lambda *a, **kw: [],
        }), patch.dict(SCOPE, {"verify": lambda folder, version: folder / version}):
            for mod, old, new, filename in cases:
                guest_archive = self.archive(self.client, mod, new, filename)
                host_archive = self.archive(self.server, mod, old, filename)
                for version, target in ((STOCK, True), ("native", False)):
                    self.launcher.row["version"] = version
                    with self.subTest(mod=mod, viewer=version), self.assertRaisesRegex(
                        ValueError, f"Shared mod {mod} differs"
                    ):
                        CHANGE(self.launcher, self.root, "Test", self.server, target, trust=target)
                host_archive.unlink()
                same_archive = self.server / "horizon-mods" / guest_archive.name
                same_archive.hardlink_to(guest_archive)
                VIEW["validate"]([self.client, self.server], False)
                VIEW["validate"]([self.client, self.server], True)
                same_archive.unlink()
                guest_archive.unlink()
        self.assertEqual(self.launcher.builds, 0)
        self.assert_clean()

    def test_pinned_native_source_when_cached(self):
        cache = ROOT / ".cache"
        if not (cache / VIEW["PIN"]["file"]).is_file():
            self.skipTest("No cached native source")
        source = VIEW["source"](self.root, cache)
        for name in ("Cargo.toml", "horizon-mod.toml", "LICENSE", "NOTICE"):
            self.assertTrue((source / name).is_file())
