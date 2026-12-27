"""Verify the two-player DimStorage fixture in a closed Horizon Workshop save."""
import argparse
import json
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "materials"))
from check_workshop_pair import guest_id
from horizon_chunks import _NBT, _inflate, _read_bounded, block_entities, chunks, decode


OVERWORLD = "minecraft:overworld"
NETHER = "minecraft:the_nether"
FREQUENCY = "public,4274"
LAPIS = "minecraft:lapis_lazuli"
CHEST = "dimstorage:dimensional_chest"
PARTS = {
    "source": (OVERWORLD, (307, 211, 300), "minecraft:barrel"),
    "overworld_chest": (OVERWORLD, (310, 211, 300), CHEST),
    "amber_barrel": (OVERWORLD, (312, 211, 300), "minecraft:barrel"),
    "nether_chest": (NETHER, (38, 119, 38), CHEST),
    "hopper": (NETHER, (38, 118, 38), "minecraft:hopper"),
    "output": (NETHER, (39, 118, 38), "minecraft:barrel"),
    "violet_barrel": (NETHER, (40, 119, 38), "minecraft:barrel"),
}
MIRRORS = ("overworld_chest", "nether_chest")
PLAYERS = {"pairamber": OVERWORLD, "pairviolet": NETHER}
PLAYER_ITEMS = {
    "pairamber": {},
    "pairviolet": {0: {"Slot": 0, "id": "minecraft:amethyst_shard", "count": 37}},
}


def read_stores(text, frequencies):
    lines = text.splitlines()
    if lines[:1] != ["# dimstorage 1"]:
        raise ValueError("Invalid DimStorage backing store header")
    store = {}
    frequency = None
    for line in lines[1:]:
        if line.startswith("f "):
            frequency = line[2:]
            if frequency in frequencies:
                if frequency in store:
                    raise ValueError(f"Duplicate backing store frequency {frequency}")
                store[frequency] = []
            continue
        if frequency not in frequencies:
            continue
        match = re.fullmatch(r"i ([0-9]{1,2}) hex:([0-9a-fA-F]+)", line)
        if match is None:
            raise ValueError(f"Invalid backing store item for {frequency}")
        slot, encoded = match.groups()
        reader = _NBT(bytes.fromhex(encoded))
        # Network NBT uses a nameless root compound.
        if reader.number(">B") != 10:
            raise ValueError(f"Expected a backing store compound for {frequency}")
        item = reader.value(10)
        if reader.at != len(reader.raw) or "Slot" in item:
            raise ValueError(f"Invalid backing store item for {frequency}")
        item.setdefault("count", 1)
        store[frequency].append({**item, "Slot": int(slot)})
    return store


def parse_store(text):
    store = read_stores(text, (FREQUENCY,))
    if FREQUENCY not in store:
        raise ValueError(f"Missing frequency {FREQUENCY} in backing store")
    return store[FREQUENCY]


def _parts(world, dimension):
    required = {}
    for name, (area, pos, block) in PARTS.items():
        if area == dimension:
            x, _, z = pos
            required.setdefault((x // 16, z // 16), []).append((name, pos, block))
    result = {}
    for key, raw in chunks(world, dimension):
        if key not in required:
            continue
        decoded = decode(raw)
        if decoded is None or decoded[:2] != key:
            raise ValueError(f"Incomplete {dimension} fixture chunk {key}")
        entities = block_entities(raw)
        for name, pos, expected in required.pop(key):
            x, y, z = pos
            blocks = decoded[2].get(y // 16, {}).get("block_states")
            index = (y % 16) * 256 + (z % 16) * 16 + x % 16
            entity = entities.get(pos, {})
            if blocks is None or blocks[index] != expected or entity.get("id") != expected:
                raise ValueError(f"Expected {expected} and its block entity in {dimension} at {pos}")
            result[name] = entity
        if not required:
            break
    if required:
        raise ValueError(f"Missing {dimension} fixture chunks {sorted(required)}")
    return result


def snapshot(world):
    parts = _parts(world, OVERWORLD) | _parts(world, NETHER)
    players = {}
    for name in PLAYERS:
        path = world / "players" / "data" / f"{guest_id(name)}.dat"
        data = _NBT(_inflate(_read_bounded(path), 1)).root()
        players[name] = {"dimension": data.get("Dimension"), "mode": data.get("playerGameType"),
                         "items": data.get("Inventory", [])}
    store = parse_store(_read_bounded(world / "dimstorage" / "inventories.dat").decode("utf-8"))
    return {
        "items": {name: data.get("Items", []) for name, data in parts.items()},
        "mirrors": {name: {key: parts[name].get(key) for key in ("frequency", "uid")}
                    for name in MIRRORS},
        "store": store,
        "players": players,
    }


def _by_slot(items, slots, name):
    result = {}
    if not isinstance(items, list):
        raise ValueError(f"Invalid inventory for {name}")
    for item in items:
        if not isinstance(item, dict):
            raise ValueError(f"Invalid item stack for {name}")
        slot, item_id, count = item.get("Slot"), item.get("id"), item.get("count")
        if (type(slot) is not int or slot not in slots or slot in result
                or not isinstance(item_id, str) or type(count) is not int or not 1 <= count <= 64):
            raise ValueError(f"Invalid item stack for {name}")
        result[slot] = item
    return result


def _totals(items):
    totals = {}
    for item in items.values():
        item_id = item["id"]
        totals[item_id] = totals.get(item_id, 0) + item["count"]
    return totals


def validate(state):
    mirrors = [state["mirrors"][name] for name in MIRRORS]
    if any(mirror["frequency"] != FREQUENCY for mirror in mirrors):
        raise ValueError(f"Expected both DimStorage chests on {FREQUENCY}")
    uids = [mirror["uid"] for mirror in mirrors]
    if any(type(uid) is not int for uid in uids) or uids[0] == uids[1]:
        raise ValueError("Expected two distinct DimStorage chest IDs")

    store = _by_slot(state["store"], range(54), "backing store")
    for name in MIRRORS:
        if _by_slot(state["items"][name], range(54), name) != store:
            raise ValueError(f"DimStorage mirror {name} differs from backing store")

    inventories = {"backing store": _totals(store)}
    for name, capacity in (("source", 27), ("hopper", 5), ("output", 27),
                           ("amber_barrel", 27), ("violet_barrel", 27)):
        inventories[name] = _totals(_by_slot(state["items"][name], range(capacity), name))
    for name, dimension in PLAYERS.items():
        player = state["players"][name]
        if player["dimension"] != dimension or player["mode"] != 0:
            raise ValueError(f"Expected {name} in Survival in {dimension}")
        if _by_slot(player["items"], range(36), name) != PLAYER_ITEMS[name]:
            raise ValueError(f"Unexpected final inventory for {name}")

    if inventories["source"] or inventories["hopper"]:
        raise ValueError("Expected empty source barrel and hopper")
    for name, items in inventories.items():
        if items.keys() - {LAPIS}:
            raise ValueError(f"Unexpected items in {name}")
    counts = {name: items.get(LAPIS, 0) for name, items in inventories.items()}
    if not all(counts[name] for name in ("backing store", "output", "amber_barrel", "violet_barrel")):
        raise ValueError("Expected lapis in shared storage, output barrel and both players' barrels")
    if sum(counts.values()) != 64:
        raise ValueError(f"Expected 64 lapis across shared storage and barrels, got {counts}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("world", type=Path, help="Workshop save directory after server shutdown")
    current = snapshot(parser.parse_args().world)
    validate(current)
    print(json.dumps(current, indent=2))
