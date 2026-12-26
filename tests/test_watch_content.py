import runpy
from pathlib import Path
import unittest
from unittest.mock import patch

tool = runpy.run_path(str(Path(__file__).resolve().parents[1] / "tools/watch-content.py"))


class ContentMonitor(unittest.TestCase):
    def test_retry_errors_but_reuse_known_hashes(self):
        def row(v):
            return {"version":"1", "sha256":str(v), "size":2, "game":"26.4.1"}
        registry = {"content":{"kind":"mod","versions":[row(i) for i in range(4)]},
                    "native":{"kind":"native-mod","versions":[row(4)]}}
        known = {"content":[row(0) | {"kind":"code"}]}
        previous = [row(1) | {"id":"content","kind":"content"},
                    row(2) | {"id":"content","kind":"unverified"}]
        calls = []
        def inspect(task, *_):
            key, _, pin = task
            calls.append(pin["sha256"])
            return pin | {"id":key,"kind":"content"}, {}, {}
        with patch.dict(tool["scan"], inspect_release=inspect):
            results = tool["changes"](registry, known, previous)
            self.assertEqual(sorted(calls), ["2","3"])
            self.assertEqual([r["sha256"] for r in results], ["1","2","3"])
            self.assertEqual(tool["changes"](registry, known, results), results)
            self.assertEqual(len(calls), 2)
