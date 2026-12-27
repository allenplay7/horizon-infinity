"""Prepare or verify an Outlands registry server from a matching Horizon installation."""
from argparse import ArgumentParser
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import runpy
import shutil
from tempfile import TemporaryDirectory
import tomllib
from zipfile import BadZipFile, ZipFile

ROOT = Path(__file__).resolve().parents[1]
INSTALL = runpy.run_path(str(ROOT / "tools/install-registry.py"))


def server_pins(pack, sides):
    if (set(sides) != {m["id"] for m in pack["mods"]} or
            set(sides.values()) - {"both", "client", "server"}):
        raise ValueError("Mod side list does not match the release")
    return {m["id"]: m for m in pack["mods"] if sides[m["id"]] != "client"}


def verify_archive(path, pin, side):
    data = path.read_bytes()
    if sha256(data).hexdigest() != pin["sha256"]:
        raise ValueError("Archive differs from release pin: " + path.name)
    with ZipFile(BytesIO(data)) as archive:
        mod = tomllib.loads(archive.read("horizon-mod.toml").decode())
    if (mod["id"], mod["version"], mod["side"]) != (pin["id"], pin["version"], side):
        raise ValueError("Wrong mod ID, version or side: " + path.name)


def verify_server(destination, pack, sides):
    pins = server_pins(pack, sides)
    mods = destination / "horizon-mods"
    if {f.name for f in mods.iterdir() if f.suffix.lower() == ".hmod"} != {k + ".hmod" for k in pins}:
        raise ValueError("Unexpected or missing server .hmod files")
    flags = (destination / "horizon-mods.txt").read_text("utf-8-sig").splitlines()
    enabled = [s.strip() for s in flags if s.strip().startswith("mod.")]
    if sorted(enabled) != sorted("mod." + k + ":true" for k in pins):
        raise ValueError("Missing, disabled or conflicting server mod settings")
    for key, pin in pins.items():
        verify_archive(mods / (key + ".hmod"), pin, sides[key])


def stage(profile, destination, pack, data, sides, share=False):
    if os.path.lexists(destination):
        raise FileExistsError(f"Existing folder left untouched at {destination}. Use --check.")
    pins = server_pins(pack, sides)
    INSTALL["verify"](profile, pack, data)
    source = profile / "home/horizon-mods"
    destination.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=destination.parent, prefix=".outlands-") as tmp:
        root = Path(tmp) / "server"
        mods = root / "horizon-mods"
        mods.mkdir(parents=True)
        for pin in pack["mods"]:
            key = pin["id"]
            path = source / (key + ".hmod")
            if key not in pins:
                verify_archive(path, pin, "client")
            elif share:
                (mods / path.name).hardlink_to(path)
            else:
                shutil.copyfile(path, mods / path.name)
        flags = "".join(f"mod.{key}:true\n" for key in sorted(pins))
        (root / "horizon-mods.txt").write_bytes(flags.encode())
        verify_server(root, pack, sides)
        root.rename(destination)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path, help="New server folder, or existing folder with --check")
    options = parser.add_mutually_exclusive_group()
    options.add_argument("--check", action="store_true", help="Verify server mod files offline")
    options.add_argument("--share", action="store_true", help="Hard-link archives on the same drive")
    parser.add_argument("--profile", type=Path, help="Path to the installed folder containing pack.json")
    args = parser.parse_args()
    try:
        pack, data = INSTALL["release"]()
        sides = json.loads((ROOT / "registry/sides.json").read_bytes())
        if args.check:
            verify_server(args.destination, pack, sides)
        else:
            profile = args.profile or INSTALL["game_home"]() / "horizon-packs" / pack["id"]
            stage(profile, args.destination, pack, data, sides, args.share)
        count = len(server_pins(pack, sides))
        print(f"Verified {count} server packages for {pack['name']} {pack['version']} in {args.destination}.")
    except (ValueError, KeyError, OSError, BadZipFile) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
