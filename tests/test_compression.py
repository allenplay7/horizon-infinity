"""Local compatibility checks for the two optional late-game archives."""
from io import BytesIO
import json
import hashlib
from pathlib import Path
import runpy
import unittest
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
C = runpy.run_path(str(ROOT / "integrations/recipes/compact.py"))


class Conversions(unittest.TestCase):
    def test_account_for_all_data_projects(self):
        evidence = C["READ"]("tests/late-crafts.json")
        included, excluded = set(evidence["catalog_matches"]), set(evidence["excluded"])
        self.assertEqual((len(included), len(excluded)), (44, 7))
        self.assertFalse(included & excluded)
        self.assertEqual(included | excluded, {k for k,v in C["CATALOG"].items() if v["kind"] == "content"})
        for key in ("compact_blocks", "vaststar", "vastcompressed"):
            self.assertEqual(C["CATALOG"][key]["sha256"], evidence["pins"][key])

    def test_one_for_one(self):
        items = set()
        for material in C["MATERIALS"]:
            for tier, prefix in enumerate(("", "double_", "triple_"), 1):
                left = f"compact_blocks:{prefix}compact_{material}"
                right = f"vastcompressed:{material}_{tier}"
                for source, target in [(left,right), (right,left)]:
                    recipe = C["conversion"](source, target)
                    self.assertEqual(recipe["ingredient"], source)
                    self.assertEqual(recipe["type"], "minecraft:stonecutting")
                    self.assertEqual(recipe["result"], {"id":target, "count":1})
                    items.add(source)
        self.assertEqual(len(items),102)

    def test_workshop_ingredient(self):
        recipe = C["VALOR"]
        self.assertEqual(recipe["key"]["C"], "infinity_workshop_capstone:frontier_beacon_core")
        self.assertEqual(recipe["pattern"][1][1], "C")
        self.assertEqual(recipe["result"], {"id":"vaststar:valor_core", "count":1})
        self.assertTrue(all(x.startswith("minecraft:") for k,x in recipe["key"].items() if k != "C"))

    def test_locked_inputs_if_available(self):
        files = [ROOT / ".cache" / C["CATALOG"][key]["file"]
                 for key in ("compact_blocks","vastcompressed","vaststar")]
        if not all(f.is_file() for f in files):
            self.skipTest("Optional data archives absent")
        data, compact = C["prepare"](*files[:2])
        tested = C["READ"]("tests/late-crafts.json")
        self.assertEqual(hashlib.sha256(data).hexdigest(), tested["world_overlay_sha256"])
        self.assertEqual(len(compact.recipes),85)
        star = C["star_package"](files[2])
        self.assertEqual(len(star.recipes),9)
        self.assertNotIn("vastadventures:", str(star.recipes))
        with ZipFile(BytesIO(data)) as z:
            self.assertEqual(len(z.namelist()),104)
            self.assertEqual(json.loads(z.read(C["VALOR_PATH"])), C["VALOR"])
            for material in C["MATERIALS"]:
                name = f"data/compact_blocks/recipe/compact_{material}.json"
                self.assertEqual(json.loads(z.read(name))["ingredient"], f"vastcompressed:{material}_1")
