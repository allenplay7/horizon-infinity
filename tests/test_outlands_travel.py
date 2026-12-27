"""Check paired Nether progression and split-dimension restart evidence offline."""

from collections import Counter
import json
import os
import re
from pathlib import Path
import unittest


TESTS = Path(__file__).resolve().parent
EVIDENCE = os.getenv("INFINITY_OUTLANDS_CPU_DIR")


def read(path):
    return json.loads(path.read_bytes())


RECEIPT = read(TESTS / "outlands-travel.json")


def live_state(snapshot):
    state = snapshot["state"]
    player = state["player"]
    inv = snapshot["inventory"]
    slots = inv["hotbar"] + inv["main"] + inv["armor"] + [inv["offhand"]]
    return {
        "dimension": state["dimension"],
        "position": player["position"],
        "xp": (player["xp"]["total"], player["xp"]["level"]),
        "health": player["health"],
        "inventory": {row["slot"]: (row["item"], row["count"], json.loads(row.get("components", "{}")))
                      for row in slots if row["item"]},
    }


class OutlandsTravelTests(unittest.TestCase):
    def test_travel_build_uses_the_paired_outlands_controls_trial(self):
        paired = read(TESTS / "outlands-rejoins.json")
        self.assertEqual(RECEIPT["horizon"], paired["horizon"])
        self.assertEqual(RECEIPT["edition"], paired["edition"])
        self.assertEqual(RECEIPT["archives"], paired["archives"])
        versions = {mod: pin["version"] for mod, pin in paired["pins"].items()}
        versions["ae2"] = read(TESTS.parent / "pack/outlands-controls-v6.json")["version"]
        self.assertEqual(RECEIPT["versions"], versions)

    def test_both_guests_earned_the_samples_and_returned(self):
        phase = RECEIPT["checkpoints"].index
        chapters = read(TESTS.parent / "progression" / "chapters.json")["chapters"]
        milestone = RECEIPT["milestone"]
        chapter = next(goal for row in chapters for goal in row["goals"]
                       if "infinity_expedition:" + goal["id"] == milestone["id"])
        self.assertEqual(RECEIPT["milestone"]["xp_reward"], chapter["xp"])
        self.assertEqual(RECEIPT["sample_order"], chapter["items"])
        first, second = RECEIPT["guests"]
        self.assertEqual([guest["dimensions"][phase("pre")] for guest in (first, second)],
                         ["the_nether", "overworld"])
        for guest, result in zip((first, second), ([1, 2], [1, 1]), strict=True):
            dims, samples, xp = guest["dimensions"], guest["samples"], guest["total_xp"]
            self.assertEqual([dims[phase(name)] for name in ("start", "both", "reunited")],
                             ["overworld", "the_nether", "overworld"])
            self.assertEqual(samples[:phase("mined")], [[0, 0]] * phase("mined"))
            self.assertEqual(samples[phase("mined")], [1, 0])
            self.assertEqual(samples[phase("pre"):], [result] * 4)
            self.assertGreaterEqual(xp[phase("pre")] - xp[phase("mined")], chapter["xp"])
            self.assertEqual(xp[phase("pre"):], [xp[phase("pre")]] * 4)


@unittest.skipUnless(EVIDENCE, "requires the stopped paired Nether travel captures")
class OutlandsTravelFixtureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.captures = [
            ({phase: read(Path(EVIDENCE) / f"trip-{side}-{phase}.json") for phase in RECEIPT["checkpoints"]},
             read(Path(EVIDENCE) / f"trip-{side}-split-disk.json"))
            for side in ("W", "E")
        ]

    def test_all_four_sessions_complete_both_indexes(self):
        folder = Path(EVIDENCE)
        recorded = RECEIPT["sessions"]
        size = recorded["index_size"]
        sessions = recorded["host_starts"]
        logs = []
        for filename, expected in zip(("aew7.log", "aee6.log"), recorded["host_read_ms"], strict=True):
            text = (folder / filename).read_text("utf-8")
            logs.append(text)
            reads = re.findall(rf"JEI crafting read: {size} recipes, \d+ bytes, host (\d+) ms", text)
            self.assertEqual(list(map(int, reads)), expected)
            self.assertEqual(len(reads), sessions)
            self.assertEqual(text.count(f"JEI crafting ready: {size} recipes,"), sessions)
        for i in range(20, 20 + sessions):
            for suffix in ("log", "out"):
                logs.append((folder / f"aeh{i}.{suffix}").read_text("utf-8"))
        combined = "\n".join(logs)
        self.assertEqual(combined.count("stopped its group"), recorded["stopped_groups"])
        self.assertNotRegex(combined, r"wasm trap:|NotNegotiated")
        lag = re.findall(r"Running (\d+)ms or \d+ ticks behind", combined)
        self.assertEqual(list(map(int, lag)), recorded["host_lag_ms"])

    def test_samples_and_advancement_are_individual(self):
        milestone = RECEIPT["milestone"]
        for guest, (captures, disk) in zip(RECEIPT["guests"], self.captures, strict=True):
            self.assertNotIn(milestone["id"], disk["before"])
            advancement = disk["advancements"][milestone["id"]]
            self.assertTrue(advancement["done"])
            self.assertEqual(set(advancement["criteria"]), {milestone["criterion"]})
            self.assertTrue(disk["advancements"]["minecraft:nether/obtain_blaze_rod"]["done"])
            start = Counter(captures["start"]["inventory"]["counts"])
            equipped = Counter(captures["equipped"]["inventory"]["counts"])
            self.assertEqual(equipped, start + Counter({
                "minecraft:iron_pickaxe": 1, "minecraft:diamond_sword": 1, "minecraft:bread": 4,
            }))
            effects = captures["firstrod"]["state"]["player"]["effects"]
            self.assertEqual({effect["id"] for effect in effects},
                             {"resistance", "fire_resistance", "night_vision", "strength"})
            for index, (phase, sample) in enumerate(captures.items()):
                with self.subTest(phase=phase):
                    self.assertEqual(sample["state"]["gamemode"], "survival")
                    self.assertIsNone(sample["state"]["menu"])
                    self.assertIsNone(sample["inventory"]["carried"])
                    counts = sample["inventory"]["counts"]
                    self.assertEqual([counts.get(item, 0) for item in RECEIPT["sample_order"]],
                                     guest["samples"][index])
                    self.assertEqual(sample["state"]["dimension"], "minecraft:" + guest["dimensions"][index])
                    self.assertEqual(sample["state"]["player"]["xp"]["total"], guest["total_xp"][index])

    def test_restart_preserves_position_xp_slot_components_and_look_targets(self):
        for guest, (captures, disk) in zip(RECEIPT["guests"], self.captures, strict=True):
            saved = {
                "dimension": disk["Dimension"],
                "position": disk["Pos"],
                "xp": (disk["XpTotal"], disk["XpLevel"]),
                "health": disk["Health"],
                "inventory": {row["Slot"]: (row["id"], row["count"], row.get("components", {}))
                              for row in disk["Inventory"]},
            }
            self.assertEqual(disk["playerGameType"], 0)
            checkpoint = guest["split_restart"]
            self.assertEqual(len(saved["inventory"]), checkpoint["occupied_slots"])
            totals = Counter()
            for item, count, _ in saved["inventory"].values():
                totals[item] += count
            self.assertEqual(totals.total(), checkpoint["items"])
            for phase in ("pre", "post", "relook"):
                with self.subTest(phase=phase):
                    sample = captures[phase]
                    self.assertEqual(live_state(sample), saved)
                    self.assertEqual(sample["inventory"]["counts"], dict(totals))
                    state = sample["state"]
                    self.assertEqual(state["player"]["block_pos"], checkpoint["block_position"])
                    block = state["looking_at"]["block"]
                    self.assertTrue(block["loaded"])
                    self.assertEqual({"block": block["block"], "position": block["pos"]}, checkpoint["target"])
            reunited = live_state(captures["reunited"])
            self.assertEqual(reunited["inventory"], saved["inventory"])
            self.assertEqual(reunited["xp"], saved["xp"])


if __name__ == "__main__":
    unittest.main()
