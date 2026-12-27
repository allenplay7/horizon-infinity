"""Check Compact Blocks 0.1.0 to 0.1.1 on closed, disposable Outlands world copies."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import runpy
import sys
import tomllib
from uuid import UUID
from zipfile import BadZipFile, ZipFile


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "integrations/materials"))
from horizon_chunks import _NBT, _inflate, _read_bounded, block_entities, chunks, decode, world_packs


COMPRESSION = runpy.run_path(str(ROOT / "tools/outlands-compression.py"))
LOCK = COMPRESSION["LOCK"]
RECIPES = COMPRESSION["RECIPES"]
MOD = COMPRESSION["MOD"]
PREFIX = MOD + ":"
OVERLAY = LOCK["overlay"]["file"]
TIERS = ("compact_", "double_compact_", "triple_compact_")
ITEM_TIERS = {
    PREFIX + prefix + material: tier
    for tier, prefix in enumerate(TIERS, 1)
    for material in LOCK["materials"]
}
CONTAINERS = {"minecraft:chest", "minecraft:trapped_chest", "minecraft:barrel"}


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def compare_packages(old, candidate):
    """Check registered block/item IDs, assets and data under both manifests."""
    with ZipFile(old) as first, ZipFile(candidate) as second:
        members = set(first.namelist())
        if members != set(second.namelist()) or any(
            len(archive.namelist()) != len(members) for archive in (first, second)
        ):
            raise ValueError("Compact Blocks archive members differ")
        manifests = [tomllib.loads(z.read("horizon-mod.toml").decode()) for z in (first, second)]
        for manifest, version in zip(manifests, ("0.1.0", "0.1.1"), strict=True):
            if (manifest.pop("version"), manifest["id"], manifest["side"], manifest["api"]) != (
                version, MOD, "both", "0.2"
            ) or any(key in manifest for key in ("wasm", "native", "jar")):
                raise ValueError(f"Unexpected Compact Blocks {version} manifest")
        if manifests[0] != manifests[1]:
            raise ValueError("Compact Blocks manifest changed beyond its version")
        if any(not name.startswith(("data/", "assets/")) and name not in {"icon.png", "horizon-mod.toml"}
               for name in members):
            raise ValueError("Expected data-only Compact Blocks archives")
        for folder in (f"data/{MOD}/horizon/block/", f"assets/{MOD}/items/"):
            ids = {PREFIX + name[len(folder):-5] for name in members
                   if name.startswith(folder) and name.endswith(".json")}
            if ids != ITEM_TIERS.keys():
                raise ValueError(f"Unexpected Compact Blocks IDs in {folder}")
        for name in sorted(members - {"horizon-mod.toml"}):
            before, after = first.read(name), second.read(name)
            if name.endswith(".json"):
                before, after = json.loads(before), json.loads(after)
            elif name == f"assets/{MOD}/license.txt":
                before, after = before.splitlines(), after.splitlines()
            if before != after:
                raise ValueError(f"Compact Blocks data or asset changed: {name}")


def verify_archives(cache, candidate):
    """Use only the reviewed local files and reproduce the pinned Outlands recipe ZIP."""
    review = json.loads((ROOT / "tests/compression-update.json").read_bytes())
    stock, vast = (LOCK["inputs"][key] for key in (MOD, COMPRESSION["VAST"]))
    if review["compared_with"] != stock or review["vastcompressed"] != vast or review["overlay"] != LOCK["overlay"]:
        raise ValueError("Compact Blocks candidate was tested against a different Outlands baseline")
    old, unchanged = cache / stock["file"], cache / vast["file"]
    for path, expected in ((old, stock), (candidate, review[MOD]), (unchanged, vast)):
        if digest(path) != expected["sha256"]:
            raise ValueError(f"Archive checksum differs for reviewed {expected['version']}: {path.name}")
    compare_packages(old, candidate)
    baseline, _ = RECIPES["prepare"](old, unchanged, with_valor=False)
    inspected = RECIPES["EXPAND"]["inspect"](candidate)
    proposed, _ = RECIPES["assemble"](candidate, unchanged, inspected, with_valor=False)
    if proposed != baseline or sha256(baseline).hexdigest() != LOCK["overlay"]["sha256"]:
        raise ValueError("Rebuilt Outlands compression ZIP differs from review")


def item_slots(stacks, label):
    """Return direct Compact Blocks stacks in their saved slots, including components."""
    if not isinstance(stacks, list):
        raise ValueError(f"Invalid inventory in {label}")
    found = {}
    seen = set()
    for item in stacks:
        if not isinstance(item, dict):
            raise ValueError(f"Invalid item in {label}")
        slot, name, count = item.get("Slot"), item.get("id"), item.get("count", 1)
        if type(slot) is not int or slot in seen or not isinstance(name, str):
            raise ValueError(f"Invalid or duplicate inventory slot in {label}")
        seen.add(slot)
        if name.startswith(PREFIX):
            if name not in ITEM_TIERS or type(count) is not int or not 1 <= count <= 64:
                raise ValueError(f"Invalid Compact Blocks stack {name} in {label}")
            found[slot] = item | {"count": count}
    return found


def snapshot(world, points, players):
    """Snapshot Compact Blocks in selected Overworld chunks and player inventories."""
    if digest(world / "datapacks" / OVERLAY) != LOCK["overlay"]["sha256"]:
        raise ValueError(f"Unexpected compression ZIP in {world}")
    if "file/" + OVERLAY not in world_packs(world):
        raise ValueError(f"Compression ZIP is disabled in {world}")

    placed = {}
    containers = {}
    required = {tuple(point) for point in points}
    for point, raw in chunks(world, "minecraft:overworld"):
        if point not in required:
            continue
        column = decode(raw)
        if column is None or column[:2] != point:
            raise ValueError(f"Incomplete Overworld fixture chunk {point}")
        cx, cz = point
        for sy, section in column[2].items():
            for i, name in enumerate(section["block_states"]):
                if name.startswith(PREFIX):
                    if name not in ITEM_TIERS:
                        raise ValueError(f"Unregistered Compact Blocks block {name} in chunk {point}")
                    placed[(cx * 16 + i % 16, sy * 16 + i // 256, cz * 16 + i // 16 % 16)] = name
        for position, entity in block_entities(raw).items():
            if entity.get("id") not in CONTAINERS:
                continue
            slots = item_slots(entity.get("Items", []), f"container {position}")
            if slots:
                x, y, z = position
                section = column[2].get(y // 16)
                index = (y % 16) * 256 + (z % 16) * 16 + x % 16
                block = section["block_states"][index] if section is not None else None
                if (x // 16, z // 16) != point or block not in CONTAINERS:
                    raise ValueError(f"Missing container block at {position}")
                containers[position] = (block, entity["id"], slots)
        required.remove(point)
        if not required:
            break
    if required:
        raise ValueError(f"Missing Overworld fixture chunks {sorted(required)}")

    inventories = {}
    for player in players:
        path = world / "players" / "data" / f"{player}.dat"
        data = _NBT(_inflate(_read_bounded(path), 1)).root()
        inventories[player] = item_slots(data.get("Inventory", []), f"player {player}")
    return {"placed blocks": placed, "container stacks": containers, "player stacks": inventories}


def verify_coverage(state):
    samples = {
        "placed blocks": state["placed blocks"].values(),
        "container stacks": (item["id"] for _, _, slots in state["container stacks"].values()
                             for item in slots.values()),
        "player stacks": (item["id"] for slots in state["player stacks"].values() for item in slots.values()),
    }
    for label, items in samples.items():
        missing = {1, 2, 3} - {ITEM_TIERS[item] for item in items}
        if missing:
            raise ValueError(f"Baseline {label} is missing Compact Blocks tiers {sorted(missing)}")


def compare_worlds(before, after):
    for label, original in before.items():
        revised = after[label]
        if original != revised:
            key = next(key for key in sorted(original.keys() | revised.keys()) if original.get(key) != revised.get(key))
            raise ValueError(f"Compact Blocks {label} changed at {key}")


def main(argv=None):
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog="Prepare the baseline on 0.1.0 with each tier placed, in a chest or barrel, and in the player "
               "inventory. Use --after on a separate copy after opening, cleanly stopping and reopening on 0.1.1.",
    )
    parser.add_argument("candidate", type=Path, help="local Compact Blocks 0.1.1 .hmod")
    parser.add_argument("before", type=Path, help="stopped 0.1.0 disposable world directory")
    parser.add_argument("--after", type=Path, help="separate stopped 0.1.1 disposable world directory")
    parser.add_argument("--chunk", type=int, nargs=2, required=True, action="append", metavar=("X", "Z"),
                        help="Overworld fixture chunk coordinates, repeatable")
    parser.add_argument("--player", type=UUID, required=True, action="append", help="guest UUID, repeatable")
    parser.add_argument("--cache", type=Path, default=Path(os.getenv("INFINITY_CACHE", ROOT / ".cache")),
                        help="local cache with the pinned Compact Blocks 0.1.0 and VastCompressed archives")
    args = parser.parse_args(argv)
    try:
        if args.after is not None and args.before.resolve() == args.after.resolve():
            raise ValueError("Use separate before and after world directories")
        verify_archives(args.cache, args.candidate)
        baseline = snapshot(args.before, args.chunk, args.player)
        verify_coverage(baseline)
        if args.after is not None:
            compare_worlds(baseline, snapshot(args.after, args.chunk, args.player))
    except (OSError, ValueError, KeyError, TypeError, BadZipFile) as error:
        parser.exit(1, f"{error}\n")
    print(f"Verified {len(ITEM_TIERS)} Compact Blocks IDs and the pinned Outlands compression ZIP.")
    if args.after is None:
        print("All three tiers are present in the baseline blocks, containers and player inventory. Rehearsal pending.")
    else:
        print("Compact Blocks positions and direct inventory slots match across the supplied fixture saves.")


if __name__ == "__main__":
    main()
