"""Check the scoped AE2 loot compatibility overlay offline."""

from copy import deepcopy
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
TOOL = runpy.run_path(str(ROOT / "tools/ae2_drops.py"))
LEGACY = {"condition": "minecraft:survives_explosion"}
FIXED = {"type": "minecraft:survives_explosion"}


def self_drop(item):
    return {
        "type": "minecraft:block",
        "pools": [{
            "rolls": 1,
            "entries": [{"type": "minecraft:item", "name": item}],
            "conditions": [LEGACY.copy()],
        }],
    }


class Ae2DropsTests(unittest.TestCase):
    def test_normalize_changes_only_the_predicate_discriminator(self):
        item = "ae2:interface"
        original = self_drop(item)
        expected = deepcopy(original)
        expected["pools"][0]["conditions"][0] = FIXED
        self.assertEqual(TOOL["normalize"](original, item), expected)

    def test_rejects_modifiers_already_converted_and_non_self_drop(self):
        item = "ae2:interface"
        for key, value in (
            ("functions", [{"type": "minecraft:set_count", "count": 2}]),
            ("conditions", [FIXED]),
            ("entries", [{"type": "minecraft:item", "name": "minecraft:iron_ingot"}]),
        ):
            with self.subTest(key=key):
                table = self_drop(item)
                table["pools"][0][key] = value
                with self.assertRaisesRegex(ValueError, "simple legacy self-drop"):
                    TOOL["normalize"](table, item)

    def test_zip_is_repeatable_and_excludes_regular_and_mounted_fluix_cables(self):
        tables = {
            f"data/ae2/loot_table/blocks/{name}.json": self_drop(f"ae2:{name}")
            for name in TOOL["BLOCKS"]
        }
        with TemporaryDirectory() as directory:
            hmod = Path(directory) / "ae2.hmod"
            with ZipFile(hmod, "w") as archive:
                for name, table in tables.items():
                    archive.writestr(name, json.dumps(table))
                for name in ("drive", "fluix_glass_cable", "mounted_fluix_glass_cable"):
                    archive.writestr(f"data/ae2/loot_table/blocks/{name}.json", "{}")
            with self.assertRaisesRegex(ValueError, "pinned Max AE2 archive"):
                TOOL["render"](hmod)
            digest = sha256(hmod.read_bytes()).hexdigest()
            with patch.dict(TOOL["declarations"].__globals__, SOURCE_SHA256=digest):
                result = TOOL["render"](hmod)
                self.assertEqual(result, TOOL["render"](hmod))
        with ZipFile(BytesIO(result)) as archive:
            self.assertEqual(len(tables), 90)
            self.assertEqual(set(archive.namelist()), set(tables) | {"pack.mcmeta"})
            pack = json.loads(archive.read("pack.mcmeta"))["pack"]
            self.assertEqual(pack["min_format"], [129, 0])
            self.assertEqual(pack["max_format"], [129, 0])

    def test_available_private_archive_uses_exact_legacy_table_scope(self):
        hmod = ROOT.parent / "Max119-Preview/119.8.30/files/002.hmod"
        if not hmod.is_file():
            self.skipTest("Private Max archive is not present")
        files = TOOL["declarations"](hmod)
        self.assertEqual(len(files), 91)
        with ZipFile(hmod) as archive:
            expected = set()
            for name in archive.namelist():
                if not name.startswith("data/ae2/loot_table/blocks/") or not name.endswith(".json"):
                    continue
                original = json.loads(archive.read(name))
                if any(LEGACY in pool.get("conditions", []) for pool in original.get("pools", [])):
                    expected.add(name)
                    fixed = json.loads(files[name])
                    self.assertEqual(fixed["pools"][0]["conditions"], [FIXED])
                    fixed["pools"][0]["conditions"] = [LEGACY]
                    self.assertEqual(fixed, original)
            self.assertEqual(set(files), expected | {"pack.mcmeta"})


if __name__ == "__main__":
    unittest.main()
