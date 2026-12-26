"""Check the cached Chunk Map patch without building or running Horizon."""

from hashlib import sha256, sha512
import json
import os
import difflib
import shutil
import subprocess
import tempfile
from pathlib import Path
import tomllib
import unittest
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
CACHE = Path(os.getenv("INFINITY_CACHE", ROOT / ".cache"))
STOCK = CACHE / "chunkmap-0.3.0.hmod"
PATCHED = CACHE / "chunkmap-0.3.0+infinity.1.hmod"
STOCK_SHA256 = "6742347f25ee2a6e34dfbfc1f8c9b1054f675a56ebc1a969ffad61fd52f4b4f0"
# Exact src/client.rs reviewed in the mapscan experiment.
CLIENT_SHA256 = "d27801c47902d5a9c4f5062e19c7c3e7b958931599f77a8a35a4b64fbd4336b8"
SDK = "0342a42bd8279d6d5ba4b06ef6f3271b797f5667"
VERSION = "0.3.0+infinity.1"


MAP = ROOT / "integrations/map"


class PublishedMapScanTests(unittest.TestCase):
    def test_locked_delta_and_sources(self):
        pin = json.loads((ROOT / "pack/map-scan.json").read_bytes())
        stock = json.loads((ROOT / "pack/pack.lock.json").read_bytes())["chunkmap"]
        self.assertEqual(pin["source"]["sha256"], stock["sha256"])
        self.assertEqual(pin["client_sha256"], CLIENT_SHA256)
        self.assertEqual(pin["sdk"], SDK)
        self.assertEqual(pin["version"], VERSION)
        self.assertEqual(sha256((MAP / "chunkmap.delta").read_bytes()).hexdigest(), pin["delta_sha256"])

    @unittest.skipUnless(shutil.which("rustc"), "Rust compiler unavailable")
    def test_real_scanner_with_paged_host_and_transient_errors(self):
        with tempfile.TemporaryDirectory() as directory:
            binary = Path(directory) / ("scan.exe" if os.name == "nt" else "scan")
            subprocess.run(["rustc", "--edition=2024", str(MAP / "test_scan.rs"), "-o", str(binary)],
                           check=True, timeout=120)
            subprocess.run([str(binary)], check=True, timeout=15)


class MapScanRegressionTests(unittest.TestCase):
    def setUp(self):
        if not PATCHED.is_file():
            self.skipTest("Optional patched Chunk Map archive is not cached")
        with STOCK.open("rb") as stream:
            self.assertEqual(sha256(stream.read()).hexdigest(), STOCK_SHA256)
        self.stock = self.enterContext(ZipFile(STOCK))
        self.patched = self.enterContext(ZipFile(PATCHED))

    def test_preserves_assets_licenses_and_all_other_codecs(self):
        unchanged = set(self.stock.namelist()) - {
            "Cargo.lock", "Cargo.toml", "horizon-mod.toml", "README.md",
            "mod.wasm", "uses.json", "src/client.rs",
        }
        self.assertTrue({"LICENSE", "LICENSE.GPL-3.0.txt", "LICENSE.LGPL-3.0.txt", "NOTICE.md",
                         "src/container.rs", "src/journal.rs", "src/migrate.rs", "src/net.rs"} <= unchanged)
        self.assertEqual(sorted(self.patched.namelist()), sorted(self.stock.namelist()))
        for name in sorted(unchanged):
            with self.subTest(name=name):
                self.assertEqual(self.patched.read(name), self.stock.read(name))
        self.assertIn(b"CC-BY-NC-SA-4.0", self.patched.read("NOTICE.md"))
        readme = self.patched.read("README.md")
        self.assertTrue(readme.startswith(self.stock.read("README.md")))
        self.assertIn(b"Horizon Infinity modification", readme)
        self.assertIn(b"Split the map folder scan across client ticks", readme)
        self.assertIn(b"0.3.0 by HerculeWu (https://github.com/GearBox-MC/chunkmap)", readme)
        self.assertIn(b"remains under CC BY-NC-SA 4.0", readme)

    def test_client_source_matches_the_reviewed_change(self):
        # Hash the entire client module to also protect its journal and save paths.
        source = self.patched.read("src/client.rs")
        self.assertEqual(sha256(source).hexdigest(), CLIENT_SHA256)
        self.assertIn((MAP / "scan.rs").read_bytes(), source)
        delta = difflib.unified_diff(self.stock.read("src/client.rs").decode().splitlines(True),
                                     source.decode().splitlines(True), fromfile="a/src/client.rs",
                                     tofile="b/src/client.rs", n=0)
        self.assertEqual("".join(delta), (MAP / "client.patch").read_text("utf8"))

    def test_manifest_and_dependencies_only_bump_the_package_version(self):
        for name in ("Cargo.toml", "Cargo.lock"):
            with self.subTest(name=name):
                old = self.stock.read(name)
                prefix = b'name = "mod-chunkmap"\nversion = "'
                original = prefix + b'0.3.0"'
                self.assertEqual(old.count(original), 1)
                self.assertEqual(self.patched.read(name), old.replace(original, prefix + VERSION.encode() + b'"'))
        old = tomllib.loads(self.stock.read("horizon-mod.toml").decode())
        new = tomllib.loads(self.patched.read("horizon-mod.toml").decode())
        self.assertEqual(new["wasm"]["sha512"], sha512(self.patched.read("mod.wasm")).hexdigest())
        self.assertNotEqual(new["wasm"]["sha512"], old["wasm"]["sha512"])
        self.assertEqual(new, old | {"version": VERSION, "wasm": old["wasm"] | {"sha512": new["wasm"]["sha512"]}})
        usage = json.loads(self.patched.read("uses.json"))
        self.assertEqual(usage["schema"], 1)
        self.assertEqual(usage["made_for"], SDK)


if __name__ == "__main__":
    unittest.main()
