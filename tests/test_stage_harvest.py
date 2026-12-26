"""Regression tests for optional Harvest staging."""
import hashlib
import json
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
API = runpy.run_path(str(ROOT / "tools/stage-harvest.py"))["stage"].__globals__
LOCK = API["LOCK"]


class HarvestTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def test_pins_cover_all_sixteen_requested_sources(self):
        pins = json.loads(LOCK.read_bytes())["packages"]
        self.assertEqual({key for key, pin in pins.items() if pin["kind"] == "native"}, {
            "farmersdelight", "expandeddelight", "storagedelight", "functionalstorage", "enderstorage",
            "mysticalagriculture", "bigreactors", "powah", "radiantgear", "craftingpad",
            "integrateddynamics", "xnet", "dimstorage",
        })
        self.assertEqual({key for key, pin in pins.items() if pin["kind"] == "content"}, {
            "ends_delight", "nethersdelight", "oceansdelight",
        })
        self.assertTrue(all(pin["notices"] and pin["license"] for pin in pins.values()))
        self.assertEqual({key for key, pin in pins.items() if pin["fit"] == "exact-pin"}, {
            "radiantgear", "craftingpad",
        })

    def test_required_dependencies_and_versions(self):
        radiant = {"version": "0.4.2", "dependencies": {"trinkets": "^0.4"}}
        with self.assertRaisesRegex(ValueError, "requires missing package trinkets"):
            API["dependency_check"]({}, {"radiantgear": radiant})
        with self.assertRaisesRegex(ValueError, "requires trinkets"):
            API["dependency_check"]({"trinkets": {"version": "0.5.0"}}, {"radiantgear": radiant})
        API["dependency_check"]({"trinkets": {"version": "0.4.4"}}, {"radiantgear": radiant})

    def test_profile_preserves_flags_and_reuses_verified_existing_archive(self):
        home = self.root / "guest"
        mods = home / "horizon-mods"
        mods.mkdir(parents=True)
        (home / "horizon-mods.txt").write_bytes(b"# preserve\r\nmod.old:true\r\n")
        cargo = self.root / "green.hmod"
        manifest = 'id="green"\nversion="1.0.0"\nside="both"\n'
        with ZipFile(cargo, "w") as archive:
            archive.writestr("horizon-mod.toml", manifest)
        digest = hashlib.sha256(cargo.read_bytes()).hexdigest()
        pins = {"green": {"kind": "content", "file": cargo.name, "sha256": digest}}
        inputs = {"green": {"id": "green", "version": "1.0.0", "side": "both"}}
        additions, edit = API["profile_plan"](home, "client", {}, inputs, {"green": cargo}, pins)
        self.assertEqual(len(additions), 1)
        self.assertEqual(edit[2], b"# preserve\r\nmod.old:true\r\nmod.green:true\r\n")
        self.assertFalse((mods / cargo.name).exists())
        API["publish_archive"](*additions[0])
        API["replace_flags"](*edit)
        self.assertTrue((mods / cargo.name).samefile(cargo))
        retry, edit = API["profile_plan"](home, "client", {}, inputs, {"green": cargo}, pins)
        self.assertEqual(retry, [])
        self.assertEqual(edit[1], edit[2])

    def test_native_source_verification_refuses_local_changes(self):
        source = self.root / "native"
        source.mkdir()
        package = self.root / "native.hmod"
        with ZipFile(package, "w") as archive:
            archive.writestr("Cargo.toml", b"example")
        (source / "Cargo.toml").write_bytes(b"example")
        API["verify_existing_source"](source, package)
        (source / "Cargo.toml").write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "existing native source differs"):
            API["verify_existing_source"](source, package)

    def test_publish_failure_rolls_back_its_own_links_and_flags(self):
        source = self.root / "source"
        scratch = self.root / "scratch"
        source.mkdir()
        scratch.mkdir()
        bundle = scratch / "qa.hmod"
        bundle.write_bytes(b"verify")
        digest = hashlib.sha256(b"verify").hexdigest()
        flag_a = self.root / "a.txt"
        flag_b = self.root / "b.txt"
        flag_a.write_bytes(b"original")
        flag_b.write_bytes(b"changed")
        new = self.root / "qa.hmod"
        with self.assertRaisesRegex(ValueError, "flag file changed"):
            API["publish"](source.resolve(), scratch, [], {}, {}, [(bundle, new, digest)], [
                (flag_a, b"original", b"new"),
                (flag_b, b"original", b"new"),
            ])
        self.assertFalse(new.exists())
        self.assertEqual(flag_a.read_bytes(), b"original")
        self.assertEqual(flag_b.read_bytes(), b"changed")


if __name__ == "__main__":
    unittest.main()
