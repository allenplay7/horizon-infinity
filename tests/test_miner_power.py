"""Guard the two endpoint pins and the decoded Refined Storage build."""
from hashlib import sha256
import json
import os
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
TOOL = runpy.run_path(str(ROOT / "tools/miner-power.py"))
PIN = TOOL["PIN"]
PREP = runpy.run_path(str(TOOL["PATCH"] / "prepare.py"))
DELTA = runpy.run_path(str(TOOL["WASM"] / "delta.py"))
STOCK = json.loads((ROOT / "pack/expansion.lock.json").read_bytes())["mods"][TOOL["KEY"]]
CACHE = Path(os.getenv("INFINITY_CACHE", ROOT / ".cache"))


class StorageTests(unittest.TestCase):
    def test_recipe_patch_pins(self):
        self.assertEqual(PIN["source"], {k: STOCK[k] for k in ("version", "file", "sha256")})
        self.assertEqual(PREP["VERSION"], PIN["version"])
        self.assertEqual(PREP["SDK"], PIN["horizon"])
        self.assertEqual(PREP["SHA256"], STOCK["sha256"])
        binary = (TOOL["PATCH"] / "controller.delta").read_bytes()
        magic, before, after, length = DELTA["HEADER"].unpack_from(binary)
        self.assertEqual(magic, DELTA["MAGIC"])
        self.assertEqual((before.hex(), after.hex(), length), (STOCK["sha256"], PIN["sha256"], PIN["size"]))
        self.assertEqual(sha256(binary).hexdigest(), PIN["delta_sha256"])

    def test_live_importer_evidence_matches_installer(self):
        evidence = json.loads((ROOT / "tests/miner-automation.json").read_bytes())
        self.assertEqual((evidence["archive"], evidence["sha256"], evidence["build"]),
                         (PIN["file"], PIN["sha256"], PIN["sdk"]))
        checks = evidence["capacity"]["checks"]
        self.assertTrue({"missing", "extract_only", "one_space", "full", "restart",
                         "guest_withdraws_stack", "both_disks_partial"} <= {row[0] for row in checks})
        for label, before, after in checks:
            with self.subTest(label=label):
                self.assertEqual(sum(x or 0 for x in before), sum(x or 0 for x in after))
                for state in (before, after):
                    self.assertLessEqual(state[1] or 0, 1024)
                    self.assertLessEqual(state[2] or 0, 65536)
        sample = evidence["mining"]["samples"][-1]
        seconds = (sample["ticks"][1] - sample["ticks"][0]) / 20
        cycles = sample["damage"][1] - sample["damage"][0]
        self.assertEqual(sample["miner_fe"][0] - sample["miner_fe"][1], seconds * 15 + cycles * 600)
        self.assertEqual(sample["crystals"][1], sample["withdrawn_after_restart"])

    def test_changed_endpoints_refused_before_install(self):
        for name, expected in (("miner_sha256", "Miner changed"), ("sdk", "pinned Outlands SDK"),
                               ("id", "pinned Outlands SDK"), ("horizon", "pinned Outlands SDK")):
            with self.subTest(name=name), patch.dict(PIN, {name: "changed"}):
                with self.assertRaisesRegex(ValueError, expected):
                    TOOL["verify"](CACHE, STOCK)

    def test_rebuild_source_fails_closed(self):
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d)
            archive = folder / "unknown.hmod"
            archive.write_bytes(b"unverified")
            with self.assertRaisesRegex(ValueError, "Unexpected Refined Storage release"):
                PREP["prepare"](archive, folder / "project")
            self.assertFalse((folder / "project").exists())

    def test_reconstructed_archive_keeps_original_data_and_license(self):
        original = CACHE / STOCK["file"]
        if not original.exists():
            self.skipTest("Run the registry build to cache the original release")
        updated = DELTA["apply_delta"](original.read_bytes(), (TOOL["PATCH"] / "controller.delta").read_bytes())
        self.assertEqual(sha256(updated).hexdigest(), PIN["sha256"])
        with tempfile.TemporaryDirectory() as temp:
            rebuilt = Path(temp) / PIN["file"]
            rebuilt.write_bytes(updated)
            TOOL["verify_sources"](CACHE, rebuilt)
            with ZipFile(original) as before, ZipFile(rebuilt) as after:
                changed = {name for name in before.namelist() if before.read(name) != after.read(name)}
                self.assertEqual(changed, {"mod.wasm", "uses.json", "horizon-mod.toml", "Cargo.toml",
                                           "Cargo.lock", "src/lib.rs", "src/rsextra.rs", "src/autocraft.rs",
                                           "src/almacen.rs", "src/red.rs"})
                for name in ("LICENSE", "LICENSE_REFINED_STORAGE.md"):
                    self.assertEqual(after.read(name), (TOOL["PATCH"] / name).read_bytes())


if __name__ == "__main__":
    unittest.main()
