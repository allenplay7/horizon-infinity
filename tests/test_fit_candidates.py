"""Offline tests for the read-only fit comparison."""
import hashlib
import io
import json
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

API = runpy.run_path(str(Path(__file__).resolve().parents[1] / "tools" / "fit-candidates.py"))
TARGET = "a" * 40
SOURCE = "b" * 40
MIXINS = "c" * 40
INDEX = {"build": {"commit": TARGET, "game": "26.4.1"},
         "content_api": "0.2", "mixins": {"rev": MIXINS}}
CARGO = '[dependencies]\nmod_api = { package = "horizon-mod-api", path = ".horizon/sdk/api/crates/horizon-mod-api" }'


def surface_fixture():
    hook = {"id": "hook:tick", "hash": "hookhash", "version": 2}
    method = {"id": "method:Items::stack", "hash": "methodhash"}
    field = {"id": "type:Stack.extra", "hash": "fieldhash"}
    item = {"id": "type:Stack", "hash": "typehash", "constructible": True, "fields_hash": "newfields",
            "paths": ["Stack"], "impls": ["Clone"], "fields": [field]}
    host = {"id": "trait:Host", "hash": "hosthash", "refs": ["trait:Items"]}
    items = {"id": "trait:Items", "hash": "itemshash", "methods": [method]}
    rows = [hook, method, field, item, host, items]
    serialized = "".join(f"{x['id']} {x['hash']}\n" for x in sorted(rows, key=lambda row: row["id"]))
    return {"schema": 2, "hash": hashlib.sha256(serialized.encode()).hexdigest()[:32],
            "hooks": [hook], "types": [item], "traits": [host, items]}


def package(*, build=SOURCE, game="26.4.1", version="1.0.0", tail="", uses=None, cargo=CARGO):
    manifest = (
        f'id="fixture"\nversion="{version}"\napi="0.2"\nside="both"\n'
        f'[native]\ngame="{game}"\nhorizon="{build}"\nmixins="{MIXINS}"\n{tail}'
    )
    stream = io.BytesIO()
    with ZipFile(stream, "w") as archive:
        archive.writestr("horizon-mod.toml", manifest)
        archive.writestr("Cargo.toml", cargo)
        if uses is not None:
            archive.writestr("uses.json", json.dumps(uses))
    return stream


def uses(*entries, made_for=SOURCE):
    return {"schema": 1, "made_for": made_for, "entries": list(entries)}


class FitTests(unittest.TestCase):
    def setUp(self):
        self.surface = API["Surface"](surface_fixture())

    def inspect(self, game_fingerprints=None, **kwargs):
        with ZipFile(package(**kwargs)) as archive:
            return API["analyze"](archive, INDEX, self.surface, game_fingerprints)

    def test_surface_checks_alias_impl_struct_hash_and_trait_routes(self):
        entries = [
            {"id": "type:Stack", "hash": "typehash", "paths": ["old::Stack"], "impls": ["Debug"],
             "built": "full", "fields_hash": "oldfields", "fields": []},
            {"id": "method:Items::stack", "hash": "methodhash",
             "reached_from": ["trait:Host", "trait:Removed"]},
            {"id": "hook:tick", "hash": "earlier", "version": 1},
        ]
        report = self.inspect(uses=uses(*entries))
        self.assertEqual(report["result"], "api-untested")
        self.assertEqual(report["differences"], [
            ["hook:tick", "changed"],
            ["hook:tick", "hook-version-changed", "1", "2"],
            ["method:Items::stack", "trait-route-removed", "trait:Removed", "trait:Items"],
            ["type:Stack", "full-struct-fields-changed", "extra"],
            ["type:Stack", "public-path-removed", "old::Stack"],
            ["type:Stack", "trait-implementation-removed", "Debug"],
        ])

    def test_clean_surface_and_missing_or_wrong_uses_are_distinct(self):
        entry = {"id": "type:Stack", "hash": "typehash", "built": "base"}
        self.assertEqual(self.inspect(uses=uses(entry))["result"], "surface-match")
        self.assertEqual(self.inspect()["result"], "api-untested")
        self.assertEqual(self.inspect(uses=uses(entry, made_for=TARGET))["uses"], "wrong-pin")
        self.assertEqual(self.inspect(uses=uses(entry, entry))["uses"], "invalid")

    def test_exact_native_rules_and_optional_same_game_fingerprints(self):
        mixin = '[[native.mixin]]\ntarget="Game::tick"\n'
        entry = {"id": "game:fn:Game::tick", "hash": "one"}
        self.assertEqual(self.inspect(build=TARGET, tail=mixin)["result"], "exact-pin")
        self.assertEqual(self.inspect(tail=mixin, game="26.3", uses=uses(entry))["result"],
                         "game-exact-only")
        self.assertEqual(self.inspect(tail=mixin, uses=uses())["missing_declared_game_ids"],
                         [entry["id"]])
        self.assertEqual(self.inspect(tail=mixin, uses=uses(entry))["result"], "game-fingerprints-unknown")
        self.assertEqual(self.inspect(tail=mixin, uses=uses(entry), game_fingerprints={
            entry["id"]: "one",
        })["result"], "surface-match")
        self.assertEqual(self.inspect(tail=mixin, uses=uses(entry), game_fingerprints={
            entry["id"]: "two",
        })["result"], "game-fingerprints-differ")
        self.assertEqual(self.inspect(tail='[[native.module]]\nid="fixture"\n', uses=uses())["result"],
                         "game-exact-only")

    def test_checks_sdk_source_and_archive_checksum(self):
        self.assertEqual(self.inspect(cargo='[dependencies]\nhorizon-mod-api = "*"')["result"],
                         "loader-metadata-mismatch")
        with TemporaryDirectory() as temp:
            path = Path(temp) / "fixture.hmod"
            path.write_bytes(package().getvalue())
            with self.assertRaisesRegex(ValueError, "pinned SHA-256"):
                API["local_archive"](path, INDEX, self.surface, None, expected="invalid")

    def test_sdk_surface_matches_index_and_cached_asset_hash(self):
        with TemporaryDirectory() as temp:
            folder = Path(temp)
            data = surface_fixture()
            raw = json.dumps(data).encode()
            (folder / "sdk.json").write_text(json.dumps(INDEX | {
                "schema": 1,
                "surface": {"hash": data["hash"]},
                "assets": {"surface.json": {"sha256": hashlib.sha256(raw).hexdigest(), "size": len(raw)}},
            }), "utf-8")
            surface = folder / "surface.json"
            surface.write_bytes(raw)
            self.assertEqual(API["load_sdk"](folder)[1].hashes["type:Stack"], "typehash")
            surface.write_bytes(raw + b" ")
            with self.assertRaisesRegex(ValueError, "differs from the local SDK index"):
                API["load_sdk"](folder)


if __name__ == "__main__":
    unittest.main()
