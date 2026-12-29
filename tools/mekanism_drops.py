"""Build the Max compatibility pack for pinned Mekanism self-drops."""

import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from zipfile import BadZipFile, ZipFile, ZipInfo


SOURCE_SHA256 = "deb3ed4b28f43f4f511b6cf98addd4ad029d77d8c7eb32cdc7646322282ed53a"
BLOCKS = {
    "mekanism": {
        "block_bio_fuel", "block_charcoal", "metallurgic_infuser",
        *(f"{tier}_{kind}" for tier in ("basic", "advanced", "elite", "ultimate")
          for kind in ("logistical_transporter", "universal_cable")),
    },
    "mekanismgenerators": {"heat_generator"},
}
PACK = {
    "pack": {
        "description": "Max Mekanism self-drop compatibility",
        "min_format": [129, 0],
        "max_format": [129, 0],
    },
}


def encode(document):
    return json.dumps(document, indent=2, ensure_ascii=False).encode() + b"\n"


def normalize(table, item):
    pools = table.get("pools")
    if table.get("type") != "minecraft:block" or not isinstance(pools, list) or len(pools) != 1:
        raise ValueError(f"Expected one block loot pool for {item}")
    pool, = pools
    if (pool.get("rolls") != 1 or pool.get("bonus_rolls", 0) != 0
            or pool.get("conditions") != [{"condition": "minecraft:survives_explosion"}]
            or pool.get("entries") != [{"type": "minecraft:item", "name": item}]
            or set(pool) - {"rolls", "bonus_rolls", "conditions", "entries", "name"}
            or set(table) - {"type", "pools", "random_sequence"}):
        raise ValueError(f"Expected a simple legacy self-drop for {item}")
    pool["conditions"][0] = {"type": "minecraft:survives_explosion"}
    return table


def declarations(hmod):
    """Return the pack metadata and the twelve corrected data files."""
    data = Path(hmod).read_bytes()
    if sha256(data).hexdigest() != SOURCE_SHA256:
        raise ValueError("Expected the pinned Max Mekanism archive")
    files = {"pack.mcmeta": encode(PACK)}
    with ZipFile(BytesIO(data)) as source:
        for namespace, blocks in sorted(BLOCKS.items()):
            for block in sorted(blocks):
                name = f"data/{namespace}/loot_table/blocks/{block}.json"
                table = json.loads(source.read(name))
                files[name] = encode(normalize(table, f"{namespace}:{block}"))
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
        parser.exit(1, f"Mekanism self-drops: {error}\n")


if __name__ == "__main__":
    main()
