import gzip
import runpy
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


TOOL = Path(__file__).resolve().parents[1] / "tools" / "check-session.py"
TRAP = ("wasm mod libjei_horizon.so stopped its group: Hook, depth 1, active epoch budget 100: "
        "epoch deadline: the call ran past its budget of 100 ms of thread CPU time")
BUSY = "wasm mod libae2_horizon.so export 810015986: its wasm group is busy"
HELD = ": held by mod libae2_horizon.so export 446778711 on thread 'Server thread' for 0 ms; this call waited 0 ms"
ATLAS = "a pack's atlas file skipped: sources[0]: unknown sprite source type things:layers"


class CheckSessionTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)

    def run_tool(self, *args):
        return subprocess.run(
            [sys.executable, "-B", str(TOOL), *map(str, args)],
            capture_output=True, text=True, check=False,
        )

    def test_incomplete_map_data_stays_visible(self):
        log = self.root / "map.log"
        for message in ("folder scan incomplete: 1 pages skipped",
                        "incomplete folder scan after retries: NotOwned",
                        "2 map regions could not be saved"):
            log.write_text("wasm mod libchunkmap.so: chunkmap: " + message, encoding="utf8")
            result = self.run_tool(log, "--kind", "error")
            self.assertEqual(result.returncode, 1)
            self.assertIn("chunkmap-incomplete", result.stdout)
        log.write_text("chunkmap: folder scan ready: 218 entries, 116 pages, longest 2 ms, 0 loose files left")
        self.assertEqual(self.run_tool(log).returncode, 0)

    def test_chunkmap_timeout_and_disconnect_remain_failures(self):
        log = self.root / "map.log"
        log.write_text(TRAP.replace("jei_horizon", "chunkmap") +
                       "\nHorizon: disconnected: a mod's payload handler failed (chunkmap)\n")
        result = self.run_tool(log)
        self.assertEqual(result.returncode, 1)
        self.assertIn("trap/chunkmap-epoch-budget", result.stdout)
        self.assertIn("error/chunkmap-disconnect", result.stdout)
        self.assertIn("docs/map-recovery.md", result.stdout)

    def test_traps_count_once_and_require_acknowledgement(self):
        log = self.root / "latest.log"
        log.write_text(f"Startup\n{TRAP}\n    wasm trap: interrupt\n{TRAP}\n")
        result = self.run_tool(log)
        self.assertEqual(result.returncode, 1)
        self.assertIn("latest.log:2", result.stdout)
        self.assertIn("trap/jei-epoch-budget, 2 occurrence(s)", result.stdout)
        self.assertNotIn("wasm trap: interrupt", result.stdout)
        self.assertIn("Restart the client or use the built-in recipe book", result.stdout)
        self.assertEqual(self.run_tool(log, "--allow", "jei-epoch-budget").returncode, 0)

    def test_crafting_reply_rejected_even_without_wasm_trap(self):
        log = self.root / "latest.log"
        message = "JEI crafting unavailable until the next recipe update: Decode"
        log.write_text("[13:01:26] [Render thread/WARN]: wasm mod libjei_horizon.so: " + message)
        result = self.run_tool(log, "--kind", "error")
        self.assertEqual(result.returncode, 1)
        self.assertIn("error/jei-crafting-unavailable", result.stdout)
        log.write_text("wasm mod example.so: " + message)
        self.assertEqual(self.run_tool(log).returncode, 0)

    def test_ae2_timeout_on_reopen_fails_and_points_to_repair(self):
        log = self.root / "latest.log"
        log.write_text("[14:34:30] [Server thread/ERROR]: " + TRAP.replace("jei_horizon", "ae2_horizon"))
        result = self.run_tool(log, "--kind", "trap")
        self.assertEqual(result.returncode, 1)
        self.assertIn("trap/ae2-epoch-budget", result.stdout)
        self.assertIn("docs/outlands-terminal.md", result.stdout)
        self.assertIn("docs/workshop-terminal.md", result.stdout)

    def test_ae2_busy_calls_group_together_and_leave_exit_status_clear(self):
        log = self.root / "latest.log"
        log.write_text(
            f"{BUSY}\n"
            f"[14:34:30] [Render thread/WARN]: Horizon: {BUSY}{HELD}\n"
            f"{BUSY}: held outside a guest call; this call waited 1 ms\n"
            f"{BUSY.replace('ae2_horizon', 'other')}{HELD}\n"
            f"{BUSY} after a busy day\n"
            f"chat: quoting {BUSY}\n"
        )
        result = self.run_tool(log)
        self.assertEqual(result.returncode, 0)
        self.assertIn("latest.log:1", result.stdout)
        self.assertIn("[notice ae2-wasm-busy, 3 occurrence(s)]", result.stdout)
        self.assertIn("check item counts or job status before retrying", result.stdout)
        self.assertIn("0 unacknowledged, 0 acknowledged, 3 informational", result.stdout)
        trap = self.run_tool(log, "--kind", "trap")
        self.assertEqual(trap.returncode, 0)
        self.assertIn("No matching diagnostics", trap.stdout)

        scanner = runpy.run_path(str(TOOL))
        self.assertIsNone(scanner["classify"](BUSY + HELD))
        self.assertEqual(scanner["scan"](log, None, None), {})
        self.assertEqual(list(scanner["scan"](log, ["notice"], None)), [("notice", "ae2-wasm-busy", None)])

    def test_ae2_busy_at_error_level_stays_a_failure(self):
        log = self.root / "latest.log"
        log.write_text(f"[14:34:30] [Server thread/ERROR]: {BUSY}{HELD}\n")
        result = self.run_tool(log, "--kind", "error", "--kind", "notice")
        self.assertEqual(result.returncode, 1)
        self.assertIn("[check error/ae2-wasm-busy, 1 occurrence(s)]", result.stdout)
        self.assertIn("1 unacknowledged", result.stdout)
        self.assertNotIn("[notice", result.stdout)

    def test_waila_rejoin_failure_on_client(self):
        log = self.root / "latest.log"
        log.write_text("Horizon: disconnected: a mod's payload handler failed (gearbox_waila)\n")
        result = self.run_tool(log, "--kind", "error")
        self.assertEqual(result.returncode, 1)
        self.assertIn("error/waila-disconnect", result.stdout)
        self.assertIn("server log", result.stdout)

    def test_waila_callback_fault_reports_one_actionable_failure(self):
        log = self.root / "supervisor.log"
        log.write_text(
            "[08:21:59] [Server thread/INFO]: guest lost connection: Disconnected\n"
            "wasm mod libgearbox_waila.so stopped its group: Callback, depth 1, "
            "active epoch budget 100: fault: error while executing at wasm backtrace:\n"
            '    0: 0x5273c5 - <unknown>!<wasm function 6361>: Missing("host")\n'
            "payload gearbox_waila:request failed: wasm call refused or trapped: fault: "
            "error while executing at wasm backtrace:\n"
            '    0: 0x5273c5 - <unknown>!<wasm function 6361>: Missing("host")\n'
        )
        result = self.run_tool(log, "--kind", "trap")
        self.assertEqual(result.returncode, 1)
        self.assertIn("supervisor.log:2", result.stdout)
        self.assertIn("check trap/waila-callback-fault, 1 occurrence(s)", result.stdout)
        self.assertIn("docs/outlands-multiplayer.md#block-details-after-a-disconnect", result.stdout)
        self.assertIn("1 unacknowledged, 0 acknowledged", result.stdout)
        self.assertNotIn('Missing("host")', result.stdout)

    def test_other_waila_and_mod_traps_keep_generic_classification(self):
        log = self.root / "latest.log"
        log.write_text(
            "[08:21:59] [Server thread/ERROR]: wasm mod libgearbox_waila.so stopped its group: "
            "Hook, depth 1, active epoch budget 100: fault: interrupt\n"
            "wasm mod libanother.so stopped its group: Callback, depth 1, "
            "active epoch budget 100: fault: interrupt\n"
        )
        result = self.run_tool(log, "--kind", "trap")
        self.assertEqual(result.returncode, 1)
        self.assertIn("2 unacknowledged, 0 acknowledged", result.stdout)
        self.assertNotIn("trap/waila-callback-fault", result.stdout)

    def test_gzip_and_filters_do_not_hide_other_namespaces(self):
        log = self.root / "session.log.gz"
        with gzip.open(log, "wt", encoding="utf-8-sig") as output:
            output.write(f"[12:00:00] [Server thread/ERROR]: {ATLAS}\n")
            output.write(ATLAS.replace("things", "unexpected") + "\n")
            output.write("content mod capstone requires materials =0.1.0\n")
            output.write("[12:00:01] [Server thread/ERROR]: Database failure\n")
        result = self.run_tool(log, "--kind", "data", "--allow", "layered-atlases")
        self.assertEqual(result.returncode, 1)
        self.assertIn("acknowledged data/layered-atlases", result.stdout)
        self.assertIn("unexpected:layers", result.stdout)
        self.assertNotIn("Database failure", result.stdout)
        result = self.run_tool(log, "--kind", "mod-load", "--contains", "CAPSTONE")
        self.assertEqual(result.returncode, 1)
        self.assertIn("check mod-load", result.stdout)
        self.assertNotIn("unexpected", result.stdout)
        self.assertIn("[check error", self.run_tool(log, "--kind", "error").stdout)

    def test_missing_or_invalid_input_is_an_error(self):
        result = self.run_tool(self.root / "missing.log")
        self.assertEqual(result.returncode, 2)
        self.assertIn("Could not read log", result.stderr)
        log = self.root / "invalid.gz"
        log.write_text("not gzip")
        self.assertEqual(self.run_tool(log).returncode, 2)

    def test_runtime_feature_warning_is_distinct_from_source_warning(self):
        log = self.root / "world.log"
        log.write_text(
            "Horizon: mod silentgems: data/silentgems/worldgen/configured_feature/"
            "overworld/ruby_ore.json: not read: the world generator does not read this file from mods\n"
            "Horizon:   silentgems:overworld/ruby_ore: unknown feature reference silentgems:overworld/ruby_ore\n"
        )
        result = self.run_tool(log, "--allow", "silentgems-source")
        self.assertEqual(result.returncode, 1)
        self.assertIn("check data/silentgems-unresolved", result.stdout)

    def test_intentional_replacement_stays_visible(self):
        log = self.root / "world.log"
        log.write_text(
            "Horizon: mod betterdeserttemples replaces data/minecraft/tags/worldgen/biome/"
            "has_structure/desert_pyramid.json: vanilla's entries are left out\n"
        )
        result = self.run_tool(log)
        self.assertEqual(result.returncode, 0)
        self.assertIn("acknowledged data/intentional-biome-tags", result.stdout)


if __name__ == "__main__":
    unittest.main()
