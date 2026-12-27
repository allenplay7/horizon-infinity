"""The two viewer editions share one world and one launcher instance."""
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import patch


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
        with patch.dict(SCOPE["FILES"], {"check": lambda *_: None}), patch.dict(
            SCOPE["CHECK"], {"check": lambda *a, **kw: [], "has_small_structures": lambda h, s, w: s}
        ):
            with self.assertRaisesRegex(ValueError, "same world packs"):
                VIEW["validate"]([self.client, self.server], False)

    def test_mismatched_active_or_parked_wasm_editions_block_switch(self):
        versions = {self.client: "0.5.0", self.server: "0.5.0+infinity.3"}
        with patch.dict(SCOPE["FILES"], {"check": lambda home, _: versions[home]}), patch.dict(
            SCOPE["CHECK"], {"check": lambda *a, **kw: [], "has_small_structures": lambda *a: True}
        ):
            for native in (False, True):
                with self.subTest(native=native), self.assertRaisesRegex(ValueError, "same WASM JEI edition"):
                    VIEW["validate"]([self.client, self.server], native)

    def test_mismatched_storage_editions_block_checks_and_switches(self):
        stock = {"file": "refined_storage_horizon-2.1.9.hmod", "sha256": "0" * 64}
        patched = {"file": "refined_storage_horizon-2.1.9+test.hmod", "sha256": "1" * 64}
        editions = {self.client: patched, self.server: stock}
        with patch.dict(SCOPE["FILES"], {"check": lambda *a: "0.5.0"}), patch.dict(SCOPE["CHECK"], {
            "check": lambda *a, **kw: [],
            "expected": lambda _: {},
            "has_small_structures": lambda *a: True,
            "storage_pins": lambda mods, _: (stock, editions[mods.parent]),
        }):
            for native in (False, True):
                with self.subTest(native=native), self.assertRaisesRegex(ValueError, "same Refined Storage edition"):
                    VIEW["validate"]([self.client, self.server], native)
            for target in (None, True):
                with self.subTest(target=target), self.assertRaisesRegex(ValueError, "same Refined Storage edition"):
                    CHANGE(self.launcher, self.root, "Test", self.server, target, trust=bool(target))
            self.assertEqual(self.launcher.builds, 0)
            self.assert_clean()
            editions[self.server] = patched
            VIEW["validate"]([self.client, self.server], False)

    def test_mismatched_shared_addons_block_viewer_change(self):
        with patch.dict(SCOPE["FILES"], {"check": lambda *_: None}), patch.dict(
            SCOPE["CHECK"], {"check": lambda *a, **kw: [], "has_small_structures": lambda *a: True}
        ):
            check = SCOPE["CHECK"]
            core = check["OPTIONS"]["core_pins"](ROOT)
            for files in ((check["COMPACT_FILE"],), (check["EXPEDITION_FILE"],),
                          tuple(pin["file"] for pin in core.values())):
                for home in (self.client, self.server):
                    mods = home / "horizon-mods"
                    mods.mkdir(exist_ok=True)
                    for filename in files:
                        (mods / filename).touch()
                    if home == self.client:
                        with self.assertRaisesRegex(ValueError, "shared add-ons"):
                            VIEW["validate"]([self.client, self.server], False)
                    else:
                        VIEW["validate"]([self.client, self.server], False)

            archive = self.server / "horizon-mods" / core["infinity_core"]["file"]
            archive.write_bytes(b"other Core version under the same filename")
            with self.assertRaisesRegex(ValueError, "shared add-ons"):
                VIEW["validate"]([self.client, self.server], False)

    def test_mismatched_shared_wasm_editions_block_viewer_change(self):
        stock = {"version": "0.3.0", "sha256": "0" * 64}
        patched = {"version": "0.3.0+infinity.1", "sha256": "1" * 64}
        for key, (label, _) in SCOPE["CHECK"]["SHARED_PATCHES"].items():
            editions = {self.client: patched, self.server: stock}
            with patch.dict(SCOPE["FILES"], {"check": lambda *a: "0.5.0"}), patch.dict(SCOPE["CHECK"], {
                "check": lambda *a, **kw: [],
                "has_small_structures": lambda *a: True,
                "shared_patch_pins": lambda mods, _, mod_id: (stock, editions[mods.parent] if mod_id == key else stock),
            }):
                for target in (None, True):
                    with self.subTest(key=key, target=target), self.assertRaisesRegex(ValueError, f"same {label} edition"):
                        CHANGE(self.launcher, self.root, "Test", self.server, target, trust=bool(target))
                self.assertEqual(self.launcher.builds, 0)
                editions[self.server] = patched
                VIEW["validate"]([self.client, self.server], False)

    def test_pinned_native_source_when_cached(self):
        cache = ROOT / ".cache"
        if not (cache / VIEW["PIN"]["file"]).is_file():
            self.skipTest("No cached native source")
        source = VIEW["source"](self.root, cache)
        for name in ("Cargo.toml", "horizon-mod.toml", "LICENSE", "NOTICE"):
            self.assertTrue((source / name).is_file())
