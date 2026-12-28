"""Exercise the exclusion audit offline, including publisher archives when cached."""
import hashlib
import json
from pathlib import Path
import runpy
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
AUDIT = runpy.run_path(str(ROOT / "tools/audit-exclusions.py"))


class ExclusionAuditTests(unittest.TestCase):
    def test_checks_both_published_digests(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "fixture.zip"
            payload = b"pinned source"
            path.write_bytes(payload)
            sha256 = hashlib.sha256(payload).hexdigest()
            sha512 = hashlib.sha512(payload).hexdigest()
            AUDIT["verify"](path, sha256, sha512)
            for first, second, expected in (("0" * 64, sha512, "SHA-256"), (sha256, "0" * 128, "SHA-512")):
                with self.subTest(expected=expected), self.assertRaisesRegex(ValueError, expected):
                    AUDIT["verify"](path, first, second)

    def test_distinguishes_paths_from_recipe_input_collisions(self):
        def recipe(result):
            return json.dumps({"type": "minecraft:crafting_shapeless",
                               "ingredients": ["minecraft:stick"], "result": {"id": result}}).encode()

        vanilla_recipe = "data/minecraft/recipe/old.json"
        different_recipe = "data/example/recipe/new.json"
        loot = "data/minecraft/loot_table/blocks/cake.json"
        baseline = {vanilla_recipe: recipe("minecraft:torch"), loot: b'{"type":"minecraft:block"}'}
        supplement = {different_recipe: recipe("minecraft:ladder"), loot: b'{"type": "minecraft:block"}'}
        assets = {"assets/example/items/ladder.json"}
        report = AUDIT["overlaps"](supplement, assets, baseline, assets, AUDIT["recipe_index"](baseline))
        self.assertEqual(report["shared_data_paths"], 1)
        self.assertEqual(report["changed_data_by_registry"], {})
        self.assertEqual(report["same_input_different_output"], [(different_recipe, vanilla_recipe)])
        self.assertEqual(report["shared_asset_paths"], sorted(assets))

    def test_excluded_archives_have_explicit_reasons(self):
        pins = AUDIT["STAGE"]["read_lock"]()
        self.assertEqual({name for name, pin in pins.items() if pin["status"] == "excluded"},
                         set(AUDIT["EXCLUDED"]))
        for name in AUDIT["EXCLUDED"]:
            self.assertTrue(pins[name]["reason"])

    def test_checked_report_tracks_recorded_pins(self):
        report = json.loads((ROOT / "tests/supplement-exclusions.json").read_bytes())
        world = json.loads((ROOT / "pack/workshop-outlands.json").read_bytes())["world"]
        self.assertEqual(report["baseline"]["workshop_world_zips"], sorted(world))
        silver = json.loads((ROOT / "pack/workshop-silver.json").read_bytes())
        self.assertEqual(report["baseline"]["recipes_sha256"], silver["silver_anchors"])
        self.assertEqual(report["baseline"]["client"], {"native": 33, "resources": 3, "wasm": 86})
        pins = AUDIT["STAGE"]["read_lock"]()
        for name in AUDIT["EXCLUDED"]:
            row = report["supplements"][name]
            self.assertEqual(row["sha256"], pins[name]["sha256"])
            for key in ("client", "workshop_world_zips"):
                self.assertEqual(row[key]["shared_data_paths"], 0)
                self.assertFalse(row[key]["shared_asset_paths"])
                self.assertFalse(row[key]["same_input_different_output"])

    def test_cached_archives_expose_the_progression_changes(self):
        pins = AUDIT["STAGE"]["read_lock"]()
        cache = ROOT / ".cache"
        if not all((cache / f"world-{pins[name]['version_id']}.zip").is_file() for name in AUDIT["EXCLUDED"]):
            self.skipTest("Excluded publisher archives are not cached")
        amplified, better_bites, silly = (
            AUDIT["read_supplement"](cache, pins[name]) for name in AUDIT["EXCLUDED"]
        )
        self.assertEqual(AUDIT["nether_values"](amplified[0]), {
            "noise_height": 256,
            "placement_attempts": {"ore_gold_nether": 20, "ore_quartz_nether": 32, "ore_debris_small": 2},
        })
        bites, assets = better_bites
        self.assertEqual(len(assets), 17)
        self.assertIn("assets/better_bites/items/golden_beetroot.json", assets)
        self.assertIn("data/minecraft/loot_table/blocks/cake.json", bites)
        beetroot = AUDIT["recipe"](bites, "better_bites", "golden_beetroot")
        self.assertEqual(AUDIT["effects"](beetroot["result"]), {
            "minecraft:strength": {"level": 1, "ticks": 1800},
            "minecraft:resistance": {"level": 1, "ticks": 1800},
        })
        recipes, assets = silly
        self.assertFalse(assets)
        self.assertFalse(any(path.startswith("data/minecraft/") for path in recipes))
        cotton = AUDIT["recipe"](recipes, "silly_eatables", "cotton_candy")
        self.assertEqual(AUDIT["shaped_ingredients"](cotton), {"minecraft:sugar": 4, "minecraft:string": 1})
        self.assertEqual(cotton["result"]["id"], "minecraft:cobweb")
        sugar = AUDIT["recipe"](recipes, "silly_eatables", "super_sugar")
        self.assertEqual(AUDIT["effects"](sugar["result"]), {"minecraft:speed": {"level": 5, "ticks": 300}})


if __name__ == "__main__":
    unittest.main()
