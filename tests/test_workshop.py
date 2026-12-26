"""Prevent changes to the tested Workshop tags, recipes and single viewer selection."""
import json
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
STAGE = runpy.run_path(str(ROOT / "tools/stage-combined.py"))
ADDON = runpy.run_path(str(ROOT / "integrations/materials/build-workshop.py"))
REPORT = STAGE["read"]("tests/workshop-results.json")


class WorkshopTests(unittest.TestCase):
    def test_ingot_has_one_recipe_and_an_additive_tag(self):
        with ZipFile(ADDON["OUTPUT"]) as archive:
            self.assertEqual({key: archive.read(key) for key in archive.namelist()}, ADDON["entries"]())
            tag = json.loads(archive.read("data/c/tags/item/ingots/refined_glowstone.json"))
            self.assertEqual(tag, {"replace": False, "values": [ADDON["INGOT"]]})
            recipe = json.loads(archive.read("data/infinity_workshop/recipe/refined_glowstone_ingot.json"))
            self.assertEqual(recipe["result"], {"id": ADDON["INGOT"], "count": 1})
            self.assertCountEqual(recipe["ingredients"], ["minecraft:glowstone", "mekanism:ingot_osmium"])
        self.assertEqual(STAGE["digest"](ADDON["OUTPUT"]), STAGE["MATERIAL_HASH"])
        alias = json.loads(ADDON["entries"]()["data/minecraft/tags/item/golden_tool_materials.json"])
        self.assertEqual(alias, {"replace": False, "values": ["#minecraft:gold_tool_materials"]})

    def test_viewer_switch_removes_only_the_verified_link(self):
        remove = STAGE["remove_trial_viewer"]
        with TemporaryDirectory() as tmp:
            home = Path(tmp)
            (home / "horizon-mods").mkdir()
            cache = home / "cache.hmod"
            cache.write_bytes(b"wasm")
            archive = home / "horizon-mods/viewer.hmod"
            archive.hardlink_to(cache)
            flags = home / "horizon-mods.txt"
            flags.write_bytes(b"mod.jei_horizon:true\r\nmod.another:true\r\n")
            pin = {"url": "https://example.org/viewer.hmod", "sha256": "wrong"}
            with patch.dict(remove.__globals__, {"read": lambda _: {"jei_horizon": pin}}):
                with self.assertRaisesRegex(ValueError, "locked WASM"):
                    remove(home)
                self.assertTrue(archive.exists())
                pin["sha256"] = STAGE["digest"](cache)
                remove(home)
            self.assertEqual(flags.read_bytes(), b"mod.another:true\r\n")
            self.assertFalse(archive.exists())
            self.assertEqual(cache.read_bytes(), b"wasm")

    def test_native_viewer_is_an_exact_off_registry_exception(self):
        check = STAGE["tool"]("check-trial")
        _, base = check["native_pins"](workshop=True)
        _, pins = check["native_pins"](foundry_jei=True)
        self.assertEqual(set(pins) - set(base), {"jei_hzn"})
        review = STAGE["tool"]("stage-harvest")["reviewed_archive"]
        pin = pins["jei_hzn"]
        self.assertTrue(review("jei_hzn", pin))
        self.assertFalse(review("jei_hzn", pin | {"url": pin["url"] + ".other"}))
        self.assertFalse(review("jei_hzn", pin | {"sha256": "0" * 64}))

    def test_local_guard_is_pinned_to_native_viewer(self):
        check = STAGE["tool"]("check-trial")
        _, original = check["native_pins"](workshop=True)
        _, integrated = check["native_pins"](foundry_jei=True)
        changed = {key for key in original if integrated[key] != original[key]}
        self.assertEqual(changed, {"dimstorage"})
        route = STAGE["read"]("pack/foundry-jei.json")["local_integrations"]["dimstorage"]
        self.assertEqual(route["original_source_sha256"], original["dimstorage"]["source_sha256"])
        self.assertEqual(route["source_sha256"], integrated["dimstorage"]["source_sha256"])
        router = runpy.run_path(str(ROOT / route["script"]))
        with self.assertRaises(ValueError):
            router["transform"](router["ANCHOR"])
        self.assertIn(b'Some("dimstorage" | "dimtablet")', router["GUARD"])
        self.assertIn(b"return Flow::Continue;", router["GUARD"])

    def test_native_viewer_receipt(self):
        viewer = STAGE["read"]("tests/native-viewer.json")
        self.assertEqual(viewer["workshop_addon"]["sha256"], STAGE["MATERIAL_HASH"])
        self.assertEqual(viewer["native_projects"], 33)
        self.assertFalse(viewer["viewer"]["wasm_jei"])
        self.assertEqual(viewer["viewer"]["transfer"]["200"], ADDON["INGOT"])
        self.assertEqual(viewer["after_restart"]["lost"], [])
        self.assertEqual(viewer["gameplay"]["toms_storage"]["left_in_barrel"], 0)

    def test_final_receipt_matches_current_locks(self):
        report = STAGE["read"]("tests/workshop-routing.json")
        _, pins = STAGE["tool"]("check-trial")["native_pins"](foundry_jei=True)
        self.assertEqual(set(report["source_hashes"]), set(pins))
        for key, pin in pins.items():
            if "source_sha256" in pin:
                self.assertEqual(report["source_hashes"][key], pin["source_sha256"])
        self.assertEqual(len(report["profiles"]["client"]) + len(pins), 104)
        self.assertEqual(len(report["profiles"]["server"]) + len(pins), 97)
        for rows in report["profiles"].values():
            self.assertNotIn("jei_horizon", rows)
            self.assertNotIn("vaststar", rows)
            self.assertEqual(rows[STAGE["MATERIAL"]]["sha256"], STAGE["MATERIAL_HASH"])
            self.assertEqual(rows[STAGE["QUEST"]]["sha256"], STAGE["QUEST_HASH"])
        self.assertEqual(report["world"], STAGE["read"]("tests/combined-trial.json")["world"])
        self.assertEqual(report["after_restart"]["lost"], [])
        checks = report["command_checks"]
        self.assertEqual(len(checks["gateways_list"]), 6)
        self.assertEqual(checks["dimstorage_list"], checks["dimtablet_list"])
        energy = checks["mininggadgets_energy"]
        self.assertEqual(energy["before_isolated_stone_fe"] - energy["after_isolated_stone_fe"], 200)

    def test_report_tracks_the_seven_port_versions(self):
        pins = STAGE["read"]("pack/workshop.json")["packages"]
        self.assertEqual({key: pin["version"] for key, pin in pins.items()},
                         {key: row["version"] for key, row in REPORT["workshop_probes"].items()})
        self.assertGreater(REPORT["initial"]["startup"]["ingredient_errors"], 0)
        self.assertEqual(REPORT["reopened"]["startup"]["ingredient_errors"], 0)
        self.assertEqual(REPORT["reopened"]["lost_on_restart"], [])
        self.assertEqual(REPORT["quests"]["after_rejoin"], 6)
