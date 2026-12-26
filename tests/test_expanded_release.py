import hashlib
import json
from pathlib import Path
import tomllib
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]


def load(path):
    return json.loads((ROOT / path).read_bytes())


class ExpandedRelease(unittest.TestCase):
    def test_published_manifest(self):
        path = ROOT / "dist/horizon-infinity-0.1.0-experimental.2.hpack"
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        self.assertEqual(path.with_suffix(".hpack.sha256").read_text(), f"{digest}  {path.name}\n")
        lock = load("pack/pack.lock.json") | load("pack/expansion.lock.json")["mods"]
        with zipfile.ZipFile(path) as archive:
            self.assertEqual(archive.namelist(), ["horizon-modpack.toml"])
            manifest = tomllib.loads(archive.read("horizon-modpack.toml").decode())
        self.assertEqual(manifest["version"], "0.1.0-experimental.2")
        self.assertEqual(len(manifest["mods"]), 20)
        self.assertEqual({p["id"]: (p["version"], p["sha256"]) for p in manifest["mods"]},
                         {k: (p["version"], p["sha256"]) for k, p in lock.items()})
        evidence = load("tests/windows-expanded.json")
        self.assertEqual(evidence["sha256"], digest)
        self.assertEqual([row["stage"] for row in evidence["runs"]], ["fresh", "reopen"])
        for row in evidence["runs"]:
            self.assertEqual(row["mods"], len(lock))
            self.assertIsNone(row["report"]["error"])
            self.assertGreater(row["report"]["chunks"], 0)

    def test_network_counts(self):
        pins = load("database/dependencies.json") | load("pack/expansion.lock.json")["mods"]
        evidence = load("tests/expanded-network.json")
        for role, exclude in (("server", "client"), ("each_guest", "server")):
            expected = sum(v["side"] != exclude for v in pins.values())
            expected += len(load("pack/content.lock.json")) + len(load("pack/native.lock.json"))
            self.assertEqual(sum(evidence[role].values()), expected)

