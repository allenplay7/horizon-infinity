"""Offline coverage for preserving the Workshop feature overlay during drop repair."""

from io import BytesIO
import json
import os
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
TOOL = runpy.run_path(str(ROOT / "tools/workshop-drops.py"))
BUILD = TOOL["build"]
DROP = "data/ae2/loot_table/blocks/fixture.json"
CERTUS = TOOL["WORLD"]["CERTUS"]


def zip_files(path, files):
    with ZipFile(path, "w") as archive:
        for name, value in files.items():
            archive.writestr(name, value)


class WorkshopDropsTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.client = self.root / "client"
        self.server = self.root / "server"
        for home in (self.client, self.server):
            (home / "horizon-mods").mkdir(parents=True)
        packs = self.server / "TestWorld/datapacks"
        packs.mkdir(parents=True)
        self.source = packs / "zzz_infinity_features.zip"
        self.original = {"pack.mcmeta": b'{"pack": {}}', "data/example/recipe/ore.json": b'{ "recipe": true }'}
        zip_files(self.source, self.original)
        self.drop = b'{"pools": []}\n'
        self.certus = {"type": "infinity_nexus_miner:mining", "neoforge:conditions": [
            {"type": "neoforge:mod_loaded", "modid": "ae2_horizon"},
        ]}

    def simulated(self, *, planned=True, patched=False):
        paired = lambda _: ({}, {CERTUS: self.certus}, patched)
        with patch.dict(BUILD.__globals__, {"verified_editions": paired, "REPAIRS": lambda _: {DROP: self.drop}}):
            return BUILD(self.client, self.server, self.source, planned_storage=planned)

    def test_planned_mode_preserves_existing_members_and_is_idempotent(self):
        with self.assertRaisesRegex(ValueError, "patched Refined Storage"):
            self.simulated(planned=False)
        upgraded = self.simulated()
        self.assertEqual(upgraded, self.simulated(planned=False, patched=True))
        with ZipFile(BytesIO(upgraded)) as archive:
            self.assertEqual(archive.read(DROP), self.drop)
            self.assertEqual(json.loads(archive.read(CERTUS)), self.certus)
            for name, payload in self.original.items():
                self.assertEqual(archive.read(name), payload)
        with ZipFile(self.source) as archive:
            self.assertEqual(set(archive.namelist()), self.original.keys())
        self.source.write_bytes(upgraded)
        self.assertEqual(self.simulated(), upgraded)

    def test_conflicting_native_hmod_world_and_existing_claims_are_refused(self):
        trials = (self.root / "native-source/example" / DROP,
                  self.client / "horizon-mods/another.hmod", self.source.with_name("extra.zip"))
        for path in trials:
            with self.subTest(provider=path.name):
                if path.suffix == ".json":
                    path.parent.mkdir(parents=True)
                    (self.root / "native-source/example/horizon-mod.toml").touch()
                    path.write_bytes(b"{}")
                else:
                    zip_files(path, {DROP: b"{}"})
                with self.assertRaisesRegex(ValueError, "Competing"):
                    self.simulated()
                path.unlink()
        zip_files(self.source, self.original | {DROP: b"{}"})
        with self.assertRaisesRegex(ValueError, "conflicting data"):
            self.simulated()

    def test_linked_reviewed_workshop_archives_when_available(self):
        if not os.getenv("INFINITY_WORKSHOP_FIXTURE"):
            self.skipTest("Set INFINITY_WORKSHOP_FIXTURE to a local Workshop trial")
        fresh = Path(os.environ["INFINITY_WORKSHOP_FIXTURE"])
        source = fresh / "server/InfinityThirteen/datapacks/zzz_infinity_features.zip"
        if not source.is_file():
            self.skipTest("The local InfinityThirteen workshop fixture is unavailable")
        self.source.unlink()
        self.source.hardlink_to(source)
        mirror = self.client / "saves/TestWorld/datapacks" / self.source.name
        mirror.parent.mkdir(parents=True)
        mirror.hardlink_to(self.source)
        for home in (self.client, self.server):
            selected, _, patched = TOOL["verified_editions"](fresh / home.name)
            if patched:
                self.skipTest("This test requires the stock Refined Storage baseline")
            for package in selected.values():
                (home / "horizon-mods" / package.name).hardlink_to(package)
        payload = BUILD(self.client, self.server, self.source, planned_storage=True)
        with ZipFile(BytesIO(payload)) as repaired, ZipFile(source) as prior:
            names = set(repaired.namelist()) - set(prior.namelist())
            self.assertEqual(sum("/loot_table/blocks/" in name for name in names), 501)
            self.assertEqual({name: repaired.read(name) for name in prior.namelist()},
                             {name: prior.read(name) for name in prior.namelist()})
            self.assertEqual(json.loads(repaired.read(CERTUS))["neoforge:conditions"][0]["modid"], "ae2_horizon")
        patched = TOOL["read"]("miner-power.json")
        archive = ROOT / ".cache" / patched["file"]
        if archive.is_file():
            for home in (self.client, self.server):
                mods = home / "horizon-mods"
                (mods / patched["source"]["file"]).unlink()
                (mods / archive.name).hardlink_to(archive)
            self.assertEqual(BUILD(self.client, self.server, self.source), payload)


if __name__ == "__main__":
    unittest.main()
