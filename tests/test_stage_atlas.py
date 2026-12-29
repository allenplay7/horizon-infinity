import sys
from pathlib import Path
from tempfile import TemporaryDirectory
import tomllib
import unittest
from unittest.mock import patch
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import stage_atlas


WORLD_DATA = f"data/{stage_atlas.MOD_ID}/datapacks/atlas_fixture/pack.mcmeta"


class StageAtlasTests(unittest.TestCase):
    def setUp(self):
        temporary = self.enterContext(TemporaryDirectory())
        self.work = Path(temporary)
        self.baseline = self.work / "original.hmod"
        self.pack = self.work / "max.hpack"
        self.output = self.work / "project"
        self.manifest = f"""id = "{stage_atlas.MOD_ID}"
version = "{stage_atlas.BASE_VERSION}"
side = "both"
capabilities = ["registries"]

[[jar]]
id = "fixture"
take = ["data/fixture/worldgen/feature/example.json"]

[wasm]
sha512 = "obsolete"
"""

    def write_pack(self, entries):
        with ZipFile(self.baseline, "w") as archive:
            for name, content in entries.items():
                archive.writestr(name, content)
        with ZipFile(self.pack, "w") as archive:
            archive.writestr("horizon-modpack.toml", f"""id = "{stage_atlas.PACK_ID}"
version = "{stage_atlas.MAX_VERSION}"
[[mods]]
id = "{stage_atlas.MOD_ID}"
version = "{stage_atlas.BASE_VERSION}"
sha256 = "{stage_atlas.sha256(self.baseline)}"
""")
        return patch.object(stage_atlas, "MAX_SHA256", stage_atlas.sha256(self.pack))

    def test_stage_preserves_payload_and_replaces_only_build_sources(self):
        local_data = b'{"pack":{"pack_format":1}}\n'
        with self.write_pack({
            stage_atlas.MANIFEST: self.manifest,
            WORLD_DATA: local_data,
            "src/lib.rs": b"parent source",
            "mod.wasm": b"old compiled binary",
            "uses.json": b"old generated hooks",
        }):
            self.assertEqual(stage_atlas.stage(self.pack, self.baseline, self.output), 1)
        expected_paths = {*stage_atlas.SOURCE_FILES, WORLD_DATA, stage_atlas.MANIFEST, "src/quests.rs"}
        self.assertEqual(
            {path.relative_to(self.output).as_posix() for path in self.output.rglob("*") if path.is_file()},
            expected_paths,
        )
        self.assertEqual((self.output / WORLD_DATA).read_bytes(), local_data)
        for member in stage_atlas.SOURCE_FILES:
            text = (stage_atlas.SOURCE / member).read_text(encoding="utf-8")
            expected = text if member == "Cargo.lock" else text.replace("\n", "\r\n")
            self.assertEqual((self.output / member).read_bytes(), expected.encode("utf-8"))
        self.assertEqual((self.output / "src/quests.rs").read_bytes(), stage_atlas.render())
        expected = tomllib.loads(self.manifest)
        del expected["wasm"]
        cargo = tomllib.loads((self.output / "Cargo.toml").read_text("utf-8"))
        expected["version"] = cargo["package"]["version"]
        self.assertEqual(tomllib.loads((self.output / stage_atlas.MANIFEST).read_text("utf-8")), expected)

    def test_stage_rejects_different_parent_or_baseline(self):
        pin = self.write_pack({stage_atlas.MANIFEST: self.manifest})
        with self.assertRaisesRegex(ValueError, "pack archive"):
            stage_atlas.stage(self.pack, self.baseline, self.output)

        with ZipFile(self.baseline, "a") as archive:
            archive.writestr("data/fixture/new.json", "{}")
        with pin, self.assertRaisesRegex(ValueError, "pinned"):
            stage_atlas.stage(self.pack, self.baseline, self.output)
        self.assertFalse(self.output.exists())

    def test_stage_preserves_existing_destination(self):
        self.output.mkdir()
        sentinel = self.output / "existing.txt"
        sentinel.write_bytes(b"existing")
        with self.write_pack({stage_atlas.MANIFEST: self.manifest}):
            with self.assertRaises(FileExistsError):
                stage_atlas.stage(self.pack, self.baseline, self.output)
        self.assertEqual(sentinel.read_bytes(), b"existing")

    def test_failed_stage_leaves_no_output(self):
        with self.write_pack({stage_atlas.MANIFEST: self.manifest, "data/../outside": b"payload"}):
            with self.assertRaisesRegex(ValueError, "Unsafe"):
                stage_atlas.stage(self.pack, self.baseline, self.output)
        self.assertFalse(self.output.exists())
        self.assertFalse(list(self.work.glob(".atlas-stage-*")))


if __name__ == "__main__":
    unittest.main()
