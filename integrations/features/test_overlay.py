import io
import json
from pathlib import Path
import runpy
import unittest
from zipfile import ZipFile

TOOL = runpy.run_path(str(Path(__file__).with_name("build-feature-overlay.py")))


class FeatureOverlayTests(unittest.TestCase):
    def test_silent_gems_keeps_feature_ids_and_payload(self):
        with ZipFile(io.BytesIO(), "w") as archive:
            for index in range(28):
                archive.writestr(f"configured/{index}", '{"type": "minecraft:ore", "size": 4}')
                archive.writestr(f"placed/{index}", json.dumps({"feature": f"silentgems:ore_{index}"}))
            paths = {
                f"data/silentgems/worldgen/{kind}_feature/ore_{index}.json": f"{kind}/{index}"
                for index in range(28) for kind in ("configured", "placed")
            }
            revised = TOOL["fix_gems"](archive, paths)
        self.assertEqual(len(revised), 28)
        self.assertEqual(revised["data/silentgems/worldgen/feature/ore_0.json"],
                         {"type": "minecraft:ore", "size": 4})

    def test_pool_preserves_each_elements_total_weight_and_order(self):
        heavy = {"element": {"element_type": "minecraft:empty_pool_element"}, "weight": 1000}
        other = {"element": {"element_type": "minecraft:single_pool_element"}, "weight": 7}
        with ZipFile(io.BytesIO(), "w") as archive:
            archive.writestr("pool", json.dumps({"elements": [heavy, other], "fallback": "minecraft:empty"}))
            paths = {f"data/repurposed_structures/worldgen/template_pool/mineshafts/{index}.json": "pool"
                     for index in range(60)}
            revised = TOOL["fix_pools"](archive, paths)
        for pool in revised.values():
            self.assertEqual(pool["fallback"], "minecraft:empty")
            self.assertEqual(pool["elements"][-1], other)
            self.assertEqual([entry["weight"] for entry in pool["elements"][:-1]], [150] * 6 + [100])
            self.assertTrue(all(entry["element"] == heavy["element"] for entry in pool["elements"][:-1]))

    def test_regions_noise_parameters(self):
        pre = "data/regions_unexplored/worldgen/noise/"
        with ZipFile(io.BytesIO(), "w") as archive:
            archive.writestr("shield", '{"firstOctave": -5, "amplitudes": [1, 1, 1]}')
            archive.writestr("weighted", '{"firstOctave": 0, "amplitudes": [1]}')
            revised = TOOL["fix_noises"](archive, {pre + key + ".json": key for key in ("shield", "weighted")})
        self.assertEqual(revised[pre + "shield.json"]["base_octave"], -5)
        self.assertEqual(revised[pre + "shield.json"]["octave_count"], 3)
        self.assertEqual(revised[pre + "weighted.json"]["base_octave"], 0)
        self.assertNotIn("octave_count", revised[pre + "weighted.json"])
        self.assertAlmostEqual(revised[pre + "weighted.json"]["base_amplitude"], 0.955388882960065)

    def test_generic_pool_scan_only_changes_overweight_worldgen_pools(self):
        large = "data/example/worldgen/template_pool/large.json"
        legal = "data/example/worldgen/template_pool/legal.json"
        unrelated = "data/example/loot_table/template_pool/unrelated.json"
        with ZipFile(io.BytesIO(), "w") as archive:
            archive.writestr(large, '{"elements": [{"weight": 300}]}')
            archive.writestr(legal, '{"elements": [{"weight": 150}]}')
            archive.writestr(unrelated, '{"elements": [{"weight": 5000}]}')
            revised = TOOL["repair_pools"](archive, {name: name for name in archive.namelist()})
        self.assertEqual(revised, {large: {"elements": [{"weight": 150}, {"weight": 150}]}})


if __name__ == "__main__":
    unittest.main()
