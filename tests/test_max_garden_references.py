"""Verify the Garden allowlist without depending on private archive fixtures."""
from hashlib import sha256, sha512
from io import BytesIO
import json
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
import tomllib
import unittest
from unittest.mock import patch
from zipfile import ZipFile


REFS = runpy.run_path(str(Path(__file__).resolve().parents[1] / "tools/max_references.py"))
ROOT = REFS["GEM_ROOT"]


def zipped(entries):
    stream = BytesIO()
    with ZipFile(stream, "w") as payload:
        for name, raw in entries:
            payload.writestr(name, raw)
    return ZipFile(BytesIO(stream.getvalue()))


def checksum(entries):
    with zipped(entries.items()) as blob:
        return REFS["member_checksum"](blob, entries)


def fixture():
    base = {name: name.encode() for name in ("mod.wasm", "uses.json", "src/lib.rs", "Cargo.lock", "Cargo.toml")}
    base.update({ROOT + "pack.mcmeta": b"{}", ROOT + "license-silent-gems.txt": b"fixture"})
    for index in range(28):
        base[f"{ROOT}data/silentgems/worldgen/feature/{index}.json"] = b"{}"
    structures = {f"{ROOT}data/repurposed_structures/worldgen/template_pool/{index}.json": b"{}"
                  for index in range(64)}
    garden = {ROOT + name: json.dumps({"record": name}).encode() if name.startswith("data/") else b"fixture"
              for name in REFS["GARDEN_ADDITIONS"]}
    with ZipFile(BytesIO(REFS["build_references"]())) as original:
        manifest = tomllib.loads(original.read("horizon-mod.toml").decode())
    manifest["version"] = "0.1.5"
    manifest["wasm"] = {"sha512": sha512(base["mod.wasm"]).hexdigest()}
    locks = {
        "GEM_MEMBERS": checksum(base),
        "GEM_NOTICE": sha256(base[ROOT + "license-silent-gems.txt"]).hexdigest(),
        "STRUCTURE_ADDITIONS": checksum(structures),
        "GARDEN_ADDITIONS": {name.removeprefix(ROOT): sha256(raw).hexdigest() for name, raw in garden.items()},
    }
    return base | structures | garden | {"horizon-mod.toml": b"fixture"}, manifest, locks


class GardenTests(unittest.TestCase):
    def check(self, entries, manifest, locks):
        validator = REFS["gem_features"]
        with zipped(entries.items()) as archive, patch.dict(validator.__globals__, locks):
            return validator(archive, manifest)

    def test_garden_reads_all_prior_ore_members(self):
        entries, manifest, locks = fixture()
        result = self.check(entries, manifest, locks)
        self.assertEqual(result, {f"{index}.json": b"{}" for index in range(28)})

    def test_garden_rejects_added_wrong_namespace_or_unreviewed_ore(self):
        for name in ("data/another/worldgen/feature/bad.json", "data/silentgems/worldgen/feature/bad.json"):
            with self.subTest(name=name):
                entries, manifest, locks = fixture()
                entries[ROOT + name] = b"{}"
                with self.assertRaisesRegex(ValueError, "exactly 28"):
                    self.check(entries, manifest, locks)

    def test_garden_rejects_missing_duplicate_or_changed_members(self):
        entries, manifest, locks = fixture()
        target = ROOT + "notices/powah/license"
        for change in ("missing", "duplicate", "changed"):
            with self.subTest(change=change):
                probes = entries.copy()
                if change == "missing":
                    del probes[target]
                elif change == "changed":
                    probes[target] = b"altered"
                members = list(probes.items())
                if change == "duplicate":
                    members.append((target, probes[target]))
                    with self.assertWarnsRegex(UserWarning, "Duplicate name"):
                        archive = zipped(members)
                else:
                    archive = zipped(members)
                with archive, patch.dict(REFS["gem_features"].__globals__, locks):
                    with self.assertRaisesRegex(ValueError, "Changed or missing Garden member"):
                        REFS["gem_features"](archive, manifest)

    def test_older_version_does_not_accept_garden_additions(self):
        entries, manifest, locks = fixture()
        manifest["version"] = "0.1.3"
        with self.assertRaisesRegex(ValueError, "Repurposed Structures overlay"):
            self.check(entries, manifest, locks)

    def test_regions_placements_uses_only_four_effective_records(self):
        lookup = REFS["regions_placements"]
        prefix = "data/regions_unexplored/worldgen/placed_feature/"
        records = {path: {"record": path} for path in REFS["GARDEN_ADDITIONS"] if path.startswith("data/")}
        with patch.dict(lookup.__globals__, {"garden_records": lambda _: records}):
            self.assertEqual(lookup(None), {
                "regions_unexplored:" + path[len(prefix):-5]: record
                for path, record in records.items() if path.startswith(prefix)
            })
        self.assertEqual(sum(path.startswith(prefix) for path in records), 4)

    def test_changed_original_rejected_before_overlay_validation(self):
        validate = REFS["verify_garden_originals"]
        with TemporaryDirectory() as scratch:
            home = Path(scratch)
            (home / "horizon-mods").mkdir()
            (home / "horizon-mods/regions_unexplored.hmod").write_bytes(b"unreviewed")
            with self.assertRaisesRegex(ValueError, "Changed original Garden archive for regions_unexplored"):
                validate(home, None, {})
