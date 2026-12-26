"""Verify WAILA's shipped queue and optional rebuilt archive offline."""

from hashlib import sha256, sha512
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import tomllib
import unittest
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
WAILA = ROOT / "integrations/waila"
CACHE = Path(os.getenv("INFINITY_CACHE", ROOT / ".cache"))
STOCK = CACHE / "gearbox_waila-0.1.2.hmod"
PATCHED = CACHE / "gearbox_waila-0.1.2+infinity.1.hmod"
STOCK_SHA256 = "ad998b0afea03431dbd790be7f36f410114f1e8811b587e3cd27ab7afc790c17"
LIB_SHA256 = "5dece5466e252d3de8253a953e34463ab88155ff4ac645a5647c0aac79868333"
SDK = "0342a42bd8279d6d5ba4b06ef6f3271b797f5667"
QUEUE_START = b"/// Horizon Infinity: only"
PAYLOAD_BODY = b"""        match cx.player() {
            Ok(player) => enqueue(player, req),
            Err(PayloadContextError::Disconnected | PayloadContextError::NoPlayer) => {}
            Err(e) => return Err(format!("{e:?}")),
        }
        Ok(())
"""


class WailaReplyTests(unittest.TestCase):
    def test_runtime_queue_with_a_minimal_host(self):
        rustc = os.getenv("RUSTC") or shutil.which("rustc")
        if not rustc:
            self.skipTest("Optional standalone Rust compiler is not on PATH")
        with tempfile.TemporaryDirectory() as temporary:
            helper = Path(temporary) / ("test-replies.exe" if os.name == "nt" else "test-replies")
            subprocess.run([rustc, "--edition=2024", str(WAILA / "test_replies.rs"), "-o", str(helper)],
                           check=True, timeout=60)
            subprocess.run([str(helper)], check=True, timeout=15)

    def test_optional_archive_preserves_wire_schema_checks_assets_and_notices(self):
        if not PATCHED.is_file():
            self.skipTest("Optional deferred-reply WAILA archive is not cached")
        self.assertEqual(sha256(STOCK.read_bytes()).hexdigest(), STOCK_SHA256)
        with ZipFile(STOCK) as stock, ZipFile(PATCHED) as patched:
            self.assertEqual(sorted(stock.namelist()), sorted(patched.namelist()))
            changed = {"Cargo.lock", "Cargo.toml", "horizon-mod.toml", "README.md", "mod.wasm",
                       "uses.json", "src/lib.rs", "src/net.rs"}
            unchanged = set(stock.namelist()) - changed
            self.assertTrue({"src/server.rs", "LICENSE", "NOTICE.md", "LICENSE.GPL-3.0.txt",
                             "LICENSE.LGPL-3.0.txt"} <= unchanged)
            for name in sorted(unchanged):
                with self.subTest(name=name):
                    self.assertEqual(patched.read(name), stock.read(name))
            self.assertEqual(sha256(patched.read("src/lib.rs")).hexdigest(), LIB_SHA256)
            prefix, marker, rest = patched.read("src/net.rs").partition(QUEUE_START)
            self.assertEqual(marker + rest, (WAILA / "replies.rs").read_bytes())

            upstream = stock.read("src/net.rs")
            start = upstream.index(b"        let player = cx.player()")
            end = upstream.index(b"        Ok(())\n    });", start) + len(b"        Ok(())\n")
            # This pins the whole registration code and callback: the request side
            # may capture cx.player(), never a host, reply token, or world handle.
            self.assertEqual(prefix, upstream[:start] + PAYLOAD_BODY + upstream[end:] + b"\n")

            readme = patched.read("README.md")
            self.assertTrue(readme.startswith(stock.read("README.md")))
            self.assertIn(b"Horizon Infinity modification", readme)
            self.assertIn(b"GearBox WAILA 0.1.2 by HerculeWu (https://github.com/GearBox-MC/waila)", readme)
            self.assertIn(b"CC BY-NC-SA 4.0 (LICENSE)", readme)
            for name, anchor in (("Cargo.toml", b""), ("Cargo.lock", b'name = "mod-gearbox-waila"\n')):
                original = anchor + b'version = "0.1.2"'
                document = stock.read(name)
                self.assertEqual(document.count(original), 1)
                self.assertEqual(patched.read(name), document.replace(original, original[:-1] + b'+infinity.1"'))

            old = tomllib.loads(stock.read("horizon-mod.toml").decode())
            new = tomllib.loads(patched.read("horizon-mod.toml").decode())
            wasm_digest = sha512(patched.read("mod.wasm")).hexdigest()
            self.assertNotEqual(wasm_digest, old["wasm"]["sha512"])
            self.assertEqual(new, old | {"version": "0.1.2+infinity.1",
                                         "wasm": old["wasm"] | {"sha512": wasm_digest}})
            usage = json.loads(patched.read("uses.json"))
            self.assertEqual(usage["schema"], 1)
            self.assertEqual(usage["made_for"], SDK)


if __name__ == "__main__":
    unittest.main()
