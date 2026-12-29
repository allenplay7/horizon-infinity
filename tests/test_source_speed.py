"""Check the launcher digest and redirect guards during the source walk."""
from hashlib import sha256
import os
from pathlib import Path
import runpy
import subprocess
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SOURCE_HASH = runpy.run_path(str(ROOT / "tools/check-trial.py"))["source_hash"]


class SourceHashTests(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        self.root = Path(directory) / "mod"
        self.root.mkdir()

    def put(self, path, content):
        file = self.root / path
        file.parent.mkdir(exist_ok=True, parents=True)
        file.write_bytes(content)
        return file

    def test_exact_relative_order_and_file_coverage(self):
        files = {"a/uses.json": b"nested", "a-/zero": b"", "Z": b"first", ".hidden": b"dot"}
        (self.root / "empty").mkdir()
        for path, content in files.items():
            self.put(path, content)
        self.put("uses.json", b"omitted from digest")
        expected = sha256()
        for path in (".hidden", "Z", "a-/zero", "a/uses.json"):
            data = files[path]
            expected.update(path.encode() + len(data).to_bytes(8, "little") + data)
        self.assertEqual(SOURCE_HASH(self.root), expected.hexdigest())

    def test_modified_bytes_are_rechecked_even_with_the_same_size_and_timestamp(self):
        path = self.put("src/lib.rs", b"old")
        pin = {"source_sha256": SOURCE_HASH(self.root), "uses_sha256": None}
        self.assertEqual(SOURCE_HASH(self.root, pin), pin["source_sha256"])
        info = path.stat()
        path.write_bytes(b"new")
        os.utime(path, ns=(info.st_atime_ns, info.st_mtime_ns))
        with self.assertRaisesRegex(ValueError, "Changed source for mod"):
            SOURCE_HASH(self.root, pin)

    def test_usage_report_is_checked_separately(self):
        path = self.put("uses.json", b"reviewed report")
        pin = {"source_sha256": SOURCE_HASH(self.root), "uses_sha256": sha256(path.read_bytes()).hexdigest()}
        self.assertEqual(SOURCE_HASH(self.root, pin), pin["source_sha256"])
        path.write_bytes(b"changed report")
        self.assertEqual(SOURCE_HASH(self.root), pin["source_sha256"])
        with self.assertRaisesRegex(ValueError, "Changed SDK usage report"):
            SOURCE_HASH(self.root, pin)

    def test_occultism_usage_report_still_requires_its_separate_pin(self):
        self.root = self.root / "occultism_horizon"
        self.put("uses.json", b"changed report")
        with self.assertRaisesRegex(ValueError, "Changed Occultism internals report"):
            SOURCE_HASH(self.root)

    def test_occultism_report_is_bound_to_the_exact_reviewed_source(self):
        self.root = self.root / "occultism_horizon"
        src = self.put("src/lib.rs", b"version one")
        report = self.put("uses.json", b"first")
        first, second = (sha256(v).hexdigest() for v in (b"first", b"second"))
        reports = SOURCE_HASH.__globals__["OCCULTISM_REPORTS"]
        def digest(data):
            return sha256(b"src/lib.rs" + len(data).to_bytes(8, "little") + data).hexdigest()
        old, new = digest(b"version one"), digest(b"version two")
        with patch.dict(reports, {old: first, new: second}, clear=True):
            self.assertEqual(SOURCE_HASH(self.root), old)
            report.write_bytes(b"second")
            with self.assertRaisesRegex(ValueError, "Changed Occultism"):
                SOURCE_HASH(self.root)
            src.write_bytes(b"version two")
            self.assertEqual(SOURCE_HASH(self.root), new)
            report.write_bytes(b"first")
            with self.assertRaisesRegex(ValueError, "Changed Occultism"):
                SOURCE_HASH(self.root)
            src.write_bytes(b"unlisted")
            with self.assertRaisesRegex(ValueError, "Changed Occultism"):
                SOURCE_HASH(self.root)

    def test_rejects_file_directory_and_dangling_symlinks(self):
        target = self.root.parent / "target"
        target.mkdir()
        file = target / "source"
        file.write_bytes(b"source")
        link = self.root / "alias"
        for path, is_directory in ((file, False), (target, True), (target / "missing", False)):
            with self.subTest(target=path.name):
                try:
                    link.symlink_to(path, target_is_directory=is_directory)
                except (NotImplementedError, OSError) as exc:
                    self.skipTest(f"Symlink creation unavailable: {exc}")
                try:
                    with self.assertRaisesRegex(ValueError, "Unexpected redirect alias"):
                        SOURCE_HASH(self.root)
                finally:
                    link.unlink()

    @unittest.skipUnless(os.name == "nt", "NTFS junctions require Windows")
    def test_rejects_junction(self):
        target = self.root.parent / "target"
        target.mkdir()
        link = self.root / "alias"
        env = dict(os.environ, INFINITY_JUNCTION_PATH=str(link), INFINITY_JUNCTION_TARGET=str(target))
        result = subprocess.run(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command",
             "New-Item -ItemType Junction -Path $env:INFINITY_JUNCTION_PATH "
             "-Target $env:INFINITY_JUNCTION_TARGET -ErrorAction Stop | Out-Null"],
            env=env, capture_output=True, timeout=15,
        )
        self.assertEqual(result.returncode, 0, result.stderr.decode(errors="replace"))
        try:
            with self.assertRaisesRegex(ValueError, "Unexpected redirect alias"):
                SOURCE_HASH(self.root)
        finally:
            link.rmdir()
