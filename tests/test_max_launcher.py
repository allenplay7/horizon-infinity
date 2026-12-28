import runpy
import unittest
from pathlib import Path
from unittest.mock import Mock, patch


TOOL = runpy.run_path(str(Path(__file__).resolve().parents[1] / "tools/max_launcher.py"))
MAX = TOOL["MAX"]
EXE = Path("a launcher path/launcher.exe")


class TestMaxLauncher(unittest.TestCase):
    def setUp(self):
        self.install = Mock(return_value={"id": "actual-id", "version": "verified-version"})
        self.play = Mock()
        for p in (patch.dict(MAX, install=self.install),
                  patch.dict(MAX["NATIVE"], launcher_data_folder=lambda: Path("test")),
                  patch.object(TOOL["subprocess"], "run", self.play),
                  patch("builtins.print")):
            p.start()
            self.addCleanup(p.stop)

    def choose(self, *answers):
        prompt = Mock(side_effect=answers)
        TOOL["run"](EXE, prompt)
        self.assertEqual(prompt.call_count, len(answers))

    def test_decline(self):
        for args in [("i", ""), ("i", "yes"), ("i", "trust"), ("Q",), ("",)]:
            self.choose(*args)
        self.install.assert_not_called()
        self.play.assert_not_called()

    def test_install(self):
        self.choose("I", "TRUST", "")
        args = self.install.call_args.args[2]
        self.assertTrue(args.max and args.safe_quarry and args.atm_seeds and args.trust_native_code)
        self.play.assert_not_called()

    def test_play(self):
        self.choose("P")
        args = self.install.call_args.args[2]
        self.assertTrue(args.check_max)
        self.assertFalse(args.trust_native_code)
        self.play.assert_called_once_with([str(EXE), "play", "--instance", "actual-id",
                                           "--version", "verified-version",
                                           "--world", "InfinityHarvest"], check=True)

    def test_check_does_not_launch(self):
        self.choose("C")
        self.assertTrue(self.install.call_args.args[2].check_max)
        self.play.assert_not_called()

    def test_failed_check_prevents_play(self):
        self.install.side_effect = ValueError("damaged")
        with self.assertRaisesRegex(ValueError, "damaged"):
            self.choose("P")
        self.play.assert_not_called()
