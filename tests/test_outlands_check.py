import hashlib
import json
import tomllib
from unittest.mock import patch
from zipfile import ZipFile
from pathlib import Path
import runpy
import tempfile
import unittest

TOOL = runpy.run_path(str(Path(__file__).resolve().parents[1] / "tools/check-outlands.py"))


class InstalledOutlandsTests(unittest.TestCase):
    def test_target_sets(self):
        guest, host = TOOL["expected"](), TOOL["expected"](True)
        self.assertEqual((len(guest), len(host)), (62, 50))
        self.assertTrue(set(host) < set(guest))
        for pins in (guest, host):
            names = {pin["url"].split("/")[-1].casefold() for pin in pins.values()}
            self.assertEqual(len(names), len(pins))
        self.assertEqual(len(TOOL["read"]("tests/structures.json")["outlands"]["world_zips"]), 8)

    def test_detect_disabled_missing_and_duplicate(self):
        errors = TOOL["audit_flags"](["mod.a:true", "mod.a:true", "mod.b:false"], {"a", "b", "c"})
        self.assertEqual(len(errors), 3)
        self.assertFalse(TOOL["audit_flags"](["mod.a:true"], {"a"}))

    def test_read_only_check(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            pins = {"a.zip": hashlib.sha256(b"abc").hexdigest()}
            audit = lambda: TOOL["audit_files"](folder, pins, ".zip")
            self.assertEqual(audit(), ["Missing a.zip"])
            (folder / "a.zip").write_bytes(b"abc")
            self.assertEqual(audit(), [])
            (folder / "a.zip").write_bytes(b"abcd")
            (folder / "copy.ZIP").touch()
            (folder / "extra").mkdir()
            (folder / "extra/pack.mcmeta").touch()
            self.assertEqual(len(audit()), 3)
            self.assertEqual((folder / "a.zip").read_bytes(), b"abcd")

    def test_seeded_hud_retains_player_settings(self):
        seed = runpy.run_path(str(TOOL["ROOT"] / "tools/generate-configs.py"))["seed_outlands"]
        with tempfile.TemporaryDirectory() as temp:
            profile = Path(temp)
            (profile / "horizon-mods.txt").write_text(
                "mod.betterpingdisplay:true\nmod.chunkmap:true\nmod.inventory_hud_next:true\nmod.gearbox_waila:true\n")
            seed(profile)
            config = profile / "config/chunkmap-common.toml"
            data = profile / "horizon-mods/.horizon-mod-data"
            ping = profile / "config/betterpingdisplay-client.toml"
            self.assertEqual(tomllib.loads(ping.read_text())["textFormatString"], "%d")
            panel = data / "inventory_hud_next/inv_offset_y"
            self.assertEqual(tomllib.loads(config.read_text())["minimap_position"], "top_left")
            self.assertEqual(tomllib.loads(config.read_text())["minimap_size"], 80)
            self.assertEqual(panel.read_text(), "-76")
            self.assertEqual((data / "gearbox_waila/offset_y").read_text(), "23")
            panel.write_text("12")
            config.write_text("minimap = false")
            seed(profile)
            self.assertEqual(panel.read_text(), "12")
            self.assertEqual(config.read_text(), "minimap = false")

    def test_block_meter_conflict(self):
        seed = runpy.run_path(str(TOOL["ROOT"] / "tools/generate-configs.py"))["seed_outlands"]
        with tempfile.TemporaryDirectory() as temp:
            profile = Path(temp)
            path = profile / "horizon-mods.txt"
            original = "mod.blockmeter:true\nmod.chunkmap:true"
            path.write_text(original)
            seed(profile)
            seed(profile)
            self.assertEqual(path.read_text(), original + "\nkey.blockmeter.toggle:key.keyboard.j\n")
            for extra in ("key.blockmeter.toggle:key.keyboard.g", "key.other.hotkey:key.keyboard.j"):
                path.write_text(original + "\n" + extra)
                seed(profile)
                self.assertEqual(path.read_text(), original + "\n" + extra)
            path.write_text(original)
            (profile / "options.txt").write_text("key_key.jump:key.keyboard.j")
            seed(profile)
            self.assertEqual(path.read_text(), original)

    def test_certus_condition_only(self):
        worker = runpy.run_path(str(TOOL["ROOT"] / "tools/outlands-world.py"))
        key = worker["CERTUS"]
        source = {"type": "infinity_nexus_miner:mining", "energy": 100, "fortune": True,
                  "ingredient": "ae2:quartz_cluster", "output": {"id": "ae2:certus_quartz_crystal"},
                  "neoforge:conditions": [{"type": "neoforge:mod_loaded", "modid": "ae2"}]}
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            with ZipFile(folder / "infinity_nexus_miner.hmod", "w") as z:
                z.writestr(key, json.dumps(source))
            entries = {}
            with patch.dict(worker["FEATURES"], {"HELPER_CHECK": lambda *args: None}):
                worker["patch_certus"](entries, folder)
                with self.assertRaises(ValueError):
                    worker["patch_certus"](entries, folder)
            source["neoforge:conditions"][0]["modid"] = "ae2_horizon"
            self.assertEqual(entries, {key: source})

    def test_world_name(self):
        for name in ("../elsewhere", "..", "a/b", "x:y", "", r"a\b"):
            with self.assertRaises(ValueError):
                TOOL["check"](Path("."), world=name)
