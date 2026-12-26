import json
from pathlib import Path
import runpy
import tempfile
import unittest
from zipfile import ZipFile

deploy = runpy.run_path(str(Path(__file__).resolve().parents[1] / "tools/stage-recipes.py"))["deploy"]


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
