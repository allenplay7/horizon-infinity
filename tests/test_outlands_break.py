"""Check the recorded Survival CPU break and optional stopped Outlands snapshots."""
from collections import Counter
import json
import os
from pathlib import Path
import re
import unittest

REPORT = json.loads(Path(__file__).with_name("outlands-break.json").read_bytes())
FIXTURE = os.getenv("INFINITY_OUTLANDS_CPU_DIR")
CPU = REPORT["cpu"]["holder"]
LOG = "minecraft:oak_log"
PLANK = "minecraft:oak_planks"
WOOD = {"logs": LOG + "|0|0|", "planks": PLANK + "|0|0|"}
JOB = "ae2_crafting_job"
PHASES = ("base", "paused", "invalid", "held", "returned")
TRAVEL = REPORT["travel"]
RUNNING = REPORT["running_break"]


def read_fixture(name):
    return json.loads((Path(FIXTURE) / (name + ".json")).read_bytes())


def cell_contents(snapshot):
    cells = {}
    for stack in snapshot["drive"]["Items"]:
        data = stack.get("components", {}).get("minecraft:custom_data", {}).get("ae2:cell", {})
        cells[stack["Slot"], stack["id"], stack["count"]] = dict(zip(
            data.get("k", []), data.get("a", []), strict=True
        ))
    return cells


def terminal_wood(capture):
    counts = Counter()
    for slot in capture["screen"]["slots"]:
        if slot["slot"] < 300 or slot.get("item") not in (LOG, PLANK):
            continue
        stored = re.search(r'translate:"gui\.ae2\.horizon\.stored",with:\[(\d+)\]', slot.get("components", ""))
        if stored:
            counts[slot["item"]] += int(stored[1])
    return {"logs": counts[LOG], "planks": counts[PLANK]}


def cell_wood(cells):
    return {material: sum(cell.get(key, 0) for cell in cells.values()) for material, key in WOOD.items()}


def job_wood(snbt):
    counts = {key: int(count) for count, key in re.findall(r'\{count:\s*(\d+)L,\s*key:\s*"([^"]+)"\}', snbt)}
    return {name: counts[key] for name, key in WOOD.items()}


class OutlandsBreakTests(unittest.TestCase):
    def test_report_conserves_the_order_through_the_held_cpu(self):
        setup = REPORT["setup"]
        self.assertEqual(REPORT["ae2"], "0.8.7-preview.12.1+infinity.6")
        self.assertEqual(REPORT["gamemode"], "survival")
        self.assertEqual((setup["tool"], setup["crafting_units"]), ("minecraft:iron_pickaxe", 2))
        self.assertEqual((setup["granted_logs"], setup["requested_planks"]), (64, 256))
        self.assertEqual(REPORT["player_planks"],
                         setup["initial_player_planks"] + setup["withdrawn_storage_planks"]
                         - setup["planks_placed_as_step"])
        self.assertEqual(REPORT["player_planks"], 65)
        self.assertEqual(REPORT["observed"], {
            "after_top_removed": "paused",
            "with_elbow_after_restart": "incomplete",
            "after_elbow_removed": "paused",
            "restarted_with_cpu_item": True,
            "first_replacement_blocked": True,
        })
        paused = REPORT["paused"]
        self.assertEqual(paused, {"logs": 61, "planks": 12, "queued_crafts": 61, "in_flight": 1})
        self.assertEqual(4 * paused["logs"] + paused["planks"], setup["requested_planks"])
        recovered = {"logs": paused["logs"], "planks": paused["planks"]}
        self.assertEqual(REPORT["held_cpu"], {
            "original_job_sequence_preserved": True, "remaining": 0, **recovered,
        })
        empty = {"logs": 0, "planks": 0}
        self.assertEqual(REPORT["storage"], {
            "base": {"logs": 0, "planks": setup["withdrawn_storage_planks"]},
            "before_request": {"logs": setup["granted_logs"], "planks": 0},
            "paused": empty, "invalid": empty, "held": empty, "returned": recovered,
        })

    def test_follow_up_orders_account_for_every_log(self):
        self.assertEqual(TRAVEL["target_ticks_per_second"], [20, 60, 20])
        self.assertIs(TRAVEL["same_paused_job_after_travel"], True)
        self.assertEqual(TRAVEL["forced_chunks"], 0)
        self.assertEqual(TRAVEL["client_loaded"], [True, False, False, True, True])
        self.assertEqual(TRAVEL["server_loaded"], TRAVEL["client_loaded"])
        refund = REPORT["storage"]["returned"]
        self.assertEqual(TRAVEL["withdrawn_refund_planks"], refund["planks"])
        self.assertEqual(TRAVEL["requested_planks"], refund["logs"] * 4)
        self.assertEqual(TRAVEL["paused"], {"logs": 58, "planks": 12})
        self.assertEqual(4 * TRAVEL["paused"]["logs"] + TRAVEL["paused"]["planks"], TRAVEL["requested_planks"])
        self.assertEqual(TRAVEL["stored_after_resume"], {"logs": 0, "planks": 244})
        self.assertEqual(TRAVEL["player_planks_before_withdrawal"], REPORT["player_planks"] + refund["planks"])
        self.assertEqual((RUNNING["granted_logs"], RUNNING["requested_planks"]), (32, 128))
        self.assertEqual(RUNNING["before_mining"], {"logs": 29, "planks": 12})
        held = RUNNING["held_cpu"]
        self.assertEqual(held, {"logs": 28, "planks": 16})
        self.assertEqual(4 * held["logs"] + held["planks"], RUNNING["granted_logs"] * 4)
        self.assertEqual(RUNNING["stored_after_replacement"], held)
        self.assertEqual(RUNNING["player_planks"],
                         TRAVEL["player_planks_before_withdrawal"] + TRAVEL["stored_after_resume"]["planks"])


@unittest.skipUnless(FIXTURE, "requires the stopped Outlands multiblock recovery captures")
class OutlandsBreakFixtureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.disk = {phase: read_fixture(f"break6-{phase}-disk") for phase in PHASES}

    def test_incomplete_shape_kept_the_exact_paused_job(self):
        base, paused, invalid = (self.disk[phase] for phase in ("base", "paused", "invalid"))
        self.assertIsNone(base["top"])
        self.assertNotIn(JOB, base["cpu"])
        self.assertEqual(invalid["cpu"], paused["cpu"])
        self.assertEqual(invalid["top"], paused["top"])
        self.assertEqual(paused["cpu"]["id"], CPU)
        for member, name in (("top", "top_offset"), ("elbow", "elbow_offset")):
            block = invalid[member]
            self.assertEqual(block["id"], "ae2:crafting_unit")
            self.assertEqual([block[axis] - paused["cpu"][axis] for axis in "xyz"], REPORT["cpu"][name])

        job = paused["cpu"][JOB]
        self.assertEqual(job["sequence"], paused["cpu"]["ae2_sequence"])
        self.assertEqual(job["paused"], 1)
        self.assertEqual((job["output"], job["remaining"]), (WOOD["planks"], REPORT["setup"]["requested_planks"]))
        self.assertCountEqual(job["inventory"], [
            {"key": key, "count": REPORT["paused"][material]} for material, key in WOOD.items()
        ])
        task, = job["tasks"]
        self.assertTrue(task["key"].startswith("ae2:crafting_pattern|"))
        self.assertEqual(task["count"], REPORT["paused"]["queued_crafts"])
        self.assertEqual(len(job["work"]), REPORT["paused"]["in_flight"])
        work, = job["work"]
        self.assertEqual(work["pattern"], task["key"])
        self.assertEqual(work["machine"], [paused["assembler"][axis] for axis in "xyz"])
        self.assertEqual(work["until"], paused["assembler"]["ae2_crafting_until"])

    def test_recovered_cpu_item_returned_only_its_job_inventory(self):
        paused, held, returned = (self.disk[phase] for phase in ("paused", "held", "returned"))
        self.assertIsNone(held["cpu"])
        self.assertIsNone(held["elbow"])
        self.assertIsNone(returned["elbow"])
        self.assertEqual(returned["top"], paused["top"])
        self.assertEqual(held["top"], paused["top"])
        self.assertEqual(returned["cpu"]["id"], CPU)
        self.assertNotIn(JOB, returned["cpu"])

        held_player = read_fixture("break6-held-player")
        returned_player = read_fixture("break6-returned-player")
        item, = [stack for stack in held_player if stack["id"] == CPU]
        self.assertEqual(item["count"], 1)
        self.assertEqual([stack for stack in held_player if stack["id"] != CPU], returned_player)
        self.assertEqual(sum(stack["count"] for stack in returned_player if stack["id"] == PLANK),
                         REPORT["player_planks"])
        self.assertFalse(any(stack["id"] == LOG for stack in returned_player))
        carried = item["components"]["minecraft:block_entity_data"]
        job = paused["cpu"][JOB]
        self.assertEqual(carried, {
            "id": CPU,
            JOB: {
                "sequence": job["sequence"], "inventory": job["inventory"], "output": job["output"],
                "remaining": REPORT["held_cpu"]["remaining"], "tasks": [], "work": [],
            },
        })

        other_stock = None
        for phase in PHASES:
            with self.subTest(phase=phase):
                cells = cell_contents(self.disk[phase])
                self.assertEqual(cell_wood(cells), REPORT["storage"][phase])
                rest = {slot: {key: count for key, count in cell.items() if key not in WOOD.values()}
                        for slot, cell in cells.items()}
                if other_stock is None:
                    other_stock = rest
                self.assertEqual(rest, other_stock)
                for block in ("provider", "terminal", "extra"):
                    self.assertEqual(self.disk[phase][block], paused[block])

    def test_client_captures_distinguish_blocked_and_successful_replacement(self):
        job = self.disk["paused"]["cpu"][JOB]
        previous = None
        for phase in ("held", "reopen", "refund"):
            capture = read_fixture(f"filter-W-break6-{phase}")
            self.assertEqual(capture["state"]["gamemode"], REPORT["gamemode"])
            item, = [stack for stack in capture["inventory"]["hotbar"] if stack["item"] == CPU]
            self.assertEqual(item["count"], 1)
            self.assertIn(f"sequence:{job['sequence']}L", item["components"])
            if previous is not None:
                self.assertEqual(item, previous)
            previous = item

        for phase, checkpoint in (("stock", "before_request"), ("refund", "held"), ("return", "returned")):
            capture = read_fixture(f"filter-W-break6-{phase}")
            self.assertEqual(terminal_wood(capture), REPORT["storage"][checkpoint])
            self.assertEqual(capture["inventory"]["counts"][PLANK], REPORT["player_planks"])
            self.assertEqual(capture["inventory"]["counts"].get(CPU, 0), int(phase == "refund"))

        for phase, formed in (("upper", True), ("single", True), ("invalid", False), ("reformed", True)):
            capture = read_fixture(f"filter-W-break6-{phase}")
            state = capture["state"]["looking_at"]["block"]["state"]
            flag = str(formed).lower()
            self.assertIn(f"formed={flag}", state)
            self.assertIn(f"busy={flag}", state)

    def test_unloaded_on_client_and_server_then_resumed_same_order(self):
        captures = [read_fixture(f"break6-trip-{phase}")
                    for phase in ("before", "travel", "away", "back", "idle")]
        self.assertEqual([row["cpu"]["loaded"] for row in captures], TRAVEL["client_loaded"])
        self.assertEqual([bool(row["present"]["chat"]) for row in captures], TRAVEL["server_loaded"])
        self.assertEqual([not row["absent"]["chat"] for row in captures], TRAVEL["server_loaded"])
        for row in captures:
            self.assertEqual(row["forced"]["chat"], ["No force loaded chunks were found in minecraft:overworld"])
            self.assertEqual(row["inventory_player"]["counts"][PLANK], TRAVEL["player_planks_before_withdrawal"])
        before, back, idle = (captures[i] for i in (0, 3, 4))
        for key in ("inventory", "sequence", "paused", "remaining"):
            self.assertEqual(before[key], back[key])
            self.assertIn("Found no elements matching ae2_crafting_job", idle[key]["chat"][0])
        self.assertEqual(job_wood(before["inventory"]["chat"][0]), TRAVEL["paused"])
        self.assertTrue(before["paused"]["chat"][0].endswith(": 1b"))
        self.assertTrue(before["remaining"]["chat"][0].endswith(f": {TRAVEL['requested_planks']}"))
        snapshot = self.check_follow_up_save("tripfinal", TRAVEL["stored_after_resume"],
                                             TRAVEL["player_planks_before_withdrawal"])
        self.assertTrue(before["sequence"]["chat"][0].endswith(f": {snapshot['cpu']['ae2_sequence']}L"))

    def test_running_break_returns_the_later_in_flight_count_once(self):
        active = read_fixture("break6-trip-active")
        self.assertIn("busy=true", active["cpu"]["state"])
        self.assertIn("Found no elements matching ae2_crafting_job.paused", active["paused"]["chat"][0])
        self.assertTrue(active["remaining"]["chat"][0].endswith(f": {RUNNING['requested_planks']}"))
        self.assertEqual(job_wood(active["inventory"]["chat"][0]), RUNNING["before_mining"])
        capture = read_fixture("filter-W-break6-rheld")
        item, = [stack for stack in capture["inventory"]["hotbar"] if stack["item"] == CPU]
        self.assertEqual(item["count"], 1)
        self.assertEqual(capture["state"]["gamemode"], REPORT["gamemode"])
        self.assertEqual(capture["inventory"]["counts"][PLANK], RUNNING["player_planks"])
        data = item["components"]
        self.assertIn('"minecraft:block_entity_data"', data)
        self.assertEqual(job_wood(data), RUNNING["held_cpu"])
        sequence = active["sequence"]["chat"][0].rsplit(": ", 1)[1]
        for field in (f"sequence:{sequence}", "remaining:0", "tasks:[]", "work:[]"):
            self.assertIn(field, data)
        self.check_follow_up_save("running", RUNNING["stored_after_replacement"], RUNNING["player_planks"])

    def check_follow_up_save(self, checkpoint, wood, player_planks):
        snapshot = read_fixture(f"break6-{checkpoint}-disk")
        self.assertEqual(snapshot["cpu"]["id"], CPU)
        self.assertNotIn(JOB, snapshot["cpu"])
        self.assertEqual(cell_wood(cell_contents(snapshot)), wood)
        player = read_fixture(f"break6-{checkpoint}-player")
        self.assertEqual(sum(stack["count"] for stack in player if stack["id"] == PLANK), player_planks)
        self.assertFalse(any(stack["id"] in (CPU, LOG) for stack in player))
        return snapshot

    def test_closed_log_keeps_busy_calls_separate_from_group_stops(self):
        text = (Path(FIXTURE) / "break6a.log").read_text(encoding="utf-8")
        patterns = {
            "jei_ready_runs": r"^wasm mod libjei_horizon\.so: JEI crafting ready:",
            "ae2_busy_calls": r"^wasm mod libae2_horizon\.so export .*its wasm group is busy:",
            "chunk_map_busy_calls": r"^wasm mod libchunkmap\.so export .*its wasm group is busy:",
            "dropped_leave_events": r"^Horizon: conn .*'s leave was dropped;",
            "ae2_or_jei_group_stops": r"^wasm mod lib(?:ae2_horizon|jei_horizon)\.so stopped its group:",
        }
        self.assertEqual({name: len(re.findall(pattern, text, re.M)) for name, pattern in patterns.items()},
                         REPORT["diagnostics"])


if __name__ == "__main__":
    unittest.main()
