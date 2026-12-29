"""Add inventory model declarations for the pinned Functional Storage drawers."""

import argparse
from io import BytesIO
import json
from pathlib import Path
import tomllib
from zipfile import BadZipFile, ZipFile, ZipInfo


NAMESPACE = "functionalstorage"
VERSION = "0.2.31"
FORMAT = [104, 0]
ASSETS = f"assets/{NAMESPACE}"
DATA = f"data/{NAMESPACE}/horizon"
WOODS = (
    "acacia", "birch", "cherry", "crimson", "dark_oak",
    "jungle", "mangrove", "oak", "spruce", "warped",
)
DRAWER_IDS = frozenset(
    {f"{wood}_{slots}" for wood in WOODS for slots in (1, 2, 4)}
    | {f"{kind}_{slots}" for kind in ("fluid", "framed") for slots in (1, 2, 4)}
    | {"compacting_drawer", "ender_drawer", "simple_compacting_drawer"}
)


def unique_members(archive):
    names = set(archive.namelist())
    if len(names) != len(archive.infolist()):
        raise ValueError("Input archive contains duplicate member names")
    return names


def declarations(hmod):
    with ZipFile(hmod) as archive:
        names = unique_members(archive)
        manifest = tomllib.loads(archive.read("horizon-mod.toml").decode())
        if (manifest.get("id"), manifest.get("version")) != (NAMESPACE, VERSION):
            raise ValueError(f"Expected {NAMESPACE} {VERSION}")

        tab = json.loads(archive.read(f"{DATA}/creative_tab/functional_storage.json"))
        registered = {
            item.removeprefix(f"{NAMESPACE}:")
            for item in tab["items"]
            if item.startswith(f"{NAMESPACE}:")
        }
        missing = {
            item for item in registered if f"{ASSETS}/items/{item}.json" not in names
        }
        if missing != DRAWER_IDS:
            raise ValueError(
                f"Unexpected missing drawer models: {', '.join(sorted(missing ^ DRAWER_IDS))}"
            )

        additions = {}
        for item in sorted(DRAWER_IDS):
            if f"{DATA}/block/{item}.json" not in names:
                raise ValueError(f"Missing block declaration for {item}")
            model = json.loads(archive.read(f"{ASSETS}/models/item/{item}.json"))
            if (model.get("parent") != f"{NAMESPACE}:block/{item}"
                    or f"{ASSETS}/models/block/{item}.json" not in names):
                raise ValueError(f"Missing or unexpected block model for {item}")
            declaration = {"model": {"type": "minecraft:model", "model": f"{NAMESPACE}:item/{item}"}}
            additions[f"{ASSETS}/items/{item}.json"] = json.dumps(
                declaration, sort_keys=True, separators=(",", ":")
            ).encode()
    return additions


def render(hmod, base):
    additions = declarations(hmod)
    with ZipFile(base) as archive:
        names = unique_members(archive)
        pack = json.loads(archive.read("pack.mcmeta"))["pack"]
        if any(pack.get(key) != FORMAT for key in ("min_format", "max_format")):
            raise ValueError("Expected a resource pack for format 104.0")
        overlap = names & additions.keys()
        if overlap:
            raise ValueError(f"Base pack already has drawer declarations: {', '.join(sorted(overlap))}")
        files = {name: archive.read(name) for name in names}
    files.update(additions)

    data = BytesIO()
    with ZipFile(data, "w") as archive:
        for name, contents in sorted(files.items()):
            info = ZipInfo(name)
            info.create_system = 3
            info.external_attr = (0o40755 if info.is_dir() else 0o100644) << 16
            archive.writestr(info, contents)
    return data.getvalue()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("hmod", type=Path)
    parser.add_argument("base", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        data = render(args.hmod, args.base)
        with args.output.open("xb") as archive:
            archive.write(data)
    except (BadZipFile, KeyError, OSError, ValueError) as error:
        parser.exit(1, f"Functional Storage drawer models: {error}\n")


if __name__ == "__main__":
    main()
