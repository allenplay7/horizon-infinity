"""Prepare a local Illager Warship datapack from the ATM10 8.8 archive."""

import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import tempfile
import urllib.request
from zipfile import BadZipFile, ZIP_DEFLATED, ZipFile, ZipInfo


SOURCE = {
    "project": 1091632,
    "file": 6561660,
    "version": "1.0.1",
    "game": "1.21.1",
    "loader": "NeoForge",
    "author": "Wario",
    "license": "Academic Free License v3.0",
    "size": 71280,
    "sha256": "e4c132c07d1aa04edc55b6e405657992c3d36da6f9f25ec8f460db405c5a7b32",
    "url": "https://edge.forgecdn.net/files/6561/660/illagerwarship-1.0.1-neoforge-1.21.1.jar",
}
TARGET = {"game": "26.4.1", "horizon": "0342a42", "pack_format": [129, 0]}
FILENAME = "illager-warship-local.zip"
DATA = "data/illagerwarship"
POOL = f"{DATA}/worldgen/template_pool/warship.json"
MEMBERS = (
    f"{DATA}/structure/warshipfix.nbt",
    f"{DATA}/worldgen/structure/warship.json",
    f"{DATA}/worldgen/structure_set/warship.json",
    POOL,
)


def read_source(local_jar):
    if local_jar is None:
        with urllib.request.urlopen(SOURCE["url"], timeout=30) as stream:
            return stream.read(SOURCE["size"] + 1)
    with local_jar.open("rb") as stream:
        return stream.read(SOURCE["size"] + 1)


def convert(archive):
    if len(archive) != SOURCE["size"] or hashlib.sha256(archive).hexdigest() != SOURCE["sha256"]:
        raise ValueError(f"Archive must match Illager Warship CurseForge file {SOURCE['file']}")
    with ZipFile(io.BytesIO(archive)) as jar:
        files = {name: jar.read(name) for name in MEMBERS}

    structure_path = f"{DATA}/worldgen/structure/warship.json"
    structure = json.loads(files[structure_path])
    structure["biomes"] = [name if ":" in name else "minecraft:" + name for name in structure["biomes"]]
    files[structure_path] = json.dumps(structure, indent=2).encode() + b"\n"

    pool = json.loads(files[POOL])
    processor = pool["elements"][0]["element"]["processors"]["processors"][0]
    if processor != {
        "processor_type": "minecraft:block_ignore",
        "blocks": [{"Name": "minecraft:structure_block"}],
    }:
        raise ValueError("Unexpected Illager Warship processor")
    processor["blocks"] = ["minecraft:structure_block"]
    files[POOL] = json.dumps(pool, indent=2).encode() + b"\n"
    files["pack.mcmeta"] = json.dumps({
        "pack": {
            "description": "Illager Warship by Wario (AFL-3.0), local Horizon adaptation",
            "min_format": TARGET["pack_format"],
            "max_format": TARGET["pack_format"],
        }
    }, indent=2).encode() + b"\n"

    output = io.BytesIO()
    with ZipFile(output, "w") as pack:
        for name, data in files.items():
            pack.writestr(ZipInfo(name), data, compress_type=ZIP_DEFLATED)
    return output.getvalue()


def stage(world, payload, *, apply=False):
    world = Path(os.path.abspath(world))
    if world.resolve() != world or not world.is_dir():
        raise ValueError("Use a real, existing pre-creation world directory")
    unexpected = sorted(entry.name for entry in world.iterdir() if entry.name != "datapacks")
    if unexpected:
        raise ValueError(f"World directory already contains {', '.join(unexpected)}")

    datapacks = world / "datapacks"
    if datapacks.resolve() != datapacks or not datapacks.is_dir():
        raise ValueError("Use a real, existing world datapacks directory")
    destination = datapacks / FILENAME
    present = False
    for entry in datapacks.iterdir():
        if entry.is_symlink() or entry.resolve() != entry:
            raise ValueError(f"Refusing redirected datapack {entry.name}")
        if entry == destination:
            if not entry.is_file() or entry.read_bytes() != payload:
                raise ValueError(f"Refusing to replace {entry}")
            present = True
        elif entry.is_dir():
            if any((entry / name).exists() for name in MEMBERS):
                raise ValueError(f"Illager Warship path collision in {entry.name}")
        elif entry.suffix.lower() == ".zip":
            with ZipFile(entry) as pack:
                if set(MEMBERS).intersection(pack.namelist()):
                    raise ValueError(f"Illager Warship path collision in {entry.name}")

    if present:
        return destination, "Already staged"
    if not apply:
        return destination, "Would stage"
    with tempfile.TemporaryDirectory(prefix=".warship-", dir=datapacks) as temporary:
        pending = Path(temporary) / FILENAME
        pending.write_bytes(payload)
        os.link(pending, destination)
    return destination, "Staged"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("world", type=Path, help="Uncreated world folder containing datapacks/")
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--jar", type=Path, help="Use the exact original local archive")
    source.add_argument("--fetch", action="store_true", help="Read the pinned file from CurseForge")
    parser.add_argument("--apply", action="store_true", help="Write one new local datapack ZIP")
    args = parser.parse_args()
    try:
        payload = convert(read_source(args.jar))
        path, message = stage(args.world, payload, apply=args.apply)
    except (OSError, ValueError, BadZipFile) as error:
        parser.exit(1, f"{error}\n")
    print(f"{message} {path}")
    print(f"SHA-256 {hashlib.sha256(payload).hexdigest()}")


if __name__ == "__main__":
    main()
