import hashlib
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile


SPEC = importlib.util.spec_from_file_location(
    "stage_warship", Path(__file__).resolve().parents[1] / "tools" / "stage-warship.py"
)
warship = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(warship)


class WarshipTests(unittest.TestCase):
    def make_source(self):
        stream = io.BytesIO()
        pool = {"elements": [{"element": {"processors": {"processors": [{
            "processor_type": "minecraft:block_ignore",
            "blocks": [{"Name": "minecraft:structure_block"}],
        }]}}}]}
        with ZipFile(stream, "w") as jar:
            for name in warship.MEMBERS:
                payload = json.dumps(pool).encode() if name == warship.POOL else b"test"
                if name.endswith("/structure/warship.json"):
                    payload = b'{"biomes":["deep_ocean","minecraft:cold_ocean"]}'
                jar.writestr(name, payload)
            jar.writestr("META-INF/neoforge.mods.toml", "not emitted")
        return stream.getvalue()

    def test_verify_and_convert_allowlist(self):
        archive = self.make_source()
        with self.assertRaisesRegex(ValueError, "Archive must match"):
            warship.convert(archive)
        with patch.dict(warship.SOURCE, size=len(archive), sha256=hashlib.sha256(archive).hexdigest()):
            output = warship.convert(archive)
            self.assertEqual(output, warship.convert(archive))
        with ZipFile(io.BytesIO(output)) as pack:
            self.assertEqual(set(pack.namelist()), {*warship.MEMBERS, "pack.mcmeta"})
            biomes = json.loads(pack.read(warship.MEMBERS[1]))["biomes"]
            self.assertEqual(biomes, ["minecraft:deep_ocean", "minecraft:cold_ocean"])
            pool = json.loads(pack.read(warship.POOL))
            processor = pool["elements"][0]["element"]["processors"]["processors"][0]
            self.assertEqual(processor["blocks"], ["minecraft:structure_block"])
            self.assertEqual(pack.read(warship.MEMBERS[0]), b"test")
            self.assertEqual(json.loads(pack.read("pack.mcmeta"))["pack"]["min_format"], [129, 0])

    def test_stage_preserves_other_packs_and_refuses_existing_world(self):
        with tempfile.TemporaryDirectory() as temporary:
            world = Path(temporary).resolve()
            datapacks = world / "datapacks"
            datapacks.mkdir()
            prior = datapacks / "existing.zip"
            with ZipFile(prior, "w") as pack:
                pack.writestr("pack.mcmeta", "{}")
            before = prior.read_bytes()
            target, status = warship.stage(world, b"new")
            self.assertEqual(status, "Would stage")
            self.assertFalse(target.exists())
            self.assertEqual(warship.stage(world, b"new", apply=True)[1], "Staged")
            self.assertEqual(prior.read_bytes(), before)
            self.assertEqual(warship.stage(world, b"new", apply=True)[1], "Already staged")
            with self.assertRaisesRegex(ValueError, "Refusing to replace"):
                warship.stage(world, b"different", apply=True)
            (world / "level.dat").touch()
            with self.assertRaisesRegex(ValueError, "level.dat"):
                warship.stage(world, b"new", apply=True)

    def test_reject_archive_and_directory_overrides(self):
        with tempfile.TemporaryDirectory() as temporary:
            world = Path(temporary).resolve()
            datapacks = world / "datapacks"
            datapacks.mkdir()
            prior = datapacks / "existing.zip"
            with ZipFile(prior, "w") as pack:
                pack.writestr(warship.POOL, "{}")
            with self.assertRaisesRegex(ValueError, "path collision"):
                warship.stage(world, b"new", apply=True)
            prior.unlink()
            override = datapacks / "prior" / warship.POOL
            override.parent.mkdir(parents=True)
            override.touch()
            with self.assertRaisesRegex(ValueError, "path collision"):
                warship.stage(world, b"new", apply=True)


if __name__ == "__main__":
    unittest.main()
