import hashlib
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import patch

TOOLS = Path(__file__).resolve().parents[1] / "tools"
env = runpy.run_path(str(TOOLS / "check-updates.py"))
fetch = env["builder"]["registry_file"]


def pin(data):
    return {"url":"https://github.com/horizon-rust/horizon-mods/releases/download/sample/mod.hmod",
            "version":"1.0.0","sha256":hashlib.sha256(data).hexdigest(),"size":len(data)}


class IsolationTests(unittest.TestCase):
    def test_same_filename_preserves_linked_stage(self):
        with tempfile.TemporaryDirectory() as temp:
            cache = Path(temp)
            original = cache / "mod.hmod"
            original.write_bytes(b"old")
            linked = cache / "installed.hmod"
            linked.hardlink_to(original)
            def download(args, **kwargs):
                Path(args[-1]).write_bytes(b"new")
            with patch("subprocess.run", side_effect=download):
                fetch("mod", pin(b"new"), cache)
            self.assertEqual(original.read_bytes(), b"new")
            self.assertEqual(linked.read_bytes(), b"old")

    def test_reject_changed_download_before_replacement(self):
        with tempfile.TemporaryDirectory() as temp:
            cache = Path(temp)
            original = cache / "mod.hmod"
            original.write_bytes(b"old")
            with patch("subprocess.run", side_effect=lambda args, **kw: Path(args[-1]).write_bytes(b"bad")):
                with self.assertRaises(ValueError):
                    fetch("mod", pin(b"new"), cache)
            self.assertEqual(original.read_bytes(), b"old")

    def test_deduplicates_profiles_and_reports_availability(self):
        old, new = pin(b"a"), pin(b"b")
        ports = {"mod":{"versions":[new,old]}}
        evaluate = env["evaluate"]
        with patch.dict(evaluate.__globals__, {"review":lambda *args:"passed"}):
            report = evaluate(ports, {"mod":old}, {"mod":old,"lost":old})
        self.assertEqual(report["mod"]["profile"], "registry")
        self.assertEqual(report["lost"]["status"], "Unavailable")
        self.assertEqual(report["mod"]["status"], "Requires gameplay review")
        self.assertNotIn("pin_warning", report["mod"])

