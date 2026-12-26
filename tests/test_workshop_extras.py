"""Offline tests for Workshop's shared client additions."""

import hashlib
import json
import os
from pathlib import Path
import runpy
import tempfile
import tomllib
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
TOOL = runpy.run_path(str(ROOT / "tools/workshop-extras.py"))
SCOPE = TOOL["preflight"].__globals__
EXTRAS = TOOL["EXTRAS"]
BASE_FLAGS = (
    b"mod.chunkmap:true\nmod.betterpingdisplay:true\nmod.blockmeter:true\n"
    b"mod.inventory_hud_next:true\nmod.gearbox_waila:true\nmod.totemcounter:true\n"
    b"mod.native_only:true"
)


class WorkshopExtrasTests(unittest.TestCase):
    def setUp(self):
        temporary = self.enterContext(tempfile.TemporaryDirectory())
        self.root = Path(temporary).resolve()
        self.cache = self.root / "cache"
        self.cache.mkdir()
        self.client = self.root / "client"
        self.mods = self.client / "horizon-mods"
        self.mods.mkdir(parents=True)
        self.flags = self.client / "horizon-mods.txt"
        self.flags.write_bytes(BASE_FLAGS)
        self.data = self.mods / ".horizon-mod-data"
        with ZipFile(self.mods / "base.hmod", "w") as archive:
            archive.writestr("horizon-mod.toml", 'id = "chunkmap"\nversion = "1"\nside = "client"\n')
        self.pins = {
            key: {"file": key + ".hmod", "version": "fixture",
                  "sha256": hashlib.sha256(key.encode()).hexdigest()}
            for key in EXTRAS["read_lock"]()
        }
        for key, pin in self.pins.items():
            (self.cache / pin["file"]).write_bytes(key.encode())

    def preflight(self, existing=None):
        def verify(cache, pins):
            self.assertEqual(cache, self.cache)
            return [self.package(key, cache / pin["file"]) for key, pin in pins.items()]

        with patch.dict(EXTRAS, {"read_lock": lambda: self.pins}), patch.dict(
            SCOPE, {"verified_additions": verify}
        ), patch.dict(TOOL["EXPAND"], {"base_packages": lambda _: existing or [
            self.package("chunkmap", self.mods / "base.hmod")
        ]}), patch("subprocess.run", side_effect=AssertionError("Network or process execution forbidden")):
            return TOOL["preflight"](self.client, self.cache)

    @staticmethod
    def package(key, path):
        return SimpleNamespace(id=key, path=path, manifest={"side": "client"}, resources={}, recipes=[])

    def test_fresh_plan_matches_public_hud_and_makes_no_changes(self):
        (self.client / "options.txt").write_text('resourcePacks:["file/infinity-xnet.zip"]\n')
        before = {file: file.read_bytes() for file in self.client.rglob("*") if file.is_file()}
        plan = self.preflight()
        self.assertEqual(before, {file: file.read_bytes() for file in self.client.rglob("*") if file.is_file()})
        self.assertTrue(all(path.is_absolute() and path.is_relative_to(self.client) for path in plan))
        self.assertEqual({path: value for path, value in plan.items() if isinstance(value, Path)}, {
            self.mods / pin["file"]: self.cache / pin["file"] for pin in self.pins.values()
        })
        self.assertNotIn(self.client / "options.txt", plan)
        self.assertTrue(plan[self.flags].startswith(BASE_FLAGS + b"\n"))
        self.assertIn(b"key.blockmeter.toggle:key.keyboard.j\n", plan[self.flags])
        self.assertEqual(plan[self.data / "fps_overlay/corner"], b"2")
        self.assertEqual(json.loads(plan[self.client / EXTRAS["RECEIPT"]])["mods"], self.pins)

        public = self.root / "public-reference"
        public.mkdir()
        (public / self.flags.name).write_bytes(BASE_FLAGS)
        config = runpy.run_path(str(ROOT / "tools/generate-configs.py"))
        config["seed_outlands_hud"](public)
        for source in public.rglob("*"):
            if source.is_file() and source.name != self.flags.name:
                target = self.client / source.relative_to(public)
                self.assertEqual(plan[target].decode(), source.read_text(encoding="utf-8"), source.name)

    def test_existing_values_partial_coordinates_and_unknown_config_are_preserved(self):
        settings = {
            self.client / "config/chunkmap-common.toml": b"malformed TOML [",
            self.client / "config/betterpingdisplay-client.toml": b'textFormatString = "%dms"\n',
            self.client / "options.txt": b'key_key.jump:key.keyboard.j\nresourcePacks:["file/elevator.zip"]\n',
            self.client / "config/mekanism/settings.json": b'{"custom":true}',
            self.data / "inventory_hud_next/armor_mode": b"4",
            self.data / "totemcounter/x": b"123",
        }
        for path, body in settings.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(body)
        plan = self.preflight()
        self.assertFalse(settings.keys() & plan.keys())
        self.assertNotIn(self.data / "totemcounter/y", plan)
        self.assertNotIn(self.data / "fps_overlay/corner", plan)
        self.assertNotIn(b"key.blockmeter.toggle", plan[self.flags])
        self.assertEqual({path: path.read_bytes() for path in settings}, settings)

    def test_reviewed_existing_extra_is_not_reowned_or_reenabled(self):
        key = "fps_overlay"
        path = self.mods / self.pins[key]["file"]
        path.write_bytes(key.encode())
        self.flags.write_bytes(BASE_FLAGS + b"\nmod.fps_overlay:false\n")
        actual = [self.package("chunkmap", self.mods / "base.hmod"), self.package(key, path)]
        plan = self.preflight(actual)
        self.assertNotIn(path, plan)
        self.assertNotIn(self.data / "fps_overlay/corner", plan)
        self.assertNotIn(key, json.loads(plan[self.client / EXTRAS["RECEIPT"]])["mods"])
        self.assertIn(b"\nmod.fps_overlay:false\n", plan[self.flags])
        path.write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "Unexpected installed client extra"):
            self.preflight(actual)

    def test_refuses_server_or_inconsistent_extra_flag(self):
        server = self.client / "server.toml"
        server.touch()
        with self.assertRaisesRegex(ValueError, "staged Workshop client"):
            self.preflight()
        server.unlink()
        self.flags.write_bytes(BASE_FLAGS + b"\nmod.fps_overlay:true\n")
        with self.assertRaisesRegex(ValueError, "setting or archive already exists"):
            self.preflight()

    def test_real_cached_pins_verify_offline_when_available(self):
        pins = EXTRAS["read_lock"]()
        cache = Path(os.getenv("INFINITY_CACHE", ROOT / ".cache")).resolve()
        artifacts = [pin["file"] for pin in pins.values()]
        artifacts.extend(f'sdk-{TOOL["FRONTIER"]["BUILD"]}-{name}.json' for name in ("calls", "surface"))
        if not all((cache / name).is_file() for name in artifacts):
            self.skipTest("Reviewed archives or SDK files are not cached")
        with patch("subprocess.run", side_effect=AssertionError("Unexpected download")):
            verified = TOOL["verified_additions"](cache, pins)
            with self.assertRaises(FileNotFoundError):
                TOOL["verified_additions"](self.cache, pins)
        self.assertEqual({package.id for package in verified}, pins.keys())
        self.assertEqual(set(self.cache.iterdir()), {self.cache / pin["file"] for pin in self.pins.values()})


if __name__ == "__main__":
    unittest.main()
