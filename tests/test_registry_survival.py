"""Guard the registry Survival test and its separate post-publication results."""
import json
from pathlib import Path
import runpy
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SMOKE = runpy.run_path(str(ROOT / "tools/smoke-registry.py"))
RECORD = json.loads((ROOT / "tests/registry-listed.json").read_bytes())


class RegistrySurvivalTests(unittest.TestCase):
    def test_post_publication_inventory_and_release(self):
        pack, data = SMOKE["INSTALL"]["release"]()
        current = json.loads((ROOT / "tests/registry-rc4.json").read_bytes())
        self.assertEqual(current["sha256"], SMOKE["sha256"](data).hexdigest())
        self.assertEqual(current["packages"], len(pack["mods"]))
        sides = json.loads((ROOT / "registry/sides.json").read_bytes())
        self.assertEqual(current["server_packages"], sum(side != "client" for side in sides.values()))
        solo = current["solo"]
        self.assertEqual(solo["saved"][SMOKE["COMPRESSED"]], 1)
        self.assertEqual(solo["unpacked"][SMOKE["COBBLE"]], 9)
        for step in ("resume", "reopen"):
            self.assertGreater(solo[step]["frames"], 0)

    def test_rc2_post_publication_inventory(self):
        solo = RECORD["solo"]
        self.assertEqual(solo["mode"], "survival")
        self.assertEqual(solo["start"], {})
        self.assertEqual(solo["mined"][SMOKE["COBBLE"]], 9)
        self.assertNotIn(SMOKE["COBBLE"], solo["saved"])
        self.assertEqual(solo["saved"][SMOKE["COMPRESSED"]], 1)
        self.assertEqual(solo["saved"], solo["restored"])
        self.assertEqual(solo["mined"], solo["unpacked"])
        self.assertNotIn(SMOKE["COMPRESSED"], solo["unpacked"])

    def test_both_guests_kept_their_items(self):
        pair = RECORD["multiplayer"]
        self.assertEqual(pair["sender_start"], {})
        self.assertEqual(pair["recipient_start"], {})
        self.assertTrue(pair["host_counts_matched_clients"])
        self.assertEqual(pair["crashes"], 0)
        sender = pair["harvested"].copy()
        stack = pair["dropped"]
        self.assertEqual(sender.pop(stack["item"]), stack["count"])
        for stage in ("before-stop", "rejoined", "end"):
            self.assertEqual(pair["checkpoints"][stage], {
                "sender": sender, "recipient": {stack["item"]: stack["count"]}})

    def test_healthy_frames_do_not_mask_a_failed_hook_or_missing_mod(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "fresh.log"
            report = path.with_suffix(".json")
            report.write_bytes(b'{"chunks":117,"frames":1600,"error":null}')
            header = "Horizon Nightly 2026-12-25 · 0342a42\nHorizon: wasm mods loaded (18)\n"
            path.write_text(header, encoding="utf8")
            self.assertEqual(SMOKE["inspect_run"](path, report)["chunks"], 117)
            for text in (header.replace("(18)", "(17)"), header + "Horizon: wasm trap: failure\n",
                         header + "    payload example:foo failed: epoch exceeded\n",
                         header + "Horizon: wasm mod libexample.so stopped its group: timeout\n"):
                path.write_text(text, encoding="utf8")
                with self.assertRaises(ValueError):
                    SMOKE["inspect_run"](path, report)
