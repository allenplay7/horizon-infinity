"""Build pack-owned material integration for Mekanism Tools."""
import json
import tempfile
from pathlib import Path
from zipfile import ZipFile, ZipInfo

ID = "infinity_workshop"
INGOT = f"{ID}:refined_glowstone_ingot"
NAME = f"{ID}-0.1.0.hmod"
OUTPUT = Path(__file__).resolve().parent / "build" / NAME
MANIFEST = f'''id = "{ID}"
name = "Infinity Workshop"
version = "0.1.0"
authors = ["Horizon Infinity contributors"]
side = "both"
api = "0.2"
capabilities = ["registries"]

[dependencies]
mekanism = "=0.4.0+hz.0342a42"
mekanismtools = "=0.2.9"
'''


def entries():
    values = {
        f"data/{ID}/horizon/item/refined_glowstone_ingot.json": {"template": "minecraft:gold_ingot"},
        f"assets/{ID}/items/refined_glowstone_ingot.json": {
            "model": {"type": "minecraft:model", "model": "minecraft:item/gold_ingot"}},
        f"assets/{ID}/lang/en_us.json": {f"item.{ID}.refined_glowstone_ingot": "Refined Glowstone Ingot"},
        "data/minecraft/tags/item/golden_tool_materials.json": {
            "replace": False, "values": ["#minecraft:gold_tool_materials"]},
        "data/c/tags/item/ingots/refined_glowstone.json": {"replace": False, "values": [INGOT]},
        f"data/{ID}/recipe/refined_glowstone_ingot.json": {
            "type": "minecraft:crafting_shapeless", "category": "misc",
            "ingredients": ["mekanism:ingot_osmium", "minecraft:glowstone"],
            "result": {"id": INGOT, "count": 1},
        },
    }
    return {"horizon-mod.toml": MANIFEST.encode(),
            **{k: (json.dumps(v, sort_keys=True, indent=2) + "\n").encode() for k, v in values.items()}}


def build(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(path, "w") as archive:
        for name, content in sorted(entries().items()):
            info = ZipInfo(name)
            info.create_system = 0
            archive.writestr(info, content)


if __name__ == "__main__":
    # Publish a new directory entry so existing hard-linked stages keep their locked bytes.
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=OUTPUT.parent) as tmp:
        pending = Path(tmp) / NAME
        build(pending)
        pending.replace(OUTPUT)
