"""Reject unreviewed Orchard pack layouts without shipping private test archives."""
from hashlib import sha256, sha512
from io import BytesIO
import json
from pathlib import Path
import runpy
import tomllib
import unittest
from unittest.mock import patch
from zipfile import ZipFile


REFS = runpy.run_path(str(Path(__file__).resolve().parents[1] / "tools/max_references.py"))
ROOT = REFS["GEM_ROOT"]
POWAH = REFS["POWAH_ROOT"]
VERSION = REFS["ORCHARD_VERSION"]


def archive_of(entries):
    stream = BytesIO()
    with ZipFile(stream, "w") as archive:
        for name, data in entries:
            archive.writestr(name, data)
    return ZipFile(BytesIO(stream.getvalue()))


def checksum(entries):
    with archive_of(entries.items()) as archive:
        return REFS["member_checksum"](archive, entries)


def fixture():
    base = {name: name.encode() for name in ("mod.wasm", "uses.json", "src/lib.rs", "Cargo.lock", "Cargo.toml")}
    base.update({ROOT + "pack.mcmeta": b"{}", ROOT + "license-silent-gems.txt": b"fixture"})
    for index in range(28):
        base[f"{ROOT}data/silentgems/worldgen/feature/{index}.json"] = b"{}"
    structures = {f"{ROOT}data/repurposed_structures/worldgen/template_pool/{index}.json": b"{}"
                  for index in range(64)}
    raw = {name: json.dumps({"record": name}).encode() if name.startswith("data/") else b"fixture"
           for name in REFS["GARDEN_ADDITIONS"]}
    garden = {ROOT + name: data for name, data in raw.items()}
    orchard = {name: data for name, data in garden.items() if not
               name.startswith((ROOT + "data/powah/", ROOT + "notices/powah/"))}
    for name, data in garden.items():
        if name.startswith((ROOT + "data/powah/", ROOT + "notices/powah/")):
            orchard[POWAH + name.removeprefix(ROOT)] = data
    orchard[POWAH + "pack.mcmeta"] = base[ROOT + "pack.mcmeta"]
    with ZipFile(BytesIO(REFS["build_references"]())) as earlier:
        manifest = tomllib.loads(earlier.read("horizon-mod.toml").decode())
    manifest["version"] = VERSION
    manifest["wasm"] = {"sha512": sha512(base["mod.wasm"]).hexdigest()}
    locks = {"GEM_MEMBERS": checksum(base), "ORCHARD_BASE_MEMBERS": checksum(base),
             "GEM_NOTICE": sha256(base[ROOT + "license-silent-gems.txt"]).hexdigest(),
             "STRUCTURE_ADDITIONS": checksum(structures),
             "GARDEN_ADDITIONS": {name: sha256(value).hexdigest() for name, value in raw.items()}}
    shared = base | structures | {"horizon-mod.toml": b"fixture"}
    return shared | orchard, shared | garden, manifest, locks


class OrchardReferencesTests(unittest.TestCase):
    def check(self, entries, manifest, locks):
        validator = REFS["gem_features"]
        with archive_of(entries) as archive, patch.dict(validator.__globals__, locks):
            return validator(archive, manifest)

    def test_selected_layout_keeps_garden_admission_strict(self):
        orchard, garden, meta, locks = fixture()
        self.assertEqual(len(self.check(orchard.items(), meta, locks)), 28)
        self.assertEqual(len(self.check(garden.items(), dict(meta, version="0.1.5"), locks)), 28)
        with self.assertRaises(ValueError):
            self.check(orchard.items(), dict(meta, version="0.1.5"), locks)
        with self.assertRaises(ValueError):
            self.check(garden.items(), meta, locks)
        for other in ("0.1.8", "0.1.9"):
            with self.subTest(version=other), self.assertRaises(ValueError):
                self.check(orchard.items(), dict(meta, version=other), locks)
        atlas = REFS["QUEST_ATLAS"]["world_registrations"]
        self.assertEqual(REFS["GEM_PROVIDERS"][atlas["sha256"]], "0.1.9")
        self.assertIn(atlas["sha256"], REFS["STRUCTURE_PROVIDERS"])

    def test_powah_member_must_be_moved_or_absent(self):
        orchard, _, meta, locks = fixture()
        old = ROOT + "notices/powah/license"
        new = POWAH + "notices/powah/license"
        data = orchard.pop(new)
        orchard[old] = data
        with self.assertRaisesRegex(ValueError, "Changed or missing Garden member"):
            self.check(orchard.items(), meta, locks)

    def test_rejects_extra_pack_namespace_and_duplicate(self):
        orchard, _, meta, locks = fixture()
        name = POWAH + "data/foreign/loot_table/unreviewed.json"
        plus = orchard | {name: b"{}"}
        with self.assertRaisesRegex(ValueError, "exactly 28"):
            self.check(plus.items(), meta, locks)
        target = POWAH + "pack.mcmeta"
        with self.assertWarnsRegex(UserWarning, "Duplicate name"), self.assertRaises(ValueError):
            self.check([*orchard.items(), (target, orchard[target])], meta, locks)

    def test_code_and_pack_metadata_are_locked(self):
        orchard, _, meta, locks = fixture()
        with self.assertRaisesRegex(ValueError, "Changed original World Registrations payload"):
            self.check((orchard | {"src/lib.rs": b"unreviewed"}).items(), meta, locks)
        with self.assertRaisesRegex(ValueError, "Changed or missing Orchard Powah pack metadata"):
            self.check((orchard | {POWAH + "pack.mcmeta": b"unreviewed"}).items(), meta, locks)

    def test_verified_records_cover_all_powah_and_regions_fixes(self):
        orchard, _, _, locks = fixture()
        read = REFS["garden_additions"]
        with archive_of(orchard.items()) as package, patch.dict(read.__globals__, locks):
            entries = read(package, version=VERSION)
        self.assertEqual(sum(name.startswith("data/powah/") for name in entries), 6)
        self.assertEqual(sum(name.startswith("data/regions_unexplored/") for name in entries), 8)


if __name__ == "__main__":
    unittest.main()
