"""Check the recorded two-client trial against the exact Max release lock."""
import hashlib
import json
from pathlib import Path
import runpy
import unittest


HERE = Path(__file__).resolve().parent
TRIAL = runpy.run_path(str(HERE.parent / "tools/max_registry_trial.py"))
PROOF = json.loads((HERE / "max-miner-multiplayer.json").read_bytes())
IRON = "minecraft:iron_ingot"
COAL = "minecraft:coal"


class MaxMachineReceipts(unittest.TestCase):
    def test_exact_roles(self):
        release = json.loads((HERE / "max-panels.json").read_bytes())
        self.assertEqual(PROOF["version"], release["version"])
        self.assertEqual(PROOF["pack_sha256"], release["pack_sha256"])
        self.assertTrue(PROOF["simultaneous"] and PROOF["solo_unchanged"])
        self.assertEqual(len(PROOF["guests"]), 2)
        ids = json.dumps(sorted(TRIAL["panel_pins"]()), separators=(",", ":")).encode()
        for guest in PROOF["guests"]:
            self.assertEqual(guest["runtime"], dict(loaded=119, wasm=31, exit=0,
                                                    ids_sha256=hashlib.sha256(ids).hexdigest()))
            for state in guest["states"].values():
                self.assertEqual((state["roster"], state["decode_errors"]), (2, 0))
        self.assertEqual(PROOF["server"], PROOF["reopened"])
        self.assertEqual(PROOF["server"]["loaded"], 104)
        self.assertEqual(PROOF["server"]["exit"], 0)

    def test_shared_furnace(self):
        self.assertEqual(set(PROOF["commands"]), {"take", "repeat", "coal-take", "coal-retry"})
        for pair in PROOF["commands"].values():
            self.assertGreater(pair["overlap_ns"], 0)
        for guest, saved in zip(PROOF["guests"], PROOF["after_restart"]["players"], strict=True):
            before = guest["states"]["before"]
            self.assertEqual(before["slots"], {"302": [IRON, 8]})
            self.assertEqual((before["xp"], before["inventory"]), (0, {}))
            for step in ("after", "retry", "rechecked", "final-both"):
                state = guest["states"][step]
                self.assertFalse(state["slots"])
                self.assertEqual((state["inventory"].get(IRON, 0), state["xp"]),
                                 (saved["inventory"].get(IRON, 0), saved["xp"]))
        self.assertEqual(sorted((g["saved"]["inventory"].get(IRON, 0), g["saved"]["xp"])
                                for g in PROOF["guests"]), [(0, 0), (8, 5)])
        self.assertEqual(PROOF["after_restart"]["furnace"], {"items": [], "recipes_used": {}})

    def test_miner_output(self):
        self.assertEqual((PROOF["frame_count"], PROOF["intact_ore"]), (32, 27))
        self.assertEqual(PROOF["core_progress"], {"registered": 0, "earned": 1, "assisted": 256})
        saved = PROOF["after_restart"]
        self.assertEqual(saved["players"][0]["earned_core_progress"], 1)
        collected = sum(player["inventory"].get(COAL, 0) for player in saved["players"])
        self.assertEqual(collected, 2)
        for name, taken in (("regular", collected), ("compact", 0)):
            machine = saved["machines"][name]
            slots = {stack["Slot"]: stack for stack in machine["items"]}
            self.assertEqual(len(slots), len(machine["items"]))
            self.assertEqual((slots[0]["id"], slots[0]["count"]), (COAL, 2))
            paid = slots[13]["components"]["minecraft:damage"]
            self.assertEqual(paid, taken + slots[0]["count"])
            self.assertEqual(machine["energy"], 8000 - 200 * paid)
            self.assertEqual((machine["active"], machine["progress"]), (0, 0))
            if name == "compact":
                ores = slots[14]["components"]["infinity_nexus_miner:miner_ores"]
                self.assertEqual(ores, {"#c:ores/coal": 256})
            else:
                self.assertEqual(slots[17]["count"], 1)

    def test_jei_and_jade(self):
        for key in ("r", "u"):
            view = PROOF["jei_" + key]
            self.assertEqual((view["key"], view["item"], view["other_screen"]), (key, IRON, "Iron Furnace"))
        hud = PROOF["other_hud"]
        self.assertEqual(hud["pixels"], hud["matching"])
        self.assertGreater(min(hud["blue_text"]), 0)
        for stage in ("quiet", "restored"):
            self.assertGreater(PROOF["jade_toggle"][stage]["title_pixels"], 0)
