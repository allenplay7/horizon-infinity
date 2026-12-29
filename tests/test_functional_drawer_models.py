from io import BytesIO
import json
from pathlib import Path
import runpy
import unittest
from zipfile import ZipFile


BUILDER = runpy.run_path(
    str(Path(__file__).resolve().parents[1] / "tools/functional_drawer_models.py")
)
ASSETS = "assets/functionalstorage"
DATA = "data/functionalstorage/horizon"


def zipped(files):
    data = BytesIO()
    with ZipFile(data, "w") as archive:
        for name, contents in files.items():
            archive.writestr(name, contents)
    data.seek(0)
    return data


def sources(*, omit_block_model=None):
    ids = sorted(BUILDER["DRAWER_IDS"])
    files = {
        "horizon-mod.toml": 'id = "functionalstorage"\nversion = "0.2.31"\n',
        f"{DATA}/creative_tab/functional_storage.json": json.dumps(
            {"items": [f"functionalstorage:{item}" for item in (*ids, "storage_controller")]}
        ),
        f"{ASSETS}/items/storage_controller.json": "{}",
    }
    for item in ids:
        files[f"{DATA}/block/{item}.json"] = "{}"
        files[f"{ASSETS}/models/item/{item}.json"] = json.dumps(
            {"parent": f"functionalstorage:block/{item}"}
        )
        if item != omit_block_model:
            files[f"{ASSETS}/models/block/{item}.json"] = "{}"
    return zipped(files)


def base_files(format_version=(104, 0)):
    return {
        "pack.mcmeta": json.dumps(
            {"pack": {"min_format": format_version, "max_format": format_version}}
        ).encode(),
        "assets/expandeddelight/textures/gui/juicer_gui.png": b"original texture",
    }


class FunctionalDrawerModelsTests(unittest.TestCase):
    def test_retains_base_and_adds_all_drawer_declarations_deterministically(self):
        base = base_files()
        result = BUILDER["render"](sources(), zipped(base))
        reversed_base = dict(reversed(tuple(base.items())))
        self.assertEqual(result, BUILDER["render"](sources(), zipped(reversed_base)))
        with ZipFile(BytesIO(result)) as archive:
            for name, contents in base.items():
                self.assertEqual(archive.read(name), contents)
            new_members = set(archive.namelist()) - base.keys()
            self.assertEqual(len(new_members), 39)
            for item in ("oak_1", "fluid_4", "simple_compacting_drawer"):
                name = f"{ASSETS}/items/{item}.json"
                self.assertIn(name, new_members)
                self.assertEqual(
                    json.loads(archive.read(name)),
                    {"model": {"type": "minecraft:model", "model": f"functionalstorage:item/{item}"}},
                )
            self.assertNotIn(f"{ASSETS}/items/storage_controller.json", new_members)

    def test_rejects_drawer_without_a_block_model(self):
        with self.assertRaisesRegex(ValueError, "block model for oak_1"):
            BUILDER["render"](sources(omit_block_model="oak_1"), zipped(base_files()))

    def test_rejects_wrong_resource_pack_format(self):
        with self.assertRaisesRegex(ValueError, "resource pack for format 104.0"):
            BUILDER["render"](sources(), zipped(base_files((103, 0))))

    def test_rejects_existing_override(self):
        base = base_files()
        base[f"{ASSETS}/items/oak_1.json"] = b"existing declaration"
        with self.assertRaisesRegex(ValueError, "already has drawer declarations"):
            BUILDER["render"](sources(), zipped(base))


if __name__ == "__main__":
    unittest.main()
