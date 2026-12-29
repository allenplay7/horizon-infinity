"""Check the private World Registrations overlay without external mod archives."""

from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile


REFS = runpy.run_path(str(Path(__file__).resolve().parents[1] / "tools/max_references.py"))
ROOT = REFS["GEM_ROOT"]
STRUCTURES = REFS["STRUCTURES"]
PLACED = f"data/{STRUCTURES}/worldgen/placed_feature/"
POOLS = f"data/{STRUCTURES}/worldgen/template_pool/mineshafts/"


def zip_bytes(entries):
    stream = BytesIO()
    with ZipFile(stream, "w") as archive:
        for path, data in entries.items():
            archive.writestr(path, data if isinstance(data, bytes) else json.dumps(data))
    return stream.getvalue()


def records():
    source, repairs = {}, {}
    for index in range(60):
        path = f"{POOLS}{index}.json"
        empty_pool = {"element_type": "minecraft:empty_pool_element"}
        source[path] = {"fallback": "minecraft:empty", "elements": [
            {"element": empty_pool, "weight": 301},
        ]}
        repairs[ROOT + path] = {"fallback": "minecraft:empty", "elements": [
            {"element": empty_pool, "weight": weight} for weight in (150, 150, 1)
        ]}
    for kind in ("crimson", "warped"):
        path = f"{PLACED}huge_{kind}_fungus.json"
        feature = f"minecraft:{kind}_fungus"
        position = {"type": "minecraft:block_predicate_filter",
                    "predicate": {"type": "minecraft:would_survive", "state": {"Name": feature}}}
        source[path] = {"feature": feature, "placement": [position]}
        repairs[ROOT + path] = {"feature": feature, "placement": [
            dict(position, predicate=dict(position["predicate"], state=feature))
        ]}
    for name in ("license-notice.md", "license.txt"):
        raw = b"Fixture attribution"
        source[f"data/{STRUCTURES}/{name}"] = raw
        repairs[f"{ROOT}notices/{STRUCTURES}/{name}"] = raw
    return source, repairs


def member_lock(members):
    with ZipFile(BytesIO(zip_bytes(members))) as archive:
        return REFS["member_checksum"](archive, members)


class StructureProviderTests(unittest.TestCase):
    def normalize(self, source, repairs, lock):
        normalize = REFS["normalize_placements"]
        with ZipFile(BytesIO(zip_bytes(source))) as original, ZipFile(BytesIO(zip_bytes(repairs))) as overlay:
            with patch.dict(normalize.__globals__, {"STRUCTURE_ADDITIONS": lock}):
                return normalize(original, overlay)

    def test_original_source_transforms(self):
        source, updates = records()
        result = self.normalize(source, updates, member_lock(updates))
        self.assertEqual(set(result), {
            f"{STRUCTURES}:huge_crimson_fungus", f"{STRUCTURES}:huge_warped_fungus",
        })
        self.assertEqual(result[f"{STRUCTURES}:huge_crimson_fungus"]["placement"][0]["predicate"]["state"],
                         "minecraft:crimson_fungus")

    def test_changes_fail_embedded_lock_even_if_size_matches(self):
        source, updates = records()
        lock = member_lock(updates)
        updates[f"{ROOT}notices/{STRUCTURES}/license.txt"] = b"Updated attribution"
        with self.assertRaisesRegex(ValueError, "reviewed.*members"):
            self.normalize(source, updates, lock)

    def test_pool_and_fungus_relabel_does_not_bypass_semantic_checks(self):
        for name in (f"{ROOT}{POOLS}0.json", f"{ROOT}{PLACED}huge_warped_fungus.json"):
            with self.subTest(name=name):
                source, updates = records()
                updates[name] = {"feature": "minecraft:brown_mushroom"}
                with self.assertRaisesRegex(ValueError, "Unexpected normalized worldgen record"):
                    self.normalize(source, updates, member_lock(updates))

    def test_changed_notice_fails_source_comparison_even_with_matching_lock(self):
        source, updates = records()
        updates[f"{ROOT}notices/{STRUCTURES}/license.txt"] = b"Incorrect attribution"
        with self.assertRaisesRegex(ValueError, "Changed Repurposed Structures attribution"):
            self.normalize(source, updates, member_lock(updates))

    def test_wrong_provider_and_signed_source_rejected(self):
        validate = REFS["structure_placements"]
        with TemporaryDirectory() as scratch:
            home = Path(scratch)
            mods = home / "horizon-mods"
            mods.mkdir()
            bad = b"not an archive"
            (mods / f'{REFS["PROVIDER"]}.hmod').write_bytes(bad)
            (mods / f"{STRUCTURES}.hmod").write_bytes(bad)
            with self.assertRaisesRegex(ValueError, "World Registrations 0.1.3"):
                validate(home)
            with patch.dict(validate.__globals__, {"STRUCTURE_PROVIDERS": (sha256(bad).hexdigest(),)}):
                with self.assertRaisesRegex(ValueError, "Changed signed Repurposed Structures"):
                    validate(home)

    def test_unreviewed_world_gems_archive_cannot_claim_either_version(self):
        for version in REFS["GEM_PROVIDERS"].values():
            with self.subTest(version=version):
                forged = zip_bytes({"horizon-mod.toml": f'version = "{version}"'.encode()})
                with self.assertRaisesRegex(ValueError, "Unreviewed World Registrations"):
                    REFS["verify_gem_provider"](forged)
