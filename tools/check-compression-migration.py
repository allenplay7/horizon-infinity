"""Compare Compact Blocks releases on stopped, disposable Outlands or Workshop worlds."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import runpy
import sys
import tomllib
from uuid import UUID
from zipfile import BadZipFile, ZipFile


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "integrations/materials"))
from horizon_chunks import _NBT, _inflate, _read_bounded, block_entities, chunks, decode, world_packs


RECIPES = runpy.run_path(str(ROOT / "integrations/recipes/compact.py"))
DEFAULT_COMPARISON = ROOT / "tests/compression-update.json"
WORKSHOP_COMPARISON = ROOT / "tests/compression-workshop.json"
MOD = RECIPES["MOD"]
VAST = "vastcompressed"
PREFIX = MOD + ":"
OVERLAY = "zzz_infinity_compression.zip"
WORKSHOP_OVERLAY = RECIPES["NAME"]
TIERS = ("compact_", "double_compact_", "triple_compact_")
ITEM_TIERS = {
    PREFIX + prefix + material: tier
    for tier, prefix in enumerate(TIERS, 1)
    for material in RECIPES["MATERIALS"]
}
CONTAINERS = {"minecraft:chest", "minecraft:trapped_chest", "minecraft:barrel"}


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def compare_packages(old, candidate, versions):
    """Check registered block/item IDs, assets and data under both manifests."""
    with ZipFile(old) as first, ZipFile(candidate) as second:
        members = set(first.namelist())
        if members != set(second.namelist()) or any(
            len(archive.namelist()) != len(members) for archive in (first, second)
        ):
            raise ValueError("Compact Blocks archive members differ")
        manifests = [tomllib.loads(z.read("horizon-mod.toml").decode()) for z in (first, second)]
        for manifest, version in zip(manifests, versions, strict=True):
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


def read_comparison(path=None, *, workshop=False):
    """Read exact comparison inputs independently of active install pins."""
    review = json.loads((path or DEFAULT_COMPARISON).read_bytes())
    if workshop and path is None:
        workshop_review = json.loads(WORKSHOP_COMPARISON.read_bytes())
        if any(workshop_review[key] != review[key] for key in (MOD, VAST)):
            raise ValueError("Historical Workshop and Outlands archive pins differ")
        review["overlay"] = workshop_review["overlay"]
    for key in ("compared_with", MOD, VAST, "overlay"):
        pin = review[key]
        if not re.fullmatch("[0-9a-f]{64}", pin["sha256"]):
            raise ValueError(f"Expected SHA-256 for comparison input {key}")
        if key != "overlay" and not (isinstance(pin["version"], str) and pin["version"].strip()):
            raise ValueError(f"Expected a version for comparison input {key}")
    for key in ("compared_with", VAST):
        if not re.fullmatch(r"[^/\\:]+[.]hmod", review[key]["file"]):
            raise ValueError(f"Expected a local archive filename for comparison input {key}")
    expected = WORKSHOP_OVERLAY if workshop else OVERLAY
    if review["overlay"]["file"] != expected:
        edition = "Workshop" if workshop else "Outlands"
        raise ValueError(f"Expected {edition} compression overlay {expected}")
    return review


def overlay_file(overlay):
    name = overlay.get("file", OVERLAY)
    if name not in (OVERLAY, WORKSHOP_OVERLAY):
        raise ValueError(f"Unexpected compression ZIP filename {name}")
    return name


def verify_archives(cache, candidate, review=None):
    """Check local input archives and reproduce the selected recipe ZIP in memory."""
    if review is None:
        review = read_comparison()
    with_valor = overlay_file(review["overlay"]) == WORKSHOP_OVERLAY
    stock, vast = review["compared_with"], review[VAST]
    old, unchanged = cache / stock["file"], cache / vast["file"]
    inspect = RECIPES["EXPAND"]["inspect"]
    packages = []
    for path, key, expected in ((old, MOD, stock), (candidate, MOD, review[MOD]), (unchanged, VAST, vast)):
        pin = expected | {"size": path.stat().st_size, "kind": "data", "api": "0.2", "side": "both"}
        packages.append(inspect(path, key, pin))
    compare_packages(old, candidate, (stock["version"], review[MOD]["version"]))
    baseline, _ = RECIPES["assemble"](old, unchanged, packages[0], with_valor=with_valor)
    proposed, _ = RECIPES["assemble"](candidate, unchanged, packages[1], with_valor=with_valor)
    if proposed != baseline or sha256(baseline).hexdigest() != review["overlay"]["sha256"]:
        edition = "Workshop" if with_valor else "Outlands"
        raise ValueError(f"Rebuilt {edition} compression ZIP differs from comparison lock")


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


def snapshot(world, points, players, overlay=None):
    """Snapshot Compact Blocks in selected Overworld chunks and player inventories."""
    if overlay is None:
        overlay = read_comparison()["overlay"]
    name = overlay_file(overlay)
    if digest(world / "datapacks" / name) != overlay["sha256"]:
        raise ValueError(f"Unexpected compression ZIP in {world}")
    if "file/" + name not in world_packs(world):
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
        epilog="Prepare the baseline with each tier placed, in a chest or barrel, and in the player inventory. "
               "Use --after on a separate copy after opening, cleanly stopping and reopening on the candidate.",
    )
    parser.add_argument("candidate", type=Path, help="local candidate Compact Blocks .hmod")
    parser.add_argument("before", type=Path, help="stopped baseline disposable world directory")
    parser.add_argument("--after", type=Path, help="separate stopped candidate disposable world directory")
    parser.add_argument("--workshop", action="store_true",
                        help=f"verify {WORKSHOP_OVERLAY} with its Valor Core recipe")
    parser.add_argument("--comparison-lock", type=Path,
                        help="JSON pins for compared_with, compact_blocks, vastcompressed and overlay. "
                             "Default: the historical Outlands or Workshop comparison (0.1.0 to 0.1.1).")
    parser.add_argument("--chunk", type=int, nargs=2, required=True, action="append", metavar=("X", "Z"),
                        help="Overworld fixture chunk coordinates, repeatable")
    parser.add_argument("--player", type=UUID, required=True, action="append", help="guest UUID, repeatable")
    parser.add_argument("--cache", type=Path, default=Path(os.getenv("INFINITY_CACHE", ROOT / ".cache")),
                        help="local cache with the baseline Compact Blocks and VastCompressed archives")
    args = parser.parse_args(argv)
    try:
        if args.after is not None and args.before.resolve() == args.after.resolve():
            raise ValueError("Use separate before and after world directories")
        review = read_comparison(args.comparison_lock, workshop=args.workshop)
        verify_archives(args.cache, args.candidate, review)
        baseline = snapshot(args.before, args.chunk, args.player, review["overlay"])
        verify_coverage(baseline)
        if args.after is not None:
            compare_worlds(baseline, snapshot(args.after, args.chunk, args.player, review["overlay"]))
    except (OSError, ValueError, KeyError, TypeError, BadZipFile) as error:
        parser.exit(1, f"{error}\n")
    edition = "Workshop" if args.workshop else "Outlands"
    print(f"Verified {len(ITEM_TIERS)} Compact Blocks IDs and the pinned {edition} compression ZIP.")
    print(f"Compared Compact Blocks {review['compared_with']['version']} and {review[MOD]['version']}.")
    if args.after is None:
        print("All three tiers are present in the baseline blocks, containers and player inventory. Rehearsal pending.")
    else:
        print("Compact Blocks positions and direct inventory slots match across the supplied fixture saves.")


if __name__ == "__main__":
    main()
