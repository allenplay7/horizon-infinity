"""Prepare the server-side subset in a new directory. Never write acceptance or credentials."""
import argparse
import os
from pathlib import Path
import runpy
import shutil
import tempfile
from zipfile import BadZipFile

TOOLS = Path(__file__).resolve().parent


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--outlands", action="store_true")
    parser.add_argument("--frontier", action="store_true")
    parser.add_argument("--expanded", action="store_true")
    world = parser.add_mutually_exclusive_group()
    world.add_argument("--bare", action="store_true", help="Install Outlands without world packs")
    world.add_argument("--world-packs", action="store_true", help="Install six world ZIPs without ATM structures")
    parser.add_argument("--share", action="store_true")
    parser.add_argument("--atm-structures", type=Path, metavar="HELLISHTRIALS_JAR",
                        help="Use the exact local Nether Trials JAR for the eight-ZIP Outlands world")
    parser.add_argument("--small-structures", action="store_true", help="Add Small Structures to a fresh eight-ZIP Outlands world")
    args = parser.parse_args(argv)
    if (args.bare or args.world_packs or args.atm_structures or args.small_structures) and not args.outlands:
        parser.error("--bare, --world-packs, --atm-structures and --small-structures require --outlands")
    if args.bare and args.atm_structures:
        parser.error("--bare cannot be combined with --atm-structures")
    if args.small_structures and (args.bare or (args.world_packs and args.atm_structures is None)):
        parser.error("--small-structures requires the full eight-ZIP Outlands setup")
    return args


def stage(args):
    out = args.destination
    if out.exists() or out.is_symlink():
        raise FileExistsError(out)
    cache = Path(os.getenv("INFINITY_CACHE", TOOLS.parent / ".cache"))
    world_worker = None
    structures = None
    if args.outlands and not args.bare:
        world_worker = runpy.run_path(str(TOOLS / "outlands-world.py"))
        structures = world_worker["preflight"](
            cache, jar=args.atm_structures, include_structures=not args.world_packs or args.atm_structures is not None,
            **({"small_structures": True} if args.small_structures else {}),
        )
    base = runpy.run_path(str(TOOLS / "build-pack.py"))
    frontier = args.frontier or args.outlands
    expanded = args.expanded or frontier
    if frontier:
        all_pins = runpy.run_path(str(TOOLS / "build-frontier.py"))["build"](outlands=args.outlands)
    elif expanded:
        runpy.run_path(str(TOOLS / "build-expanded.py"))["build"]()
    else:
        base["build"]()

    out.mkdir(exist_ok=False, parents=True)
    mods = out / "horizon-mods"
    mods.mkdir()
    read = base["read"]
    pins = read("pack/pack.lock.json")
    dependencies = read("database/dependencies.json")
    server = {i: pins[i] for i, v in dependencies.items() if v["side"] != "client"}
    if expanded:
        expansion = read("pack/expansion.lock.json")["mods"]
        server.update({i: p for i, p in expansion.items() if p["side"] != "client"})
    if frontier:
        sides = dependencies | expansion | read("pack/frontier.json")["packages"]
        if args.outlands:
            sides.update(read("pack/outlands.json")["packages"])
        server = {i: p for i, p in all_pins.items() if sides[i]["side"] != "client"}

    for i, pin in server.items():
        archive = cache / pin["url"].split("/")[-1]
        if base["digest"](archive.read_bytes()) != pin["sha256"]:
            raise ValueError(f"Archive differs from pin: {i}")
        if args.share:
            (mods / archive.name).hardlink_to(archive)
        else:
            shutil.copy(archive, mods)
    (out / "horizon-mods.txt").write_text("".join(f"mod.{i}:true\n" for i in server))

    configs = runpy.run_path(str(TOOLS / "generate-configs.py"))
    with tempfile.TemporaryDirectory() as temporary:
        settings = Path(temporary)
        configs["apply"](settings)
        for i, record in read("configs/settings.json").items():
            if i in server and record["scope"] == "common" and record["file"]:
                destination = out / "config" / record["file"]
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(settings / "config" / record["file"], destination)
    if expanded:
        configs["seed_expansion"](out)
    if world_worker is not None:
        world_options = {"atm_structures": structures} if structures is not None else {}
        if args.small_structures:
            world_options["small_structures"] = True
        world_worker["prepare"](out, cache, server=True, **world_options)
    print(len(server), "server packages staged")
    if world_worker is not None:
        print("Before first startup set the server world name to InfinityOutlandsPlus.")


if __name__ == "__main__":
    try:
        stage(parse_args())
    except (ValueError, OSError, BadZipFile) as error:
        raise SystemExit(str(error)) from None
