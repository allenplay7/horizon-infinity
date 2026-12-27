"""Check the private Outlands AE2 control prototype evidence."""

from hashlib import sha256
import json
import os
from pathlib import Path
import re
import runpy
import unittest


TESTS = Path(__file__).resolve().parent
FILTERS = runpy.run_path(str(TESTS / "test_outlands_filters.py"))
LOG = FILTERS["LOG"]
PLANKS = FILTERS["PLANKS"]
COBBLE = FILTERS["COBBLE"]
TABLE = FILTERS["TABLE"]
JOB = FILTERS["JOB"]
BUILD = "0.8.7-preview.12.1+infinity.5"
CANDIDATE = "0.8.7-preview.12.1+infinity.6"


def read(path):
    return json.loads(path.read_bytes())


def terminal_stock(screen, item):
    row, = [entry for entry in screen["slots"] if 300 <= entry["slot"] < 336 and entry["item"] == item]
    match = re.search(r'gui\.ae2\.horizon\.stored",with:\[(\d+)\]', row["components"])
    return int(match[1])


def prototype_5_record(folder):
    def capture(label):
        return read(folder / f"filter-{label}.json")

    def carried(label, item):
        return capture(label)["inventory"]["counts"].get(item, 0)

    def transfer_snapshot(label):
        screen = capture(label)["screen"]
        grid = [entry for entry in screen["slots"] if 336 <= entry["slot"] < 345 and entry["item"]]
        if any(entry["item"] != PLANKS for entry in grid):
            raise ValueError("A different ingredient appeared in the crafting table grid")
        preview = next(entry for entry in screen["slots"] if entry["slot"] == 345)
        return [sum(entry["count"] for entry in grid), preview.get("count", 0) if preview["item"] == TABLE else 0]

    transfers = []
    for suffix in ("", *map(str, range(1, 7))):
        label = "W-newjoin" + suffix
        transfers.append({
            "transfer": transfer_snapshot(label), "clear": transfer_snapshot(label + "-clear"),
        })

    base, paused, done = (capture(label) for label in ("released", "v5paused", "v5done"))
    job = paused["cpu"][JOB]
    held = {stack["key"].split("|", 1)[0]: stack["count"] for stack in job["inventory"]}
    cancel_screen = capture("W-v5cancel-stock")["screen"]

    network = [FILTERS["stored_items"](build) for build in (base, paused, done)]
    other = [{key: count for key, count in stock.items()
              if key not in {FILTERS["item_key"](LOG), FILTERS["item_key"](PLANKS)}} for stock in network]
    if other[1:] != [other[0], other[0]]:
        raise ValueError("Items outside the tested wood recipe changed")
    hosts = [(folder / filename).read_text("utf-8") for filename in ("aeh16.out", "aeh17.out")]
    logs = [(folder / filename).read_text("utf-8") for filename in ("aeh16.log", "aeh17.log", "aew5.log", "aee4.log")]
    diagnostics = "\n".join([*logs, *hosts])
    rust = (folder / "aev5-test1.log").read_text("utf-8")
    passed = re.search(r"test result: ok\. (\d+) passed; 0 failed", rust)
    names = re.findall(r"^test autocrafting::([^ ]+) \.\.\. ok$", rust, re.M)
    return {
        "transfer_trial": {
            "guest_rejoins_while_other_guest_kept_terminal_open": 6,
            "slot_totals": ["grid_planks", "table_preview"],
            "first_attempts": transfers,
        },
        "live_controls": {
            "first_request_planks": 108,
            "paired_actions_before_reload": ["resume", "pause"],
            "paused_save": {
                "paused": bool(job["paused"]),
                "request_counter": job["remaining"],
                "queued_crafts": sum(task["count"] for task in job["tasks"]),
                "active_work": len(job["work"]),
                "held": held,
            },
            "paired_action_after_reload": "cancel",
            "stock_after_cancel": {item: terminal_stock(cancel_screen, item) for item in (LOG, PLANKS)},
            "replacement": {
                "requested_planks": 96,
                "other_guest_kept_cpu_screen_open": True,
                "fresh_actions": ["pause", "resume"],
                "stored_planks": terminal_stock(capture("W-v5endcheck")["screen"], PLANKS),
                "saved_cpu_idle": JOB not in done["cpu"],
            },
        },
        "stock": {
            "network": [FILTERS["network_totals"](stock) for stock in network],
            "crafting_guest_planks": [
                carried(label, PLANKS) for label in ("W-newjoin", "W-v5cancel-stock", "W-v5end")],
            "crafting_guest_cobblestone": [carried(label, COBBLE) for label in ("W-newjoin", "W-v5end")],
            "other_guest_filter_sample_logs": [carried(label, LOG) for label in ("E-released", "E-v5end")],
        },
        "logs": {
            "host_logins_by_session": [text.count("joined the game") for text in hosts],
            "guest_jei_loads": [text.count("JEI crafting ready: 5588 recipes,") for text in logs[2:]],
            "mod_group_stops": diagnostics.count("stopped its group"),
            "wasm_traps": diagnostics.count("wasm trap:"),
        },
        "rust_only": {
            "passed_tests": int(passed[1]),
            "stale_button_and_replacement_tests": sorted(
                name for name in names if name in {
                    "stale_job_buttons_cannot_control_a_replacement",
                    "rebuilt_cpu_does_not_reuse_a_job_and_cancel_preserves_stock",
                }),
        },
    }


def candidate_6_record(folder):
    def capture(label):
        return read(folder / f"filter-{label}.json")

    def carried(label, item):
        return capture(label)["inventory"]["counts"].get(item, 0)

    def grid(screen):
        return [entry for entry in screen["slots"] if 336 <= entry["slot"] < 345 and entry["item"]]

    def preview(screen):
        return next(entry for entry in screen["slots"] if entry["slot"] == 345)

    phases = {}
    for phase, initial, suffix in (
        ("base", "initial", "base"),
        ("temporary_override", "override", "changed"),
        ("restored", "restored", "normal"),
    ):
        labels = [f"W-six-{name}" for name in (initial, *(f"{suffix}{i}" for i in range(1, 4)))]
        transfers = [capture(label) for label in labels]
        clears = [capture(label + "-clear") for label in labels]
        same_mode = all(row["state"]["screen"] == "container" for row in transfers + clears)
        if not same_mode:
            raise ValueError("Expected an open terminal in each capture")
        grids = [grid(row["screen"]) for row in transfers]
        previews = [preview(row["screen"]) for row in transfers]
        if any(stack["item"] != PLANKS or stack["count"] != 1 for stacks in grids for stack in stacks):
            raise ValueError("Expected one oak plank in each occupied recipe slot")
        phases[phase] = {
            "occupied_grid_slots": [[stack["slot"] - 336 for stack in stacks] for stacks in grids],
            "crafting_table_previews": [entry["count"] if entry["item"] == TABLE else 0 for entry in previews],
            "stored_planks_with_grid_filled": [terminal_stock(row["screen"], PLANKS) for row in transfers],
            "stored_planks_after_clear": [terminal_stock(row["screen"], PLANKS) for row in clears],
            "grid_and_preview_empty_after_clear": [
                not grid(row["screen"]) and not preview(row["screen"])["item"] for row in clears],
        }

    base, paused, done = (capture(label) for label in ("v5done", "six-paused", "six-done"))
    job = paused["cpu"][JOB]
    held = {stack["key"].split("|", 1)[0]: stack["count"] for stack in job["inventory"]}
    cancel_screen = capture("W-six-cancel-stock")["screen"]
    finished_screen = capture("W-six-complete")["screen"]
    network = [FILTERS["stored_items"](build) for build in (base, paused, done)]
    exclude = {FILTERS["item_key"](LOG), FILTERS["item_key"](PLANKS)}
    other = [{key: count for key, count in stock.items() if key not in exclude} for stock in network]
    if other[1:] != [other[0], other[0]]:
        raise ValueError("Items outside the tested wood recipe changed")

    hosts = [(folder / filename).read_text("utf-8") for filename in ("aeh18.out", "aeh19.out")]
    logs = [(folder / filename).read_text("utf-8") for filename in ("aeh18.log", "aeh19.log", "aew6.log", "aee5.log")]
    diagnostics = "\n".join([*logs, *hosts])
    rust = (folder / "aev6-test.log").read_text("utf-8")
    passed = re.search(r"test result: ok\. (\d+) passed; 0 failed", rust)
    names = re.findall(r"^test autocrafting::([^ ]+) \.\.\. ok$", rust, re.M)
    return {
        "transfer_trial": {
            "guest_rejoins_while_other_guest_kept_terminal_open": 9,
            "temporary_server_override_removed_after_disable": True,
            "phases": phases,
        },
        "live_controls": {
            "supplied_oak_logs": 16,
            "supplied_coal_for_refueling": 64,
            "stored_logs_before_order": terminal_stock(capture("W-six-16")["screen"], LOG),
            "first_request_planks": 64,
            "paired_actions_before_reload": ["resume", "pause"],
            "paused_save": {
                "paused": bool(job["paused"]),
                "request_counter": job["remaining"],
                "queued_crafts": sum(task["count"] for task in job["tasks"]),
                "active_work": len(job["work"]),
                "held": held,
            },
            "paired_action_after_reload": "cancel",
            "stock_after_cancel": {item: terminal_stock(cancel_screen, item) for item in (LOG, PLANKS)},
            "replacement": {
                "requested_planks": 52,
                "other_guest_kept_cpu_screen_open": True,
                "fresh_actions": ["pause", "resume"],
                "stored_planks": terminal_stock(finished_screen, PLANKS),
                "saved_cpu_idle": JOB not in done["cpu"],
            },
        },
        "stock": {
            "network": [FILTERS["network_totals"](stock) for stock in network],
            "crafting_guest_planks": [carried(label, PLANKS) for label in (
                "W-six-initial", "W-six-withdraw", "W-six-cancel-stock", "W-six-complete", "W-six-end")],
            "crafting_guest_cobblestone": [carried(label, COBBLE) for label in ("W-six-initial", "W-six-end")],
            "other_guest_filter_sample_logs": [carried(label, LOG) for label in ("E-v5end", "E-six-end")],
        },
        "logs": {
            "host_logins_by_session": [text.count("joined the game") for text in hosts],
            "guest_jei_loads": [text.count("JEI crafting ready: 5588 recipes,") for text in logs[2:]],
            "reload_warnings": [
                [int(ms), int(ticks)] for ms, ticks in re.findall(r"(\d+)ms or (\d+) ticks behind", diagnostics)],
            "mod_group_stops": diagnostics.count("stopped its group"),
            "wasm_traps": diagnostics.count("wasm trap:"),
        },
        "rust_only": {
            "passed_tests": int(passed[1]),
            "stale_button_and_replacement_tests": sorted(
                name for name in names if name in {
                    "stale_job_buttons_cannot_control_a_replacement",
                    "rebuilt_cpu_does_not_reuse_a_job_and_cancel_preserves_stock",
                }),
        },
    }


class OutlandsControlTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        builds = read(TESTS / "outlands-controls.json")["builds"]
        cls.build = builds[BUILD]
        cls.observed = cls.build["observations"]
        cls.candidate = builds[CANDIDATE]
        cls.candidate_observed = cls.candidate["observations"]

    def test_first_attempt_transfer_works_with_each_guest_rejoin(self):
        transfer = self.observed["transfer_trial"]
        attempts = transfer["first_attempts"]
        self.assertEqual(transfer["guest_rejoins_while_other_guest_kept_terminal_open"], 6)
        self.assertEqual(len(attempts), 1 + transfer["guest_rejoins_while_other_guest_kept_terminal_open"])
        self.assertEqual(attempts, [{"transfer": [4, 1], "clear": [0, 0]}] * 7)
        logs = self.observed["logs"]
        self.assertEqual(logs["host_logins_by_session"], [8, 2])
        self.assertEqual(logs["guest_jei_loads"], [2, 8])
        self.assertEqual((logs["mod_group_stops"], logs["wasm_traps"]), (0, 0))

    def test_cancel_and_replacement_balance_all_items(self):
        observed = self.observed
        controls = observed["live_controls"]
        paused = controls["paused_save"]
        self.assertTrue(paused["paused"])
        self.assertEqual((paused["queued_crafts"], paused["active_work"]), (24, 1))
        self.assertEqual(controls["paired_actions_before_reload"], ["resume", "pause"])
        self.assertEqual(controls["paired_action_after_reload"], "cancel")
        control_output = controls["first_request_planks"]
        self.assertEqual(control_output, paused["request_counter"])
        held = paused["held"]
        self.assertEqual(held, {LOG: 24, PLANKS: 12})
        self.assertEqual(control_output, held[LOG] * 4 + held[PLANKS])
        self.assertEqual(controls["stock_after_cancel"], held)
        replacement = controls["replacement"]
        self.assertTrue(replacement["other_guest_kept_cpu_screen_open"])
        self.assertEqual(replacement["fresh_actions"], ["pause", "resume"])
        self.assertTrue(replacement["saved_cpu_idle"])
        self.assertEqual(replacement["requested_planks"], held[LOG] * 4)
        self.assertEqual(replacement["stored_planks"], replacement["requested_planks"])

        stock = observed["stock"]
        base, stopping, finished = stock["network"]
        self.assertEqual([(s["types"], s["items"]) for s in stock["network"]],
                         [(63, 4130), (61, 4095), (62, 4191)])
        for key in ("other_types", "other_items", "other_storage_keys_sha256"):
            self.assertEqual(base[key], stopping[key])
            self.assertEqual(base[key], finished[key])
        self.assertEqual(base["other_types"], 61)
        self.assertEqual(stock["crafting_guest_cobblestone"], [192, 192])
        self.assertEqual(stock["other_guest_filter_sample_logs"], [1, 1])
        self.assertEqual(stock["crafting_guest_planks"], [328, 336, 348])
        wood = [s["tracked"][LOG] * 4 + s["tracked"][PLANKS] for s in stock["network"]]
        wood[1] += control_output
        self.assertEqual([net + guest for net, guest in zip(wood, stock["crafting_guest_planks"], strict=True)],
                         [444, 444, 444])

    def test_stale_click_checks_are_recorded_as_rust_only(self):
        self.assertFalse(self.build["published"])
        self.assertEqual(self.build["sha256"], "17dbce2342b903a174b3a3841e7d14c023c7bdf26a1ef665e69bb2c463bb253f")
        rust = self.observed["rust_only"]
        self.assertEqual(rust["passed_tests"], 112)
        self.assertEqual(rust["stale_button_and_replacement_tests"], [
            "rebuilt_cpu_does_not_reuse_a_job_and_cancel_preserves_stock",
            "stale_job_buttons_cannot_control_a_replacement",
        ])

    def test_matches_optional_private_prototype_captures(self):
        fixture = os.getenv("INFINITY_OUTLANDS_CPU_DIR")
        if not fixture:
            self.skipTest("Set INFINITY_OUTLANDS_CPU_DIR to compare the local prototype captures")
        self.assertEqual(self.observed, prototype_5_record(Path(fixture)))


    def test_candidate_matches_the_locked_build(self):
        root = TESTS.parent
        pin = read(root / "pack/outlands-controls-v6.json")
        self.assertEqual(self.candidate["version"], pin["version"])
        self.assertEqual(self.candidate["sha256"], pin["sha256"])
        patch = root / "integrations/terminal/ae2-controls-v6.patch"
        self.assertEqual(sha256(patch.read_bytes()).hexdigest(), pin["patch_sha256"])
        self.assertEqual(self.candidate["recipe_index_invalidation"], "tags_updated(ServerDataLoad)")
        self.assertEqual(self.candidate_observed["rust_only"], self.observed["rust_only"])

    def test_candidate_reloads_recipe_layout_on_server_data_load(self):
        trial = self.candidate_observed["transfer_trial"]
        self.assertEqual(trial["guest_rejoins_while_other_guest_kept_terminal_open"], 9)
        self.assertTrue(trial["temporary_server_override_removed_after_disable"])
        for phase, layout in (
            ("base", [0, 1, 3, 4]), ("temporary_override", [0, 2, 4, 6, 8]), ("restored", [0, 1, 3, 4]),
        ):
            with self.subTest(phase=phase):
                observed = trial["phases"][phase]
                self.assertEqual(observed["occupied_grid_slots"], [layout] * 4)
                self.assertEqual(observed["crafting_table_previews"], [1] * 4)
                self.assertEqual(observed["stored_planks_with_grid_filled"], [96 - len(layout)] * 4)
                self.assertEqual(observed["stored_planks_after_clear"], [96] * 4)
                self.assertEqual(observed["grid_and_preview_empty_after_clear"], [True] * 4)
        logs = self.candidate_observed["logs"]
        self.assertEqual(logs["host_logins_by_session"], [11, 2])
        self.assertEqual(logs["reload_warnings"], [[6054, 121], [5274, 105]])
        self.assertEqual((logs["mod_group_stops"], logs["wasm_traps"]), (0, 0))

    def test_candidate_cancel_and_replacement_preserve_inputs_after_restart(self):
        case = self.candidate_observed
        controls = case["live_controls"]
        paused = controls["paused_save"]
        self.assertTrue(paused["paused"])
        self.assertEqual(controls["paired_actions_before_reload"], ["resume", "pause"])
        self.assertEqual(controls["paired_action_after_reload"], "cancel")
        self.assertEqual(controls["supplied_oak_logs"], 16)
        self.assertEqual(controls["stored_logs_before_order"], controls["supplied_oak_logs"])
        self.assertEqual(controls["supplied_coal_for_refueling"], 64)
        self.assertEqual(controls["first_request_planks"], 64)
        self.assertEqual(paused["request_counter"], controls["first_request_planks"])
        self.assertEqual((paused["queued_crafts"], paused["active_work"]), (13, 1))
        held = paused["held"]
        self.assertEqual(held, {LOG: 13, PLANKS: 12})
        self.assertEqual(held[LOG] * 4 + held[PLANKS], controls["first_request_planks"])
        self.assertEqual(controls["stock_after_cancel"], held)

        replacement = controls["replacement"]
        self.assertTrue(replacement["other_guest_kept_cpu_screen_open"])
        self.assertEqual(replacement["fresh_actions"], ["pause", "resume"])
        self.assertEqual(replacement["requested_planks"], held[LOG] * 4)
        self.assertEqual(replacement["stored_planks"], 52)
        self.assertTrue(replacement["saved_cpu_idle"])

        stock = case["stock"]
        base, stopping, finished = stock["network"]
        self.assertEqual(base, self.observed["stock"]["network"][-1])
        self.assertEqual([(row["types"], row["items"]) for row in stock["network"]],
                         [(62, 4191), (61, 4095), (62, 4147)])
        for key in ("other_types", "other_items", "other_storage_keys_sha256"):
            self.assertEqual(base[key], stopping[key])
            self.assertEqual(base[key], finished[key])
        self.assertEqual(stock["crafting_guest_planks"], [348, 444, 444, 456, 456])
        self.assertEqual(stock["crafting_guest_cobblestone"], [192, 192])
        self.assertEqual(stock["other_guest_filter_sample_logs"], [1, 1])
        initial = base["tracked"][PLANKS] + stock["crafting_guest_planks"][0]
        final = finished["tracked"][PLANKS] + stock["crafting_guest_planks"][-1]
        self.assertEqual(initial + controls["supplied_oak_logs"] * 4, final)

    def test_matches_optional_local_candidate_captures(self):
        fixture = os.getenv("INFINITY_OUTLANDS_CPU_DIR")
        if not fixture:
            self.skipTest("Set INFINITY_OUTLANDS_CPU_DIR to compare the local candidate captures")
        self.assertEqual(self.candidate_observed, candidate_6_record(Path(fixture)))


if __name__ == "__main__":
    unittest.main()
