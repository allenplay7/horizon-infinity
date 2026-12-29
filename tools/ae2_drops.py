"""Build the Max compatibility pack for pinned AE2 self-drops."""

import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from zipfile import BadZipFile, ZipFile, ZipInfo


SOURCE_SHA256 = "815e6a4014c5950042eb19b4ba126bfc0e868237e40a344f56b65acc0dd1d447"
COLORS = (
    "white", "orange", "magenta", "light_blue", "yellow", "lime", "pink", "gray",
    "light_gray", "cyan", "purple", "blue", "brown", "green", "red", "black",
)
CABLES = (
    "glass_cable", "covered_cable", "smart_cable", "covered_dense_cable", "smart_dense_cable",
)
BLOCKS = frozenset(
    {f"{color}_{cable}" for color in COLORS for cable in CABLES}
    | {
        "cable_interface", "energy_level_emitter", "interface", "io_port", "level_emitter",
        "me_chest", "pattern_access_terminal", "pattern_encoding_terminal", "storage_bus",
        "wireless_access_point",
    }
)
PACK = {
    "pack": {
        "description": "Max AE2 self-drop compatibility",
        "min_format": [129, 0],
        "max_format": [129, 0],
    },
}


def normalize(table, item):
    expected = {
        "type": "minecraft:block",
        "pools": [{
            "rolls": 1,
            "entries": [{"type": "minecraft:item", "name": item}],
            "conditions": [{"condition": "minecraft:survives_explosion"}],
        }],
    }
    if table != expected:
        raise ValueError(f"Expected a simple legacy self-drop for {item}")
    table["pools"][0]["conditions"][0] = {"type": "minecraft:survives_explosion"}
    return table


def declarations(hmod):
    """Return the pack metadata and the ninety corrected data files."""
    data = Path(hmod).read_bytes()
    if sha256(data).hexdigest() != SOURCE_SHA256:
        raise ValueError("Expected the pinned Max AE2 archive")
    files = {"pack.mcmeta": json.dumps(PACK, indent=2).encode() + b"\n"}
    with ZipFile(BytesIO(data)) as source:
        for block in sorted(BLOCKS):
            name = f"data/ae2/loot_table/blocks/{block}.json"
            table = normalize(json.loads(source.read(name)), f"ae2:{block}")
            files[name] = json.dumps(table, indent=2).encode() + b"\n"
    return files


def render(hmod):
    files = declarations(hmod)
    data = BytesIO()
    with ZipFile(data, "w") as archive:
        for name, content in sorted(files.items()):
            entry = ZipInfo(name)
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            archive.writestr(entry, content)
    return data.getvalue()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("hmod", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        data = render(args.hmod)
        with args.output.open("xb") as archive:
            archive.write(data)
    except (BadZipFile, KeyError, OSError, ValueError) as error:
        parser.exit(1, f"AE2 self-drops: {error}\n")


if __name__ == "__main__":
    main()
