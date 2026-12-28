"""Offline verification for the combined trial installer."""
import hashlib
import json
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import Mock, patch
from zipfile import ZipFile, ZipInfo


ROOT = Path(__file__).resolve().parents[1]
FUNCTIONS = runpy.run_path(str(ROOT / "tools/stage-combined.py"))
GLOBALS = FUNCTIONS["verify_profiles"].__globals__


def dummy_package(folder, filename, mod_id, version):
    path = folder / filename
    with ZipFile(path, "w") as archive:
        # Both profiles share one expected quest hash, even across a ZIP timestamp boundary.
        archive.writestr(ZipInfo("horizon-mod.toml"), f'id = "{mod_id}"\nversion = "{version}"\n')
    return {"version": version, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}


class CombinedProfilesTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.quest = FUNCTIONS["QUEST"]
        self.frontier = FUNCTIONS["FRONTIER"]
        self.frontier_pin = FUNCTIONS["read"]("pack/content.lock.json")[self.frontier]
        self.frontier_archive = ROOT / "progression/build" / self.frontier_pin["file"]
        self.historical_pin = FUNCTIONS["read"]("tests/combined-trial.json")["profiles"]["server"]["mods"][self.frontier]
        self.reference = {"profiles": {}}
        self.expected = {}
        for side, label in (("server", "server"), ("client", "guest")):
            home = self.root / side
            mods = home / "horizon-mods"
            mods.mkdir(parents=True)
            base = dummy_package(mods, "base.hmod", "base", "2.0")
            quest = dummy_package(mods, "quest.hmod", self.quest, "0.1.0")
            self.reference["profiles"][label] = {"mods": {
                "base": base, "vaststar": {"version": "1", "sha256": "excluded"},
                self.frontier: self.historical_pin.copy(),
            }}
            (mods / self.frontier_archive.name).write_bytes(self.frontier_archive.read_bytes())
            self.expected[side] = {"base": base, self.quest: quest, self.frontier: {
                field: self.frontier_pin[field] for field in ("version", "sha256")
            }}
            (home / "horizon-mods.txt").write_text(
                f"# test fixture\nmod.base:true\nmod.{self.quest}:true\nmod.{self.frontier}:true\n",
                encoding="utf-8",
            )
        digest = patch.dict(GLOBALS, {"QUEST_HASH": quest["sha256"]})
        digest.start()
        self.addCleanup(digest.stop)

    def verify(self):
        return FUNCTIONS["verify_profiles"](self.root, self.reference)

    def test_reviewed_profiles_include_only_enabled_pinned_packages(self):
        self.assertEqual(self.verify(), self.expected)
        for label in ("server", "guest"):
            self.assertIn("vaststar", self.reference["profiles"][label]["mods"])
            self.assertEqual(self.reference["profiles"][label]["mods"][self.frontier], self.historical_pin)

    def test_old_frontier_and_current_version_with_wrong_hash_are_rejected(self):
        path = self.root / "client/horizon-mods" / self.frontier_archive.name
        historical = ROOT / "progression/build" / f'{self.frontier}-{self.historical_pin["version"]}.hmod'
        for archive, payload in (
            (historical.name, historical.read_bytes()),
            (path.name, self.frontier_archive.read_bytes() + b"changed bytes"),
        ):
            with self.subTest(archive=archive):
                path.write_bytes(payload)
                with self.assertRaisesRegex(ValueError, f"Unexpected client package set.*{self.frontier}"):
                    self.verify()

    def test_disabled_or_missing_package_flag_fails(self):
        flags = self.root / "client/horizon-mods.txt"
        for base_flag in ("mod.base:false\n", ""):
            with self.subTest(base_flag=base_flag):
                flags.write_text(f"{base_flag}mod.{self.quest}:true\n", encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "disabled client package: base"):
                    self.verify()

    def test_duplicate_flag_fails_even_when_package_is_enabled(self):
        with (self.root / "server/horizon-mods.txt").open("a", encoding="utf-8") as flags:
            flags.write("mod.base:true\n")
        with self.assertRaisesRegex(ValueError, "duplicate flag for base"):
            self.verify()

    def test_duplicate_manifest_id_and_package_drift_are_rejected(self):
        mods = self.root / "server/horizon-mods"
        dummy_package(mods, "copy.hmod", "base", "2.0")
        with self.assertRaisesRegex(ValueError, "Duplicate .* server package: base"):
            self.verify()
        (mods / "copy.hmod").unlink()
        dummy_package(mods, "base.hmod", "base", "3.0")
        with self.assertRaisesRegex(ValueError, "Unexpected server package set.*base"):
            self.verify()


class CombinedFreshStageTests(unittest.TestCase):
    def test_existing_destination_is_protected_before_preflight(self):
        with tempfile.TemporaryDirectory() as temporary:
            destination = Path(temporary) / "existing"
            destination.mkdir()
            world = destination / "world.marker"
            world.write_bytes(b"keep this")
            tool = Mock(side_effect=AssertionError("must not inspect SDK"))
            with patch.dict(GLOBALS, {"tool": tool}):
                with self.assertRaisesRegex(FileExistsError, "unused destination"):
                    FUNCTIONS["stage"](destination, Path("unused-sdk"))
            tool.assert_not_called()
            self.assertEqual(world.read_bytes(), b"keep this")

    def test_failed_preflight_leaves_no_destination_or_scratch_tree(self):
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            destination = base / "stage"
            load_sdk = Mock(side_effect=ValueError("wrong SDK"))
            tool = Mock(return_value={"FIT": {"load_sdk": load_sdk}})
            archives = Mock()
            with patch.dict(GLOBALS, {"tool": tool, "archives": archives}):
                with self.assertRaisesRegex(ValueError, "wrong SDK"):
                    FUNCTIONS["stage"](destination, base / "sdk")
            load_sdk.assert_called_once_with(base / "sdk")
            archives.assert_not_called()
            self.assertEqual(list(base.iterdir()), [])

    def test_failed_prepare_removes_partial_files_before_publication(self):
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            destination = base / "stage"
            load_sdk = Mock()
            tool = Mock(return_value={"FIT": {"load_sdk": load_sdk}})

            def archives(folder, _cache, _local, **_options):
                folder.mkdir()
                (folder / "mock.hmod").write_bytes(b"fixture")

            def prepare(root, _sdk, _cache, inputs, **_options):
                self.assertTrue((inputs / "mock.hmod").is_file())
                root.mkdir()
                (root / "partial-world").write_bytes(b"fixture")
                raise ValueError("forced validation failure")

            with patch.dict(GLOBALS, {"tool": tool, "archives": archives, "prepare": prepare}):
                with self.assertRaisesRegex(ValueError, "forced validation failure"):
                    FUNCTIONS["stage"](destination, base / "sdk")
            self.assertEqual(list(base.iterdir()), [])


    def test_success_publishes_complete_receipt_after_preparation(self):
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            destination = base / "stage"
            tool = Mock(return_value={"FIT": {"load_sdk": Mock()}})
            receipt = {"profiles": {}, "native_sources": {}, "world": {}}

            def prepare(root, _sdk, _cache, _inputs, **_options):
                self.assertFalse(destination.exists())
                root.mkdir()
                (root / "ready").write_bytes(b"reviewed")
                return receipt

            with patch.dict(GLOBALS, {"tool": tool, "archives": Mock(), "prepare": prepare}):
                self.assertEqual(FUNCTIONS["stage"](destination, base / "sdk"), receipt)
            self.assertEqual(json.loads((destination / "combined.json").read_bytes()), receipt)
            self.assertEqual((destination / "ready").read_bytes(), b"reviewed")
            self.assertEqual(list(base.iterdir()), [destination])


if __name__ == "__main__":
    unittest.main()
