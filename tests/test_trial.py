import hashlib
import json
from pathlib import Path
import runpy
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
trial = runpy.run_path(str(ROOT / "tools/check-trial.py"))


class TrialTests(unittest.TestCase):
    def test_coverage(self):
        read = trial["read"]
        pins = read(ROOT / "pack/native.lock.json")
        lock = read(ROOT / "pack/next-trials.json")
        pins.update({k: v for k, v in lock["candidates"].items() if v["kind"] == "native"})
        result = read(ROOT / "tests/native-trial.json")
        self.assertEqual(len(pins), 10)
        self.assertEqual(result["horizon"], lock["target"]["horizon"])
        self.assertEqual(result["mixins"], lock["target"]["mixins"])
        self.assertEqual({i: p["version"] for i, p in result["native"].items()},
                         {i: p["version"] for i, p in pins.items()})
        for side in ("client", "server"):
            self.assertFalse(result["builds"][side]["left_out"])

    def test_tamper(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            library = root / "sample.dll"
            library.write_bytes(b"unit test fixture")
            target = {"horizon": "abc", "mixins": "def"}
            receipt = dict(target="client", horizon="abc", horizon_mixins="def", left_out=[],
                           mods=[dict(id="sample", version="1", sha256="fixture")],
                           libraries=[dict(file=library.name, kind="mod", mod="sample",
                                           sha256=hashlib.sha256(library.read_bytes()).hexdigest())])
            (root / "native-mods.json").write_text(json.dumps(receipt))
            args = root, "client", target, {"sample": ("1", "fixture")}
            trial["verify"](*args)
            library.write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "Bad library hash"):
                trial["verify"](*args)

