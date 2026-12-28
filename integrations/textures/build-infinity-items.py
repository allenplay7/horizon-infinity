"""Build the client-only Infinity item resource pack from original RGBA sprites."""

import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from zipfile import ZipFile, ZipInfo

HERE = Path(__file__).resolve().parent
TARGET = HERE.parents[1] / "dist/infinity-items-0.1.0-rc.3.zip"
ITEMS = {
    "infinity_core": "infinity_core",
    "relay": "infinity_core",
    "silver_ingot": "infinity_materials",
    "refined_glowstone_ingot": "infinity_workshop",
    "frontier_beacon_core": "infinity_workshop_capstone",
}


def prepare():
    def encode(obj):
        return (json.dumps(obj, sort_keys=True, separators=(",", ":")) + "\n").encode()

    entries = {"pack.mcmeta": encode({"pack": {
        "description": "Horizon Infinity | Core, Relay and Workshop items",
        "min_format": [104, 0], "max_format": [104, 0],
    }})}
    for item, namespace in ITEMS.items():
        base = f"assets/{namespace}"
        name = f"{namespace}:item/{item}"
        entries[f"{base}/items/{item}.json"] = encode({"model": {"type": "minecraft:model", "model": name}})
        entries[f"{base}/models/item/{item}.json"] = encode({
            "parent": "minecraft:item/generated", "textures": {"layer0": name},
        })
        entries[f"{base}/textures/item/{item}.png"] = (HERE / "infinity-items" / (item + ".png")).read_bytes()
    entries["pack.png"] = entries["assets/infinity_core/textures/item/infinity_core.png"]
    output = BytesIO()
    with ZipFile(output, "w") as z:
        for name, data in sorted(entries.items()):
            info = ZipInfo(name)
            info.create_system = 0
            z.writestr(info, data)
    return output.getvalue()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    archive = prepare()
    checksum = f"{sha256(archive).hexdigest()}  {TARGET.name}\n".encode()
    for path, data in [(TARGET, archive), (TARGET.with_suffix(".zip.sha256"), checksum)]:
        if args.check:
            if path.read_bytes() != data:
                raise SystemExit(f"Stale item pack output: {path}")
        else:
            path.write_bytes(data)
    print(checksum.decode().strip())
