from hashlib import sha256
import io
import re
import json
from pathlib import Path
import runpy
import unittest
from zipfile import ZipFile


TOOL = runpy.run_path(str(Path(__file__).with_name("build-xnet-models.py")))


class TestModels(unittest.TestCase):
    def test_property_free_models(self):
        pack = TOOL["prepare"]()
        self.assertEqual(pack, TOOL["prepare"]())
        with ZipFile(io.BytesIO(pack)) as archive:
            self.assertEqual(len(archive.namelist()), 21)
            self.assertEqual(json.loads(archive.read("pack.mcmeta"))["pack"]["min_format"], [104, 0])
            rendered = set()
            for name in TOOL["NAMES"]:
                states = json.loads(archive.read(f"assets/xnet/blockstates/{name}.json"))
                self.assertEqual(set(states), {"variants"})
                self.assertEqual(list(states["variants"]), [""])
                namespace, path = states["variants"][""]["model"].split(":")
                self.assertEqual(namespace, "xnet")
                item = json.loads(archive.read(f"assets/xnet/items/{name}.json"))
                parent = json.loads(archive.read(f"assets/xnet/models/item/{name}.json"))
                self.assertEqual(item["model"]["model"], "xnet:" + path)
                self.assertEqual(parent["parent"], "xnet:" + path)
                model = json.loads(archive.read(f"assets/xnet/models/{path}.json"))
                rendered.add(json.dumps(model, sort_keys=True))
                for cube in model["elements"]:
                    self.assertEqual(len(cube["faces"]), 6)
                    for face in cube["faces"].values():
                        self.assertIn(face["texture"].removeprefix("#"), model["textures"])
                    for lo, hi in zip(cube["from"], cube["to"], strict=True):
                        self.assertTrue(0 <= lo < hi <= 16)
            self.assertEqual(len(rendered), 5)

    def test_filter_is_limited_to_the_exact_lower_blockstates(self):
        root = Path(__file__).resolve().parents[2]
        lock = json.loads((root / "pack/workshop-xnet-models.json").read_bytes())
        payload = TOOL["prepare"]()
        self.assertEqual(sha256(payload).hexdigest(), lock["sha256"])
        with ZipFile(io.BytesIO(payload)) as archive:
            self.assertTrue(all(entry.compress_type == 0 for entry in archive.infolist()))
            filters = json.loads(archive.read("pack.mcmeta"))["filter"]["block"]
            self.assertEqual(len(filters), 5)
            for name, rule in zip(TOOL["NAMES"], filters):
                path = f"blockstates/{name}.json"
                self.assertEqual(rule, {"namespace": "^xnet$", "path": "^" + re.escape(path) + "$"})
                self.assertIn("assets/xnet/" + path, archive.namelist())
                self.assertIsNone(re.search(rule["path"], path + ".bak"))
                self.assertIsNone(re.search(rule["path"], path.replace(".json", "_json")))
                self.assertIsNone(re.search(rule["namespace"], "otherxnet"))

    def test_only_the_five_affected_blocks(self):
        self.assertEqual(set(TOOL["NAMES"]), {"redstone_proxy", "redstone_proxy_upd",
                                              "antenna_base", "antenna", "antenna_dish"})
        with self.assertRaises(ValueError):
            TOOL["shapes"]("connector")

    def test_inventory_variant_adds_only_missing_item_resources(self):
        colors = ("green", "red", "routing", "yellow")
        names = {"router", "wireless_router", "facade", "advanced_connector_blue"} | {
            f"{family}_{color}" for family in ("netcable", "connector", "advanced_connector") for color in colors
        }
        base = TOOL["prepare"]()
        updated = TOOL["prepare"](items=True)
        self.assertEqual(updated, TOOL["prepare"](items=True))
        self.assertEqual(base, TOOL["prepare"](items=False))
        with ZipFile(io.BytesIO(base)) as before, ZipFile(io.BytesIO(updated)) as after:
            self.assertEqual(set(after.namelist()) - set(before.namelist()), {
                f"assets/xnet/{prefix}/{name}.json" for prefix in ("items", "models/item") for name in names
            })
            for path in before.namelist():
                self.assertEqual(after.read(path), before.read(path), path)
            models = set()
            for name in sorted(names):
                with self.subTest(name=name):
                    item = json.loads(after.read(f"assets/xnet/items/{name}.json"))
                    self.assertEqual(item["model"], {"type": "minecraft:model", "model": f"xnet:item/{name}"})
                    model = json.loads(after.read(f"assets/xnet/models/item/{name}.json"))
                    models.add(json.dumps(model, sort_keys=True))
                    textures = set()
                    for cube in model["elements"]:
                        self.assertEqual(set(cube["faces"]), {"north", "south", "east", "west", "up", "down"})
                        for lo, hi in zip(cube["from"], cube["to"], strict=True):
                            self.assertTrue(0 <= lo < hi <= 16)
                        textures.update(face["texture"].removeprefix("#") for face in cube["faces"].values())
                    self.assertLessEqual(textures, set(model["textures"]))
                    if name.startswith("advanced_connector_"):
                        self.assertIn("gold", textures)
            self.assertEqual(len(models), len(names))
