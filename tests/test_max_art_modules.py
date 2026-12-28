"""Verify that the published source tree can regenerate the private Max art locks."""

from copy import deepcopy
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
import tomllib
import unittest
from unittest.mock import patch
import zipfile
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
MODULES = runpy.run_path(str(ROOT / "tools/max_modules.py"))
TAB = MODULES["load_tool"]("tools/max_tab.py")


class MaxArtModulesTests(unittest.TestCase):
    def test_compressor_is_restored_even_when_a_build_fails(self):
        tool = MODULES["load_tool"]("tools/locked_compression.py")
        previous = zipfile.zlib
        with self.assertRaisesRegex(RuntimeError, "interrupted"):
            with tool["locked_compression"]():
                raise RuntimeError("interrupted")
        self.assertIs(zipfile.zlib, previous)

    def test_added_asset_entries_have_platform_independent_headers(self):
        with TemporaryDirectory() as scratch:
            original = list(MODULES["build_modules"](Path(scratch), lootr_preview=True))
        lock = TAB["LOCK"]["art"]
        def unix_entry(*args, **kwargs):
            info = zipfile.ZipInfo(*args, **kwargs)
            info.create_system = 3
            return info

        with patch.dict(MODULES["build_art"].__globals__, {"ZipInfo": unix_entry}):
            rebuilt = list(MODULES["build_art"](original, lock))
        found = set()
        for body in rebuilt:
            with ZipFile(BytesIO(body)) as archive:
                for name in set(archive.namelist()) & lock["assets"].keys():
                    self.assertEqual(archive.getinfo(name).create_system, 0)
                    found.add(name)
        self.assertEqual(found, set(lock["assets"]))

    def test_art_verifies_all_eleven_exact_pins(self):
        checked = MODULES["verify"](target="art")
        want = TAB["pins"]("art")
        self.assertEqual(checked.keys(), MODULES["MODULES"])
        self.assertEqual(len(checked), 11)
        for package, record in checked.items():
            self.assertEqual(record, {key: want[package][key] for key in ("version", "sha256")})

    def test_only_reviewed_module_bytes_and_dependencies_change(self):
        def archive_members(payloads):
            result = {}
            for payload in payloads:
                with ZipFile(BytesIO(payload)) as archive:
                    entries = {name: archive.read(name) for name in archive.namelist()}
                manifest = tomllib.loads(entries["horizon-mod.toml"].decode("utf-8"))
                result[manifest["id"]] = payload, entries, manifest
            return result

        lock = TAB["LOCK"]["art"]
        with TemporaryDirectory() as scratch:
            originals = list(MODULES["build_modules"](Path(scratch), lootr_preview=True))
        previous = archive_members(originals)
        revised = archive_members(MODULES["build_art"](originals, lock))
        self.assertEqual(previous.keys(), revised.keys())
        changed = {key for key in previous if previous[key][0] != revised[key][0]}
        self.assertEqual(changed, set(lock["replace"]))
        self.assertEqual(len(changed), 5)

        for package in changed:
            with self.subTest(package=package):
                _, old_entries, old_manifest = previous[package]
                _, new_entries, new_manifest = revised[package]
                art = {name: metadata["sha256"] for name, metadata in lock["assets"].items()
                       if metadata["provider"] == package}
                self.assertEqual(new_entries.keys(), old_entries.keys() | art.keys())
                for name, data in old_entries.items():
                    if name != "horizon-mod.toml" and name not in art:
                        self.assertEqual(new_entries[name], data)
                for name, checksum in art.items():
                    self.assertEqual(sha256(new_entries[name]).hexdigest(), checksum)
                dependencies = {
                    dep: f'={lock["replace"][dep]["version"]}' if dep in changed else version
                    for dep, version in old_manifest.get("dependencies", {}).items()
                }
                self.assertEqual(new_manifest, dict(old_manifest, dependencies=dependencies,
                                                   version=lock["replace"][package]["version"]))

    def test_changed_sprite_pin_is_rejected(self):
        lock = deepcopy(TAB["LOCK"]["art"])
        name = next(iter(lock["assets"]))
        lock["assets"][name]["sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "artwork does not match the pin"):
            list(MODULES["build_art"]([], lock))
