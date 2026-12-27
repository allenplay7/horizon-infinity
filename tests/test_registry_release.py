"""Guard the standalone registry package separately from the larger installer profiles."""
import copy
import hashlib
from io import BytesIO
import json
from pathlib import Path
import runpy
import unittest
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
BUILD = runpy.run_path(str(ROOT / "tools/build-registry.py"))
PROOF = json.loads((ROOT / "tests/registry-outlands.json").read_bytes())


class RegistryPackTests(unittest.TestCase):
    def test_release_bytes_and_saved_trials(self):
        pack, data = BUILD["archive"]()
        self.assertEqual(pack["id"], PROOF["id"])
        self.assertEqual(pack["version"], PROOF["version"])
        self.assertEqual(len(pack["mods"]), PROOF["packages"])
        self.assertEqual(hashlib.sha256(data).hexdigest(), PROOF["sha256"])
        path = ROOT / "dist" / (pack["id"] + "-" + pack["version"] + ".hpack")
        self.assertEqual(path.read_bytes(), data)
        self.assertEqual(path.with_suffix(".hpack.sha256").read_text(), PROOF["sha256"] + "  " + path.name + "\n")
        with ZipFile(BytesIO(data)) as archive:
            self.assertIsNone(archive.testzip())
            self.assertEqual(len(archive.namelist()), PROOF["settings"] + 1)
            manifest = archive.read("horizon-modpack.toml").decode()
            license_text = (ROOT / "registry/LICENSE").read_text()
            self.assertTrue(all("# " + line in manifest for line in license_text.splitlines() if line))
            for name in archive.namelist():
                if name != "horizon-modpack.toml":
                    self.assertRegex(name, r"^overrides/horizon-mods/\.horizon-mod-data/[a-z0-9_]+/[a-z0-9_]+$")
        for key in ("initial", "reopened"):
            self.assertIsNone(PROOF[key]["error"])
            self.assertGreater(PROOF[key]["chunks"], 0)
        self.assertEqual(PROOF["survival_crafts_with_supplied_items"][-1]["inventory"],
                         PROOF["after_restart"]["inventory"])

    def test_reject_changed_digest_and_revoked_project_or_file(self):
        pack, _ = BUILD["archive"]()
        pin = pack["mods"][0]
        pack["mods"] = [pin]
        version = {"api": "0.2", "game": "26.4.1", "version": pin["version"], "file": {"sha256": pin["sha256"]}}
        index = {"revoked": [], "projects": [{"id": pin["id"], "kind": "mod", "versions": [version]}]}
        verify = BUILD["verify_index"]
        verify(pack, index)
        for ban in [{"id": pin["id"]}, pin]:
            with self.assertRaises(ValueError):
                verify(pack, dict(index, revoked=[ban]))
        broken = copy.deepcopy(index)
        broken["projects"][0]["versions"][0]["file"]["sha256"] = "f" * 64
        with self.assertRaises(ValueError):
            verify(pack, broken)

    def test_multiplayer_reconnect_and_no_jei(self):
        pack, _ = BUILD["archive"]()
        self.assertNotIn("jei_horizon", {m["id"] for m in pack["mods"]})
        mp = PROOF["dedicated"]
        self.assertEqual(mp["prior_to_restart"][-1]["inventory"], mp["reconnected_inventory"])
        self.assertEqual(mp["after_restart"]["inventory"], mp["server_final_inventory"])
        self.assertEqual(mp["server_final_inventory"], {"additional_lights:al_lamp_blackstone": 4,
                                                       "minecraft:cobblestone": 9})
        self.assertEqual(mp["log_checks"]["stopped_groups"], 0)

    def test_duplicate_pins_rejected(self):
        text = (ROOT / "registry/horizon-modpack.toml").read_text()
        with self.assertRaises(ValueError):
            BUILD["check_manifest"](text + "\n[[mods]]" + text.rsplit("[[mods]]", 1)[1])
