"""Generate five client block models for the property-free XNet 0.2.51 blocks."""
import argparse
import io
import json
from pathlib import Path
from zipfile import ZIP_STORED, ZipFile, ZipInfo

NAMES = ("antenna_base", "antenna", "antenna_dish", "redstone_proxy", "redstone_proxy_upd")
TEXTURES = {
    "particle": "xnet:block/connector_side",
    "socket": "xnet:block/connector_side",
    "metal": "minecraft:block/iron_block",
    "dark": "minecraft:block/polished_deepslate",
    "accent": "minecraft:block/light_blue_concrete",
    "signal": "minecraft:block/redstone_block",
    "gold": "minecraft:block/gold_block",
}


def box(texture, origin, end):
    return {"from": origin, "to": end,
            "faces": {side: {"texture": "#" + texture}
                      for side in ("north", "south", "east", "west", "up", "down")}}


def shapes(name):
    if name == "antenna_base":
        return [box("dark", [1, 0, 1], [15, 3, 15]), box("socket", [3, 3, 3], [13, 10, 13]),
                box("accent", [4, 10, 4], [12, 11, 12]), box("metal", [6, 11, 6], [10, 16, 10])]
    if name == "antenna":
        return [box("metal", [6, 0, 6], [10, 16, 10]), box("dark", [5, 4, 5], [11, 7, 11]),
                box("accent", [5, 7, 5], [11, 8, 11]), box("dark", [5, 13, 5], [11, 15, 11])]
    if name == "antenna_dish":
        return [box("metal", [6, 0, 6], [10, 4, 10]), box("dark", [4, 4, 4], [12, 6, 12]),
                box("metal", [2, 6, 2], [14, 8, 14]), box("metal", [0, 8, 0], [16, 10, 2]),
                box("metal", [0, 8, 14], [16, 10, 16]), box("metal", [0, 8, 2], [2, 10, 14]),
                box("metal", [14, 8, 2], [16, 10, 14]), box("dark", [7, 8, 7], [9, 13, 9]),
                box("accent", [6, 13, 6], [10, 15, 10])]
    if name in ("redstone_proxy", "redstone_proxy_upd"):
        cap = "gold" if name.endswith("_upd") else "metal"
        return [box("dark", [1, 0, 1], [15, 3, 15]), box("socket", [2, 3, 2], [14, 11, 14]),
                box("signal", [2, 11, 2], [14, 13, 14]), box(cap, [1, 13, 1], [15, 15, 15]),
                box("signal", [6, 15, 6], [10, 16, 10])]
    raise ValueError(name)


def files():
    result = {"pack.mcmeta": {"pack": {"description": "Infinity | XNet block models",
                                       "min_format": [104, 0], "max_format": [104, 0]}}}
    # Blockstates stack across resource packs. Discard only the incompatible
    # lower definitions, before the renderer binds our unconditional variants.
    # Use individual anchored literals within Horizon's supported pattern subset.
    result["pack.mcmeta"]["filter"] = {"block": [
        {"namespace": "^xnet$", "path": rf"^blockstates/{name}\.json$"} for name in NAMES
    ]}
    for name in NAMES:
        model = "infinity_" + name
        result[f"assets/xnet/items/{name}.json"] = {
            "model": {"type": "minecraft:model", "model": "xnet:block/" + model}}
        result[f"assets/xnet/models/item/{name}.json"] = {"parent": "xnet:block/" + model}
        result[f"assets/xnet/blockstates/{name}.json"] = {"variants": {"": {"model": "xnet:block/" + model}}}
        result[f"assets/xnet/models/block/{model}.json"] = {
            "parent": "minecraft:block/block", "textures": TEXTURES, "elements": shapes(name)}
    return result


def prepare():
    # Keep this small client-only ZIP byte-stable across zlib and zlib-ng.
    stream = io.BytesIO()
    with ZipFile(stream, "w") as archive:
        for key, value in sorted(files().items()):
            info = ZipInfo(key)
            info.create_system = 3
            archive.writestr(info, json.dumps(value, sort_keys=True).encode(), compress_type=ZIP_STORED)
    return stream.getvalue()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    path = parser.parse_args().output
    if path.suffix.lower() != ".zip":
        parser.error("Expected a .zip path")
    payload = prepare()
    with path.open("xb") as output:
        output.write(payload)
