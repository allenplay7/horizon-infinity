from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import runpy
import tempfile
import tomllib
import unittest
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
TOOL = runpy.run_path(str(ROOT / "tools/stage-recipes.py"))
deploy = TOOL["deploy"]


class RecipeTrial(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.homes = [root / "server", root / "client"]
        for home in self.homes:
            (home / "horizon-mods").mkdir(parents=True)
            (home / "horizon-mods.txt").write_bytes(b"mod.original:true")
        self.source = root / "source"
        for mod, version in [("powah", "0.2.78"), ("occultism_horizon", "0.14.0-alpha.1")]:
            folder = self.source / mod
            folder.mkdir(parents=True)
            (folder / "horizon-mod.toml").write_text(f'id="{mod}"\nversion="{version}"\n')
        items = self.source / "powah/data/powah/horizon/item"
        items.mkdir(parents=True)
        for name in ("dielectric_casing", "dielectric_rod", "dielectric_rod_horizontal"):
            (items / (name + ".json")).write_text("{}")

    def test_occultism_dusts_update_reproduces_reviewed_archive(self):
        folder = ROOT / "integrations/materials/occultism-dust-smelting"
        parent = TOOL["package"](folder)
        self.assertEqual(sha256(parent).hexdigest(),
                         "ade583fd6d509b1a173fe8d36571e61e321dcd1879a0c6931fd805442f24500e")
        updated = TOOL["occultism_dusts_update"]()
        self.assertEqual(updated, TOOL["occultism_dusts_update"]())
        pin = json.loads((ROOT / "registry/max-occultism-art-trial.json").read_bytes())
        self.assertEqual(sha256(updated).hexdigest(), pin["infinity_occultism_dusts"]["sha256"])
        with ZipFile(BytesIO(parent)) as old, ZipFile(BytesIO(updated)) as new:
            self.assertEqual(old.namelist(), new.namelist())
            self.assertEqual([name for name in old.namelist() if old.read(name) != new.read(name)],
                             ["horizon-mod.toml"])
            manifest = tomllib.loads(new.read("horizon-mod.toml").decode())
            self.assertEqual(manifest["version"], "0.1.1")
            self.assertEqual(manifest["dependencies"], {"occultism_horizon": "=0.14.1-alpha.1"})

    def test_preview_reuse_and_identical_files(self):
        deploy(self.source, self.homes, False)
        self.assertFalse(list(self.homes[0].rglob("*.hmod")))
        deploy(self.source, self.homes, True)
        deploy(self.source, self.homes, True)
        self.assertEqual(len(list(self.homes[0].rglob("*.hmod"))), 2)
        for path in self.homes[0].rglob("*.hmod"):
            self.assertTrue(path.samefile(self.homes[1] / "horizon-mods" / path.name))
            with ZipFile(path) as z:
                self.assertTrue(all(n.endswith(".json") or n == "horizon-mod.toml" for n in z.namelist()))
        self.assertEqual(len((self.homes[0] / "horizon-mods.txt").read_text().splitlines()), 3)

    def test_respect_disabled(self):
        (self.homes[1] / "horizon-mods.txt").write_text("mod.infinity_power:false\n")
        with self.assertRaisesRegex(ValueError, "disabled"):
            deploy(self.source, self.homes, True)
        self.assertFalse(list(self.homes[0].rglob("*.hmod")))

    def test_detect_new_upstream_recipe(self):
        folder = self.source / "powah/data/powah/recipe"
        folder.mkdir()
        (folder / "frame.json").write_text(json.dumps({"result":{"id":"powah:dielectric_casing"}}))
        with self.assertRaisesRegex(ValueError, "Existing casing"):
            deploy(self.source, self.homes, True)
