"""Acceptance and failure cases for the two-viewer Foundry trial."""
from copy import deepcopy
import json
from pathlib import Path
import runpy
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
M = runpy.run_path(str(ROOT / "tools/max_shared_furnace.py"))
REPORT = json.loads((ROOT / "tests/max-shared-furnace.json").read_bytes())


class SharedFurnaceTests(unittest.TestCase):
    def setUp(self):
        self.data = deepcopy(REPORT)
        self.a, self.b = self.data["guests"]

    def reject(self, problem):
        with self.assertRaisesRegex(ValueError, problem):
            M["check_report"](self.data)

    def test_exact_active_set_and_either_winner(self):
        self.assertEqual(M["check_report"](self.data), 0)
        for phase in M["PHASES"][3:]:
            self.a["states"][phase], self.b["states"][phase] = self.b["states"][phase], self.a["states"][phase]
        for key in ("inventory", "xp"):
            self.a["saved"][key], self.b["saved"][key] = self.b["saved"][key], self.a["saved"][key]
        self.assertEqual(M["check_report"](self.data), 1)

    def test_apiary_requires_its_own_locked_version_and_archive(self):
        tab = M["TAB"]
        apiary = tab["metadata"]("apiary")
        self.data["target"] = "apiary"
        self.reject("reviewed launcher archive")
        self.data["version"] = apiary["version"]
        self.reject("reviewed launcher archive")
        self.data = json.loads((ROOT / "tests/max-shared-furnace-apiary.json").read_bytes())
        self.assertEqual(self.data["pack_sha256"], apiary["sha256"])
        self.assertEqual(M["check_report"](self.data), 1)
        self.assertEqual(self.data["guests"][1]["saved"]["xp"], 5)
        self.data["version"] = REPORT["version"]
        self.reject("reviewed launcher archive")

    def test_other_max_target_is_not_accepted_by_relabeling(self):
        meta = M["TAB"]["metadata"]("garden")
        self.data.update(target="garden", version=meta["version"], pack_sha256=meta["sha256"])
        self.reject("unsupported shared-furnace release")

    def test_one_guest_dropped(self):
        self.b["states"]["before"]["roster"] = 1
        self.reject("player missing")

    def test_fewer_loaded_mods(self):
        self.a["runtime"]["loaded"] -= 1
        self.reject("client set")

    def test_sequential_commands(self):
        self.data["commands"]["take"]["overlap_ns"] = 0
        self.reject("overlap")

    def test_stale_output(self):
        self.b["states"]["before"]["slots"]["302"][1] = 7
        self.reject("viewers disagree")

    def test_duplicate_credit_on_empty_retry(self):
        self.a["states"]["retry"]["xp"] += 6
        self.reject("retry")

    def test_two_collectors_with_matching_saved_inventories(self):
        for phase in M["PHASES"][3:]:
            self.b["states"][phase] = deepcopy(self.a["states"][phase])
        for key in ("xp", "inventory"):
            self.b["saved"][key] = deepcopy(self.a["saved"][key])
        self.reject("duplicated")

    def test_unspent_credit_on_saved_furnace(self):
        self.data["saved_furnace"]["recipes_used"]["minecraft:iron_ingot_from_smelting_raw_iron"] = 8
        self.reject("residual")

    def test_no_cross_player_hud_state(self):
        self.data["other_hud"]["blue_text"][1] = 0
        self.reject("tooltip")

    def test_closed_furnace_checked_independently(self):
        pos = tuple(self.data["fixture"]["furnace"])
        block = {"id": M["FURNACE"], "RecipesUsed": {"iron": 8}}
        with patch.dict(M["CHUNK"], chunk_at=lambda *args: b"", block_entities=lambda _: {pos: block}):
            with patch.object(Path, "is_file", return_value=True):
                with self.assertRaisesRegex(ValueError, "saved furnace retains"):
                    M["check_world"](self.data, Path("unused"))


if __name__ == "__main__":
    unittest.main()
