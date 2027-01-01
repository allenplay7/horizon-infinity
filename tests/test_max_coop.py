"""Contract tests for the opt-in Atlas Co-op generation."""

import json
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
TOOL_PATH = ROOT / "tools/max_registry_trial.py"
TAB_PATH = ROOT / "tools/max_tab.py"
TOOL = runpy.run_path(str(TOOL_PATH))
TAB = TOOL["TAB"]
PROVIDER = TOOL["WORLD_REGISTRATIONS"]
COOP_LOCK_PATH = ROOT / "registry/max-atlas-coop-trial.json"


class TestAtlasCoop(unittest.TestCase):
    def test_preparation_preserves_pack_and_requires_both_ui_source_changes(self):
        preparation = runpy.run_path(str(ROOT / "tests/test_max_registry_trial.py"))["TestRegistryTrial"]
        preparation.check_world_registrations_preparation(
            self, "atlas_coop", "atlas_crusher", "0.1.15", "0.1.16",
            {"src/ritual.rs": "previous Crusher UI"},
            {"src/lib.rs": "mod ritual; // updated Co-op pages", "src/ritual.rs": "new Co-op UI"},
        )

    def test_import_and_world_copy_match_the_same_locked_pack(self):
        proof = json.loads((ROOT / "tests/max-coop-atlas.json").read_bytes())
        lock = TOOL["atlas_coop_lock"]()
        parent = TOOL["atlas_crusher_lock"]()
        self.assertEqual(proof["version"], lock["version"])
        self.assertEqual(proof["sha256"], lock["sha256"])
        self.assertEqual(proof["instance_pin"], TAB["metadata"]("atlas-coop")["base"])
        self.assertTrue(proof["private_catalog"])
        self.assertFalse(proof["player_kit_ready"])
        visits = proof["visits"]
        self.assertTrue(visits["960"]["passed"])
        self.assertTrue(visits["wide-retry"]["passed"])
        self.assertFalse(visits["1280"]["passed"])
        self.assertTrue(visits["1280"]["smoke_ok"])
        self.assertEqual(visits["1280"]["exit"], 0)
        failure, = visits["1280"]["findings"]
        self.assertEqual((failure["kind"], failure["mod"], failure["deadline"]), ("trap", PROVIDER, True))
        self.assertFalse(proof["gui_import_checked"])
        self.assertEqual((proof["verified"], proof["enabled_on_import"], proof["native_held"]), (119, 86, 33))
        self.assertFalse(proof["selected_on_import"])
        self.assertTrue(proof["selected_after_restart"])
        search = proof["searches"]
        editions = ["horizon_infinity", "horizon_infinity_max", "horizon_infinity_plus"]
        self.assertEqual(search["after_versions"], editions)
        self.assertEqual(search["before_versions"], [editions[0], editions[2]])
        self.assertTrue(search["summary_only_change_after_import"])
        self.assertIn(lock["version"].split("experimental.")[1], search["corrected_summary"])
        self.assertEqual((proof["enabled_in_isolated_world"], proof["native_projects"]), (119, 33))
        self.assertEqual(proof["upgrade"]["mod"], PROVIDER)
        self.assertEqual(proof["upgrade"]["saved_version"], parent["world_registrations"]["version"])
        self.assertEqual(proof["upgrade"]["current_version"], lock["world_registrations"]["version"])
        self.assertTrue(proof["source_preserved"])
        self.assertEqual(proof["backup_files_verified"], 34)
        self.assertEqual([s["width"] for s in proof["screens"]], [960, 1280])
        for shot in proof["screens"]:
            self.assertEqual(shot["height"], 720)
            self.assertGreaterEqual(shot["heading_gap_px"], 27)
            self.assertEqual(shot["changed_instruction_rows"], [1, 3])
            for field in ("ritual_boards_match_parent", "button_return", "keyboard_return", "inventory_unchanged"):
                self.assertIs(shot[field], True)
            self.assertEqual((shot["exit"], shot["decode_errors"]), (0, 0))

    def test_retries_cannot_hide_a_stopped_world_registrations_hook(self):
        runner = runpy.run_path(str(ROOT / "tools/check_atlas_sessions.py"))
        loaded = "Horizon: wasm mods loaded (31): packages 61 ms\n"
        trap = ("wasm mod libinfinity_local_world_registrations.so stopped its group: Hook, depth 1, "
                "active epoch budget 100: epoch deadline: the call ran past its budget\n")
        with TemporaryDirectory() as temp:
            root = Path(temp)
            for label, body in (("first", loaded + trap), ("retry", loaded)):
                folder = root / label
                folder.mkdir()
                (folder / "client.log").write_text(body, encoding="utf8")
                (folder / "exit.json").write_text('{"code":0}', encoding="utf8")
                (folder / "smoke.json").write_text('{"error":null,"frames":272}', encoding="utf8")
            actual = runner["check_visits"](root)
            self.assertTrue(actual["retry"]["passed"])
            self.assertTrue(actual["first"]["smoke_ok"])
            self.assertFalse(actual["first"]["passed"])
            self.assertEqual(actual["first"]["findings"], [
                dict(kind="trap", mod=PROVIDER, deadline=True, line=2, count=1),
            ])
            (root / "first" / "exit.json").unlink()
            with self.assertRaises(FileNotFoundError):
                runner["check_visits"](root)

    def test_discovery_depends_on_the_coop_lock(self):
        original_is_file = Path.is_file

        def discover(present):
            def is_file(path):
                return present if path == COOP_LOCK_PATH else original_is_file(path)

            with patch.object(Path, "is_file", is_file):
                return runpy.run_path(str(TAB_PATH))["TRIAL_TARGETS"]

        absent = discover(False)
        available = discover(True)
        self.assertIn("atlas-crusher", absent)
        self.assertNotIn("atlas-coop", absent)
        self.assertEqual(available, (*absent, "atlas-coop"))

    def test_metadata_and_engine_keep_crusher_parent_and_native_sources(self):
        validate = TOOL["atlas_coop_lock"]
        parent = TAB["metadata"]("atlas-crusher")
        previous = TAB["pins"]("atlas-crusher")
        sources = TAB["native_sources"]("atlas-crusher")
        lock = {
            "version": "0.1.0-experimental.119.8.39",
            "sha256": "9" * 64,
            "parent_sha256": parent["sha256"],
            "world_registrations": {"kind": "mod", "version": "0.1.16", "sha256": "6" * 64},
            "base_members_sha256": "b" * 64,
        }
        with TemporaryDirectory() as directory:
            path = Path(directory) / COOP_LOCK_PATH.name
            with patch.dict(validate.__globals__, ATLAS_COOP_LOCK=path):
                with self.assertRaisesRegex(ValueError, "Supply registry/max-atlas-coop-trial.json"):
                    validate()
                path.write_text(json.dumps(lock), encoding="utf-8")
                self.assertEqual(validate(), lock)

        original_run_path = runpy.run_path

        def run_trial(path):
            if Path(path) == TOOL_PATH:
                return validate.__globals__
            return original_run_path(path)

        with patch.dict(validate.__globals__, atlas_coop_lock=lambda proposed=None: validate(
            lock if proposed is None else proposed
        )), patch.object(runpy, "run_path", side_effect=run_trial):
            self.assertEqual(TAB["metadata"]("atlas-coop"), parent | {
                key: lock[key] for key in ("version", "sha256")
            })
            pins = TAB["pins"]("atlas-coop")
            self.assertEqual(len(pins), 119)
            self.assertEqual(pins, previous | {PROVIDER: lock["world_registrations"]})
            self.assertEqual(TAB["native_sources"]("atlas-coop"), sources)

        receipt = dict(horizon=parent["sdk"], target="client", external_source=False, left_out=[],
                       mods=[dict(id=key, version=previous[key]["version"], sha256=digest)
                             for key, digest in sources.items()])
        check = TOOL["check_engine"]
        with patch.dict(check.__globals__, atlas_coop_pins=lambda: pins):
            self.assertEqual(check(receipt, atlas_coop=True), 33)
            self.assertEqual(check(receipt, atlas_crusher=True), 33)
            with self.assertRaisesRegex(ValueError, "Choose one generation"):
                check(receipt, atlas_crusher=True, atlas_coop=True)
            receipt["mods"][0]["sha256"] = "f" * 64
            with self.assertRaisesRegex(ValueError, "Native receipt differs"):
                check(receipt, atlas_coop=True)


if __name__ == "__main__":
    unittest.main()
