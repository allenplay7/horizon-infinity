import hashlib
import io
import json
from pathlib import Path
import runpy
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[2]
TOOL = runpy.run_path(str(ROOT / "integrations/features/patch-certus-overlay.py"))
COMBINED = runpy.run_path(str(ROOT / "tools/stage-combined.py"))


class CertusOverlayTests(unittest.TestCase):
    def test_source_recipe_requires_both_pins_and_changes_only_mod_id(self):
        with tempfile.TemporaryDirectory() as temporary:
            mods = Path(temporary)
            miner = mods / "miner.hmod"
            original = {
                "type": "infinity_nexus_miner:mining", "ingredient": "ae2:quartz_cluster",
                "output": {"id": "ae2:certus_quartz_crystal"}, "energy": 100, "fortune": True,
                "neoforge:conditions": [{"type": "neoforge:mod_loaded", "modid": "ae2"}],
            }
            with ZipFile(miner, "w") as archive:
                archive.writestr(TOOL["CERTUS"], json.dumps(original))
            seen = []
            refs = {key: {"url": f"https://example.com/{archive}"}
                    for key, archive in (("ae2_horizon", "ae2.hmod"), ("infinity_nexus_miner", "miner.hmod"))}
            with patch.dict(TOOL["FEATURES"], {"HELPER_READ": lambda _: refs,
                            "HELPER_CHECK": lambda path, key, pin: seen.append((path.name, key))}):
                recipe = TOOL["certus_recipe"](mods)
            self.assertEqual(seen, [("ae2.hmod", "ae2_horizon"), ("miner.hmod", "infinity_nexus_miner")])
            original["neoforge:conditions"][0]["modid"] = "ae2_horizon"
            self.assertEqual(recipe, original)

    def test_archive_preserves_members_and_rejects_an_unreviewed_override(self):
        with tempfile.TemporaryDirectory() as temporary:
            source = Path(temporary) / "feature.zip"
            recipe = {"ingredient": "ae2:quartz_cluster"}
            base = {"pack.mcmeta": b"{ }\n", "data/example/test.json": b'{"test":1}\n'}
            with ZipFile(source, "w") as archive:
                for name, data in base.items():
                    archive.writestr(name, data)
            prior = source.read_bytes()
            payload = TOOL["build"](source, recipe)
            self.assertEqual(payload, TOOL["build"](source, recipe))
            self.assertEqual(source.read_bytes(), prior)
            with ZipFile(io.BytesIO(payload)) as archive:
                self.assertEqual(set(archive.namelist()), {*base, TOOL["CERTUS"]})
                for name, data in base.items():
                    self.assertEqual(archive.read(name), data)
            source.write_bytes(payload)
            self.assertEqual(TOOL["build"](source, recipe), payload)
            with self.assertRaisesRegex(ValueError, "unreviewed Certus"):
                TOOL["build"](source, {})

    def test_combined_setup_uses_both_sides_keeps_cache_and_refuses_saves(self):
        stage = COMBINED["stage_workshop_certus"]
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            packs = root / "server" / "InfinityHarvest" / "datapacks"
            packs.mkdir(parents=True)
            cached = root / "cached.zip"
            with ZipFile(cached, "w") as original:
                original.writestr("pack.mcmeta", "{}")
            cache_before = cached.read_bytes()
            feature = packs / "zzz_infinity_features.zip"
            feature.hardlink_to(cached)
            other = packs / "existing.zip"
            other.write_bytes(b"other pack")
            client_world = root / "client/saves/InfinityHarvest"
            recipe = {"ingredient": "ae2:quartz_cluster"}
            checked = []

            def checked_recipe(side):
                checked.append(side)
                return recipe

            helper = TOOL | {"certus_recipe": checked_recipe}
            with patch.dict(stage.__globals__, {"runpy": SimpleNamespace(run_path=lambda _: helper),
                                                "WORKSHOP_FEATURE_SHA256": "invalid-test-pin"}):
                with self.assertRaisesRegex(ValueError, "reviewed Certus pin"):
                    stage(packs, client_world, "server mods", "client mods")
            self.assertFalse(client_world.exists())
            self.assertTrue(feature.samefile(cached))
            checked.clear()
            pin = hashlib.sha256(TOOL["build"](feature, recipe)).hexdigest()
            with patch.dict(stage.__globals__, {"runpy": SimpleNamespace(run_path=lambda _: helper),
                                                "WORKSHOP_FEATURE_SHA256": pin}):
                stage(packs, client_world, "server mods", "client mods")
                with self.assertRaisesRegex(ValueError, "unused Workshop client world"):
                    stage(packs, client_world, "server mods", "client mods")
            self.assertEqual(checked, ["server mods", "client mods"])
            self.assertEqual(cached.read_bytes(), cache_before)
            self.assertTrue((client_world / "datapacks" / feature.name).samefile(feature))
            self.assertTrue((client_world / "datapacks" / other.name).samefile(other))
            with ZipFile(feature) as patched:
                self.assertEqual(json.loads(patched.read(TOOL["CERTUS"])), recipe)


if __name__ == "__main__":
    unittest.main()
