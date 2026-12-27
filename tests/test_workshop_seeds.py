"""Check the Workshop seed trial's source pins and single-line change."""

from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
TOOL = runpy.run_path(str(ROOT / "tools/stage-workshop-seeds.py"))
HASH = TOOL["REPAIR"]["CHECK"]["source_hash"]
STAGE = TOOL["stage"]


class WorkshopSeedStageTests(unittest.TestCase):
    def setUp(self):
        folder = Path(self.enterContext(TemporaryDirectory()))
        self.source = folder / "native-source"
        self.destination = folder / "candidate"
        self.source.mkdir()
        self.runtime = self.source / TOOL["RUNTIME"]
        self.runtime.parent.mkdir(parents=True)
        self.runtime.write_bytes(b"// reviewed default\n" + TOOL["BEFORE"] + b"// next rule\n")
        for index in range(32):
            project = self.source / f"native_{index}"
            project.mkdir()
            (project / "data.txt").write_text(f"reviewed project {index}", encoding="utf-8")
        self.stock = {project.name: {"version": "0.2.46", "sha256": HASH(project)}
                      for project in self.source.iterdir()}
        variant = folder / "candidate-hash"
        (variant / "src").mkdir(parents=True)
        (variant / "src/runtime.rs").write_bytes(self.runtime.read_bytes().replace(TOOL["BEFORE"], TOOL["AFTER"]))
        self.enterContext(patch.dict(STAGE.__globals__, {
            "WORKSHOP": {"projects": lambda: self.stock},
            "VERIFY": self.verify,
            "STOCK": self.stock[TOOL["MOD"]]["sha256"],
            "CANDIDATE": HASH(variant),
        }))

    def verify(self, tree, expected):
        if {path.name for path in tree.iterdir()} != expected.keys():
            raise ValueError("Unexpected source set")
        for name, pin in expected.items():
            if HASH(tree / name) != pin["sha256"]:
                raise ValueError(f"Changed source for {name}")

    def files(self, tree):
        return {path.relative_to(tree): path.read_bytes() for path in tree.rglob("*") if path.is_file()}

    def test_stages_exactly_one_line_in_an_independent_tree(self):
        before = self.files(self.source)
        STAGE(self.source, self.destination)
        changed = before[TOOL["RUNTIME"]].replace(TOOL["BEFORE"], TOOL["AFTER"], 1)
        self.assertEqual(self.files(self.destination), before | {TOOL["RUNTIME"]: changed})
        self.assertEqual(self.files(self.source), before)
        existing = Path("native_0/data.txt")
        self.assertFalse((self.destination / existing).samefile(self.source / existing))

    def test_refuses_tampered_or_additional_source_projects(self):
        path = self.source / "native_0/data.txt"
        baseline = path.read_bytes()
        path.write_bytes(b"tampered")
        with self.assertRaisesRegex(ValueError, "Changed source for native_0"):
            STAGE(self.source, self.destination)
        path.write_bytes(baseline)
        (self.source / "extra_project").mkdir()
        with self.assertRaisesRegex(ValueError, "Unexpected source set"):
            STAGE(self.source, self.destination)
        self.assertFalse(self.destination.exists())

    def test_refuses_unrecognized_candidate_hash(self):
        with patch.dict(STAGE.__globals__, {"CANDIDATE": "0" * 64}):
            with self.assertRaisesRegex(ValueError, "Changed source for mysticalagriculture"):
                STAGE(self.source, self.destination)
        self.assertIn(TOOL["BEFORE"], self.runtime.read_bytes())
        self.assertFalse(self.destination.exists())

    def test_refuses_duplicate_original_line(self):
        self.runtime.write_bytes(TOOL["BEFORE"] * 2)
        modified = HASH(self.source / TOOL["MOD"])
        self.stock[TOOL["MOD"]]["sha256"] = modified
        with patch.dict(STAGE.__globals__, {"STOCK": modified}):
            with self.assertRaisesRegex(ValueError, "exactly one original secondary-seed"):
                STAGE(self.source, self.destination)
        self.assertFalse(self.destination.exists())

    def test_refuses_existing_destination_and_path_inside_source(self):
        self.destination.mkdir()
        with self.assertRaises(FileExistsError):
            STAGE(self.source, self.destination)
        self.assertEqual(list(self.destination.iterdir()), [])
        with self.assertRaisesRegex(ValueError, "outside the source"):
            STAGE(self.source, self.source / "candidate")
        self.assertFalse((self.source / "candidate").exists())


class WorkshopSeedPinTests(unittest.TestCase):
    def test_stock_pin_matches_the_current_workshop_source(self):
        pins = TOOL["WORKSHOP"]["projects"]()
        self.assertEqual(len(pins), 33)
        self.assertEqual(pins[TOOL["MOD"]], {"version": TOOL["VERSION"], "sha256": TOOL["STOCK"]})
