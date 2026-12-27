"""Exercise the exact DimStorage staging gates without downloading the port."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import os
import runpy
import shutil
import unittest

ROOT = Path(__file__).resolve().parents[1]
PATCH = runpy.run_path(str(ROOT / "tools/workshop-dimstorage.py"))
INSTALL = runpy.run_path(str(ROOT / "tools/install-workshop.py"))
PIN = json.loads((ROOT / "pack/workshop-dimstorage.json").read_bytes())


class DimStorageBuild(unittest.TestCase):
    def test_engine_selection_only_changes_dimstorage(self):
        current = INSTALL["projects"]()
        previous = INSTALL["projects"](legacy=True)
        self.assertEqual(len(current), 33)
        self.assertEqual(previous["dimstorage"]["sha256"], PIN["original"])
        self.assertEqual(current["dimstorage"]["sha256"], PIN["source"])
        self.assertNotEqual(PIN["source"], PIN["original"])
        self.assertEqual(previous | {"dimstorage": current["dimstorage"]}, current)
        _, pins = INSTALL["tool"]("check-trial")["native_pins"](foundry_jei=True)
        self.assertEqual(pins["dimstorage"]["source_sha256"], PIN["original"])

    def test_unknown_input_is_untouched(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "src").mkdir()
            body = root / "src/support.rs"
            body.write_bytes(b"unexpected")
            with self.assertRaisesRegex(ValueError, "base DimStorage"):
                PATCH["install"](root, PIN)
            self.assertEqual(body.read_bytes(), b"unexpected")

    @unittest.skipUnless(os.getenv("INFINITY_DIMSTORAGE_SOURCE"), "requires the prior Workshop source")
    def test_locked_source(self):
        with TemporaryDirectory() as tmp:
            source = Path(tmp) / "dimstorage"
            shutil.copytree(os.environ["INFINITY_DIMSTORAGE_SOURCE"], source)
            PATCH["install"](source, PIN)
            self.assertEqual(PATCH["SOURCE_HASH"](source), PIN["source"])
            with self.assertRaisesRegex(ValueError, "base DimStorage"):
                PATCH["install"](source, PIN)
