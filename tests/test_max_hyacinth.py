"""Verify the narrow, deterministic Hyacinth artifact reconstruction."""
from contextlib import nullcontext
from copy import deepcopy
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import runpy
import tomllib
import unittest
from unittest.mock import Mock, patch
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

TOOL = runpy.run_path(str(Path(__file__).resolve().parents[1] / "tools/max_hyacinth.py"))
STATE = TOOL["build_provider"].__globals__


def bundle(members):
    stream = BytesIO()
    with ZipFile(stream, "w") as archive:
        archive.comment = b"keep archive comment"
        for name, payload in members:
            info = ZipInfo(name)
            info.comment = b"keep entry comment"
            archive.writestr(info, payload)
    return stream.getvalue()


def json_bytes(value):
    return (json.dumps(value, indent=2, sort_keys=True) + "\n").encode()


class HyacinthTests(unittest.TestCase):
    def setUp(self):
        self.old = {"type": "minecraft:multiface_growth", "config": deepcopy(TOOL["SETTINGS"])}
        self.feature = TOOL["FEATURE"]
        self.placed = TOOL["PLACED"]
        self.block = TOOL["BLOCK"]
        self.mod_manifest = TOOL["MOD_MANIFEST"]
        self.pack_manifest = TOOL["PACK_MANIFEST"]
        self.mod_members = [
            (self.mod_manifest, b'id = "regions_unexplored"\nversion = "0.5.12+infinity.offset.1"\n'),
            (self.feature, json_bytes(self.old)),
            (self.placed, json_bytes({"feature": TOOL["KEY"], "placement": [{"type": "minecraft:biome"}]})),
            (self.block, json_bytes({"template": "minecraft:glow_lichen"})),
            ("assets/regions_unexplored/textures/block/change_nothing.png", b"binary fixture"),
        ]

    def test_provider_rebuild_moves_every_value_and_preserves_other_members(self):
        original = bundle(self.mod_members)
        flat = {"type": self.old["type"], **self.old["config"]}
        updated = [
            (name, (payload.replace(TOOL["OLD_PROVIDER"].encode(), TOOL["NEW_PROVIDER"].encode())
                    if name == self.mod_manifest else json_bytes(flat) if name == self.feature else payload))
            for name, payload in self.mod_members
        ]
        exact = bundle(updated)
        with patch.dict(STATE, OLD_PROVIDER_SHA=sha256(original).hexdigest(),
                        NEW_PROVIDER_SHA=sha256(exact).hexdigest()):
            rebuilt = TOOL["build_provider"](original)
        self.assertEqual(rebuilt, exact)
        with ZipFile(BytesIO(original)) as before, ZipFile(BytesIO(rebuilt)) as after:
            self.assertEqual(before.namelist(), after.namelist())
            self.assertEqual(after.comment, before.comment)
            self.assertEqual({name for name in before.namelist() if before.read(name) != after.read(name)},
                             {self.mod_manifest, self.feature})

    def test_pack_rebuild_changes_only_version_and_one_pin(self):
        manifest = f'id = "{TOOL["PACK"]}"\nversion = "{TOOL["OLD_PACK"]}"\n'.encode()
        before_pin = (
            f'id = "{TOOL["PROVIDER"]}"\nversion = "{TOOL["OLD_PROVIDER"]}"\n'
            f'sha256 = "{TOOL["OLD_PROVIDER_SHA"]}"\n'
        ).encode()
        manifest += b"\n[[mods]]\n" + before_pin
        for index in range(118):
            manifest += f'\n[[mods]]\nid = "fixture_{index}"\nversion = "1.0.0"\nsha256 = "fixture"\n'.encode()
        expected_manifest = manifest.replace(TOOL["OLD_PACK"].encode(), TOOL["NEW_PACK"].encode())
        expected_manifest = expected_manifest.replace(
            before_pin, before_pin.replace(TOOL["OLD_PROVIDER"].encode(), TOOL["NEW_PROVIDER"].encode())
            .replace(TOOL["OLD_PROVIDER_SHA"].encode(), TOOL["NEW_PROVIDER_SHA"].encode()))
        other = ("overrides/options.txt", b"resourcePacks:[]")
        original = bundle([(self.pack_manifest, manifest), other])
        revised = bundle([(self.pack_manifest, expected_manifest), other])
        with patch.dict(STATE, OLD_PACK_SHA=sha256(original).hexdigest(), NEW_PACK_SHA=sha256(revised).hexdigest()):
            actual = TOOL["build_pack"](original)
        self.assertEqual(actual, revised)
        parsed = tomllib.loads(expected_manifest.decode())
        self.assertEqual(len(parsed["mods"]), 119)
        self.assertEqual(parsed["mods"][0]["sha256"], TOOL["NEW_PROVIDER_SHA"])

    def test_rejects_unpinned_archives_and_post_migration_drift(self):
        for fn in (TOOL["build_provider"], TOOL["build_pack"]):
            with self.subTest(fn=fn.__name__), self.assertRaisesRegex(ValueError, "Original .* SHA-256 mismatch"):
                fn(b"unexpected ZIP")
        original = bundle(self.mod_members)
        with patch.dict(STATE, OLD_PROVIDER_SHA=sha256(original).hexdigest(), NEW_PROVIDER_SHA="0" * 64):
            with self.assertRaisesRegex(ValueError, "Reproduced Regions provider SHA-256 mismatch"):
                TOOL["build_provider"](original)

    def test_rejects_unrecognized_settings_and_disconnected_placement(self):
        self.old["config"]["search_range"] = 21
        with self.assertRaisesRegex(ValueError, "Unexpected original"):
            TOOL["flatten"](self.old)
        disconnected = bundle([
            (name, json_bytes({"feature": "regions_unexplored:wrong"}) if name == self.placed else data)
            for name, data in self.mod_members
        ])
        with patch.dict(STATE, OLD_PROVIDER_SHA=sha256(disconnected).hexdigest()):
            with self.assertRaisesRegex(ValueError, "Changed Hyacinth Flowers placement"):
                TOOL["build_provider"](disconnected)

    def test_rewrite_uses_locked_backend_only_for_deflated_members(self):
        stream = BytesIO()
        with ZipFile(stream, "w", compression=ZIP_DEFLATED) as archive:
            archive.writestr("sample.json", b"original")
        adapter = Mock(side_effect=nullcontext)
        with patch.dict(STATE, LOCKED_COMPRESSION=adapter):
            with ZipFile(BytesIO(bundle([("sample.json", b"original")]))) as stored:
                TOOL["rewrite"](stored, {"sample.json": b"update"})
            adapter.assert_not_called()
            with ZipFile(stream) as compressed:
                rebuilt = TOOL["rewrite"](compressed, {"sample.json": b"update"})
            adapter.assert_called_once_with()
        with ZipFile(BytesIO(rebuilt)) as archive:
            self.assertEqual(archive.getinfo("sample.json").compress_type, ZIP_DEFLATED)
            self.assertEqual(archive.read("sample.json"), b"update")

    def test_unchanged_member_preserves_its_original_deflate_stream(self):
        stream = BytesIO()
        content = b"A" * 4096
        with ZipFile(stream, "w", compression=ZIP_DEFLATED, compresslevel=0) as archive:
            archive.writestr("unchanged.json", content)
            archive.writestr("updated.txt", b"before", compress_type=0)
        adapter = Mock(side_effect=nullcontext)
        with patch.dict(STATE, LOCKED_COMPRESSION=adapter):
            with ZipFile(stream) as source:
                info = source.getinfo("unchanged.json")
                original = TOOL["original_deflate"](source, info)
                rebuilt = TOOL["rewrite"](source, {"updated.txt": b"after"})
        adapter.assert_not_called()
        with ZipFile(BytesIO(rebuilt)) as archive:
            self.assertEqual(archive.read("unchanged.json"), content)
            self.assertEqual(TOOL["original_deflate"](archive, archive.getinfo("unchanged.json")), original)
            self.assertEqual(archive.read("updated.txt"), b"after")

    def test_rejects_missing_zip_member_or_ambiguous_version(self):
        with ZipFile(BytesIO(bundle(self.mod_members))) as source:
            with self.assertRaisesRegex(ValueError, "ZIP members"):
                TOOL["rewrite"](source, {"missing.json": b"new"})
        with self.assertRaisesRegex(ValueError, "exactly one"):
            TOOL["replace_once"](b"before before", b"before", b"after")


if __name__ == "__main__":
    unittest.main()
