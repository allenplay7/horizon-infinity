import hashlib
import json
from pathlib import Path
import runpy
import tempfile
import unittest
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
worlds = runpy.run_path(str(ROOT / "tools/stage-world-packs.py"))
config = runpy.run_path(str(ROOT / "tools/generate-configs.py"))


class DataTests(unittest.TestCase):
    def test_matching_defaults_and_preservation(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            config["seed_native"](home)
            heat = home / "config/mekanism/heat-generator.json"
            furnace = home / "config/ironfurnaces_foundry.json"
            self.assertEqual(json.loads(heat.read_bytes())["heatGeneration"], 800)
            self.assertIs(json.loads(furnace.read_bytes())["misc"]["lightupdates"], True)
            heat.write_text('{"heatGeneration":300}')
            config["seed_native"](home)
            self.assertEqual(json.loads(heat.read_bytes()), {"heatGeneration":300})

    def test_reject_existing_world(self):
        with tempfile.TemporaryDirectory() as tmp:
            world = Path(tmp)
            (world / "level.dat").touch()
            with self.assertRaisesRegex(ValueError, "fresh"):
                worlds["stage"](world, world, True)
            self.assertFalse((world / "datapacks").exists())

    def test_format_bounds_hash_and_code(self):
        with tempfile.TemporaryDirectory() as tmp:
            archive = Path(tmp) / "test.zip"
            for maximum, extra in [(129, "data/test/a.json"), (107, "data/test/a.json"),
                                   (129, "data/test/a.class"), (129, "../data/test/a.json")]:
                meta = {"min_format": 107, "max_format": [maximum, 0]}
                with ZipFile(archive, "w") as z:
                    z.writestr("pack.mcmeta", json.dumps({"pack":meta}))
                    z.writestr(extra, "{}")
                data = archive.read_bytes()
                pin = dict(format=meta, size=len(data), sha256=hashlib.sha256(data).hexdigest(),
                           sha512=hashlib.sha512(data).hexdigest())
                if maximum == 129 and extra == "data/test/a.json":
                    self.assertEqual(worlds["verify"](archive, pin), {extra})
                    pin["sha256"] = "0" * 64
                with self.assertRaises(ValueError):
                    worlds["verify"](archive, pin)

    def test_native_partners_are_not_standalone(self):
        data = json.loads((ROOT / "database/content-catalog.json").read_bytes())
        for key in ("arsenal", "deepbore_quarry", "vastpacks", "voltz", "wayfarer_stones"):
            self.assertEqual(data["packages"][key]["status"], "blocked")
