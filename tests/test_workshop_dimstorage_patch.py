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
    def test_terminal_build_only_changes_the_jei_native_project(self):
        previous = INSTALL["projects"](legacy="hoppers")
        current = INSTALL["projects"]()
        pin = json.loads((ROOT / "pack/workshop-terminal.json").read_bytes())["jei"]
        self.assertEqual(previous["jei_hzn"]["sha256"], pin["original"])
        self.assertEqual(current, previous | {"jei_hzn": {"sha256": pin["source"], "version": pin["version"]}})
        self.assertEqual(INSTALL["projects"](legacy="terminal"), previous | {
            "jei_hzn": {"sha256": pin["previous_source"], "version": pin["previous_version"]},
        })

    def test_hopper_build_only_changes_dimstorage(self):
        current = INSTALL["projects"](legacy="hoppers")
        previous = INSTALL["projects"](legacy=True)
        menus = INSTALL["projects"](legacy="menus")
        self.assertEqual(menus["dimstorage"]["sha256"], PIN["menus"])
        self.assertEqual(menus | {"dimstorage": current["dimstorage"]}, current)
        self.assertEqual(len({PIN["original"], PIN["menus"], PIN["source"]}), 3)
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
            previous = Path(tmp) / "menus"
            shutil.copytree(source, previous)
            for path, step in [("src/support.rs", "repair"), ("src/lib.rs", "hooks")]:
                file = previous / path
                file.write_bytes(PATCH[step](file.read_text(encoding="utf8")).encode())
            self.assertEqual(PATCH["SOURCE_HASH"](previous), PIN["menus"])
            PATCH["install"](previous, PIN)
            PATCH["install"](source, PIN)
            self.assertEqual(PATCH["SOURCE_HASH"](previous), PATCH["SOURCE_HASH"](source))
            self.assertEqual(PATCH["SOURCE_HASH"](source), PIN["source"])
            with self.assertRaisesRegex(ValueError, "base DimStorage"):
                PATCH["install"](source, PIN)
