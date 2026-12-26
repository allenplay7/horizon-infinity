"""Offline tests for staging the two verified Harvest world fixes."""

import hashlib
import io
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
TOOL = runpy.run_path(str(ROOT / "tools/install-world-fixes.py"))
LOOT = TOOL["LOOT_NAME"]
FEATURE = TOOL["FEATURE_NAME"]


class WorldFixInstallTests(unittest.TestCase):
    def fixture(self, root):
        server = root / "server"
        datapacks = server / "FreshHarvest" / "datapacks"
        datapacks.mkdir(parents=True)
        cache = root / "cache"
        sample = datapacks / "nullscape.zip"
        sample.write_bytes(b"original user datapack")
        payloads = {LOOT: b"loot", FEATURE: b"features"}
        expected = {name: hashlib.sha256(payload).hexdigest() for name, payload in payloads.items()}
        replacements = {
            "verified_world_hashes": lambda: expected,
            "local_world_packs": lambda *_: {"nullscape": sample},
            "loot_bytes": lambda *_: payloads[LOOT],
            "installed_content": lambda *_: ({}, {}),
            "feature_entries": lambda *_: {},
            "feature_bytes": lambda *_: payloads[FEATURE],
        }
        return server, datapacks, cache, sample, replacements

    def test_preflight_then_apply_reuses_staged_files_and_hardlinks(self):
        with tempfile.TemporaryDirectory() as temporary:
            server, packs, cache, sample, replacements = self.fixture(Path(temporary))
            install = TOOL["install"]
            with patch.dict(TOOL["stage"].__globals__, replacements):
                dry = install(server, None, packs, cache=cache)
                self.assertEqual(dry["mode"], "preflight")
                self.assertFalse(cache.exists())
                self.assertEqual(set(p.name for p in packs.iterdir()), {sample.name})
                applied = install(server, None, packs, cache=cache, apply=True)
                again = install(server, None, packs, cache=cache, apply=True)
            for name, row in applied["artifacts"].items():
                self.assertEqual(row["action"], "hardlink")
                self.assertTrue((packs / name).samefile(cache / f"{row['sha256']}-{name}"))
                self.assertEqual(again["artifacts"][name]["action"], "already staged")
            self.assertEqual(sample.read_bytes(), b"original user datapack")

    def test_refuses_conflicting_existing_bytes_and_existing_terrain(self):
        with tempfile.TemporaryDirectory() as temporary:
            server, packs, cache, _, replacements = self.fixture(Path(temporary))
            (packs / FEATURE).write_bytes(b"player customization")
            install = TOOL["install"]
            with patch.dict(TOOL["stage"].__globals__, replacements):
                with self.assertRaisesRegex(ValueError, "differs from the validated"):
                    install(server, None, packs, cache=cache, apply=True)
                self.assertEqual((packs / FEATURE).read_bytes(), b"player customization")
                (packs / FEATURE).unlink()
                (packs.parent / "level.dat").write_bytes(b"existing terrain")
                with self.assertRaisesRegex(ValueError, "before first start"):
                    install(server, None, packs, cache=cache, apply=True)
            self.assertFalse((packs / LOOT).exists())
            self.assertFalse(cache.exists())

    def test_unverified_result_cannot_be_staged(self):
        with tempfile.TemporaryDirectory() as temporary:
            server, packs, cache, _, replacements = self.fixture(Path(temporary))
            replacements["feature_bytes"] = lambda *_: b"changed"
            with (
                patch.dict(TOOL["stage"].__globals__, replacements),
                self.assertRaisesRegex(ValueError, "differs from the verified Harvest"),
            ):
                TOOL["install"](server, None, packs, cache=cache, apply=True)
            self.assertFalse((packs / LOOT).exists())
            self.assertFalse(cache.exists())

    def test_second_link_failure_rolls_back_first(self):
        with tempfile.TemporaryDirectory() as temporary:
            server, packs, cache, sample, replacements = self.fixture(Path(temporary))
            original = TOOL["publish_link"]

            def failure(source, target):
                if target.name == FEATURE:
                    raise OSError("simulated publication failure")
                return original(source, target)

            with (
                patch.dict(TOOL["stage"].__globals__, replacements | {"publish_link": failure}),
                self.assertRaisesRegex(OSError, "simulated"),
            ):
                TOOL["install"](server, None, packs, cache=cache, apply=True)
            self.assertEqual(set(p.name for p in packs.iterdir()), {sample.name})

    def test_feature_serialization_is_deterministic_and_zip_readable(self):
        entries = {"pack.mcmeta": {"pack": {"min_format": 129}},
                   "data/test/worldgen/template_pool/test.json": {"elements": [{"weight": 150}]}}
        payload = TOOL["feature_bytes"](entries)
        self.assertEqual(payload, TOOL["feature_bytes"](dict(reversed(list(entries.items())))))
        with ZipFile(io.BytesIO(payload)) as archive:
            self.assertEqual(set(archive.namelist()), entries.keys())
            self.assertIn(b'"weight": 150', archive.read("data/test/worldgen/template_pool/test.json"))

    def test_callable_rejects_datapacks_outside_the_server(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "server").mkdir()
            with self.assertRaisesRegex(ValueError, "SERVER/WORLD/datapacks"):
                TOOL["install"](root / "server", None, root / "other/world/datapacks")


if __name__ == "__main__":
    unittest.main()
