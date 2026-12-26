"""Regression checks for the offline server sampler contract."""
from contextlib import redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
import runpy
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, call, patch


ROOT = Path(__file__).resolve().parents[1]
TOOL = runpy.run_path(str(ROOT / "tools/sample-server.py"))


def status(pid=27, *, phase="running", paused=False, players=("ExamplePlayer",),
           tps=19.9996, chunks=73, p95=8.1259, rss=512 * 1048576):
    return {
        "engine_pid": pid,
        "phase": phase,
        "sample": {
            "game": {
                "paused": paused,
                "players": list(players),
                "tps": tps,
                "chunks": chunks,
                "mspt": {"p95": p95},
            },
            "rss_bytes": rss,
        },
    }


class ServerSamplingTests(unittest.TestCase):
    def setUp(self):
        sandbox = tempfile.TemporaryDirectory()
        self.addCleanup(sandbox.cleanup)
        folder = Path(sandbox.name)
        self.server = folder / "horizon-server.exe"
        self.world = folder / "server"
        self.report = folder / "report.json"
        self.stdout = io.StringIO()
        self.stderr = io.StringIO()
        self.command = Mock()
        self.clock = SimpleNamespace(monotonic=Mock(), sleep=Mock())
        patcher = patch.dict(TOOL["main"].__globals__, {
            "subprocess": SimpleNamespace(check_output=self.command),
            "time": self.clock,
        })
        patcher.start()
        self.addCleanup(patcher.stop)

    def run_main(self, *options):
        argv = ["sample-server.py", str(self.server), str(self.world), str(self.report), *options]
        with patch("sys.argv", argv), redirect_stdout(self.stdout), redirect_stderr(self.stderr):
            TOOL["main"]()

    def test_samples_at_both_endpoints_and_reports_only_health(self):
        self.command.side_effect = [json.dumps(row) for row in (
            status(chunks=73),
            status(tps=19.9, chunks=76, p95=11.1259, rss=603 * 1048576 + 70100),
            status(tps=19.98, chunks=74, p95=8.3, rss=541 * 1048576),
        )]
        self.clock.monotonic.side_effect = [100, 100, 100.01, 100.01, 105.02, 105.02, 110.01]
        self.run_main("--seconds", "10", "--interval", "5", "--players", "1")

        expected = call([self.server, "--dir", self.world, "status", "--json"], timeout=15)
        self.assertEqual(self.command.call_args_list, [expected] * 3)
        for actual, scheduled in zip(self.clock.sleep.call_args_list, (0, 4.99, 4.98), strict=True):
            self.assertAlmostEqual(actual.args[0], scheduled)
        raw = self.report.read_text(encoding="utf-8")
        self.assertNotIn("ExamplePlayer", raw + self.stdout.getvalue())
        self.assertTrue(raw.endswith("\n"))
        self.assertEqual(json.loads(raw), {
            "players": 1,
            "samples": [
                {"second": 0.01, "tps": 20.0, "chunks": 73, "p95_ms": 8.126, "rss_mib": 512.0},
                {"second": 5.02, "tps": 19.9, "chunks": 76, "p95_ms": 11.126, "rss_mib": 603.1},
                {"second": 10.01, "tps": 19.98, "chunks": 74, "p95_ms": 8.3, "rss_mib": 541.0},
            ],
            "median_tps": 19.98,
            "max_reported_p95_ms": 11.126,
            "peak_sampled_rss_mib": 603.1,
        })

    def test_rejects_stopped_paused_or_wrong_player_count(self):
        for payload in (status(phase="stopping"), status(paused=True), status(players=())):
            with self.subTest(payload=payload):
                self.clock.monotonic.return_value = 100
                self.command.return_value = json.dumps(payload)
                with self.assertRaisesRegex(ValueError, "active server"):
                    self.run_main("--players", "1")
                self.assertFalse(self.report.exists())

    def test_restart_refuses_partial_report(self):
        self.clock.monotonic.return_value = 100
        self.command.side_effect = [json.dumps(status(pid=27)), json.dumps(status(pid=31))]
        with self.assertRaisesRegex(RuntimeError, "restarted"):
            self.run_main("--seconds", "5", "--interval", "5", "--players", "1")
        self.assertEqual(self.command.call_count, 2)
        self.assertFalse(self.report.exists())

    def test_bad_durations_refused_before_any_sampling(self):
        for seconds, interval in ((60, 0), (4, 5), (11, 5)):
            with self.subTest(seconds=seconds, interval=interval):
                with self.assertRaises(SystemExit) as error:
                    self.run_main("--seconds", str(seconds), "--interval", str(interval))
                self.assertEqual(error.exception.code, 2)
        self.assertIn("positive multiple", self.stderr.getvalue())
        self.command.assert_not_called()
        self.clock.sleep.assert_not_called()
        self.assertFalse(self.report.exists())

    def test_existing_report_not_overwritten(self):
        self.report.write_text("existing results", encoding="utf-8")
        with self.assertRaises(SystemExit) as error:
            self.run_main()
        self.assertEqual(error.exception.code, 2)
        self.assertIn("new report filename", self.stderr.getvalue())
        self.assertEqual(self.report.read_text(encoding="utf-8"), "existing results")
        self.command.assert_not_called()


if __name__ == "__main__":
    unittest.main()
