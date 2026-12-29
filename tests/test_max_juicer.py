"""Juicer menu delivery and existing-instance behavior on Launcher 0.2.151."""
from hashlib import sha256
import json
from pathlib import Path
import runpy
import struct
import unittest
import zlib

ROOT = Path(__file__).resolve().parents[1]
TAB = runpy.run_path(str(ROOT / "tools/max_tab.py"))
UPGRADE = runpy.run_path(str(ROOT / "tools/max_upgrade.py"))
RESULT = json.loads(Path(__file__).with_name("max-juicer.json").read_bytes())
LOCK = TAB["metadata"]("juicer")


class Juicer(unittest.TestCase):
    def test_only_the_resource_overlay_changed(self):
        self.assertEqual(TAB["pins"]("juicer"), TAB["pins"]("kitchen"))
        self.assertEqual(TAB["native_sources"]("juicer"), TAB["native_sources"]("kitchen"))
        old = TAB["metadata"]("kitchen")
        self.assertNotEqual(LOCK["overlay_sha256"], old["overlay_sha256"])
        self.assertEqual(LOCK["base"], old["base"])
        self.assertEqual(RESULT["exact_mod_files_unchanged_from_kitchen"], 119)
        with self.assertRaises(ValueError):
            TAB["juicer_overlay"](b"unreviewed base pack")

    def test_original_panel_and_progress_crop(self):
        folder = ROOT / "integrations/textures"
        raw = (folder / "juicer_gui.png").read_bytes()
        self.assertEqual(sha256(raw).hexdigest(), LOCK["sprite_sha256"])
        self.assertEqual(struct.unpack_from(">IIBB", raw, 16), (256, 256, 8, 6))
        # The generator writes a single IDAT with filter byte zero per row.
        self.assertEqual(raw[37:41], b"IDAT")
        end = 41 + struct.unpack_from(">I", raw, 33)[0]
        content = zlib.decompress(raw[41:end])
        drawing = runpy.run_path(str(folder / "generate_juicer.py"))
        self.assertEqual(content, drawing["lines"])
        self.assertEqual(len(content), 256 * 1025)

        def pixel(x, y):
            offset = 1025 * y + 1 + 4 * x
            return content[offset:offset + 4]

        for x, y in [(48, 25), (48, 43), (80, 60), (116, 60), (8, 84), (152, 142)]:
            self.assertEqual(pixel(x + 5, y + 5)[3], 255)
            self.assertNotEqual(pixel(x + 5, y + 5), pixel(x - 1, y))
        self.assertEqual(pixel(200, 40)[3], 0)
        self.assertNotEqual(pixel(79 + 8, 35 + 8), pixel(177 + 8, 8))
        self.assertEqual(pixel(177 + 8, 8)[3], 255)

    def test_fresh_install_and_native_engine(self):
        fresh, build = RESULT["install"], RESULT["build"]
        self.assertEqual((fresh["sha256"], fresh["version"]), (LOCK["sha256"], LOCK["version"]))
        self.assertEqual(fresh["verified"], 119)
        self.assertEqual((fresh["enabled"], len(fresh["held_native"])), (86, 33))
        self.assertEqual((fresh["public_downloads"], fresh["public_signatures_verified"]), (91, 11))
        self.assertEqual((build["enabled"], build["compiled"], build["excluded"]), (119, 33, []))
        self.assertEqual(build["asset_sha256"], LOCK["sprite_sha256"])
        self.assertEqual(build["native_binaries_verified"], 35)
        self.assertTrue(build["reused"])
        self.assertTrue(build["defaults"]["resource_packs_match"])
        self.assertTrue(build["defaults"]["resource_selection"]["matches"])
        self.assertFalse(RESULT["public"]["listed"])

    def test_launcher_upgrade_kept_the_previous_zip(self):
        report = RESULT["upgrade"]
        after = report["after"]
        self.assertTrue(after["record_matches"])
        self.assertEqual(after["version"], LOCK["version"])
        self.assertEqual(after["verified"], 119)
        self.assertTrue(after["defaults"]["resource_selection"]["matches"])
        self.assertFalse(UPGRADE["ready"](after))
        self.assertIn("resourcepacks/infinity-layers.zip", after["defaults"]["changed"])
        self.assertEqual(report["expected_override"]["sha256"], LOCK["overlay_sha256"])
        self.assertEqual(report["observed_override"]["sha256"], TAB["metadata"]("kitchen")["overlay_sha256"])
        self.assertIsNone(report["observed_override"]["asset_sha256"])
        self.assertTrue(all(report["preserved"].values()))
        self.assertFalse(report["native_consent"])
        self.assertEqual(after["activation"]["content_disabled"], ["jade_horizon"])

    def test_reversible_resource_only_repair(self):
        fix = RESULT["upgrade_resource"]
        self.assertEqual(fix["asset_sha256"], LOCK["sprite_sha256"])
        self.assertEqual(fix["members"], ["pack.mcmeta", RESULT["build"]["asset"]])
        self.assertTrue(fix["unrelated_options_preserved"])
        self.assertEqual(fix["options_before"], fix["options_after_add"])
        self.assertEqual(fix["options_before"], fix["options_final"])
        self.assertEqual(fix["options_enabled"]["selected"],
                         [*fix["options_before"]["selected"], "file/" + fix["artifact"]])

    def test_actual_modpacks_install_handlers(self):
        ui = RESULT["ui"]
        self.assertEqual(ui["sha256"], LOCK["sha256"])
        self.assertEqual(ui["target"], LOCK["version"])
        self.assertEqual(set(ui["theme_flags"]), {"glass", "blocky"})
        for mode, run in ui["theme_flags"].items():
            with self.subTest(mode=mode):
                self.assertEqual((run["verified"], run["enabled"], run["held_native"]), (119, 86, 33))
                for flag in ("single_installable_result", "record_at_100", "home_selected",
                             "sidebar_handler", "selected_in_stock_cli"):
                    self.assertTrue(run[flag], flag)

    def test_saved_station_and_crafting_results(self):
        game = RESULT["solo"]
        runtime = RESULT["build"]["runtime"]
        self.assertEqual(game["exact_saved_versions"], 119)
        self.assertEqual(runtime["enabled_mods"], game["exact_saved_versions"])
        self.assertEqual(runtime["recipe_viewer"], "jei_hzn")
        self.assertEqual(runtime["tooltip"], "jade_horizon")
        self.assertEqual(game["jade"]["block"], "expandeddelight:juicer")
        self.assertEqual(game["jade"]["pos"], [160, 110, 158])
        for block, output, slot in (("expandeddelight:juicer", "apple_juice", 304),
                                    ("farmersdelight:cooking_pot", "cinnamon_apples", 308)):
            row = game["stations"][block]
            self.assertEqual((row["output"], row["result_slot"]), ("expandeddelight:" + output, slot))
            self.assertEqual(row["saved"], row["initial"] + 1)
        for name, grid in (("minecraft:crafting_table", 2), ("minecraft:iron_block", 3)):
            row = game["crafts"][name]
            self.assertEqual(row["grid"], grid)
            self.assertEqual(row["saved"], row["initial"] + 1)


if __name__ == "__main__":
    unittest.main()
