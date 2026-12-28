"""Keep the three launcher identities separate and their lock files reproducible."""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import runpy
import tomllib
import unittest
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
BUILD = runpy.run_path(str(ROOT / "tools/build-editions.py"))
PROOF = json.loads((ROOT / "tests/launcher-editions.json").read_bytes())["editions"]


class LauncherEditionTests(unittest.TestCase):
    def test_distinct_nested_packs_reproduce_all_pins_and_settings(self):
        builds = list(BUILD["editions"]())
        self.assertEqual([p["id"] for p, _ in builds], [
            "horizon_infinity", "horizon_infinity_plus", "horizon_infinity_max"])
        last = set()
        settings = None
        for pack, payload in builds:
            key = pack["id"]
            with self.subTest(edition=key):
                name = f"{key}-{pack['version']}.hpack"
                path = ROOT / "dist" / name
                digest = sha256(payload).hexdigest()
                self.assertEqual(path.read_bytes(), payload)
                self.assertEqual(path.with_suffix(".hpack.sha256").read_bytes(),
                                 f"{digest}  {name}\n".encode())
                self.assertEqual(PROOF[key]["sha256"], digest)
                self.assertEqual(PROOF[key]["version"], pack["version"])
                self.assertEqual(PROOF[key]["mods"], len(pack["mods"]))
                pins = {(m["id"], m["version"], m["sha256"]) for m in pack["mods"]}
                self.assertLess(last, pins)
                self.assertEqual(len({pin[0] for pin in pins}), len(pack["mods"]))
                last = pins
                with ZipFile(BytesIO(payload)) as archive:
                    self.assertIsNone(archive.testzip())
                    self.assertEqual(tomllib.loads(archive.read("horizon-modpack.toml").decode()), pack)
                    overrides = {n: archive.read(n) for n in archive.namelist() if n.startswith("overrides/")}
                    self.assertEqual(len(overrides), 6)
                    self.assertEqual(len(archive.namelist()), 7)
                    if settings is not None:
                        self.assertEqual(overrides, settings)
                    settings = overrides

    def test_saved_items_in_separate_launcher_worlds(self):
        for tag in ("0342a42", "0ee5716"):
            trial = PROOF["horizon_infinity"][tag]
            self.assertIsNone(trial["error"])
            self.assertGreater(trial["chunks"], 0)
            self.assertGreater(trial["meshed_sections"], 0)
        worlds = set()
        for tier in ("plus", "max"):
            entry = PROOF["horizon_infinity_" + tier]
            for prop in ("world", "items", "table"):
                self.assertEqual(entry["craft"][prop], entry["reopen"][prop])
            for stage in ("craft", "reopen"):
                run = entry[stage]
                self.assertEqual(run["gamemode"], "survival")
                self.assertEqual(run["items"]["cratedelight:apple_crate"], 1)
                self.assertNotIn("minecraft:apple", run["items"])
                self.assertGreater(run["chunks"], 0)
                self.assertGreater(run["frames"], 0)
            worlds.add(entry["craft"]["world"])
        self.assertEqual(len(worlds), 2)
