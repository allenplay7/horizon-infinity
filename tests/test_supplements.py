"""Offline checks for supplementary data verification and pre-start staging."""
import hashlib
import json
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
TOOL = runpy.run_path(str(ROOT / "tools/stage-supplements.py"))
GLOBALS = TOOL["stage"].__globals__


class SupplementsTests(unittest.TestCase):
    def setUp(self):
        workspace = tempfile.TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        root = Path(workspace.name)
        self.profile, self.world = root / "client", root / "world"
        self.native, self.cache = root / "native-source", root / ".cache"
        (self.profile / "horizon-mods").mkdir(parents=True)
        with ZipFile(self.profile / "horizon-mods/base.hmod", "w") as archive:
            archive.writestr("data/example/tags/worldgen/biome/test.json", '{"values":[]}')
        (self.native / "base").mkdir(parents=True)
        (self.native / "base/horizon-mod.toml").write_text('id="base"', encoding="utf8")
        self.cache.mkdir()
        self.cached = self.cache / "world-proof.zip"
        self.pack_format = {"min_format": 129, "max_format": 129}
        self.make_candidate()
        self.mock = patch.dict(GLOBALS, {"read_lock": self.pins})
        self.mock.start()
        self.addCleanup(self.mock.stop)

    def make_candidate(self, pool="example:test", minimum=None):
        meta = dict(self.pack_format, description="fixture")
        if minimum is not None:
            meta["min_format"] = minimum
        with ZipFile(self.cached, "w") as archive:
            archive.writestr("pack.mcmeta", json.dumps({"pack": meta}))
            archive.writestr("data/example/worldgen/structure/site.json",
                             json.dumps({"type": "minecraft:jigsaw", "start_pool": pool}))
            archive.writestr("data/example/worldgen/template_pool/test.json", json.dumps({
                "fallback": "minecraft:empty",
                "elements": [{"weight": 1, "element": {
                    "element_type": "minecraft:single_pool_element", "location": "example:site",
                }}],
            }))
            archive.writestr("data/example/structure/site.nbt", "fixture")
            archive.writestr("data/example/tags/worldgen/biome/test.json", '{"values":[]}')
        self.original = self.cached.read_bytes()

    def pins(self):
        return {"example": {
            "id": "proof", "version_id": "proof", "status": "fresh-world-trial", "dependencies": [],
            "url": "https://cdn.modrinth.com/data/proof/versions/proof/example.zip",
            "size": len(self.original), "format": self.pack_format,
            "sha256": hashlib.sha256(self.original).hexdigest(),
            "sha512": hashlib.sha512(self.original).hexdigest(),
        }, "excluded": {"status": "excluded", "reason": "Progression changes"}}

    def stage(self, apply=False, pack="example"):
        return TOOL["stage"](self.profile, self.world, self.native, [pack], apply=apply, cache=self.cache)

    def test_dry_run_and_fresh_link(self):
        self.assertEqual(self.stage(), {"supplement-example.zip": self.cached.name})
        self.assertFalse(self.world.exists())
        self.stage(apply=True)
        destination = self.world / "datapacks/supplement-example.zip"
        self.assertTrue(destination.samefile(self.cached))
        with self.assertRaisesRegex(ValueError, "already present"):
            self.stage(apply=True)

    def test_existing_world_and_exclusion(self):
        self.world.mkdir()
        (self.world / "level.dat").touch()
        with self.assertRaisesRegex(ValueError, "before the world"):
            self.stage(apply=True)
        with self.assertRaisesRegex(ValueError, "Progression changes"):
            self.stage(pack="excluded")
        self.assertFalse((self.world / "datapacks").exists())

    def test_wrong_hash_format_and_unresolved_pool(self):
        self.cached.write_bytes(self.original[:-1] + bytes([self.original[-1] ^ 1]))
        with self.assertRaisesRegex(ValueError, "hash mismatch"):
            self.stage()
        self.make_candidate(minimum=121)
        with self.assertRaisesRegex(ValueError, "Unexpected pack format"):
            self.stage()
        self.make_candidate(pool="example:missing")
        with self.assertRaisesRegex(ValueError, "Unknown worldgen/template_pool"):
            self.stage()

    def test_overlay_conflict_with_existing_resource(self):
        datapacks = self.world / "datapacks"
        datapacks.mkdir(parents=True)
        with ZipFile(datapacks / "baseline.zip", "w") as archive:
            archive.writestr("pack.mcmeta", json.dumps({
                "pack": {"description": "test", "min_format": 129, "max_format": 129},
                "overlays": {"entries": [{"directory": "modern", "min_format": 129, "max_format": 129}]},
            }))
            archive.writestr("modern/data/example/worldgen/structure/site.json", "{}")
        with self.assertRaisesRegex(ValueError, "conflicts with baseline.zip"):
            self.stage()

    def test_recipe_collision_tests_inputs_and_result_components(self):
        def index(name, item):
            path = f"data/test/recipe/{name}.json"
            recipe = {"type": "minecraft:crafting_shapeless", "ingredients": ["minecraft:stick"],
                      "result": {"id": item}}
            return TOOL["index_data"]([path], lambda _: json.dumps(recipe), name)
        with self.assertRaisesRegex(ValueError, "recipe.*conflicts"):
            TOOL["check_conflicts"](index("a", "minecraft:torch"), index("b", "minecraft:ladder"), "a", "b")


if __name__ == "__main__":
    unittest.main()
