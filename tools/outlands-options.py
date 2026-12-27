"""Keep the client and dedicated world selections in sync."""


import hashlib
import json
import re
import runpy
from pathlib import Path


EXPEDITION_ID = "infinity_expedition"
EXPEDITION_FILE = "infinity_expedition-0.1.0.hmod"
EXPEDITION_SHA256 = "00697f6bada3bd4e5893d43c210e5ccddb362a462fd69c1ff1b1ef6495fd9b8e"
CORE_DIRECTORIES = {"infinity_core": "dist", "infinity_expedition_core": "progression/build"}
TOOL_WEAR = "durabilityviewer"
HARVEST = runpy.run_path(str(Path(__file__).with_name("ae2-harvest.py")))


def full_outlands(args):
    return args.outlands and not args.bare and (not args.world_packs or args.atm_structures is not None)


def read_expedition(root):
    payload = (root / "progression" / "build" / EXPEDITION_FILE).read_bytes()
    if hashlib.sha256(payload).hexdigest() != EXPEDITION_SHA256:
        raise ValueError("Base Infinity Expedition archive differs from its reviewed pin")
    return payload


def core_pins(root):
    pins = json.loads((root / "pack/content.lock.json").read_bytes())
    return {key: pins[key] for key in CORE_DIRECTORIES}


def read_outlands_quests(root):
    packages = [(EXPEDITION_ID, EXPEDITION_FILE, read_expedition(root))]
    for key, pin in core_pins(root).items():
        payload = (root / CORE_DIRECTORIES[key] / pin["file"]).read_bytes()
        if hashlib.sha256(payload).hexdigest() != pin["sha256"]:
            raise ValueError(f"{key} archive differs from its reviewed pin")
        if key == HARVEST["KEY"]:
            if pin["file"] != HARVEST["FILE"] or pin["sha256"] != HARVEST["ORIGINAL"]:
                raise ValueError("Review the Infinity Core pickaxe repair for this release")
            payload = HARVEST["payload"](payload)
        packages.append((key, pin["file"], payload))
    return packages


def stage_outlands_quests(mods, packages):
    for key, filename, payload in packages:
        with (mods / filename).open("xb") as stream:
            stream.write(payload)
        yield key


def stage_patches(args, cache, pins):
    if not full_outlands(args):
        return {}
    patches = {}
    if getattr(args, "ae2_terminal", False):
        worker = runpy.run_path(str(Path(__file__).with_name("outlands-ae2.py")))
        patches["ae2_horizon"] = worker["resolve"](cache, pins["ae2_horizon"])
    for stock, key, script in (
        (args.stock_jei, "jei_horizon", "jei-batches.py"),
        (args.stock_storage, "refined_storage_horizon", "miner-power.py"),
        (args.stock_map, "chunkmap", "map-scan.py"),
        (args.stock_waila, "gearbox_waila", "waila-replies.py"),
    ):
        if not stock:
            worker = runpy.run_path(str(Path(__file__).with_name(script)))
            patches[key] = worker["verify"](cache, pins[key])
    if "infinity_nexus_miner" in pins or "infinity_nexus_core" in pins:
        worker = runpy.run_path(str(Path(__file__).with_name("miner-inventory.py")))
        patches.update(worker["verify"](cache, pins))
    return patches


def tool_wear_pin(root, stock):
    original = {"file": stock["url"].rsplit("/", 1)[-1], "version": stock["version"],
                "sha256": stock["sha256"]}
    pin = json.loads((root / "pack/tool-wear.json").read_bytes())
    if (pin["id"] != TOOL_WEAR or pin["source"] != original
            or pin["file"] != original["file"] or pin["file"] != "durabilityviewer.hmod"
            or pin["version"] != "1.13.1+infinity.1"
            or not re.fullmatch(r"[a-f0-9]{64}", pin["sha256"])
            or pin["sha256"] == original["sha256"]):
        raise ValueError("Unexpected reviewed Durability Viewer pin")
    return pin


def select_archive(cache, key, pin, patches):
    if key in patches:
        return patches[key]
    return cache / pin["url"].split("/")[-1], pin["sha256"]


def add_options(parser, *, client):
    parser.add_argument("--ae2-terminal", action="store_true",
                        help="Use the reviewed AE2 CPU and terminal patch on every full Outlands host and client")
    parser.add_argument("--stock-jei", action="store_true",
                        help="Use registry JEI instead of the full Outlands recipe batching fix")
    parser.add_argument("--stock-storage", action="store_true",
                        help="Use registry Refined Storage, which can lose Importer items when a disk refuses them")
    parser.add_argument("--stock-map", action="store_true",
                        help="Use registry Chunk Map instead of the full Outlands scan fix")
    parser.add_argument("--stock-waila", action="store_true",
                        help="Use registry GearBox WAILA instead of the full Outlands reply fix")
    world = parser.add_mutually_exclusive_group()
    world.add_argument("--bare", action="store_true", help="Install Outlands without world packs")
    world.add_argument("--world-packs", action="store_true", help="Install six ZIPs without ATM structures")
    parser.add_argument("--atm-structures", type=Path, metavar="HELLISHTRIALS_JAR",
                        help="Use the pinned local Nether Trials JAR in place of its download")
    toggle(parser, "small-structures", "Small Structures on both client and host")
    toggle(parser, "compression", "Compact Blocks and its Outlands world datapack")
    toggle(parser, "expedition", "Infinity Expedition and the Infinity Core pair")
    if client:
        toggle(parser, "client-extras", "FPS Overlay, Particle Rain and Smooth Swapping on the client")


def toggle(parser, flag, label):
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--" + flag, action="store_true", default=None, help="Include " + label + " (default)")
    group.add_argument("--no-" + flag, action="store_false", dest=flag.replace("-", "_"), default=None,
                       help="Skip " + label)


def resolve(parser, args):
    if not args.outlands and (args.bare or args.world_packs or args.atm_structures):
        parser.error("--bare, --world-packs and --atm-structures require --outlands")
    if args.bare and args.atm_structures:
        parser.error("--bare cannot be combined with --atm-structures")
    full = full_outlands(args)
    for flag in ("ae2_terminal", "stock_jei", "stock_storage", "stock_map", "stock_waila"):
        if getattr(args, flag) and not full:
            parser.error(f"--{flag.replace('_', '-')} requires the full --outlands setup")
    for name in ("small_structures", "compression", "expedition", "client_extras"):
        if hasattr(args, name):
            choice = getattr(args, name)
            if choice is not None and not full:
                parser.error(f"The {name.replace('_', ' ')} option requires the full --outlands setup")
            setattr(args, name, full if choice is None else choice)
    return args
