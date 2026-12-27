"""Verify eight paired XNet routes and their capacity test in a closed Workshop save."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_dimensional import CHEST, NETHER, OVERWORLD, _by_slot, _totals, read_stores
from horizon_chunks import _read_bounded, block_entities, chunks, decode


FREQUENCIES = tuple(f"public,{channel}" for channel in range(4310, 4314))
COPPER = "minecraft:copper_ingot"
STONE = "minecraft:stone"
SHARED = (23, 24, 23, 24)
OPENED = {1, 2, 4, 7}
EARLIER_OUTPUT = (24, 9, 10, 23, 17, 14, 17, 16)
DRAIN_OUTPUT = (0, 17, 17, 0, 10, 9, 9, 8)


def layout(index):
    dimension, x, y, z = ((OVERWORLD, 353, 212, 294), (NETHER, 81, 120, 36))[index % 2]
    z += 3 * (index // 2)
    source = x + (5 if dimension == NETHER else 3)
    barrel = "minecraft:barrel"
    parts = {
        "controller": ((x, y, z), "xnet:controller"),
        "chest": ((source, y - 1, z), CHEST),
        "hopper": ((source, y - 2, z), "minecraft:hopper"),
        "lock": ((source - 1, y - 2, z), "minecraft:redstone_block"),
        "drain": ((source + 1, y - 2, z), barrel),
        "earlier": ((x + 7, y - 1, z), barrel),
        "output": ((x + 6, y - 1, z), barrel),
    }
    route = (
        f"{source},{y},{z},down,ext,10,0,w,stack,1,-,ignored,first,off,off,off,-,{COPPER},off,off,off,off;"
        f"{x + 6},{y},{z},down,ins,10,0,w,single,1,-,ignored,first,off,off,off,-,off,off,off,off"
    )
    return dimension, parts, route


def snapshot(world, blocked=False):
    endpoints = [{} for _ in range(8)]
    for dimension in (OVERWORLD, NETHER):
        needed = {}
        for index in range(8):
            area, parts, _ = layout(index)
            if area != dimension:
                continue
            if not blocked and index < 4:
                x, y, z = parts["controller"][0]
                parts["named"] = ((x + 7, y + 2, z), "minecraft:barrel")
            for name, (pos, block) in parts.items():
                x, _, z = pos
                needed.setdefault((x // 16, z // 16), []).append((index, name, pos, block))
        for key, raw in chunks(world, dimension):
            if key not in needed:
                continue
            chunk = decode(raw)
            if chunk is None or chunk[:2] != key:
                raise ValueError(f"Incomplete XNet fixture chunk {dimension} {key}")
            entities = block_entities(raw)
            for index, name, pos, expected in needed.pop(key):
                x, y, z = pos
                blocks = chunk[2].get(y // 16, {}).get("block_states")
                slot = (y % 16) * 256 + (z % 16) * 16 + x % 16
                if blocks is None or blocks[slot] != expected:
                    raise ValueError(f"Expected {expected} at {dimension} {pos}")
                if name != "lock":
                    entity = entities.get(pos, {})
                    if entity.get("id") != expected:
                        raise ValueError(f"Expected {expected} block entity at {dimension} {pos}")
                    endpoints[index][name] = entity
            if not needed:
                break
        if needed:
            raise ValueError(f"Missing XNet fixture chunks in {dimension} {sorted(needed)}")
    encoded = _read_bounded(world / "dimstorage/inventories.dat").decode("utf-8")
    return {"endpoints": endpoints, "store": read_stores(encoded, FREQUENCIES)}


def _stack(slot, item, count):
    return {"Slot": slot, "id": item, "count": count}


def validate(state, blocked=False):
    stores = {}
    for frequency, shared in zip(FREQUENCIES, SHARED):
        slots = _by_slot(state["store"].get(frequency, []), range(54), frequency)
        if _totals(slots) != ({COPPER: shared} if blocked else {}):
            raise ValueError(f"Unexpected shared inventory for {frequency}")
        stores[frequency] = slots
    uids = set()
    if len(state["endpoints"]) != 8:
        raise ValueError("Expected eight paired XNet endpoints")
    for index, endpoint in enumerate(state["endpoints"]):
        frequency = FREQUENCIES[index // 2]
        dimension, _, route = layout(index)
        label = f"{dimension} {frequency}"
        controller = endpoint["controller"]
        if (controller.get("ch0.enabled") != 1 or controller.get("ch0.type") != "item"
                or controller.get("ch0") != route):
            raise ValueError(f"Unexpected XNet stack route at {label}")

        chest = endpoint["chest"]
        uid = chest.get("uid")
        if chest.get("frequency") != frequency or type(uid) is not int or uid in uids:
            raise ValueError(f"Unexpected DimStorage chest identity at {label}")
        uids.add(uid)
        if _by_slot(chest.get("Items", []), range(54), label) != stores[frequency]:
            raise ValueError(f"DimStorage chest differs from backing store at {label}")

        for name, count, capacity in (("hopper", 0, 5), ("earlier", EARLIER_OUTPUT[index], 27),
                                      ("drain", DRAIN_OUTPUT[index], 27)):
            items = _by_slot(endpoint[name].get("Items", []), range(capacity), f"{label} {name}")
            if _totals(items) != ({COPPER: count} if count else {}):
                raise ValueError(f"Unexpected {name} inventory at {label}")
        output = {0: _stack(0, COPPER, 64)}
        output.update({slot: _stack(slot, STONE, 64) for slot in range(1, 27)})
        if not blocked and index in OPENED:
            output[1] = _stack(1, COPPER, SHARED[index // 2])
        if _by_slot(endpoint["output"].get("Items", []), range(27), f"{label} output") != output:
            raise ValueError(f"Unexpected capacity-test output at {label}")
        if not blocked and index < 4:
            named = _by_slot(endpoint["named"].get("Items", []), range(27), label)
            wanted = {}
            if index == 0:
                wanted[0] = _stack(0, COPPER, 11) | {"components": {"minecraft:custom_name": "Transit"}}
            if index == 2:
                wanted[0] = _stack(0, "minecraft:diamond_pickaxe", 1) | {
                    "components": {"minecraft:custom_name": "Quarry", "minecraft:damage": 81}}
            if named != wanted:
                raise ValueError(f"Unexpected named cargo at {label}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("world", type=Path, help="Workshop save directory after server shutdown")
    parser.add_argument("--blocked", action="store_true", help="verify the full-output checkpoint")
    parser.add_argument("--json", action="store_true", help="print all inspected data")
    args = parser.parse_args()
    current = snapshot(args.world, blocked=args.blocked)
    validate(current, blocked=args.blocked)
    if args.json:
        print(json.dumps(current, indent=2))
    else:
        print("Verified eight XNet routes and four shared inventories.")
        print("94 ingots waiting." if args.blocked else "94 waiting ingots delivered. Named cargo intact.")
