"""Exercise dedicated staging from a verified local RC2-shaped profile."""

from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
TOOL = runpy.run_path(str(ROOT / "tools/stage-registry-server.py"))
BUILD = runpy.run_path(str(ROOT / "tools/build-registry.py"))
INVALID = (ValueError, OSError)


class RegistryServerTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory(prefix="outlands server ")
        self.addCleanup(tmp.cleanup)
        self.profile, self.destination = Path(tmp.name) / "profile", Path(tmp.name) / "server"
        home = self.profile / "home"
        self.mods = home / "horizon-mods"
        self.mods.mkdir(parents=True)
        self.sides = {"shared": "both", "dedicated": "server", "viewer": "client"}
        self.pack = {"id": "horizon_infinity", "version": "0.1.0-rc.2", "format": 1, "game": "26.4.1",
                     "mods": [{"id": key, "version": "1.0.0", "sha256": self.archive(key, side)}
                              for key, side in self.sides.items()]}
        self.data = b"fake release asset"
        (self.profile / "horizon_infinity-0.1.0-rc.2.hpack").write_bytes(self.data)
        (self.profile / "pack.json").write_text(json.dumps({
            "id": self.pack["id"], "version": self.pack["version"], "sha256": sha256(self.data).hexdigest(),
            "mods": [f"{key} 1.0.0" for key in self.sides],
        }), encoding="utf-8")
        (home / "horizon-mods.txt").write_text("".join(f"mod.{key}:true\n" for key in self.sides), encoding="utf-8")

    def archive(self, key, side):
        path = self.mods / f"{key}.hmod"
        with ZipFile(path, "w") as archive:
            archive.writestr("horizon-mod.toml", f'id = "{key}"\nversion = "1.0.0"\nside = "{side}"\n')
        return sha256(path.read_bytes()).hexdigest()

    def stage(self, share=False):
        return TOOL["stage"](self.profile, self.destination, self.pack, self.data, self.sides, share=share)

    def verify(self):
        return TOOL["verify_server"](self.destination, self.pack, self.sides)

    def test_real_release_covers_all_54_pins_and_server_split(self):
        pack, _ = BUILD["archive"]()
        sides = json.loads((ROOT / "registry/sides.json").read_bytes())
        self.assertEqual(set(sides), {pin["id"] for pin in pack["mods"]})
        self.assertEqual(Counter(sides.values()), {"both": 38, "client": 14, "server": 2})

    def test_copies_exact_server_pins_and_refuses_existing_destination(self):
        self.stage()
        staged = self.destination / "horizon-mods"
        self.assertEqual({path.name for path in staged.glob("*.hmod")}, {"shared.hmod", "dedicated.hmod"})
        self.verify()
        self.assertEqual((staged / "shared.hmod").read_bytes(), (self.mods / "shared.hmod").read_bytes())
        self.assertFalse((staged / "shared.hmod").samefile(self.mods / "shared.hmod"))
        with self.assertRaises(INVALID):
            self.stage()
        self.verify()

    def test_hardlink_mode(self):
        self.stage(share=True)
        self.verify()
        self.assertTrue((self.destination / "horizon-mods/shared.hmod").samefile(self.mods / "shared.hmod"))

    def test_stage_checks_source_pin_and_archive_side(self):
        pin = self.pack["mods"][0]
        wrong_side = self.archive(pin["id"], "client")
        with self.assertRaises(INVALID):
            self.stage()
        pin["sha256"] = wrong_side
        with self.assertRaises(INVALID):
            self.stage()
        self.assertFalse(self.destination.exists())

    def test_verifier_rejects_disabled_extra_and_changed_mods(self):
        self.stage()
        flags = self.destination / "horizon-mods.txt"
        enabled = flags.read_text(encoding="utf-8")
        for value in [enabled.replace("mod.shared:true", "mod.shared:false"), enabled + "mod.viewer:true\n"]:
            flags.write_text(value, encoding="utf-8")
            with self.assertRaises(INVALID):
                self.verify()
        flags.write_text(enabled, encoding="utf-8")
        (self.destination / "horizon-mods/shared.hmod").write_bytes(b"changed")
        with self.assertRaises(INVALID):
            self.verify()
