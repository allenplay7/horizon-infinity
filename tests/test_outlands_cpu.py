"""Recorded Outlands CPU recovery and optional checks of the stopped private fixtures."""
from collections import Counter
import json
import os
from pathlib import Path
import re
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "integrations/materials"))
from horizon_chunks import _inflate, _NBT, _read_bounded, block_entities, chunk_at

REPORT = json.loads((ROOT / "tests/outlands-cpu.json").read_bytes())
PAIR = REPORT["paired_restart"]
FIXTURE = os.getenv("INFINITY_OUTLANDS_CPU_DIR")
LOG = "minecraft:oak_log"
PLANKS = "minecraft:oak_planks"
TABLE = "minecraft:crafting_table"
JOB = "ae2_crafting_job"
SEQUENCE = "ae2_sequence"
CPU_POS = (162, 29, 174)
DRIVE_POS = (163, 29, 174)
PROVIDER_POS = (162, 29, 173)
ASSEMBLER_POS = (161, 29, 173)
TERMINAL_POS = (161, 29, 174)


def stored_items(drive):
    counts = Counter()
    for stack in drive["Items"]:
        cell = stack.get("components", {}).get("minecraft:custom_data", {}).get("ae2:cell")
        if cell is not None:
            counts.update(dict(zip(cell["k"], cell["a"], strict=True)))
    return counts


def saved_player_stock(world):
    player_file, = (world / "players/data").glob("*.dat")
    player = _NBT(_inflate(_read_bounded(player_file), 1)).root()
    counts = Counter()
    for stack in player["Inventory"]:
        counts[stack["id"]] += stack["count"]
    return counts


class OutlandsCpuTests(unittest.TestCase):
    def test_cancel_without_cells_balances_the_order(self):
        spec = REPORT["cancel_without_cells"]
        held = spec["held_after_cancel"]
        self.assertEqual(spec["logs_supplied"] * 4, spec["requested_planks"])
        self.assertEqual(held[LOG] * 4 + held[PLANKS], spec["requested_planks"])
        self.assertEqual(spec["paused_at"], held[PLANKS])
        self.assertEqual(spec["remaining_work"], 0)
        self.assertIn(spec["restored_first"], spec["removed_cells"])
        self.assertEqual(held, spec["stored_after_restart"])
        self.assertIsNone(spec["job_after_return"])

    def test_type_limit_blocks_then_accepts_each_return_once(self):
        case = REPORT["cancel_at_type_limit"]
        original = REPORT["cancel_without_cells"]
        self.assertEqual(case["input_logs"], original["stored_after_restart"][LOG])
        self.assertEqual(case["player_planks"], original["player_planks"] + original["stored_after_restart"][PLANKS])
        self.assertEqual(case["input_logs"] * 4, case["requested_planks"])
        self.assertEqual(case["starting_types"] + case["added_types"], case["limit"])
        self.assertEqual([step["cell_items"] for step in case["saves"]], [161, 164, 193])
        for n, step in enumerate(case["saves"]):
            self.assertEqual(step["cpu_logs"] + step["cell_logs"], 30)
            self.assertEqual(step["cpu_planks"] + step["cell_planks"], 4)
            self.assertEqual(step["cell_types"], case["limit"])
            self.assertEqual(bool(step["cpu_logs"] or step["cpu_planks"]), n < 2)
            self.assertEqual((step["cell_logs"], step["cell_planks"]), [(0, 0), (0, 4), (30, 4)][n])

    def test_cancel_at_byte_limit_never_spends_the_same_space_twice(self):
        case = REPORT["cancel_at_byte_limit"]
        self.assertEqual(case["requested_planks"], case["input_logs"] * 4)
        self.assertEqual(len(case["saves"]), 4)
        for i, step in enumerate(case["saves"]):
            held = step["cpu_logs"] + step["cpu_planks"]
            self.assertEqual(step["cell_logs"] + step["cpu_logs"], case["input_logs"] - 1)
            self.assertEqual(step["cell_planks"] + step["cpu_planks"], 4)
            self.assertEqual(step["items"] + 64 * i + held, 4287 + 33)
            room = (case["cell_bytes"] - case["bytes_per_type"] * step["types"]) * case["items_per_byte"]
            self.assertGreaterEqual(room, step["items"])
            self.assertEqual(room - step["items"], [1, 0, 61, 32][i])
            self.assertEqual(step["cell_planks"], [0, 1, 4, 4][i])
            self.assertEqual(step["cell_logs"], [0, 0, 0, 29][i])

    def test_reviewed_versions(self):
        outlands = json.loads((ROOT / "pack/outlands.json").read_bytes())
        stock = json.loads((ROOT / "pack/pack.lock.json").read_bytes())["ae2_horizon"]
        repair = json.loads((ROOT / "pack/workshop-terminal.json").read_bytes())["ae2"]
        jei = json.loads((ROOT / "pack/jei-batches.json").read_bytes())
        self.assertEqual(REPORT["game"], outlands["game"])
        self.assertEqual(REPORT["horizon"], outlands["horizon"])
        self.assertEqual(REPORT["horizon"], jei["horizon"])
        self.assertEqual(REPORT["interrupted"]["ae2"], stock["version"])
        self.assertEqual(repair["original"], stock["sha256"])
        self.assertEqual(REPORT["recovered"]["ae2"], repair["version"])
        self.assertEqual(REPORT["repeat"]["ae2"], repair["version"])
        self.assertEqual(REPORT["recovered"]["jei"], REPORT["interrupted"]["jei"])
        self.assertIn(REPORT["interrupted"]["jei"], {build["version"] for build in jei["legacy"]})
        self.assertEqual(REPORT["repeat"]["jei"], jei["version"])

    def test_interrupted_order_and_one_recovery(self):
        order = REPORT["order"]
        self.assertEqual(order, {"output": PLANKS, "count": 64, "input_logs": 16})
        interrupted = REPORT["interrupted"]
        self.assertEqual(interrupted["job"], {
            "held_logs": 11, "held_planks": 20, "queued_crafts": 11, "in_flight": 1, "paused": False,
        })
        self.assertEqual(interrupted["stored_planks"], 0)
        self.assertEqual(interrupted["player_planks"], 2)
        self.assertEqual(interrupted["player_tables"], 0)
        job = interrupted["job"]
        # In-flight work is one of the eleven queued crafts.
        self.assertEqual(job["queued_crafts"], job["held_logs"])
        self.assertEqual(job["held_logs"] * 4 + job["held_planks"], order["count"])
        recovered = REPORT["recovered"]
        self.assertIsNone(recovered["job"])
        self.assertIs(recovered["original_job_sequence_preserved"], True)
        self.assertEqual(recovered["stored_planks"], order["count"])
        self.assertEqual(recovered["player_planks"], interrupted["player_planks"])
        self.assertEqual(recovered["player_tables"], interrupted["player_tables"])

    def test_repeat_accounts_for_the_transferred_recipe(self):
        repeat = REPORT["repeat"]
        self.assertIsNone(repeat["job"])
        self.assertIs(repeat["original_job_sequence_preserved"], True)
        self.assertEqual(repeat["observed_actions"], [
            "transfer_crafting_table_recipe", "take_one_crafting_table", "clear_crafting_grid",
        ])
        self.assertEqual((repeat["stored_planks"], repeat["player_planks"], repeat["player_tables"]),
                         (60, 2, 1))
        recovered = REPORT["recovered"]
        self.assertEqual(repeat["stored_planks"] + repeat["player_tables"] * 4,
                         recovered["stored_planks"])
        self.assertEqual(repeat["player_planks"], recovered["player_planks"])

    def test_only_stock_ae2_hit_the_hook_deadline(self):
        for name, stops, budget, busy in (
            ("interrupted", 1, 100, 1),
            ("recovered", 0, None, 0),
            ("repeat", 0, None, 1),
        ):
            with self.subTest(checkpoint=name):
                self.assertEqual(REPORT[name]["log"], {
                    "ae2_group_stops": stops, "ae2_hook_budget_ms": budget, "ae2_busy_calls": busy,
                    "jei_group_stops": 0, "jei_recipes_ready": 5588,
                })

    def test_paired_pause_survives_restart(self):
        self.assertEqual(PAIR["server_packages"], 55)
        self.assertEqual(PAIR["client_packages"], {"west": 70, "east": 70})
        self.assertEqual(PAIR["order"], {
            "cpu": "ae2:4k_crafting_storage", "plan_bytes": 400, "requested_planks": 256,
        })
        self.assertEqual(PAIR["paused_by"], "east")
        paused = PAIR["paused_save"]
        self.assertEqual(paused, {
            "held_logs": 58, "held_planks": 24, "queued_crafts": 58, "in_flight": 1, "stored_planks": 0,
        })
        expected_view = {"paused": True, "crafted_planks": paused["held_planks"]}
        self.assertEqual(PAIR["observed_cpu_views"], {
            "before_stop": {"west": expected_view, "east": expected_view},
            "after_restart": {"west": expected_view, "east": expected_view},
        })
        self.assertEqual(PAIR["granted_logs"], 64)
        self.assertEqual(paused["held_logs"] * 4 + paused["held_planks"], PAIR["granted_logs"] * 4)
        self.assertEqual(PAIR["granted_logs"] * 4, PAIR["order"]["requested_planks"])

    def test_paired_resume_stores_the_order_once(self):
        completed = PAIR["completed_save"]
        self.assertEqual(PAIR["resumed_by"], "west")
        self.assertEqual(PAIR["ticks_per_second"], [20, 60, 20])
        self.assertIs(completed["original_job_sequence_preserved"], True)
        self.assertIsNone(completed["job"])
        self.assertEqual(completed["stored_planks"], PAIR["order"]["requested_planks"])
        self.assertEqual(PAIR["observed_terminal_planks"],
                         {"west": completed["stored_planks"], "east": completed["stored_planks"]})
        self.assertEqual(PAIR["existing_planks_withdrawn_by_west"], 60)
        inventories = {"west": PAIR["existing_planks_withdrawn_by_west"], "east": 0}
        self.assertEqual(PAIR["player_planks"], {"before_stop": inventories, "after_resume": inventories})


@unittest.skipUnless(FIXTURE, "requires the stopped Outlands CPU recovery fixtures")
class OutlandsCpuFixtureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture = Path(FIXTURE)
        cls.stock_world = cls.fixture / "camp/saves/InfinityFast"
        cls.repaired_world = cls.fixture / "fastfix/saves/InfinityFast"
        cls.stock = block_entities(chunk_at(cls.stock_world, "minecraft:overworld", (10, 10)))
        cls.repaired = block_entities(chunk_at(cls.repaired_world, "minecraft:overworld", (10, 10)))

    def test_cancel_survives_restart_with_both_cells_removed(self):
        def snapshot(label):
            return json.loads((self.fixture / f"paircpu-{label}.json").read_bytes())

        spec = REPORT["cancel_without_cells"]
        blocked, returned = snapshot("blocked"), snapshot("returned")
        self.assertFalse(blocked["drive"].get("Items"))
        job = blocked["cpu"][JOB]
        self.assertEqual(job["remaining"], 0)
        self.assertEqual(job["tasks"], [])
        self.assertEqual(job["work"], [])
        self.assertEqual(job["sequence"], returned["cpu"][SEQUENCE])
        self.assertNotIn(JOB, returned["cpu"])
        self.assertCountEqual(job["inventory"], [
            {"key": name + "|0|0|", "count": count} for name, count in spec["held_after_cancel"].items()
        ])
        self.assertEqual([i["id"] for i in returned["drive"]["Items"]], spec["removed_cells"])
        expected = stored_items(snapshot("done")["drive"])
        self.assertEqual(expected.pop(PLANKS + "|0|0|"), 256)
        expected.update({key + "|0|0|": n for key, n in spec["stored_after_restart"].items()})
        self.assertEqual(stored_items(returned["drive"]), expected)
        for label in ("blocked", "returned"):
            self.assertEqual(snapshot("W-" + label)["inventory"]["counts"], {PLANKS: spec["player_planks"]})
            self.assertEqual(snapshot("E-" + label)["inventory"]["counts"],
                             dict.fromkeys(spec["removed_cells"], 1) if label == "blocked" else {})

    def test_partial_returns_preserve_every_existing_type_and_both_inventories(self):
        case = REPORT["cancel_at_type_limit"]

        def load(label):
            return json.loads((self.fixture / f"paircpu-{label}.json").read_bytes())

        sequence = None
        stock = None
        guest = {"ae2:item_storage_cell_16k": 1}
        for label, step, removed in zip(("at-limit", "one-slot", "two-slots"), case["saves"],
                                         (None, "minecraft:black_concrete", "minecraft:black_terracotta"),
                                         strict=True):
            snapshot = load(label)
            cpu = snapshot["cpu"]
            if sequence is None:
                sequence = cpu[SEQUENCE]
            self.assertEqual(cpu[SEQUENCE], sequence)
            held = {LOG: step["cpu_logs"], PLANKS: step["cpu_planks"]}
            if any(held.values()):
                job = cpu[JOB]
                self.assertEqual((job["remaining"], job["tasks"], job["work"]), (0, [], []))
                self.assertEqual(job["sequence"], sequence)
                self.assertCountEqual(job["inventory"], [
                    {"key": key + "|0|0|", "count": amount} for key, amount in held.items() if amount
                ])
            else:
                self.assertNotIn(JOB, cpu)
            drive = snapshot["drive"]
            self.assertEqual([cell["id"] for cell in drive["Items"]], ["ae2:item_storage_cell_1k"])
            active = stored_items(drive)
            self.assertEqual((len(active), active.total()), (step["cell_types"], step["cell_items"]))
            self.assertEqual(active.pop(LOG + "|0|0|", 0), step["cell_logs"])
            self.assertEqual(active.pop(PLANKS + "|0|0|", 0), step["cell_planks"])
            if stock is None:
                stock = active.copy()
            if removed:
                self.assertEqual(stock.pop(removed + "|0|0|"), 1)
                guest[removed] = 1
            self.assertEqual(active, stock)
            self.assertEqual(load("W-" + label)["inventory"]["counts"], {PLANKS: case["player_planks"]})
            self.assertEqual(load("E-" + label)["inventory"]["counts"], guest)

    def test_partial_stack_returns_match_four_stopped_snapshots(self):
        case = REPORT["cancel_at_byte_limit"]

        def load(label):
            return json.loads((self.fixture / f"paircpu-{label}.json").read_bytes())

        stone = "minecraft:cobblestone"
        before = stored_items(load("two-slots")["drive"])
        self.assertEqual(before.pop(LOG + "|0|0|"), case["input_logs"])
        self.assertEqual(before.pop(PLANKS + "|0|0|"), 4)
        before[stone + "|0|0|"] += case["supplied_cobblestone"]
        sequence = load("byte-zero")["cpu"][SEQUENCE]
        for i, label in enumerate(("byte-zero", "byte-one", "byte-two", "byte-three")):
            step = case["saves"][i]
            data = load(label)
            cpu = data["cpu"]
            self.assertEqual(cpu[SEQUENCE], sequence)
            if i < 3:
                job = cpu[JOB]
                self.assertEqual(job["sequence"], sequence)
                self.assertEqual((job["remaining"], job["tasks"], job["work"]), (0, [], []))
                self.assertCountEqual(job["inventory"], [
                    {"key": key + "|0|0|", "count": step[field]}
                    for key, field in ((LOG, "cpu_logs"), (PLANKS, "cpu_planks")) if step[field]
                ])
            else:
                self.assertNotIn(JOB, cpu)
            cell = stored_items(data["drive"])
            self.assertEqual((len(cell), cell.total()), (step["types"], step["items"]))
            expected = before.copy()
            expected[stone + "|0|0|"] -= 64 * i
            expected[LOG + "|0|0|"] = step["cell_logs"]
            expected[PLANKS + "|0|0|"] = step["cell_planks"]
            self.assertEqual(cell, +expected)
            inventory = load("W-" + label)["inventory"]
            self.assertIsNone(inventory["carried"])
            self.assertEqual(inventory["counts"], {PLANKS: case["player_planks"]} | ({stone: 64 * i} if i else {}))

    def test_closed_saves_show_the_same_order_recover(self):
        stock_cpu = self.stock[CPU_POS]
        repaired_cpu = self.repaired[CPU_POS]
        self.assertEqual(stock_cpu["id"], "ae2:4k_crafting_storage")
        self.assertEqual(repaired_cpu["id"], stock_cpu["id"])
        job = stock_cpu[JOB]
        self.assertEqual(job["output"], REPORT["order"]["output"] + "|0|0|")
        self.assertEqual(job["remaining"], REPORT["order"]["count"])
        held = REPORT["interrupted"]["job"]
        self.assertCountEqual(job["inventory"], [
            {"key": LOG + "|0|0|", "count": held["held_logs"]},
            {"key": PLANKS + "|0|0|", "count": held["held_planks"]},
        ])
        task, = job["tasks"]
        self.assertTrue(task["key"].startswith("ae2:crafting_pattern|"))
        self.assertEqual(task["count"], held["queued_crafts"])
        self.assertEqual(len(job["work"]), held["in_flight"])
        self.assertEqual(bool(job.get("paused")), held["paused"])
        assembler = self.stock[ASSEMBLER_POS]
        work, = job["work"]
        self.assertEqual(work["pattern"], task["key"])
        self.assertEqual(tuple(work["machine"]), ASSEMBLER_POS)
        self.assertEqual(work["until"], assembler["ae2_crafting_until"])
        self.assertEqual(tuple(assembler["ae2_crafting_cpu"]), CPU_POS)
        self.assertEqual(stock_cpu[SEQUENCE], job["sequence"])
        self.assertEqual(repaired_cpu[SEQUENCE], job["sequence"])
        self.assertNotIn(JOB, repaired_cpu)

    def test_closed_saves_preserve_storage_pattern_and_player_stock(self):
        for name, world, entities in (
            ("interrupted", self.stock_world, self.stock),
            ("recovered", self.repaired_world, self.repaired),
        ):
            with self.subTest(checkpoint=name):
                drive = entities[DRIVE_POS]
                self.assertEqual(drive["id"], "ae2:drive")
                self.assertCountEqual([
                    (stack["Slot"], stack["id"], stack["count"]) for stack in drive["Items"]
                ], [(0, "ae2:item_storage_cell_1k", 1), (1, "ae2:item_storage_cell_16k", 1)])
                cell = stored_items(drive)
                self.assertEqual(cell[PLANKS + "|0|0|"], REPORT[name]["stored_planks"])
                self.assertEqual(cell[LOG + "|0|0|"], 0)
                self.assertEqual(cell[TABLE + "|0|0|"], 0)
                patterns = entities[PROVIDER_POS]["Items"]
                stack, = patterns
                self.assertEqual((stack["Slot"], stack["id"], stack["count"]),
                                 (0, "ae2:crafting_pattern", 1))
                pattern = stack["components"]["minecraft:custom_data"]["ae2_pattern"]
                self.assertEqual(pattern["recipe"], PLANKS)
                self.assertEqual(pattern["grid"], [{"count": 1, "id": LOG}] + [{}] * 8)
                self.assertFalse(entities[ASSEMBLER_POS].get("Items"))
                self.assertFalse(entities[TERMINAL_POS].get("Items"))
                inventory = saved_player_stock(world)
                self.assertEqual(inventory[PLANKS], REPORT[name]["player_planks"])
                self.assertEqual(inventory[TABLE], REPORT[name]["player_tables"])

        stock = stored_items(self.stock[DRIVE_POS])
        repaired = stored_items(self.repaired[DRIVE_POS])
        stock[PLANKS + "|0|0|"] += REPORT["order"]["count"]
        self.assertEqual(repaired, stock)

    def test_repeat_receipts_match_the_repaired_save(self):
        saved = json.loads((self.fixture / "fix2-saved.json").read_bytes())
        finish = json.loads((self.fixture / "fix2-finish.json").read_bytes())
        repeat = REPORT["repeat"]
        self.assertEqual(saved["cpu"]["id"], self.repaired[CPU_POS]["id"])
        self.assertEqual(saved["cpu"][SEQUENCE], self.stock[CPU_POS][SEQUENCE])
        self.assertNotIn(JOB, saved["cpu"])
        self.assertEqual(saved["provider"]["Items"], self.repaired[PROVIDER_POS]["Items"])
        cell = stored_items(saved["drive"])
        self.assertEqual(cell[PLANKS + "|0|0|"], repeat["stored_planks"])
        recovered = stored_items(self.repaired[DRIVE_POS])
        recovered[PLANKS + "|0|0|"] -= repeat["player_tables"] * 4
        self.assertEqual(cell, recovered)
        self.assertEqual(finish["state"]["gamemode"], "survival")
        self.assertIsNone(finish["state"]["menu"])
        self.assertIsNone(finish["inventory"]["carried"])
        self.assertEqual(finish["inventory"]["counts"][PLANKS], repeat["player_planks"])
        self.assertEqual(finish["inventory"]["counts"][TABLE], repeat["player_tables"])

    def test_private_logs_match_compiled_diagnostics(self):
        for checkpoint, file in (("interrupted", "fast2.log"), ("recovered", "fix1.log"),
                                 ("repeat", "fix2.log")):
            with self.subTest(checkpoint=checkpoint):
                text = (self.fixture / file).read_text(encoding="utf-8")
                expected = REPORT[checkpoint]["log"]
                ae2_stops = re.findall(r"^wasm mod libae2_horizon\.so stopped its group:.*", text, re.M)
                self.assertEqual(len(ae2_stops), expected["ae2_group_stops"])
                if ae2_stops:
                    self.assertIn(f"active epoch budget {expected['ae2_hook_budget_ms']}: epoch deadline",
                                  ae2_stops[0])
                    self.assertIn("wasm trap: interrupt", text)
                self.assertEqual(len(re.findall(
                    r"^wasm mod libae2_horizon\.so export .*its wasm group is busy:", text, re.M
                )), expected["ae2_busy_calls"])
                self.assertEqual(len(re.findall(
                    r"^wasm mod libjei_horizon\.so stopped its group:", text, re.M
                )), expected["jei_group_stops"])
                self.assertIn(f"JEI crafting ready: {expected['jei_recipes_ready']} recipes,", text)
                for key in ("ae2", "jei"):
                    before = REPORT["interrupted"][key]
                    after = REPORT[checkpoint][key]
                    if before != after:
                        self.assertIn(f"mod {key}_horizon was {before} when the world was saved, now {after}", text)


@unittest.skipUnless(FIXTURE, "requires the stopped two-guest Outlands CPU snapshots")
class OutlandsCpuPairFixtureTests(unittest.TestCase):
    def test_paused_and_completed_server_snapshots(self):
        fixture = Path(FIXTURE)
        pause = json.loads((fixture / "paircpu-paused.json").read_bytes())
        done = json.loads((fixture / "paircpu-done.json").read_bytes())
        paused_cpu = pause["cpu"]
        done_cpu = done["cpu"]
        self.assertEqual(paused_cpu["id"], PAIR["order"]["cpu"])
        self.assertEqual(done_cpu["id"], paused_cpu["id"])
        job = paused_cpu[JOB]
        expected = PAIR["paused_save"]
        self.assertEqual(job["paused"], 1)
        self.assertEqual(job["output"], PLANKS + "|0|0|")
        self.assertEqual(job["remaining"], PAIR["order"]["requested_planks"])
        self.assertCountEqual(job["inventory"], [
            {"key": LOG + "|0|0|", "count": expected["held_logs"]},
            {"key": PLANKS + "|0|0|", "count": expected["held_planks"]},
        ])
        task, = job["tasks"]
        self.assertTrue(task["key"].startswith("ae2:crafting_pattern|"))
        self.assertEqual(task["count"], expected["queued_crafts"])
        self.assertEqual(len(job["work"]), expected["in_flight"])
        work, = job["work"]
        self.assertEqual(work["pattern"], task["key"])
        self.assertEqual(tuple(work["machine"]), ASSEMBLER_POS)
        self.assertEqual(work["until"], pause["assembler"]["ae2_crafting_until"])
        self.assertEqual(tuple(pause["assembler"]["ae2_crafting_cpu"]), CPU_POS)
        self.assertEqual(paused_cpu[SEQUENCE], job["sequence"])
        self.assertEqual(done_cpu[SEQUENCE], job["sequence"])
        self.assertNotIn(JOB, done_cpu)
        self.assertEqual(done["provider"], pause["provider"])
        held_cell = stored_items(pause["drive"])
        done_cell = stored_items(done["drive"])
        self.assertEqual(held_cell[PLANKS + "|0|0|"], expected["stored_planks"])
        self.assertEqual(held_cell[LOG + "|0|0|"], 0)
        self.assertEqual(done_cell[PLANKS + "|0|0|"], PAIR["completed_save"]["stored_planks"])
        held_cell[PLANKS + "|0|0|"] += PAIR["order"]["requested_planks"]
        self.assertEqual(done_cell, held_cell)

    def test_guest_inventory_snapshots(self):
        fixture = Path(FIXTURE)
        for phase, label in (("before_stop", "before"), ("after_resume", "after")):
            for guest, prefix in (("west", "W"), ("east", "E")):
                with self.subTest(phase=phase, guest=guest):
                    sample = json.loads((fixture / f"paircpu-{prefix}-{label}.json").read_bytes())
                    inventory = sample["inventory"]
                    self.assertEqual(sample["state"]["gamemode"], "survival")
                    self.assertIsNone(inventory["carried"])
                    self.assertEqual(inventory["counts"].get(PLANKS, 0), PAIR["player_planks"][phase][guest])
                    self.assertEqual(inventory["counts"].get(LOG, 0), 0)


if __name__ == "__main__":
    unittest.main()
