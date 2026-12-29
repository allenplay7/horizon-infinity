"""Check the scoped Mekanism loot compatibility overlay offline."""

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
TOOL = runpy.run_path(str(ROOT / "tools/mekanism_drops.py"))
LEGACY = {"condition": "minecraft:survives_explosion"}
FIXED = {"type": "minecraft:survives_explosion"}


def self_drop(item):
    return {
        "type": "minecraft:block",
        "pools": [{
            "name": "main", "rolls": 1.0, "bonus_rolls": 0.0,
            "conditions": [LEGACY.copy()],
            "entries": [{"type": "minecraft:item", "name": item}],
        }],
        "random_sequence": item.replace(":", ":blocks/"),
    }


class MekanismDropsTests(unittest.TestCase):
    def test_normalize_preserves_every_other_field(self):
        item = "mekanism:metallurgic_infuser"
        original = self_drop(item)
        expected = deepcopy(original)
        expected["pools"][0]["conditions"][0] = FIXED
        self.assertEqual(TOOL["normalize"](original, item), expected)

    def test_normalize_rejects_non_self_drops_and_complex_pools(self):
        item = "mekanism:metallurgic_infuser"
        for key, value in (
            ("entries", [{"type": "minecraft:item", "name": "minecraft:iron_ingot"}]),
            ("rolls", 2),
            ("conditions", [LEGACY, {"condition": "minecraft:match_tool"}]),
            ("functions", [{"type": "minecraft:set_count", "count": 2}]),
        ):
            with self.subTest(key=key):
                table = self_drop(item)
                table["pools"][0][key] = value
                with self.assertRaisesRegex(ValueError, "simple legacy self-drop"):
                    TOOL["normalize"](table, item)

    def test_generated_zip_has_exact_scope_and_is_repeatable(self):
        expected = {
            f"data/{namespace}/loot_table/blocks/{block}.json":
                self_drop(f"{namespace}:{block}")
            for namespace, names in TOOL["BLOCKS"].items()
            for block in names
        }
        with TemporaryDirectory() as directory:
            hmod = Path(directory) / "mekanism.hmod"
            with ZipFile(hmod, "w") as archive:
                for name, table in expected.items():
                    archive.writestr(name, json.dumps(table))
                archive.writestr("data/mekanism/loot_table/blocks/unrelated.json", "{}")
            with self.assertRaisesRegex(ValueError, "pinned Max Mekanism archive"):
                TOOL["render"](hmod)
            digest = sha256(hmod.read_bytes()).hexdigest()
            with patch.dict(TOOL["declarations"].__globals__, SOURCE_SHA256=digest):
                result = TOOL["render"](hmod)
                self.assertEqual(result, TOOL["render"](hmod))
        with ZipFile(BytesIO(result)) as archive:
            self.assertEqual(len(expected), 12)
            self.assertEqual(set(archive.namelist()), set(expected) | {"pack.mcmeta"})
            pack = json.loads(archive.read("pack.mcmeta"))["pack"]
            self.assertEqual(pack["min_format"], [129, 0])
            self.assertEqual(pack["max_format"], [129, 0])
            for path, old in expected.items():
                fixed = json.loads(archive.read(path))
                self.assertEqual(fixed["pools"][0]["conditions"], [FIXED])
                fixed["pools"][0]["conditions"] = [LEGACY]
                self.assertEqual(fixed, old)

    def test_available_private_archive_has_only_the_reviewed_leaf_change(self):
        hmod = ROOT.parent / "Max119-Preview/119.8.29/files/072.hmod"
        if not hmod.is_file():
            self.skipTest("Private Max archive is not present")
        files = TOOL["declarations"](hmod)
        self.assertEqual(len(files), 13)
        with ZipFile(hmod) as archive:
            for name, data in files.items():
                if name == "pack.mcmeta":
                    continue
                fixed = json.loads(data)
                self.assertEqual(fixed["pools"][0]["conditions"], [FIXED])
                fixed["pools"][0]["conditions"] = [LEGACY]
                self.assertEqual(fixed, json.loads(archive.read(name)))


if __name__ == "__main__":
    unittest.main()
