"""Offline checks for narrowly scoped local loot-table repairs."""

import json
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile


TOOL = runpy.run_path(str(Path(__file__).with_name("self_drops.py")))
REPAIR = TOOL["repairs"]


class SelfDropsTests(unittest.TestCase):
    def test_simple_repairs_preserve_data_and_ignore_modern_loot(self):
        with TemporaryDirectory() as temporary:
            sources, expected = {}, {}
            for key, (namespace, _) in TOOL["SOURCES"].items():
                source = Path(temporary) / f"{key}.hmod"
                sources[key] = source
                prefix = f"data/{namespace}/loot_table/blocks/"
                name = prefix + "fixture.json"
                table = loot(namespace, "fixture")
                modern = loot(namespace, "modern", condition_key="type")
                with ZipFile(source, "w") as archive:
                    archive.writestr(name, json.dumps(table))
                    archive.writestr(prefix + "modern.json", json.dumps(modern))
                expected[name] = loot(namespace, "fixture", condition_key="type")
            small_scope = {key: (namespace, 1) for key, (namespace, _) in TOOL["SOURCES"].items()}
            with patch.dict(REPAIR.__globals__, {"SOURCES": small_scope}):
                result = REPAIR(sources)
                self.assertEqual({name: json.loads(body) for name, body in result.items()}, expected)
                self.assertEqual(list(result), sorted(result))
                self.assertEqual(result, REPAIR(dict(reversed(tuple(sources.items())))))
            with self.assertRaisesRegex(ValueError, "Expected 90 reviewed self-drops.*found 1"):
                REPAIR(sources)

    def test_refuses_legacy_loot_with_a_different_item_or_extra_effect(self):
        for mutation in ("wrong_item", "extra_effect", "multiple_rolls"):
            with self.subTest(mutation=mutation):
                table = loot("example", "fixture")
                pool = table["pools"][0]
                if mutation == "wrong_item":
                    pool["entries"][0]["name"] = "example:other"
                if mutation == "extra_effect":
                    pool["conditions"].append({"type": "minecraft:killed_by_player"})
                if mutation == "multiple_rolls":
                    pool["rolls"] = 2
                with self.assertRaisesRegex(ValueError, "unexpected self-drop"):
                    TOOL["_repair"](table, "example:fixture", "fixture.json")

    def test_only_integrated_storage_items_start_with_an_empty_disk_marker(self):
        items = TOOL["STORAGE_BLOCKS"]
        self.assertEqual(len(items), 10)
        for item in [*items, "refined_storage_horizon:drive_almacen", "ae2:interface"]:
            namespace, block = item.split(":")
            repaired = json.loads(TOOL["_repair"](loot(namespace, block), item, "fixture.json"))
            entry = repaired["pools"][0]["entries"][0]
            if item in items:
                self.assertEqual(entry["modifier"], {
                    "type": "minecraft:set_components",
                    "components": {"minecraft:custom_data": {"rsh_vacio": 1}},
                })
            else:
                self.assertNotIn("modifier", entry)

    def test_exact_source_set_required(self):
        with self.assertRaisesRegex(ValueError, "Expected verified"):
            REPAIR({})


def loot(namespace, block, *, condition_key="condition"):
    return {
        "type": "minecraft:block",
        "random_sequence": f"{namespace}:blocks/{block}",
        "pools": [{"rolls": 1.0, "bonus_rolls": 0.0,
                   "entries": [{"type": "minecraft:item", "name": f"{namespace}:{block}"}],
                   "conditions": [{condition_key: TOOL["EXPLOSION"]}]}],
    }


if __name__ == "__main__":
    unittest.main()
