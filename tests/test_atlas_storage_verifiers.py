"""Verify that Max .31 retains its Atlas catalog and pins the exact AE2 overlay."""

from io import BytesIO
import json
from pathlib import Path
import runpy
import tomllib
import unittest
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
PREVIEWS = ROOT.parent / "Max119-Preview"
REFERENCES = runpy.run_path(str(ROOT / "tools/max_references.py"))
ADVANCEMENTS = runpy.run_path(str(ROOT / "tools/check_atlas_advancements.py"))
AE2 = runpy.run_path(str(ROOT / "tools/ae2_drops.py"))


class AtlasStorageVerifierTests(unittest.TestCase):
    def test_advancement_catalog_matches_the_pinned_atlas_storage_pack(self):
        archives = PREVIEWS / "119.8.31/files"
        pack = archives / "042.hpack"
        if not pack.is_file():
            self.skipTest("Private .31 preview is not installed")
        expected = json.loads(ADVANCEMENTS["CATALOG"].read_bytes())
        self.assertEqual(ADVANCEMENTS["extract_catalog"](pack, archives), expected)

    def test_storage_provider_checks_the_exact_payload_and_ae2_tables(self):
        archives = PREVIEWS / "119.8.31/files"
        provider = archives / "049.hmod"
        if not provider.is_file():
            self.skipTest("Private .31 preview is not installed")
        loot = AE2["declarations"](archives / "002.hmod")
        del loot["pack.mcmeta"]
        self.assertEqual(len(loot), 90)
        prefix = REFERENCES["POWAH_ROOT"]
        payload = provider.read_bytes()
        self.assertEqual(len(REFERENCES["verify_gem_provider"](payload)), 28)
        changed = BytesIO()
        with ZipFile(BytesIO(payload)) as original, ZipFile(changed, "w") as altered:
            self.assertEqual(
                {name for name in original.namelist() if name.startswith(prefix + "data/ae2/")},
                {prefix + name for name in loot},
            )
            manifest = tomllib.loads(original.read("horizon-mod.toml").decode())
            for name, expected in loot.items():
                self.assertEqual(json.loads(original.read(prefix + name)), json.loads(expected))
            target = prefix + "data/ae2/loot_table/blocks/interface.json"
            for name in original.namelist():
                raw = original.read(name)
                if name == target:
                    table = json.loads(raw)
                    table["pools"][0]["conditions"][0] = {"condition": "minecraft:survives_explosion"}
                    raw = json.dumps(table).encode()
                altered.writestr(name, raw)
        with ZipFile(changed) as altered:
            with self.assertRaisesRegex(ValueError, "Changed original World Registrations payload"):
                REFERENCES["gem_features"](altered, manifest)


if __name__ == "__main__":
    unittest.main()
