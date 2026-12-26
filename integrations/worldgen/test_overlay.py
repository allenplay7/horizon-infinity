"""Static checks for the optional worldgen overlay."""
import json
from io import BytesIO
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

API = runpy.run_path(str(Path(__file__).with_name("build-desert-overlay.py")))


class DesertOverlayTests(unittest.TestCase):
    def setUp(self):
        self.tag = API["DESERT_TAG"]
        self.prefix = API["BIOME_TAG"]
        self.structure = API["VANILLA_STRUCTURE"]
        self.regions = {self.tag: {"values": sorted(API["REGIONS_DESERTS"])}}
        self.yung = {self.tag: {"replace": True, "values": []}}

    def test_regions_routes_only_to_the_modded_temple_without_world_packs(self):
        plan = API["apply_choices"](self.regions, self.yung)
        self.assertEqual(plan[self.structure]["biomes"], [])
        self.assertEqual(plan[self.tag], {"replace": True, "values": []})
        tags = plan[API["YUNG_TAG"]]
        self.assertFalse(tags["replace"])
        self.assertEqual({v["id"] for v in tags["values"]}, API["REGIONS_DESERTS"])
        self.assertTrue(all(value["required"] is False for value in tags["values"]))

    def test_combined_tags_keep_consumers_and_disable_only_vanilla_pyramid(self):
        towns = {}
        for key in API["TOWNS_OVERLAPS"]:
            name = self.prefix + key + ".json"
            towns[name] = {"replace": True, "values": ["minecraft:desert",
                         {"id": "terralith:desert_oasis", "required": False}]}
            self.regions.setdefault(name, {"values": ["regions_unexplored:outback"]})
        plan = API["apply_choices"](self.regions, self.yung, towns)
        self.assertEqual(plan[self.structure]["biomes"], [])
        self.assertEqual(plan[self.tag]["values"][:2], towns[self.tag]["values"])
        self.assertEqual({v["id"] for v in plan[self.tag]["values"][2:]}, API["REGIONS_DESERTS"])
        self.assertEqual(len(plan), 10)
        self.assertNotIn(API["TOWNS_MIMIC"], plan)
        self.assertNotIn(API["EXPLORIFY_SHRINE"], plan)

    def test_changed_input_tag_policy_refuses_overlay(self):
        self.yung[self.tag]["values"].append("minecraft:desert")
        with self.assertRaisesRegex(ValueError, "no longer suppresses"):
            API["apply_choices"](self.regions, self.yung)

    def test_active_overlay_paths_replace_base_at_format_129(self):
        raw = BytesIO()
        with ZipFile(raw, "w") as archive:
            archive.writestr("pack.mcmeta", json.dumps({"overlays": {"entries": [
                {"min_format": 95, "max_format": [129, 0], "directory": "active"},
                {"min_format": 130, "max_format": 150, "directory": "future"},
            ]}}))
            archive.writestr(self.tag, "{}")
            archive.writestr(f"active/{self.tag}", "{}")
            archive.writestr(f"future/{self.tag}", "{}")
        with ZipFile(raw) as archive:
            self.assertEqual(API["effective_paths"](archive), {self.tag: f"active/{self.tag}"})

    def test_zip_reproducibility_and_no_overwrite(self):
        with TemporaryDirectory() as temp:
            one = Path(temp) / "one.zip"
            two = Path(temp) / "two.zip"
            entries = API["apply_choices"](self.regions, self.yung)
            API["write"](one, entries)
            API["write"](two, entries)
            self.assertEqual(one.read_bytes(), two.read_bytes())
            with self.assertRaises(FileExistsError):
                API["write"](one, entries)


if __name__ == "__main__":
    unittest.main()
