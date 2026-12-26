import hashlib
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile


SPEC = importlib.util.spec_from_file_location(
    "nether_trials", Path(__file__).resolve().parents[1] / "tools" / "build-nether-trials-local.py"
)
trials = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(trials)


class NetherTrialsTests(unittest.TestCase):
    def test_convert_exact_namespace_and_normalize_legacy_json(self):
        nbt = trials.PREFIX + "structure/test.nbt"
        loot = trials.PREFIX + "loot_table/spawners/test.json"
        chest = trials.PREFIX + "loot_table/chests/test.json"
        stream = io.BytesIO()
        with ZipFile(stream, "w") as jar:
            jar.writestr(nbt, b"template bytes")
            jar.writestr("mods/Java.class", b"unrelated content")
            jar.writestr("data/minecraft/loot_table/override.json", "{}")
            jar.writestr(trials.PROCESSOR, json.dumps({"processors": [{"rules": [
                {"output_state": {"Name": "minecraft:tnt"}}
            ]}]}))
            jar.writestr(loot, json.dumps({"pools": [{"entries": [{
                "type": "item",
                "conditions": [{"condition": "minecraft:random_chance", "chance": 0.5}],
                "functions": [
                    {"function": "set_name", "name": [{"text": "Key"}]},
                    {"function": "minecraft:set_components", "components": {
                        "minecraft:fire_resistant": {}
                    }},
                ],
            }]}]}))
            jar.writestr(chest, json.dumps({"pools": [{
                "rolls": 1,
                "functions": [{"function": "minecraft:set_count", "count": 2}],
                "entries": [{
                    "type": "minecraft:item",
                    "name": "minecraft:book",
                    "functions": [{"function": "minecraft:enchant_randomly", "options": ["minecraft:mending"]}],
                }],
            }]}))
        original = stream.getvalue()
        with self.assertRaisesRegex(ValueError, "pinned hash"):
            trials.convert(original)
        with patch.dict(trials.SOURCE, size=len(original), sha256=hashlib.sha256(original).hexdigest()):
            with self.assertRaisesRegex(ValueError, "inventory"):
                trials.convert(original)
            with patch.object(trials, "COUNTS", {"structure": 1, "worldgen": 1, "loot_table": 2}):
                result = trials.convert(original)
                self.assertEqual(result, trials.convert(original))
        with ZipFile(io.BytesIO(result)) as output:
            self.assertEqual(set(output.namelist()), {nbt, loot, chest, trials.PROCESSOR, "pack.mcmeta"})
            self.assertEqual(output.read(nbt), b"template bytes")
            self.assertEqual(json.loads(output.read("pack.mcmeta"))["pack"]["min_format"], [129, 0])
            self.assertEqual(
                json.loads(output.read(trials.PROCESSOR))["processors"][0]["rules"][0]["output_state"],
                {"id": "minecraft:tnt"},
            )
            entry = json.loads(output.read(loot))["pools"][0]["entries"][0]
            self.assertEqual(entry["type"], "minecraft:item")
            self.assertNotIn("conditions", entry)
            self.assertNotIn("functions", entry)
            self.assertEqual(entry["condition"], {"type": "minecraft:random_chance", "chance": 0.5})
            self.assertEqual(entry["modifier"][0], {
                "type": "minecraft:set_components",
                "components": {"minecraft:custom_name": {"text": "Key"}},
            })
            self.assertEqual(entry["modifier"][1]["components"], {
                "minecraft:damage_resistant": {"types": "#minecraft:is_fire"}
            })

            pool = json.loads(output.read(chest))["pools"][0]
            self.assertEqual(pool["modifier"], [{"type": "minecraft:set_count", "count": 2}])
            self.assertEqual(
                pool["entries"][0]["modifier"],
                [{"type": "minecraft:enchant_randomly", "options": ["minecraft:mending"]}],
            )

    def test_implicit_integer_range_is_a_typed_provider(self):
        entry = {"functions": [{"function": "minecraft:set_count", "count": {"min": 1, "max": 2}}]}
        trials.adapt_loot_node(entry)
        self.assertEqual(entry["modifier"][0]["count"], {"type": "minecraft:uniform", "min": 1, "max": 2})

    def test_output_is_idempotent_and_never_overwrites(self):
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / trials.FILENAME
            self.assertEqual(trials.write(output, b"first"), "Built")
            self.assertEqual(trials.write(output, b"first"), "Already built")
            with self.assertRaises(FileExistsError):
                trials.write(output, b"second")
            self.assertEqual(output.read_bytes(), b"first")


if __name__ == "__main__":
    unittest.main()
