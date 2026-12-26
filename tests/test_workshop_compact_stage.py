"""Exercise Compact Blocks staging against disposable, pinned Workshop worlds."""

from contextlib import ExitStack, redirect_stdout
import hashlib
import io
import json
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch
from zipfile import ZipFile, ZipInfo


ROOT = Path(__file__).resolve().parents[1]
COMPACT = runpy.run_path(str(ROOT / "integrations/recipes/compact.py"))
INSTALL = COMPACT["install"]
COMBINED = COMPACT["COMBINED"]
CERTUS = "data/infinity_nexus_miner/recipe/miner/ae2/certus_crystal.json"


def pack(entries):
    buffer = io.BytesIO()
    with ZipFile(buffer, "w") as archive:
        for path, value in entries.items():
            archive.writestr(ZipInfo(path), json.dumps(value, sort_keys=True))
    return buffer.getvalue()


def digest(payload):
    return hashlib.sha256(payload).hexdigest()


class WorkshopCompactStageTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.server = self.root / "server"
        self.client = self.root / "client"
        world = COMBINED["WORLD"]
        self.host_packs = self.server / world / "datapacks"
        self.solo_packs = self.client / "saves" / world / "datapacks"
        baseline = COMPACT["READ"]("tests/combined-trial.json")["world"]
        self.assertEqual(len(baseline), 9)
        self.feature = COMBINED["FEATURE_ZIP"]
        self.metadata = {"pack": {"min_format": [129, 0], "max_format": [129, 0]}}
        legacy = pack({"pack.mcmeta": self.metadata})
        certus = {"ingredient": "ae2:quartz_cluster", "neoforge:conditions": [
            {"type": "neoforge:mod_loaded", "modid": "ae2_horizon"},
        ]}
        self.corrected = pack({"pack.mcmeta": self.metadata, CERTUS: certus})
        self.legacy = {name: pack({"pack.mcmeta": self.metadata, "fixture.json": name}) for name in baseline}
        self.legacy[self.feature] = legacy
        self.baseline = self.legacy | {self.feature: self.corrected}
        for packs in (self.host_packs, self.solo_packs):
            packs.mkdir(parents=True)
            for name, content in self.baseline.items():
                (packs / name).write_bytes(content)
        (self.server / "server.toml").write_text(
            f'[world]\nname = "{world}"\n[engine]\npath = "verified-build.exe"\n', encoding="utf-8",
        )
        self.flags = b"# existing flags\r\nmod.vastcompressed:true"
        for profile in (self.client, self.server):
            (profile / "horizon-mods").mkdir()
            (profile / "horizon-mods.txt").write_bytes(self.flags)
        self.cache = self.root / "cache"
        self.cache.mkdir()
        self.archives = {name: self.cache / f"{name}.hmod" for name in ("compact_blocks", "vaststar")}
        for name, path in self.archives.items():
            path.write_bytes(pack({"horizon-mod.toml": name}))
        self.overlay = pack({"pack.mcmeta": self.metadata, "fixture.json": "compact and Valor Core"})
        self.prepare = Mock(return_value=(self.overlay, object()))
        self.verify_profiles = Mock()
        records = {"tests/combined-trial.json": {"world": {name: digest(body) for name, body in self.legacy.items()}},
                   "tests/late-crafts.json": {"world_overlay_sha256": digest(self.overlay)}}
        patches = ExitStack()
        self.addCleanup(patches.close)
        patches.enter_context(patch.dict(INSTALL.__globals__, {
            "READ": records.__getitem__, "prepare": self.prepare, "star_package": Mock(),
        }))
        patches.enter_context(patch.dict(COMBINED, {
            "verify_profiles": self.verify_profiles, "outlands_pins": dict,
        }))
        patches.enter_context(patch.dict(COMBINED["expected_world_hashes"].__globals__, {
            "WORKSHOP_FEATURE_SHA256": digest(self.corrected),
        }))
        patches.enter_context(patch.dict(COMPACT["EXPAND"], {"base_packages": Mock(), "verify_side": Mock()}))
        patches.enter_context(patch.dict(COMPACT["FRONTIER"]["BASE"], {
            "registry_file": lambda name, _pin, _cache: self.archives[name],
        }))

    def install(self, apply=True):
        with redirect_stdout(io.StringIO()):
            INSTALL(self.root, self.cache, apply=apply)

    def assert_unmodified(self):
        for home, packs in ((self.client, self.solo_packs), (self.server, self.host_packs)):
            self.assertEqual((home / "horizon-mods.txt").read_bytes(), self.flags)
            self.assertEqual(list((home / "horizon-mods").iterdir()), [])
            self.assertFalse((packs / COMPACT["NAME"]).exists())

    def test_preview_leaves_profiles_untouched_and_apply_mirrors_exact_tenth_zip(self):
        self.install(apply=False)
        self.assert_unmodified()
        self.install()
        host = self.host_packs / COMPACT["NAME"]
        solo = self.solo_packs / COMPACT["NAME"]
        self.assertTrue(host.samefile(solo))
        self.assertEqual(host.read_bytes(), self.overlay)
        for home, packs in ((self.client, self.solo_packs), (self.server, self.host_packs)):
            self.assertEqual({path.name for path in packs.iterdir()}, self.baseline.keys() | {COMPACT["NAME"]})
            self.assertEqual((packs / self.feature).read_bytes(), self.corrected)
            with ZipFile(packs / self.feature) as archive:
                self.assertEqual(json.loads(archive.read(CERTUS))["neoforge:conditions"][0]["modid"], "ae2_horizon")
            for archive in self.archives.values():
                self.assertTrue((home / "horizon-mods" / archive.name).samefile(archive))
            self.assertEqual((home / "horizon-mods.txt").read_bytes(),
                             self.flags + b"\nmod.compact_blocks:true\nmod.vaststar:true\n")

    def test_missing_solo_world_refused_before_recipe_preflight(self):
        for path in self.solo_packs.iterdir():
            path.unlink()
        self.solo_packs.rmdir()
        self.solo_packs.parent.rmdir()
        with self.assertRaisesRegex(ValueError, "uninitialized combined world"):
            self.install()
        self.verify_profiles.assert_not_called()
        self.prepare.assert_not_called()
        self.assert_unmodified()

    def test_historical_feature_hash_is_refused_on_either_side(self):
        for packs in (self.host_packs, self.solo_packs):
            with self.subTest(side=packs):
                feature = packs / self.feature
                feature.write_bytes(self.legacy[self.feature])
                with self.assertRaisesRegex(ValueError, "World packs differ from verified inputs"):
                    self.install()
                self.assertEqual(feature.read_bytes(), self.legacy[self.feature])
                feature.write_bytes(self.corrected)
        self.prepare.assert_not_called()
        self.assert_unmodified()

    def test_initialized_world_refused_on_either_side(self):
        for packs in (self.host_packs, self.solo_packs):
            with self.subTest(side=packs):
                marker = packs.parent / "level.dat"
                marker.write_bytes(b"save fixture")
                with self.assertRaisesRegex(ValueError, "uninitialized combined world"):
                    self.install()
                self.assertEqual(marker.read_bytes(), b"save fixture")
                marker.unlink()
        self.prepare.assert_not_called()
        self.assert_unmodified()

    def test_rollback_removes_links_and_reverts_flags_after_late_failure(self):
        link = Path.hardlink_to

        def fail_last(path, target):
            if path.parent == self.server / "horizon-mods" and path.name == "vaststar.hmod":
                self.assertNotEqual((self.client / "horizon-mods.txt").read_bytes(), self.flags)
                self.assertTrue((self.solo_packs / COMPACT["NAME"]).exists())
                self.assertTrue((path.parent / "compact_blocks.hmod").exists())
                raise OSError("synthetic late link failure")
            link(path, target)

        with patch.object(Path, "hardlink_to", fail_last), self.assertRaisesRegex(OSError, "synthetic late link"):
            self.install()
        self.assert_unmodified()
        for packs in (self.host_packs, self.solo_packs):
            self.assertEqual({path.name: path.read_bytes() for path in packs.iterdir()}, self.baseline)
        self.assertTrue(all(path.is_file() for path in self.archives.values()))


if __name__ == "__main__":
    unittest.main()
