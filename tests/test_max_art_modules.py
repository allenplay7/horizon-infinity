"""Verify that the published source tree can regenerate the private Max art locks."""

from copy import deepcopy
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import runpy
import json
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

    def test_reference_targets_regenerate_all_twelve_including_nightly_harvest(self):
        with TemporaryDirectory() as scratch:
            outputs = {}
            for target in ("unified", "nightly", "valor"):
                root = Path(scratch) / target
                outputs[target] = MODULES["verify"](target=target, output=root)
                self.assertEqual(set(outputs[target]), MODULES["MODULES"] | {MODULES["WORLD_REGISTRATIONS"]})
                self.assertEqual(len(list(root.iterdir())), 12)
                for name, pin in outputs[target].items():
                    self.assertEqual(sha256((root / (name + ".hmod")).read_bytes()).hexdigest(), pin["sha256"])
                with ZipFile(root / (MODULES["WORLD_REGISTRATIONS"] + ".hmod")) as archive:
                    self.assertEqual(archive.namelist(), ["horizon-mod.toml"])
                    jars = tomllib.loads(archive.read("horizon-mod.toml").decode())["jar"]
                    self.assertEqual(len(jars), 4)
                    self.assertEqual(sum(len(jar["take"]) for jar in jars), 98)
                with ZipFile(root / "infinity_expedition_harvest.hmod") as archive:
                    deps = tomllib.loads(archive.read("horizon-mod.toml").decode())["dependencies"]
                    self.assertEqual(deps["craftingpad"], "=0.4.1" if target == "unified" else "=0.4.2")
            for old, new, delta in (("unified", "nightly", "infinity_expedition_harvest"),
                                    ("nightly", "valor", "infinity_workshop_capstone")):
                self.assertEqual({k for k in outputs[old] if outputs[old][k] != outputs[new][k]}, {delta})
            with self.assertRaises(FileExistsError):
                MODULES["verify"](target="valor", output=root)
            with self.assertRaisesRegex(ValueError, "cannot embed"):
                MODULES["verify"](scratch, target="valor")

    def test_failed_export_leaves_no_partial_output_and_can_be_retried(self):
        with TemporaryDirectory() as scratch:
            parent = Path(scratch)
            output = parent / "modules"
            archives = [("first", b"archive one"), ("second", b"archive two")]
            write_bytes = Path.write_bytes

            def interrupted(path, data):
                if path.name == "second.hmod":
                    self.assertFalse(output.exists())
                    self.assertEqual((path.parent / "first.hmod").read_bytes(), archives[0][1])
                    raise OSError("write interrupted")
                return write_bytes(path, data)

            export = MODULES["export_modules"]
            with patch.object(Path, "write_bytes", interrupted):
                with self.assertRaisesRegex(OSError, "write interrupted"):
                    export(output, archives)
            self.assertEqual(list(parent.iterdir()), [])

            export(output, archives)
            self.assertEqual({p.stem: p.read_bytes() for p in output.iterdir()}, dict(archives))
            self.assertEqual(list(parent.iterdir()), [output])

    def test_reference_manifest_rejects_changed_or_repeated_selections(self):
        build = MODULES["load_tool"]("tools/max_references.py")["reference_archive"]
        metadata = json.loads((ROOT / "pack/world-originals.json").read_bytes())
        definitions = json.loads((ROOT / "pack/world-registrations.json").read_bytes())["definitions"]
        self.assertEqual(build(metadata, definitions), build(metadata, list(reversed(definitions))))
        for invalid in (definitions[:-1], definitions + [definitions[0]],
                        [dict(definitions[0], sha256="f" * 64), *definitions[1:]]):
            with self.assertRaisesRegex(ValueError, "definitions"):
                build(metadata, invalid)
        bad = deepcopy(metadata)
        bad["structory.zip"]["url"] = "file:///not-a-jar"
        with self.assertRaisesRegex(ValueError, "Invalid reference"):
            build(bad, definitions)

    def test_valor_refresh_keeps_the_same_engine_and_changes_only_the_pair(self):
        before = TAB["pins"]("nightly")
        after = TAB["pins"]("valor")
        self.assertEqual(before.keys(), after.keys())
        self.assertEqual(len(after), 119)
        self.assertEqual({k for k in after if before[k] != after[k]},
                         {"vaststar", "infinity_workshop_capstone"})
        self.assertEqual(after["vaststar"]["version"], before["vaststar"]["version"])
        self.assertEqual(after["vaststar"]["sha256"],
                         "65fad9ffe488b425dd5ee1ac02c86e5edafb784a57ca2b3fa5f396ae178b6c7c")
        self.assertEqual(TAB["native_sources"]("nightly"), TAB["native_sources"]("valor"))
        self.assertEqual(TAB["metadata"]("nightly")["sdk"], TAB["metadata"]("valor")["sdk"])

    def test_feedback_refresh_keeps_the_other_118_archives_and_32_native_sources(self):
        before, after = (TAB["pins"](t) for t in ("valor", "feedback"))
        self.assertEqual(before.keys(), after.keys())
        self.assertEqual(len(after), 119)
        self.assertEqual({k for k in after if before[k] != after[k]}, {"jei_hzn"})
        self.assertEqual(after["jei_hzn"]["version"], "0.10.12+foundry.17.5")
        self.assertEqual(after["jei_hzn"]["sha256"],
                         "9b2c6e0617d621b09bef613dd36329d2ff17d30102544ee5997ad9d58d1d0a36")
        original, revised = (TAB["native_sources"](t) for t in ("valor", "feedback"))
        self.assertEqual(len(revised), 33)
        self.assertEqual(original.keys(), revised.keys())
        self.assertEqual({k for k in revised if original[k] != revised[k]}, {"jei_hzn"})
        self.assertEqual(revised["jei_hzn"],
                         "0eae54e370035f7d7a0640471431b0290e2502220c892ce790423798d8dcdc6f")
        self.assertEqual(TAB["metadata"]("feedback")["sdk"], TAB["metadata"]("valor")["sdk"])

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
