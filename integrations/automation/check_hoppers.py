"""Verify the dual-hopper DimStorage fixture in a closed Horizon Workshop save."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_dimensional import CHEST, NETHER, OVERWORLD, _by_slot, _totals, read_stores
from horizon_chunks import _read_bounded, block_entities, chunks, decode


RECORD = Path(__file__).resolve().parents[2] / "tests/workshop-hoppers.json"
FREQUENCIES = tuple(f"public,{channel}" for channel in range(4280, 4284))
NUGGET = "minecraft:gold_nugget"
DIMENSIONS = (OVERWORLD, NETHER)
CHEST_POSITIONS = {
    OVERWORLD: ((327, 211, 301), (333, 211, 301), (327, 211, 297), (333, 211, 297)),
    NETHER: ((55, 119, 38), (61, 119, 38), (55, 119, 42), (61, 119, 42)),
}
# Each entry defines the offset from the chest, block kind and inventory capacity.
PARTS = {
    "input": ((0, 2, 0), "minecraft:barrel", 27),
    "feed": ((0, 1, 0), "minecraft:hopper", 5),
    "chest": ((0, 0, 0), CHEST, 54),
    "drain": ((0, -1, 0), "minecraft:hopper", 5),
    "output": ((1, -1, 0), "minecraft:barrel", 27),
}


def _parts(world, dimension):
    needed = {}
    for frequency, chest in zip(FREQUENCIES, CHEST_POSITIONS[dimension]):
        for name, (offset, block, _) in PARTS.items():
            x, y, z = pos = tuple(coordinate + shift for coordinate, shift in zip(chest, offset))
            needed.setdefault((x // 16, z // 16), []).append((frequency, name, pos, block))
    result = {frequency: {} for frequency in FREQUENCIES}
    for key, raw in chunks(world, dimension):
        if key not in needed:
            continue
        decoded = decode(raw)
        if decoded is None or decoded[:2] != key:
            raise ValueError(f"Incomplete {dimension} hopper fixture chunk {key}")
        entities = block_entities(raw)
        for frequency, name, pos, expected in needed.pop(key):
            x, y, z = pos
            blocks = decoded[2].get(y // 16, {}).get("block_states")
            index = (y % 16) * 256 + (z % 16) * 16 + x % 16
            entity = entities.get(pos, {})
            if blocks is None or blocks[index] != expected or entity.get("id") != expected:
                raise ValueError(f"Expected {expected} block and block entity at {dimension} {pos}")
            result[frequency][name] = entity
        if not needed:
            break
    if needed:
        raise ValueError(f"Missing {dimension} hopper fixture chunks {sorted(needed)}")
    return result


def parse_store(text):
    return read_stores(text, FREQUENCIES)


def snapshot(world):
    return {
        "dimensions": {dimension: _parts(world, dimension) for dimension in DIMENSIONS},
        "store": parse_store(_read_bounded(world / "dimstorage/inventories.dat").decode("utf-8")),
    }


def validate(state, expected):
    if (not isinstance(expected, (list, tuple)) or len(expected) != len(FREQUENCIES)
            or any(not isinstance(row, (list, tuple)) or len(row) != 3
                   or any(type(count) is not int or count < 0 for count in row)
                   for row in expected)):
        raise ValueError("Expected four rows of Overworld output, Nether output and shared counts")
    uids = set()
    for frequency, (overworld_output, nether_output, shared) in zip(FREQUENCIES, expected):
        store = _by_slot(state["store"].get(frequency, []), range(54), f"backing store {frequency}")
        wanted_shared = {NUGGET: shared} if shared else {}
        if _totals(store) != wanted_shared:
            raise ValueError(f"Expected {shared} gold nuggets in backing store {frequency}")
        for dimension, output in zip(DIMENSIONS, (overworld_output, nether_output)):
            endpoint = state["dimensions"][dimension][frequency]
            chest = endpoint["chest"]
            if chest.get("frequency") != frequency:
                raise ValueError(f"Wrong chest frequency for {dimension} {frequency}")
            uid = chest.get("uid")
            if type(uid) is not int or uid in uids:
                raise ValueError("Expected eight distinct DimStorage chest IDs")
            uids.add(uid)
            for name, (_, _, capacity) in PARTS.items():
                label = f"{dimension} {frequency} {name}"
                items = _by_slot(endpoint[name].get("Items", []), range(capacity), label)
                if name == "chest":
                    if items != store:
                        raise ValueError(f"Mirror differs from backing store at {label}")
                    continue
                count = output if name == "output" else 0
                wanted = {NUGGET: count} if count else {}
                if _totals(items) != wanted:
                    raise ValueError(f"Expected {count} gold nuggets at {label}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("world", type=Path, help="Workshop save directory after server shutdown")
    parser.add_argument("--record", type=Path, default=RECORD, help="fixture JSON with final count rows")
    args = parser.parse_args()
    current = snapshot(args.world)
    expected = json.loads(args.record.read_bytes())["final"]
    validate(current, expected)
    print(json.dumps({"frequencies": FREQUENCIES, "final": expected}, indent=2))
