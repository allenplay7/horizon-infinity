import json
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
ENV = runpy.run_path(str(ROOT / "tools" / "expand.py"))


def make_package(folder, mod_id, side="both", dependencies="", resources=None):
    path = folder / f"{mod_id}.hmod"
    manifest = f'id = "{mod_id}"\nversion = "1.0.0"\napi = "0.2"\nside = "{side}"\n'
    with ZipFile(path, "w") as archive:
        archive.writestr("horizon-mod.toml", manifest + dependencies)
        for name, body in (resources or {}).items():
            archive.writestr(name, json.dumps(body))
    return path


def pin(path, side="both"):
    return {
        "api": "0.2", "file": path.name, "game": "26.4.1", "kind": "data",
        "sha256": ENV["AUDIT"]["file_digest"](path), "side": side, "size": path.stat().st_size,
        "url": f"https://github.com/horizon-rust/horizon-mods/releases/download/test/{path.name}",
        "version": "1.0.0",
    }


class ExpansionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.base = self.root / "base"
        self.archives = self.root / "files"
        self.base.mkdir()
        self.archives.mkdir()

    def test_manifest_checksum_and_native_guard(self):
        path = make_package(self.archives, "extra")
        original_pin = pin(path)
        with ZipFile(path, "a") as archive:
            archive.writestr("unsafe.dll", b"native placeholder")
        with self.assertRaisesRegex(ValueError, "checksum or size"):
            ENV["inspect"](path, "extra", original_pin)
        with self.assertRaisesRegex(ValueError, "Native or Java"):
            ENV["inspect"](path, "extra", pin(path))

    def test_additive_tags_merge_and_replaced_tags_fail(self):
        tag = "data/minecraft/tags/block/mineable/pickaxe.json"
        base = make_package(self.base, "base", resources={tag: {"values": ["minecraft:stone"]}})
        extra = make_package(self.archives, "extra", resources={tag: {"values": ["minecraft:cobblestone"]}})
        base_package, extra_package = ENV["inspect"](base), ENV["inspect"](extra)
        self.assertEqual(ENV["verify_side"]([base_package], [extra_package]), {tag: ["base", "extra"]})
        replacement = make_package(self.archives, "extra", resources={tag: {"replace": True, "values": []}})
        with self.assertRaisesRegex(ValueError, "Resource collision"):
            ENV["verify_side"]([base_package], [ENV["inspect"](replacement)])

    def test_recipe_signature_detects_different_outputs(self):
        def recipe(output):
            return {"type": "minecraft:crafting_shapeless", "ingredients": ["minecraft:coal"], "result": {"id": output}}

        base = make_package(self.base, "base", resources={"data/base/recipe/a.json": recipe("minecraft:torch")})
        extra = make_package(self.archives, "extra", resources={"data/extra/recipe/a.json": recipe("minecraft:charcoal")})
        with self.assertRaisesRegex(ValueError, "Conflicting recipe outputs"):
            ENV["verify_side"]([ENV["inspect"](base)], [ENV["inspect"](extra)])

    def test_manifest_dependencies_for_expansion_are_checked(self):
        base = make_package(self.base, "base")
        extra = make_package(self.archives, "extra", dependencies='[dependencies]\nbase = "=1.0.0"\n')
        parsed = ENV["inspect"](extra)
        self.assertEqual(ENV["verify_side"]([ENV["inspect"](base)], [parsed]), {})
        with self.assertRaisesRegex(ValueError, "extra requires base"):
            ENV["verify_side"]([], [parsed])

    def test_extras_only_stage_preserves_base_and_separates_sides(self):
        base = make_package(self.base, "base")
        overlay = make_package(self.archives, "overlay", "client")
        server = make_package(self.archives, "server_helper", "server")
        lock = self.root / "expansion.json"
        lock.write_text(json.dumps({
            "game": "26.4.1", "nightly": "nightly-2026-12-25-0342a42",
            "mods": {"overlay": pin(overlay, "client"), "server_helper": pin(server, "server")},
        }), encoding="utf-8")
        stage = ENV["stage"]
        output = self.root / "staged"
        with patch.dict(stage.__globals__, {"LOCK": lock}):
            stage(output, self.base, self.base, archives=self.archives, extras_only=True, share=True)
            with self.assertRaises(FileExistsError):
                stage(output, self.base, self.base, archives=self.archives)
        self.assertEqual({p.name for p in (output / "client" / "horizon-mods").iterdir()},
                         {overlay.name, server.name})
        self.assertEqual({p.name for p in (output / "server" / "horizon-mods").iterdir()},
                         {server.name})
        staged = output / "server" / "horizon-mods" / server.name
        self.assertTrue(staged.samefile(output / "client" / "horizon-mods" / server.name))
        self.assertFalse(staged.samefile(server))
        self.assertEqual([p.name for p in self.base.iterdir()], [base.name])


if __name__ == "__main__":
    unittest.main()
