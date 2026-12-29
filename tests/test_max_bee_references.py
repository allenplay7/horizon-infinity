"""Validate the Apiary extension without storing its private inputs in tests."""
from hashlib import sha256
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

TOOLS = Path(__file__).resolve().parents[1]
ORCHARD = runpy.run_path(str(TOOLS / "tests/test_max_orchard_references.py"))
REFS = ORCHARD["REFS"]
ROOT = REFS["GEM_ROOT"]


def fixture():
    base, _, manifest, locks = ORCHARD["fixture"]()
    additions = {name: name.encode() for name in REFS["APIARY_ADDITIONS"]}
    locks["APIARY_ADDITIONS"] = {name: sha256(data).hexdigest() for name, data in additions.items()}
    base.update({ROOT + name: data for name, data in additions.items()})
    return base, dict(manifest, version=REFS["APIARY_VERSION"]), locks


def validate(entries, manifest, locks):
    gem_features = REFS["gem_features"]
    with ORCHARD["archive_of"](entries) as archive, patch.dict(gem_features.__globals__, locks):
        return gem_features(archive, manifest)


class BeeReferenceTests(unittest.TestCase):
    def test_exact_additions_keep_existing_silent_gems(self):
        base, manifest, locks = fixture()
        self.assertEqual(len(validate(base.items(), manifest, locks)), 28)

    def test_requires_both_notice_files_and_correct_feature_hash(self):
        for name, expected in (
            ("notices/repurposed_structures/bee-tree-license", "Missing or duplicate Apiary member"),
            ("notices/repurposed_structures/bee-tree-provenance.md", "Missing or duplicate Apiary member"),
            ("data/repurposed_structures/worldgen/placed_feature/azalea_bees_05.json", "Changed Apiary input"),
        ):
            with self.subTest(name=name):
                base, manifest, locks = fixture()
                base.pop(ROOT + name)
                if expected == "Changed Apiary input":
                    base[ROOT + name] = b"changed"
                with self.assertRaisesRegex(ValueError, expected):
                    validate(base.items(), manifest, locks)

    def test_no_duplicate_members_or_unknown_feature(self):
        base, manifest, locks = fixture()
        key = ROOT + next(iter(REFS["APIARY_ADDITIONS"]))
        with self.assertWarns(UserWarning), self.assertRaisesRegex(ValueError, "duplicate Apiary member"):
            validate([*base.items(), (key, base[key])], manifest, locks)
        base[ROOT + "data/repurposed_structures/worldgen/feature/extra.json"] = b"{}"
        with self.assertRaisesRegex(ValueError, "Changed reviewed Repurposed Structures"):
            validate(base.items(), manifest, locks)

    def test_requires_unchanged_powah_top_pack(self):
        base, manifest, locks = fixture()
        key = REFS["POWAH_ROOT"] + "notices/powah/license"
        base[ROOT + "notices/powah/license"] = base.pop(key)
        with self.assertRaisesRegex(ValueError, "missing Garden member"):
            validate(base.items(), manifest, locks)

    def test_limits_external_files_to_verified_inputs(self):
        reader = REFS["apiary_input"]
        name = "notices/repurposed_structures/bee-tree-license"
        with TemporaryDirectory() as directory:
            root = Path(directory)
            file = root / name
            file.parent.mkdir(parents=True)
            file.write_bytes(b"fixture")
            with patch.dict(reader.__globals__, {"APIARY_ADDITIONS": {name: sha256(b"fixture").hexdigest()}}):
                self.assertEqual(reader(root, name), b"fixture")
                with self.assertRaisesRegex(ValueError, "Unexpected Apiary input path"):
                    reader(root, "../outside")
                file.write_bytes(b"x" * 65537)
                with self.assertRaisesRegex(ValueError, "too large"):
                    reader(root, name)

    def test_checks_baseline_before_using_external_files(self):
        with self.assertRaisesRegex(ValueError, "exact Orchard"):
            REFS["build_apiary"](b"invalid", Path("missing"))
