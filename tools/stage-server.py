"""Prepare the server-side subset in a new directory. Never write acceptance or credentials."""
import argparse
import os
from pathlib import Path
import runpy
import shutil
import tempfile
from zipfile import BadZipFile

TOOLS = Path(__file__).resolve().parent


OPTIONS = runpy.run_path(str(Path(__file__).with_name("outlands-options.py")))


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--outlands", action="store_true")
    parser.add_argument("--frontier", action="store_true")
    parser.add_argument("--expanded", action="store_true")
    parser.add_argument("--share", action="store_true")
    OPTIONS["add_options"](parser, client=False)
    return OPTIONS["resolve"](parser, parser.parse_args(argv))


def stage(args):
    out = args.destination
    if out.exists() or out.is_symlink():
        raise FileExistsError(out)
    expedition = OPTIONS["read_expedition"](Path(__file__).resolve().parents[1]) if OPTIONS["full_outlands"](args) else None
    cache = Path(os.getenv("INFINITY_CACHE", TOOLS.parent / ".cache"))
    world_worker = None
    structures = None
    if args.outlands and not args.bare:
        world_worker = runpy.run_path(str(TOOLS / "outlands-world.py"))
        structures = world_worker["preflight"](
            cache, jar=args.atm_structures, include_structures=not args.world_packs or args.atm_structures is not None,
            **({"small_structures": True} if args.small_structures else {}),
        )
    compression = None
    if args.compression:
        compression = runpy.run_path(str(TOOLS / "outlands-compression.py"))
        compression_payload = compression["preflight"](cache)
    base = runpy.run_path(str(TOOLS / "build-pack.py"))
    frontier = args.frontier or args.outlands
    expanded = args.expanded or frontier
    if frontier:
        all_pins = runpy.run_path(str(TOOLS / "build-frontier.py"))["build"](outlands=args.outlands)
    elif expanded:
        runpy.run_path(str(TOOLS / "build-expanded.py"))["build"]()
    else:
        base["build"]()

    patches = OPTIONS["stage_patches"](args, cache, all_pins if frontier else {})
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
        archive, expected = OPTIONS["select_archive"](cache, i, pin, patches)
        if base["digest"](archive.read_bytes()) != expected:
            raise ValueError(f"Archive differs from pin: {i}")
        if args.share:
            (mods / archive.name).hardlink_to(archive)
        else:
            shutil.copy(archive, mods)
    enabled = list(server)
    if expedition is not None:
        enabled.append(OPTIONS["stage_expedition"](mods, expedition))
    (out / "horizon-mods.txt").write_text("".join(f"mod.{i}:true\n" for i in enabled))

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
    if compression is not None:
        compression["stage"](out, compression_payload, server=True)
    print(len(list(mods.glob("*.hmod"))), "server archives staged")
    if world_worker is not None:
        print("Before first startup set the server world name to InfinityOutlandsPlus.")


if __name__ == "__main__":
    try:
        stage(parse_args())
    except (ValueError, OSError, BadZipFile) as error:
        raise SystemExit(str(error)) from None
