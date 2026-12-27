"""Check the Workshop cancel/refund trial and its optional stopped captures."""
from collections import Counter
import json
import os
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
REPORT = json.loads((ROOT / "tests/workshop-return-pause.json").read_bytes())
STATES = REPORT["states"]
TRIAL = REPORT["trial"]
MIGRATION = REPORT["migration"]
WORLD = os.getenv("INFINITY_CPU_CANCEL_WORLD")
CAPTURES = Path(WORLD).parents[1] if WORLD else None
JOB = "ae2_crafting_job"
CELL = "ae2:item_storage_cell_1k"
CPU = "ae2:1k_crafting_storage"


def capture(name):
    return json.loads((CAPTURES / f"ret-{name}.json").read_bytes())


def short_key(key):
    return key.removeprefix("minecraft:").removesuffix("|0|0|")


def held_stock(items):
    return {short_key(item["key"]): item["count"] for item in items}


def cell_stock(text):
    keys = json.loads(re.search(r'\bk:\s*(\[[^\]]*\])', text)[1])
    counts = [int(n) for n in re.findall(r"(\d+)L", re.search(r"\ba:\s*\[L;([^\]]*)\]", text)[1])]
    return dict(zip(map(short_key, keys), counts, strict=True))


def command_job(text):
    original_sequence = int(re.search(r"\bae2_sequence: (\d+)L", text)[1])
    if f"{JOB}:" not in text:
        return original_sequence, None
    inventory = re.search(r"\binventory: (\[[^\]]*\])", text)[1]
    return original_sequence, {
        "sequence": int(re.search(r"\bsequence: (\d+)L", text)[1]),
        "remaining": int(re.search(r"\bremaining: (\d+)", text)[1]),
        "paused": "paused: 1b" in text,
        "output": short_key(re.search(r'\boutput: "([^"]+)"', text)[1]),
        "held": {short_key(key): int(n) for n, key in re.findall(r'count: (\d+)L, key: "([^"]+)"', inventory)},
    }


def occupied(inventory):
    slots = [*inventory["hotbar"], *inventory["main"], *inventory["armor"], inventory["offhand"]]
    return [(item["slot"], item["item"], item["count"]) for item in slots if item.get("item")]


class WorkshopReturnPauseTests(unittest.TestCase):
    def test_trial_matches_reviewed_workshop_build(self):
        target = json.loads((ROOT / "pack/workshop.json").read_bytes())["target"]
        ae2 = json.loads((ROOT / "pack/workshop-terminal.json").read_bytes())["ae2"]
        self.assertEqual(REPORT["horizon"], target["horizon"])
        self.assertEqual(REPORT["game"], target["game"])
        self.assertEqual(REPORT["ae2"], {key: ae2[key] for key in ("version", "sha256")})
        self.assertEqual(TRIAL["gamemode"], "survival")
        self.assertEqual(TRIAL["guests"], 2)
        fixed = json.loads((ROOT / "pack/outlands-controls.json").read_bytes())
        self.assertEqual(MIGRATION["ae2"], {key: fixed[key] for key in ("version", "sha256")})
        self.assertEqual(fixed["patch_base"], REPORT["ae2"]["sha256"])

    def test_repeated_cancel_and_late_pause_preserved_stock(self):
        self.assertEqual(STATES["repeat"]["elapsed"] - STATES["cancelled"]["elapsed"], 165)
        self.assertEqual(STATES["blocked"]["elapsed"] - STATES["restored"]["elapsed"], 216)
        self.assertEqual(sorted({row["elapsed"] for row in STATES.values()}),
                         [row["elapsed"] for row in STATES.values()])
        for pair in REPORT["calls_ms"].values():
            self.assertEqual(min(start for start, _ in pair), 0)
            self.assertLess(max(start for start, _ in pair), min(end for _, end in pair))
        self.assertIs(TRIAL["original_job_sequence_preserved"], True)
        self.assertEqual((STATES["pause"]["remaining"], STATES["detached"]["remaining"]), (8, 8))
        self.assertEqual(TRIAL["order_chests"], 8)
        for name in ("cancelled", "repeat", "late-pause", "rejoin", "restored", "held", "blocked", "stalled"):
            self.assertEqual(STATES[name]["remaining"], 0)
            self.assertIs(STATES[name]["paused"], name not in ("cancelled", "repeat"))
        self.assertEqual(4 * REPORT["held_stock"]["oak_log"] + REPORT["held_stock"]["oak_planks"],
                         4 * STATES["baseline"]["cell"]["oak_log"])
        self.assertIsNone(STATES["manual"]["remaining"])
        self.assertEqual(STATES["manual"]["cell"], Counter(STATES["stalled"]["cell"]) + Counter(REPORT["held_stock"]))

    def test_migration_refunds_same_stock_without_resume(self):
        self.assertEqual(MIGRATION["restored_from"], "blocked")
        self.assertIs(MIGRATION["automatic"], True)
        self.assertEqual(MIGRATION["elapsed_since_blocked"], 354)
        self.assertEqual(MIGRATION["state"], {key: value for key, value in STATES["manual"].items() if key != "elapsed"})


@unittest.skipUnless(CAPTURES, "requires private Workshop cancel/refund captures")
class WorkshopReturnPauseFixtureTests(unittest.TestCase):
    def test_captured_clicks_and_live_inventory_checkpoints(self):
        for phase, timing in REPORT["calls_ms"].items():
            calls = capture(f"calls-{phase}")
            self.assertEqual([row[:2] for row in calls], timing)
            self.assertEqual([row[2] for row in calls], [{"ok": True, "screen": "container"}] * 2)

        base_tick = int(re.search(r"\d+", capture("baseline")["tick"])[0])
        for phase, expected in STATES.items():
            with self.subTest(phase=phase):
                data = capture(phase)
                tick = int(re.search(r"\d+", data["tick"])[0])
                self.assertEqual(tick - base_tick, expected["elapsed"])
                self.assertIn(f'id: "{CPU}"', data["cpu"])
                sequence, job = command_job(data["cpu"])
                if phase == "baseline":
                    previous_sequence = sequence
                else:
                    if phase == "pause":
                        active_sequence = sequence
                        self.assertGreater(active_sequence, previous_sequence)
                    self.assertEqual(sequence, active_sequence)
                if expected["remaining"] is None:
                    self.assertIsNone(job)
                else:
                    self.assertEqual(job, {
                        "sequence": sequence, "remaining": expected["remaining"], "paused": expected["paused"],
                        "output": "chest", "held": REPORT["held_stock"],
                    })
                    if expected["remaining"] == 0:
                        self.assertIn("tasks: []", data["cpu"])
                        self.assertIn("work: []", data["cpu"])

                west = data["players"]["W"]
                detached = expected["cell_location"] == "west"
                if detached:
                    self.assertEqual(data["drive"], "Found no elements matching Items")
                    cell, = [item for item in west["inventory"]["main"] if item.get("item") == CELL]
                    self.assertEqual(cell_stock(cell["components"]), expected["cell"])
                else:
                    self.assertEqual(cell_stock(data["drive"]), expected["cell"])
                    self.assertIn(f'Slot: {TRIAL["drive_slot"]}b, id: "{CELL}"', data["drive"])
                    if phase in ("restored", "held", "blocked"):
                        cell, = [item for item in west["screen"]["slots"] if item.get("item") == CELL]
                        self.assertEqual(cell["slot"], 300 + TRIAL["drive_slot"])
                        self.assertEqual(cell_stock(cell["components"]), expected["cell"])
                for guest, player in data["players"].items():
                    self.assertEqual(player["state"]["gamemode"], TRIAL["gamemode"])
                    self.assertEqual(player["state"]["player"]["xp"]["total"], 0)
                    self.assertIsNone(player["inventory"]["carried"])
                    personal = [(TRIAL["west_inventory_slot"], CELL, 1)] if guest == "W" and detached else []
                    self.assertEqual(occupied(player["inventory"]), personal)

    def test_saved_refund_survives_both_restarts_and_manual_resume(self):
        active_sequence, _ = command_job(capture("late-pause")["cpu"])
        for disk_name, phase in (("held-disk", "late-pause"), ("blocked-disk", "blocked"), ("manual-disk", "manual")):
            with self.subTest(checkpoint=disk_name):
                self.check_saved_network(capture(disk_name), STATES[phase], active_sequence)

    def test_blocked_save_migrates_without_a_resume_click(self):
        blocked = capture(MIGRATION["restored_from"])
        migrated = capture("migrated")
        self.assertEqual(int(re.search(r"\d+", migrated["tick"])[0]) - int(re.search(r"\d+", blocked["tick"])[0]),
                         MIGRATION["elapsed_since_blocked"])
        sequence, saved_job = command_job(blocked["cpu"])
        self.assertEqual((saved_job["sequence"], saved_job["remaining"], saved_job["paused"]), (sequence, 0, True))
        self.assertEqual(command_job(migrated["cpu"]), (sequence, None))
        self.assertEqual(cell_stock(migrated["drive"]), MIGRATION["state"]["cell"])
        for player in migrated["players"].values():
            self.assertEqual(player["state"]["screen"], "playing")
            self.assertFalse(occupied(player["inventory"]))
            self.assertIsNone(player["inventory"]["carried"])
        source = capture("blocked-disk")
        saved = capture("migrated-disk")
        self.check_saved_network(source, STATES[MIGRATION["restored_from"]], sequence)
        self.check_saved_network(saved, MIGRATION["state"], sequence)
        for checkpoint in (source, saved):
            self.assertEqual(set(checkpoint["players"]), {"W", "E"})
        self.assertEqual(source["network"].keys(), saved["network"].keys())
        self.assertEqual({entity["id"] for position, entity in source["network"].items()
                          if entity != saved["network"][position]}, {"ae2:drive", CPU})

    @unittest.skipUnless(WORLD, "Set INFINITY_CPU_CANCEL_WORLD to check the local Workshop logs")
    def test_six_sessions_and_build_change(self):
        old, new = REPORT["ae2"]["version"], MIGRATION["ae2"]["version"]
        migration = f"ae2_horizon was {old} when the world was saved, now {new}"
        self.assertIn(migration, (CAPTURES / "host7.err").read_text("utf-8"))
        for i, (joins, delay) in enumerate(zip(TRIAL["join_counts"], TRIAL["before_first_join_lag_ms"],
                                                 strict=True), 4):
            log = (CAPTURES / f"host{i}.out").read_text("utf-8")
            self.assertEqual(log.count("joined the game"), joins)
            self.assertEqual(joins, 2)
            startup, _, after = log.partition("joined the game")
            self.assertEqual(re.findall(r"Running (\d+)ms or \d+ ticks behind", startup),
                             [] if delay is None else [str(delay)])
            self.assertNotIn("Can't keep up!", after)
            errors = (CAPTURES / f"host{i}.err").read_text("utf-8")
            self.assertNotRegex(errors, r"stopped its group|wasm trap:|panicked at")

    def test_active_pause_is_distinct_from_cancelled_stock(self):
        order = REPORT["next_order"]
        initial = MIGRATION["state"]["cell"]
        self.assertEqual(order["request"], 8)
        held = order["paused"]
        self.assertEqual(held["oak_log"] * 4 + held["oak_planks"], order["request"] * 8)
        self.assertEqual(initial["oak_log"] * 4 + initial["oak_planks"], order["request"] * 8)
        self.assertEqual(order["final"], {"chest": initial["chest"] + order["request"]})

    @unittest.skipUnless(WORLD, "Set INFINITY_CPU_CANCEL_WORLD to verify the paired Workshop session")
    def test_live_order_stays_paused_until_resumed(self):
        order = REPORT["next_order"]
        old = capture("consistent")
        self.assertEqual(cell_stock(old["drive"]), MIGRATION["state"]["cell"])
        previous, idle = command_job(old["cpu"])
        self.assertIsNone(idle)
        sequence, job = command_job(capture("realpause")["cpu"])
        self.assertGreater(sequence, previous)
        self.assertEqual(job, dict(sequence=sequence, remaining=order["request"], paused=True,
                                   output="chest", held=order["paused"]))
        disk = capture("realpause-disk")
        cpu, = [block for block in disk["network"].values() if block["id"] == CPU]
        stored = cpu[JOB]
        self.assertEqual((stored["sequence"], stored["remaining"], stored["paused"]), (sequence, 8, 1))
        self.assertEqual(held_stock(stored["inventory"]), job["held"])
        self.assertTrue(stored["tasks"] and stored["work"])
        for stage in ("realpause", "stillpaused", "finished"):
            record = capture(stage)
            final = stage == "finished"
            self.assertEqual(command_job(record["cpu"]), (sequence, None if final else job))
            self.assertEqual(cell_stock(record["drive"]), order["final"] if final else {"chest": 45})
            for player in record["players"].values():
                self.assertFalse(occupied(player["inventory"]))
                self.assertIsNone(player["inventory"]["carried"])
        self.check_saved_network(capture("finished-disk"),
                                 dict(remaining=None, cell_location="drive", cell=order["final"]), sequence)

    def check_saved_network(self, saved, expected, sequence):
        network = tuple(saved["network"].values())
        cpu, = [entity for entity in network if entity["id"] == CPU]
        drive, = [entity for entity in network if entity["id"] == "ae2:drive"]
        self.assertEqual(cpu["ae2_sequence"], sequence)
        if expected["remaining"] is None:
            self.assertNotIn(JOB, cpu)
        else:
            job = cpu[JOB]
            self.assertEqual((job["sequence"], job["remaining"], job["paused"]), (sequence, 0, 1))
            self.assertEqual(short_key(job["output"]), "chest")
            self.assertEqual((job["tasks"], job["work"]), ([], []))
            self.assertNotIn("pending", job)
            self.assertEqual(held_stock(job["inventory"]), REPORT["held_stock"])
        detached = expected["cell_location"] == "west"
        if detached:
            self.assertFalse(drive.get("Items"))
            stack, = saved["players"]["W"]["Inventory"]
        else:
            stack, = drive["Items"]
        slot = TRIAL["west_inventory_slot"] if detached else TRIAL["drive_slot"]
        self.assertEqual((stack["Slot"], stack["id"], stack["count"]), (slot, CELL, 1))
        cell = stack["components"]["minecraft:custom_data"]["ae2:cell"]
        self.assertEqual(dict(zip(map(short_key, cell["k"]), cell["a"], strict=True)), expected["cell"])
        for guest, player in saved["players"].items():
            self.assertEqual((player["playerGameType"], player["XpTotal"]), (0, 0))
            if guest != "W" or not detached:
                self.assertFalse(player["Inventory"])


if __name__ == "__main__":
    unittest.main()
