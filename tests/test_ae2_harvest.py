"""AE2 tool recovery on fresh and previously installed Full Outlands profiles."""

from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import runpy
import tempfile
import tomllib
import unittest
from unittest.mock import patch
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
TOOL = runpy.run_path(str(ROOT / "tools/repair-outlands-core.py"))
CHECK, CORE = TOOL["CHECK"], TOOL["CORE"]
STOCK = (ROOT / "dist" / CORE["FILE"]).read_bytes()
FIXED = CORE["payload"](STOCK)


class HarvestTests(unittest.TestCase):
    def test_adds_only_the_missing_pickaxe_entries_and_build_metadata(self):
        self.assertEqual(sha256(STOCK).hexdigest(), CORE["ORIGINAL"])
        self.assertEqual(sha256(FIXED).hexdigest(), CORE["SHA256"])
        self.assertIs(CORE["payload"](FIXED), FIXED)
        with self.assertRaises(ValueError):
            CORE["payload"](STOCK + b"extra")
        with ZipFile(BytesIO(STOCK)) as old, ZipFile(BytesIO(FIXED)) as new:
            self.assertCountEqual(new.namelist(), [*old.namelist(), CORE["TAG"]])
            for name in old.namelist():
                if name == "horizon-mod.toml":
                    previous = tomllib.loads(old.read(name).decode())
                    updated = tomllib.loads(new.read(name).decode())
                    self.assertEqual(updated, previous | {"version": "0.1.0+infinity.1"})
                else:
                    self.assertEqual(old.read(name), new.read(name))
            tag = json.loads(new.read("data/minecraft/tags/block/mineable/pickaxe.json"))
            self.assertEqual(tag, {"replace": False, "values": [
                "ae2:charger", "ae2:crank", "ae2:growth_accelerator", "ae2:not_so_mysterious_cube"]})

    def test_new_installs_upgrade_while_old_archives_still_pass_nondefault_check(self):
        options = CHECK["OPTIONS"]
        with tempfile.TemporaryDirectory() as temp:
            mods = Path(temp)
            keys = list(options["stage_outlands_quests"](mods, options["read_outlands_quests"](ROOT)))
            flags = [f"mod.{key}:true" for key in keys]
            core = mods / CORE["FILE"]
            self.assertEqual(core.read_bytes(), FIXED)
            for data, strict, valid in ((FIXED, True, True), (FIXED, False, True), (STOCK, False, True),
                                        (STOCK, True, False), (b"changed", False, False)):
                core.write_bytes(data)
                wanted = {}
                CHECK["add_quest_pins"](mods, flags, wanted, set(), strict)
                self.assertEqual(not CHECK["audit_files"](mods, wanted, ".hmod"), valid)

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.profiles = [(root / "client", False), (root / "server", True)]
        self.paths = []
        for home, _ in self.profiles:
            mods = home / "horizon-mods"
            mods.mkdir(parents=True)
            (home / "horizon-mods.txt").write_text("mod.ae2_horizon:true\nmod.infinity_local_world_registrations:true\n")
            path = mods / CORE["FILE"]
            path.write_bytes(STOCK)
            self.paths.append(path)

    def test_upgrade_restore_idempotence_and_exclusion(self):
        with patch.dict(CHECK, check=lambda *_: []):
            for restore, expected in ((False, FIXED), (True, STOCK)):
                self.assertEqual(TOOL["repair"](self.profiles, restore=restore), 2)
                self.assertEqual(TOOL["repair"](self.profiles, restore=restore), 0)
                self.assertEqual([p.read_bytes() for p in self.paths], [expected] * 2)
            with self.assertRaisesRegex(ValueError, "distinct"):
                TOOL["repair"](self.profiles * 2)
            (self.profiles[1][0] / "workshop-outlands.json").touch()
            with self.assertRaisesRegex(ValueError, "Workshop"):
                TOOL["repair"](self.profiles)
            self.assertEqual(self.paths[0].read_bytes(), STOCK)

    def test_native_viewer_preflight_includes_server_and_refuses_mixed_compression(self):
        old, new = sorted(CHECK["COMPACT_FILES"])

        def compact(path):
            with ZipFile(path, "x") as archive:
                archive.writestr("horizon-mod.toml", 'id = "compact_blocks"')

        compact(self.paths[0].parent / old)
        checked = []

        def check(home, server, world, native):
            checked.append((server, native))
            return []

        with patch.dict(CHECK, check=check):
            for candidate in (None, new):
                if candidate:
                    compact(self.paths[1].parent / candidate)
                with self.assertRaisesRegex(ValueError, "Match Compact Blocks"):
                    TOOL["repair"](self.profiles, native_jei=True)
                self.assertEqual([p.read_bytes() for p in self.paths], [STOCK, STOCK])
                self.assertEqual(checked, [(False, True), (True, True)])
                checked.clear()
            (self.paths[0].parent / old).rename(self.paths[0].parent / new)
            self.assertEqual(TOOL["repair"](self.profiles, native_jei=True), 2)
            self.assertEqual(checked, [(False, True), (True, True)])

    def test_failed_verification_or_second_write_keeps_both_installs(self):
        with patch.dict(CHECK, check=lambda home, server, *_: ["incomplete"] if server else []):
            with self.assertRaisesRegex(ValueError, "incomplete"):
                TOOL["repair"](self.profiles)
        replace = Path.replace

        def fail_on_host(path, destination):
            if destination == self.paths[1]:
                self.assertEqual(self.paths[0].read_bytes(), FIXED)
                raise OSError("simulated host write failure")
            return replace(path, destination)

        with patch.dict(CHECK, check=lambda *_: []), patch.object(Path, "replace", fail_on_host):
            with self.assertRaisesRegex(OSError, "host write failure"):
                TOOL["repair"](self.profiles)
        self.assertEqual([p.read_bytes() for p in self.paths], [STOCK, STOCK])
        self.assertFalse(any((home / TOOL["AE2"]["LOCK"]).exists() for home, _ in self.profiles))
