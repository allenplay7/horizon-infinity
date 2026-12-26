import io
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

    def test_only_the_five_affected_blocks(self):
        self.assertEqual(set(TOOL["NAMES"]), {"redstone_proxy", "redstone_proxy_upd",
                                              "antenna_base", "antenna", "antenna_dish"})
        with self.assertRaises(ValueError):
            TOOL["shapes"]("connector")
