"""Check the paired Outlands filter and CPU persistence evidence."""

from collections import Counter
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import unittest


TESTS = Path(__file__).resolve().parent
ROOT = TESTS.parent
LOG = "minecraft:oak_log"
PLANKS = "minecraft:oak_planks"
COBBLE = "minecraft:cobblestone"
TABLE = "minecraft:crafting_table"
CONCRETE = "minecraft:black_concrete"
CELL_1K = "ae2:item_storage_cell_1k"
CELL_16K = "ae2:item_storage_cell_16k"
JOB = "ae2_crafting_job"


def read(path):
    return json.loads(path.read_bytes())


def item_key(item):
    return item + "|0|0|"


def stored_items(snapshot):
    counts = Counter()
    for cell in snapshot["drive"].get("Items", []):
        data = cell.get("components", {}).get("minecraft:custom_data", {}).get("ae2:cell")
        if data:
            counts.update(dict(zip(data["k"], data["a"], strict=True)))
    return counts


def saved_state(snapshot):
    cells = snapshot["drive"]["Items"]
    filters = {}
    for cell in cells:
        custom = cell.get("components", {}).get("minecraft:custom_data", {})
        accepted = custom.get("ae2:cell_config", {}).get("filters", [])
        filters[cell["id"]] = [key.split("|", 1)[0] for key in accepted if key]
    job = snapshot["cpu"].get(JOB)
    stored = stored_items(snapshot)
    return {
        "cells_and_filters": filters,
        "stored_logs": stored[item_key(LOG)],
        "stored_planks": stored[item_key(PLANKS)],
        "cpu_job": None if job is None else {
            "remaining": job["remaining"],
            "queued_tasks": len(job["tasks"]),
            "active_work": len(job["work"]),
            "held_items": {row["key"].split("|", 1)[0]: row["count"] for row in job["inventory"]},
        },
    }


def visible_filtered_cell(snapshot):
    cell, = [entry for entry in snapshot["screen"]["slots"]
             if entry["slot"] >= 300 and entry["item"] == CELL_16K]
    components = cell["components"]
    filters = json.loads(re.search(r'filters:(\[[^\]]*\])', components)[1])
    log_cell = re.search(r'"ae2:cell":\{a:\[L;(\d+)L\],k:\["minecraft:oak_log\|0\|0\|"\]\}', components)
    if log_cell is None and '"ae2:cell":' in components:
        raise ValueError("Unexpected contents in the filtered drive capture")
    return {
        "filters": [key.split("|", 1)[0] for key in filters if key],
        "stored_logs": int(log_cell[1]) if log_cell else 0,
    }


def network_totals(counts):
    unaffected = {key: count for key, count in counts.items() if key not in {item_key(LOG), item_key(PLANKS)}}
    canonical = json.dumps(unaffected, sort_keys=True, separators=(",", ":")).encode()
    return {
        "types": len(counts),
        "items": counts.total(),
        "tracked": {item: counts[item_key(item)] for item in (LOG, PLANKS, COBBLE)},
        "other_types": len(unaffected),
        "other_items": sum(unaffected.values()),
        "other_storage_keys_sha256": sha256(canonical).hexdigest(),
    }


def filter_record(folder):
    def capture(label):
        return read(folder / f"filter-{label}.json")

    def player(label, item):
        return capture(label)["inventory"]["counts"].get(item, 0)

    checkpoints = ("W-transfer", "W-transfer2", "W-clear", "W-postreload", "W-postreload-clear")
    screens = [capture(label)["screen"] for label in checkpoints]
    blocked, output, released = (capture(label) for label in ("blocked", "output", "released"))
    initial_storage = stored_items(read(folder / "paircpu-byte-three.json"))
    final_storage = stored_items(released)
    if (initial_storage - final_storage != Counter({item_key(LOG): 2})
            or final_storage - initial_storage != Counter({item_key(PLANKS): 4})):
        raise ValueError("Unexpected per-key changes in the original network stock")

    logs = [(folder / filename).read_text(encoding="utf-8") for filename in ("aew4.log", "aee3.log", "aeh13.log")]
    joined_logs = "\n".join([*logs, (folder / "aeh13.out").read_text(encoding="utf-8")])
    warning = re.search(r"(\d+)ms or (\d+) ticks behind", joined_logs)
    return {
        "crafting_table_transfer": {
            "checkpoints": ["first_attempt", "retry", "clear", "transfer_after_reload", "clear_after_reload"],
            "grid_planks": [
                sum(entry["count"] for entry in screen["slots"]
                    if 336 <= entry["slot"] < 345 and entry["item"] == PLANKS)
                for screen in screens],
            "table_preview": [
                sum(entry["count"] for entry in screen["slots"] if entry["slot"] == 345 and entry["item"] == TABLE)
                for screen in screens],
            "player_planks": [player(label, PLANKS) for label in checkpoints],
        },
        "cancelled_order": {
            "requested_planks": 116,
            "paused_before_first_log_was_consumed": True,
            "blocked_save": saved_state(blocked),
            "cell_after_reload": visible_filtered_cell(capture("E-rejoin1")),
            "rejected_cobblestone_shift_click": {
                "guest_counts": [player(label, COBBLE) for label in ("W-only16", "W-rejected")],
            },
            "after_adding_oak_log_filter": visible_filtered_cell(capture("E-accepted")),
        },
        "completed_order": {
            "requested_planks": 8,
            "blocked_output_save": saved_state(output),
            "cell_after_reload": visible_filtered_cell(capture("E-still27")),
            "released_save": saved_state(released),
            "original_order_sequence_preserved": output["cpu"][JOB]["sequence"] == released["cpu"]["ae2_sequence"],
        },
        "conservation": {
            "network_before": network_totals(initial_storage),
            "network_after": network_totals(final_storage),
            "crafting_guest_planks": [player(label, PLANKS) for label in ("W-fresh", "W-plan", "W-released")],
            "crafting_guest_cobblestone": [player(label, COBBLE) for label in ("W-fresh", "W-released")],
            "supplied_filter_sample_oak_logs": [
                player(label, LOG) for label in ("E-rejoin1", "E-allowed", "E-released")],
        },
        "diagnostics": {
            "host_reload_warning": {"ms_behind": int(warning[1]), "ticks_behind": int(warning[2])},
            "mod_group_stops": joined_logs.count("stopped its group"),
            "wasm_traps": joined_logs.count("wasm trap:"),
            "complete_guest_jei_loads": [text.count("JEI crafting ready: 5588 recipes,") for text in logs[:2]],
        },
    }


class OutlandsFilterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = read(TESTS / "outlands-filters.json")
        cls.observations = cls.report["observations"]

    def test_pins_match_the_reviewed_outlands_build(self):
        ae2 = read(ROOT / "pack/workshop-terminal.json")["ae2"]
        jei = read(ROOT / "pack/jei-batches.json")
        self.assertEqual(self.report["guests"], 2)
        self.assertEqual(self.report["ae2"], ae2["version"])
        self.assertEqual(self.report["jei"], jei["version"])
        self.assertEqual(self.report["horizon"], jei["horizon"])
        self.assertEqual(self.report["game"], jei["game"])

    def test_recipe_transfer_clears_and_works_again_after_reload(self):
        transfer = self.observations["crafting_table_transfer"]
        self.assertEqual(transfer["grid_planks"], [0, 4, 0, 4, 0])
        self.assertEqual(transfer["table_preview"], [0, 1, 0, 1, 0])
        self.assertEqual(transfer["player_planks"], [324] * len(transfer["checkpoints"]))
        diagnostics = self.observations["diagnostics"]
        self.assertEqual(diagnostics["host_reload_warning"], {"ms_behind": 10534, "ticks_behind": 210})
        self.assertEqual((diagnostics["mod_group_stops"], diagnostics["wasm_traps"]), (0, 0))
        self.assertEqual(diagnostics["complete_guest_jei_loads"], [4, 4])

    def test_cancelled_inputs_wait_for_a_compatible_filter(self):
        case = self.observations["cancelled_order"]
        self.assertTrue(case["paused_before_first_log_was_consumed"])
        saved = case["blocked_save"]
        self.assertEqual(saved["cells_and_filters"], {CELL_16K: [CONCRETE]})
        self.assertEqual(saved["cpu_job"], {
            "remaining": 0, "queued_tasks": 0, "active_work": 0, "held_items": {LOG: 29},
        })
        self.assertEqual((saved["stored_logs"], saved["stored_planks"]), (0, 0))
        self.assertEqual(case["requested_planks"], saved["cpu_job"]["held_items"][LOG] * 4)
        self.assertEqual(case["cell_after_reload"], {"filters": [CONCRETE], "stored_logs": 0})
        self.assertEqual(case["rejected_cobblestone_shift_click"]["guest_counts"], [192, 192])
        self.assertEqual(case["after_adding_oak_log_filter"], {
            "filters": [CONCRETE, LOG], "stored_logs": saved["cpu_job"]["held_items"][LOG],
        })

    def test_finished_outputs_wait_for_the_unfiltered_cell(self):
        case = self.observations["completed_order"]
        blocked, released = case["blocked_output_save"], case["released_save"]
        self.assertEqual(blocked["cells_and_filters"], {CELL_16K: [CONCRETE, LOG]})
        self.assertEqual(blocked["cpu_job"], {
            "remaining": 8, "queued_tasks": 0, "active_work": 0, "held_items": {PLANKS: 8},
        })
        self.assertEqual(case["requested_planks"], blocked["cpu_job"]["held_items"][PLANKS])
        self.assertEqual((blocked["stored_logs"], blocked["stored_planks"]), (27, 0))
        self.assertEqual(case["cell_after_reload"], {"filters": [CONCRETE, LOG], "stored_logs": 27})
        self.assertTrue(case["original_order_sequence_preserved"])
        self.assertEqual(released["cells_and_filters"], {CELL_16K: [CONCRETE, LOG], CELL_1K: []})
        self.assertEqual(released["stored_planks"], blocked["cpu_job"]["held_items"][PLANKS])
        self.assertEqual(released["stored_logs"], blocked["stored_logs"])
        self.assertIsNone(released["cpu_job"])

    def test_stock_balances_without_counting_the_supplied_filter_sample(self):
        case = self.observations["conservation"]
        initial, final = case["network_before"], case["network_after"]
        self.assertEqual((initial["types"], final["types"]), (63, 63))
        self.assertEqual((initial["items"], final["items"]), (4128, 4130))
        for key in ("other_types", "other_items", "other_storage_keys_sha256"):
            self.assertEqual(initial[key], final[key])
        for stage in (initial, final):
            self.assertEqual(stage["items"], stage["other_items"] + stage["tracked"][LOG] + stage["tracked"][PLANKS])
        self.assertEqual(initial["tracked"][COBBLE], final["tracked"][COBBLE])
        before, withdrawn, after = case["crafting_guest_planks"]
        self.assertEqual(withdrawn - before, initial["tracked"][PLANKS])
        self.assertEqual(after, withdrawn)
        self.assertEqual(case["crafting_guest_cobblestone"], [192, 192])
        self.assertEqual(case["supplied_filter_sample_oak_logs"], [0, 1, 1])
        self.assertEqual((initial["tracked"][LOG] - final["tracked"][LOG]) * 4, final["tracked"][PLANKS])

    def test_matches_optional_stopped_captures(self):
        fixture = os.getenv("INFINITY_OUTLANDS_CPU_DIR")
        if not fixture:
            self.skipTest("Set INFINITY_OUTLANDS_CPU_DIR to compare the local filter captures")
        self.assertEqual(self.observations, filter_record(Path(fixture)))


if __name__ == "__main__":
    unittest.main()
