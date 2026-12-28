"""Verify every pack-defined Infinity item resolves to unique client art."""

from io import BytesIO
import json
from pathlib import Path
import runpy
import struct
import unittest
from zipfile import ZipFile
import zlib

HERE = Path(__file__).resolve().parent
BUILD = runpy.run_path(str(HERE / "build-infinity-items.py"))
INSTALL = runpy.run_path(str(HERE.parents[1] / "tools/infinity-icons.py"))


class InfinityItemTests(unittest.TestCase):
    def test_distributed_pack_matches_sources(self):
        self.assertEqual(BUILD["TARGET"].name, INSTALL["NAME"])
        self.assertEqual(INSTALL["load"](), BUILD["prepare"]())

    def test_item_models_resolve_to_original_sprites(self):
        ids = {"infinity_core:infinity_core", "infinity_core:relay", "infinity_materials:silver_ingot",
               "infinity_workshop:refined_glowstone_ingot", "infinity_workshop_capstone:frontier_beacon_core"}
        self.assertEqual({ns + ":" + item for item, ns in BUILD["ITEMS"].items()}, ids)
        with ZipFile(BytesIO(INSTALL["load"]())) as pack:
            self.assertIsNone(pack.testzip())
            self.assertEqual(len(pack.infolist()), 2 + 3 * len(ids))
            meta = json.loads(pack.read("pack.mcmeta"))["pack"]
            self.assertEqual(meta["min_format"], [104, 0])
            self.assertEqual(meta["max_format"], [104, 0])
            images = set()
            for key in ids:
                ns, item = key.split(":")
                model = f"{ns}:item/{item}"
                base = f"assets/{ns}"
                view = json.loads(pack.read(f"{base}/items/{item}.json"))
                self.assertEqual(view["model"], {"type": "minecraft:model", "model": model})
                data = json.loads(pack.read(f"{base}/models/item/{item}.json"))
                self.assertEqual(data["parent"], "minecraft:item/generated")
                self.assertEqual(data["textures"], {"layer0": model})
                png = pack.read(f"{base}/textures/item/{item}.png")
                self.assertEqual(png[:8], b"\x89PNG\r\n\x1a\n")
                self.assertEqual(struct.unpack(">IIBBBBB", png[16:29]), (32, 32, 8, 6, 0, 0, 0))
                # The source sprites use plain scanlines and a single IDAT chunk.
                self.assertEqual(png[37:41], b"IDAT")
                pixels = zlib.decompress(png[41:41 + int.from_bytes(png[33:37], "big")])
                self.assertEqual(len(pixels), 129 * 32)
                self.assertFalse(any(pixels[::129]))
                alpha = [pixels[y * 129 + 4 * x + 4] for y in range(32) for x in range(32)]
                self.assertEqual(set(alpha), {0, 255})
                self.assertGreater(alpha.count(255), 200)
                images.add(pixels)
            self.assertEqual(len(images), len(ids))
