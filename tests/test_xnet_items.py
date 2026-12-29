from hashlib import sha256
import json
from pathlib import Path
import runpy
import unittest


ROOT = Path(__file__).resolve().parents[1]
MODELS = runpy.run_path(str(ROOT / "integrations/textures/build-xnet-models.py"))
REPORT = json.loads((ROOT / "tests/max-xnet-items.json").read_bytes())
LOCK = json.loads((ROOT / "registry/max-xnet-items-trial.json").read_bytes())


class XNetModelsTests(unittest.TestCase):
    def test_private_pack_and_saved_samples(self):
        self.assertEqual((REPORT["version"], REPORT["sha256"]), (LOCK["version"], LOCK["sha256"]))
        self.assertEqual((REPORT["saved_mods"], REPORT["unchanged_pins"]), (119, 119))
        self.assertEqual(sha256(MODELS["prepare"]()).hexdigest(), LOCK["parent_xnet_sha256"])
        self.assertEqual(sha256(MODELS["prepare"](items=True)).hexdigest(), LOCK["xnet_sha256"])
        self.assertCountEqual(REPORT["icons"], ["xnet:" + v[0] for v in MODELS["inventory_models"]()])
        self.assertEqual((len(REPORT["icons"]), REPORT["barrel_after_restart"]), (16, 18))
        parent = json.loads((ROOT / "tests/max-ae2-fuel.json").read_bytes())
        for field in ("milestones", "personal_claims"):
            self.assertEqual(REPORT[field], parent[field])
        self.assertEqual(REPORT["player_level"], parent["level_after_restart"])

    def test_fresh_and_stale_resource_diagnosis(self):
        self.assertEqual(set(REPORT["stock_cli"]), {"0.2.161", "0.2.162"})
        for check in REPORT["stock_cli"].values():
            self.assertEqual((check["verified"], check["held_native"]), (119, 33))
            fresh = check["installed"]
            self.assertTrue(fresh["stock_defaults"])
            self.assertEqual(fresh["diagnostic"], "review")
            self.assertEqual(fresh["xnet_sha256"], LOCK["xnet_sha256"])
            stale = check["reimport"]
            self.assertFalse(stale["stock_defaults"])
            self.assertEqual(stale["diagnostic"], "resources")
            self.assertEqual(stale["changed"], ["resourcepacks/infinity-xnet.zip"])
            self.assertEqual(stale["xnet_sha256"], LOCK["parent_xnet_sha256"])
            self.assertEqual(stale["verified"], 119)
