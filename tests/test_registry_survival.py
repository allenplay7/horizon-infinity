"""Guard the registry Survival test and its separate post-publication results."""
import json
import os
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import Mock, patch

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

    def test_public_catalog_installed_the_tested_release_and_kept_the_inventory(self):
        current = json.loads((ROOT / "tests/registry-rc4.json").read_bytes())
        run = current["listed"]
        self.assertEqual(run["instance"]["id"], "pack:" + current["id"])
        self.assertEqual(run["sha256"], current["sha256"])
        self.assertEqual(run["version"], current["version"])
        self.assertEqual(run["checks"]["server_packages"], current["server_packages"])
        for step in ("fresh", "reopen"):
            self.assertGreater(run[step]["chunks"], 0)
            self.assertGreater(run[step]["frames"], 0)
        inventory = run["saved"].copy()
        self.assertEqual(inventory.pop(SMOKE["COMPRESSED"]), 1)
        self.assertNotIn(SMOKE["COBBLE"], inventory)
        self.assertEqual(run["unpacked"], inventory | {SMOKE["COBBLE"]: 9})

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

    def test_empty_engine_install_and_listing_share_only_the_trial_home(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pack = {"id": "horizon_infinity"}
            profile = root / "horizon-packs" / pack["id"] / "home"
            seen = {}
            verify = Mock()

            def install(command, *, env, stdout, check):
                self.assertEqual(command, ["launcher", "mods", "install", pack["id"],
                                           "--source", "horizon", "--json"])
                self.assertTrue(check)
                self.assertNotIn("HORIZON_MOD_INDEX", env)
                self.assertEqual(Path(env["HORIZON_HOME"]), root)
                engine = Path(env["HORIZON_LAUNCHER_HOME"])
                self.assertTrue(engine.is_relative_to(root))
                self.assertFalse(engine.exists())
                self.assertTrue(Path(env["HORIZON_LAUNCHER_LOCATION_FILE"]).is_relative_to(root))
                profile.mkdir(parents=True)
                seen.update(env)

            def listing(command, *, env):
                self.assertEqual(env, seen)
                return json.dumps([{"id": "pack:horizon_infinity", "kind": "pack",
                                    "home": str(profile), "selected": True}])

            with patch.dict(os.environ, HORIZON_MOD_INDEX="parent", HORIZON_HOME="player"), \
                    patch("subprocess.run", side_effect=install), \
                    patch.dict(SMOKE["INSTALL"], verify=verify), \
                    patch("subprocess.check_output", side_effect=listing):
                info = SMOKE["clean_install"]("launcher", root, pack, b"")
                verify.assert_called_once_with(profile.parent, pack, b"", fresh=True)
                self.assertTrue(info["selected_after_install"])
                self.assertEqual(os.environ["HORIZON_HOME"], "player")
                self.assertEqual(os.environ["HORIZON_MOD_INDEX"], "parent")

    def test_registered_instance_must_be_unique_and_point_to_the_new_home(self):
        with tempfile.TemporaryDirectory() as tmp:
            profile = Path(tmp)
            (profile / "home").mkdir()
            pack = {"id": "horizon_infinity"}
            row = {"id": "pack:horizon_infinity", "kind": "pack",
                   "home": str(profile / "home"), "selected": False}
            check = SMOKE["require_instance"]
            self.assertEqual(check([row], pack, profile),
                             {"id": "pack:horizon_infinity", "selected_after_install": False})
            for invalid in ([], [row, row], [dict(row, kind="port")], [dict(row, home=str(profile))]):
                with self.subTest(rows=invalid), self.assertRaises(ValueError):
                    check(invalid, pack, profile)

    def test_healthy_frames_do_not_mask_a_failed_hook_or_missing_mod(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "fresh.log"
            report = path.with_suffix(".json")
            report.write_bytes(b'{"chunks":0,"frames":1600,"error":null}')
            header = "Horizon Nightly 2026-12-25 · 0342a42\nHorizon: wasm mods loaded (18)\n"
            path.write_text(header, encoding="utf8")
            self.assertEqual(SMOKE["inspect_run"](path, report, 117)["chunks"], 117)
            with self.assertRaises(ValueError):
                SMOKE["inspect_run"](path, report, 0)
            for text in (header.replace("(18)", "(17)"), header + "Horizon: wasm trap: failure\n",
                         header + "    payload example:foo failed: epoch exceeded\n",
                         header + "Horizon: wasm mod libexample.so stopped its group: timeout\n"):
                path.write_text(text, encoding="utf8")
                with self.assertRaises(ValueError):
                    SMOKE["inspect_run"](path, report, 117)
