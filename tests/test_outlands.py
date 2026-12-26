"""Verify the Outlands package selection and locally reconstructed optional world."""
import os
from pathlib import Path
import runpy
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
BUILD = runpy.run_path(str(ROOT / "tools/build-frontier.py"))
WORLD = runpy.run_path(str(ROOT / "tools/outlands-world.py"))
READ = BUILD["BASE"]["read"]
CACHE = Path(os.getenv("INFINITY_CACHE", ROOT / ".cache"))


class OutlandsTests(unittest.TestCase):
    def setUp(self):
        self.previous = (READ("pack/pack.lock.json") | READ("pack/expansion.lock.json")["mods"]
                         | READ("pack/frontier.json")["packages"])
        self.lock = READ("pack/outlands.json")

    def test_registry_edition(self):
        pins = BUILD["add_outlands"](self.previous, self.lock)
        self.assertEqual(len(pins), 62)
        self.assertEqual(sum(p["kind"] == "data" for p in self.lock["packages"].values()), 11)
        sides = READ("database/dependencies.json") | {i:p for i,p in pins.items() if "side" in p}
        self.assertEqual(sum(sides[i]["side"] != "client" for i in pins), 50)
        for mod_id,pin in self.lock["packages"].items():
            BUILD["check_registry"](mod_id, pin, READ("database/horizon-ports.json")[mod_id])
            if pin["kind"] == "data":
                source = READ("database/content-catalog.json")["packages"][mod_id]
                self.assertEqual((source["status"],source["sha256"]), ("feasible",pin["sha256"]))

    def test_disallow_replacements_and_native(self):
        first = next(iter(self.lock["packages"]))
        pin = self.lock["packages"][first]
        for key, change in (("jei_horizon",{}), (first,{"kind":"native"}), (first,{"side":"none"})):
            with self.assertRaises(ValueError):
                BUILD["add_outlands"](self.previous, self.lock | {"packages":{key:pin | change}})

    def test_never_overwrite_world_or_existing_mod(self):
        for server in (True, False):
            with tempfile.TemporaryDirectory() as tmp:
                profile = Path(tmp)
                (profile / "horizon-mods").mkdir()
                (profile / "horizon-mods.txt").write_bytes(b"")
                world = (profile if server else profile/"saves") / WORLD["WORLD"]
                world.mkdir(parents=True)
                with self.assertRaises(ValueError):
                    WORLD["prepare"](profile,CACHE,server=server)
                world.rmdir()
                mod = profile/"horizon-mods/infinity_local_world_registrations.hmod"
                mod.write_bytes(b"existing")
                with self.assertRaises(ValueError):
                    WORLD["prepare"](profile,CACHE,server=server)
                self.assertEqual(mod.read_bytes(), b"existing")

    def test_local_world_if_cached(self):
        import hashlib
        names = ["silentgems.hmod", "repurposed_structures.hmod"]
        worlds = READ("pack/world-packs.json")
        inputs = names + ["world-" + p["version_id"] + ".zip" for p in worlds.values()]
        if any(not (CACHE / i).is_file() for i in inputs):
            self.skipTest("Optional local world downloads unavailable")
        with tempfile.TemporaryDirectory(dir=CACHE) as tmp:
            profile = Path(tmp)
            mods = profile/"horizon-mods"
            mods.mkdir()
            for name in names:
                (mods/name).hardlink_to(CACHE/name)
            flags = profile/"horizon-mods.txt"
            flags.write_bytes(b"mod.silentgems:true")
            report = WORLD["prepare"](profile,CACHE,server=True)
            expected = READ("tests/windows-outlands.json")["optional_world"]
            self.assertEqual(report["sha256"],expected["local_companion_sha256"])
            self.assertEqual(len(report["definitions"]),98)
            self.assertEqual(flags.read_text().splitlines(),["mod.silentgems:true","mod.infinity_local_world_registrations:true"])
            packs = profile/WORLD["WORLD"]/"datapacks"
            self.assertEqual(len(list(packs.glob("*.zip"))),6)
            overlay = (packs/"infinity_features.zip").read_bytes()
            self.assertEqual(hashlib.sha256(overlay).hexdigest(),expected["overlay_sha256"])
