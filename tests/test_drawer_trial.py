"""Offline reproducibility checks for the Max drawer resource trial."""

from copy import deepcopy
from io import BytesIO
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
import tomllib
import unittest
from unittest.mock import patch
import warnings
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
TOOL = runpy.run_path(str(ROOT / "tools/build_drawer_pack.py"))
TAB = TOOL["TAB"]
MANIFEST = TOOL["MANIFEST"]
LAYER = TOOL["LAYER"]
PACK = TOOL["PACK"]


def zip_bytes(entries):
    buffer = BytesIO()
    with ZipFile(buffer, "w") as archive:
        archive.comment = b"fixture comment"
        for name, data in entries:
            archive.writestr(name, data)
    return buffer.getvalue()


class DrawerTrialTests(unittest.TestCase):
    def test_trial_metadata_keeps_all_119_quest_atlas_pins(self):
        parent = TAB["metadata"]("quest-atlas")
        trial = TAB["drawer_trial"]()
        self.assertEqual(parent["version"], "0.1.0-experimental.119.8.26")
        self.assertEqual(parent["sha256"], trial["parent_sha256"])
        self.assertEqual(
            parent["sha256"],
            "0fbd1e425367a4f1e6714589c0bbc7c8a2bc7d00d21b51f1e6fc99df498e6f2f",
        )
        self.assertEqual(trial["version"], "0.1.0-experimental.119.8.27")
        self.assertEqual(TOOL["VERSION"], trial["version"])
        self.assertEqual(
            TAB["metadata"]("drawers"),
            parent | {"version": trial["version"], "sha256": trial["sha256"]},
        )
        pins = TAB["pins"]("drawers")
        self.assertEqual(pins, TAB["pins"]("quest-atlas"))
        self.assertEqual(len(pins), 119)
        self.assertEqual(sum(pin["kind"] == "native-mod" for pin in pins.values()), 33)

    def test_available_preview_archives_rebuild_exactly(self):
        previews = ROOT.parent / "Max119-Preview"
        parent_path = previews / "119.8.26/files/042.hpack"
        trial_path = previews / "119.8.27/files/042.hpack"
        if not parent_path.is_file() or not trial_path.is_file():
            self.skipTest("Private preview archives are not present")
        parent = parent_path.read_bytes()
        trial = trial_path.read_bytes()
        lock = TAB["drawer_trial"]()
        self.assertEqual(TOOL["digest"](parent), lock["parent_sha256"])
        self.assertEqual(TOOL["digest"](trial), lock["sha256"])
        with ZipFile(BytesIO(trial)) as archive:
            overlay = archive.read(LAYER)
        self.assertEqual(TOOL["digest"](overlay), lock["layer_sha256"])
        self.assertEqual(TOOL["pack_bytes"](parent, overlay), trial)


class DrawerPackFixtureTests(unittest.TestCase):
    def setUp(self):
        self.parent_version = TAB["metadata"]("quest-atlas")["version"]
        self.old_layer = zip_bytes([("pack.mcmeta", b"original")])
        self.new_layer = zip_bytes([("pack.mcmeta", b"new")])

    def parent(self, count=119, extra=""):
        rules = "".join(f'mod_{index} = "1.0"\n' for index in range(count))
        manifest = f'version = "{self.parent_version}"\n{extra}[mods]\n{rules}'
        return zip_bytes([
            (MANIFEST, manifest.encode()), (LAYER, self.old_layer), ("keep.txt", b"unchanged"),
        ])

    def local_metadata(self, parent):
        return patch.dict(TAB, {"metadata": lambda target: {
            "version": self.parent_version, "sha256": TOOL["digest"](parent),
        }})

    def test_pack_bytes_changes_only_manifest_version_and_overlay(self):
        parent = self.parent()
        with self.local_metadata(parent):
            trial = TOOL["pack_bytes"](parent, self.new_layer)
            self.assertEqual(TOOL["pack_bytes"](parent, self.new_layer), trial)
        with ZipFile(BytesIO(parent)) as old, ZipFile(BytesIO(trial)) as new:
            before = tomllib.loads(old.read(MANIFEST).decode())
            after = tomllib.loads(new.read(MANIFEST).decode())
            self.assertEqual(after, before | {"version": TOOL["VERSION"]})
            self.assertEqual(new.read(LAYER), self.new_layer)
            self.assertEqual(new.read("keep.txt"), old.read("keep.txt"))
            self.assertEqual(new.namelist(), old.namelist())
            self.assertEqual(new.comment, old.comment)

    def test_pack_bytes_requires_exact_parent_archive(self):
        parent = self.parent()
        with self.local_metadata(parent), self.assertRaisesRegex(ValueError, "exact Max Quest Atlas"):
            TOOL["pack_bytes"](parent + b"changed", self.new_layer)

    def test_pack_bytes_rejects_duplicate_overlay_members(self):
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)
            duplicate = zip_bytes([("pack.mcmeta", b"first"), ("pack.mcmeta", b"second")])
        parent = self.parent()
        with self.local_metadata(parent), self.assertRaisesRegex(ValueError, "Invalid drawer overlay"):
            TOOL["pack_bytes"](parent, duplicate)

    def test_pack_bytes_rejects_unchanged_overlay_extra_version_and_wrong_pin_count(self):
        for parent, layer, message in (
            (self.parent(), self.old_layer, "different drawer overlay"),
            (self.parent(extra=f'# version = "{self.parent_version}"\n'),
             self.new_layer, "one pack version"),
            (self.parent(count=118), self.new_layer, "Pack requirements changed"),
        ):
            with self.subTest(message=message):
                with self.local_metadata(parent), self.assertRaisesRegex(ValueError, message):
                    TOOL["pack_bytes"](parent, layer)

    def catalog(self, parent):
        return {"projects": [
            {"id": "other", "kind": "modpack", "versions": []},
            {"id": PACK, "kind": "modpack", "summary": "Max 119.8.26 · Previous", "versions": [{
                "version": self.parent_version,
                "extra": "must survive",
                "file": {"sha256": TOOL["digest"](parent)},
            }]},
        ]}

    def test_replace_pack_updates_only_trial_catalog_entry(self):
        parent = self.parent()
        catalog = self.catalog(parent)
        before = deepcopy(catalog)
        data = b"new trial pack"
        with TemporaryDirectory() as directory:
            path = Path(directory) / "trial.hpack"
            with self.local_metadata(parent):
                self.assertIs(TOOL["replace_pack"](catalog, path, data), catalog)
            self.assertFalse(path.exists())
            self.assertEqual(catalog["projects"][0], before["projects"][0])
            summary = catalog["projects"][1]["summary"]
            self.assertTrue(summary.startswith("Max 119.8.27 "))
            self.assertNotIn("119.8.26", summary)
            self.assertIn("33 native mods", summary)
            self.assertEqual(catalog["projects"][1]["versions"], [{
                "version": TOOL["VERSION"],
                "changelog": TOOL["CHANGELOG"],
                "extra": "must survive",
                "file": {
                    "name": path.name, "sha256": TOOL["digest"](data),
                    "size": len(data), "url": path.as_uri(),
                },
            }])

    def test_replace_pack_rejects_unreviewed_catalog_entries(self):
        parent = self.parent()
        with TemporaryDirectory() as directory:
            path = Path(directory) / "trial.hpack"
            for field in ("kind", "version", "sha256", "signature"):
                with self.subTest(field=field):
                    catalog = self.catalog(parent)
                    project = catalog["projects"][1]
                    version, = project["versions"]
                    location = {"kind": project, "version": version}.get(field, version["file"])
                    location[field] = "unexpected"
                    before = deepcopy(catalog)
                    with self.local_metadata(parent), self.assertRaisesRegex(ValueError, "private Max Quest Atlas"):
                        TOOL["replace_pack"](catalog, path, b"new pack")
                    self.assertEqual(catalog, before)


if __name__ == "__main__":
    unittest.main()
