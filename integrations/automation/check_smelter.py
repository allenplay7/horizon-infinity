"""Check the XNet smelter fixture in a closed Horizon Infinity Workshop save."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "materials"))
from horizon_chunks import block_entities, chunks, decode


PARTS = {
    "hopper": ((15, 220, -4), "minecraft:hopper"),
    "barrel": ((16, 220, -4), "minecraft:barrel"),
    "furnator": ((12, 220, -8), "powah:furnator_basic"),
    "controller": ((1, 222, -8), "xnet:controller"),
    "solar": ((1, 223, -8), "powah:solar_panel_basic"),
    "raw": ((3, 221, -8), "minecraft:barrel"),
    "fuel": ((4, 221, -8), "minecraft:barrel"),
    "furnace": ((6, 221, -8), "ironfurnaces:iron_furnace"),
    "output": ((10, 221, -8), "dimstorage:dimensional_chest"),
    "mirror": ((15, 221, -4), "dimstorage:dimensional_chest"),
    "basic": ((12, 221, -8), "powah:energy_cell_basic"),
    "starter": ((14, 221, -8), "powah:energy_cell_starter"),
}
ROUTES = (
    ("3,222,-8,down,ext", "6,222,-8,down,ins", "minecraft:raw_iron"),
    ("4,222,-8,down,ext", "5,221,-8,east,ins", "minecraft:coal"),
    ("6,220,-8,up,ext", "10,222,-8,down,ins", "minecraft:iron_ingot"),
    ("12,222,-8,down,ext", "14,222,-8,down,ins", None),
)
CHESTS = ("output", "mirror")


def snapshot(world):
    needed = {(x // 16, z // 16) for (x, _, z), _ in PARTS.values()}
    columns, entities = {}, {}
    for key, raw in chunks(world, "overworld"):
        if key not in needed:
            continue
        chunk = decode(raw)
        if chunk is None or chunk[:2] != key:
            raise ValueError(f"Incomplete smelter chunk {key}")
        columns[key] = chunk[2]
        entities.update(block_entities(raw))
        needed.remove(key)
        if not needed:
            break
    if needed:
        raise ValueError(f"Missing smelter chunks {sorted(needed)}")
    parts = {}
    for name, (pos, expected) in PARTS.items():
        x, y, z = pos
        blocks = columns[x // 16, z // 16].get(y // 16, {}).get("block_states")
        index = (y % 16) * 256 + (z % 16) * 16 + x % 16
        if blocks is None or blocks[index] != expected:
            raise ValueError(f"Expected {expected} at {x} {y} {z}")
        if name == "solar":
            continue
        data = entities.get(pos, {})
        if data.get("id") != expected:
            raise ValueError(f"Missing {expected} block entity at {x} {y} {z}")
        parts[name] = data

    controller = parts["controller"]
    return {
        "channels": [
            {"type": controller.get(f"ch{i}.type"),
             "enabled": controller.get(f"ch{i}.enabled"),
             "entries": controller.get(f"ch{i}")}
            for i in range(len(ROUTES))
        ],
        "items": {name: parts[name].get("Items", [])
                  for name in ("raw", "fuel", "furnace", "hopper", "barrel", "furnator", *CHESTS)},
        "frequencies": {name: parts[name].get("frequency") for name in CHESTS},
        "energy": {name: parts[name].get("energy", 0) for name in ("basic", "starter")},
    }


def _validate_route(index, channel, route):
    source, target, item = route
    kind = "energy" if item is None else "item"
    if channel["type"] != kind or channel["enabled"] != 1:
        raise ValueError(f"XNet channel {index} must be enabled and carry {kind}")
    entries = channel["entries"]
    if not isinstance(entries, str):
        raise ValueError(f"Missing XNet channel {index} entries")
    split_entries = [entry.split(",", 5) for entry in entries.split(";")]
    settings = {",".join(fields[:5]): fields[5].split(",")
                for fields in split_entries if len(fields) == 6}
    if len(split_entries) != 2 or settings.keys() != {source, target}:
        raise ValueError(f"Unexpected XNet channel {index} endpoints")
    if item is None:
        if any(fields != ["0", "32", "-", "ignored", "off", "off", "off", "off"]
               for fields in settings.values()):
            raise ValueError("XNet energy endpoints must be ungated at 32 FE/t")
        return
    for endpoint, filters in ((source, [item]), (target, [])):
        fields = settings[endpoint]
        # The port stores twelve settings, then filter IDs and four colour gates.
        if fields != ["10", "0", "w", "single", "1", "-", "ignored", "first",
                      "off", "off", "off", "-", *filters, "off", "off", "off", "off"]:
            raise ValueError(f"Unexpected XNet channel {index} filter or gate")


def _totals(items):
    totals = {}
    slots = set()
    if not isinstance(items, list):
        raise ValueError("Invalid saved inventory")
    for stack in items:
        if not isinstance(stack, dict):
            raise ValueError("Invalid saved item stack")
        item, count, slot = stack.get("id"), stack.get("count"), stack.get("Slot")
        if (not isinstance(item, str) or type(count) is not int or not 1 <= count <= 64
                or type(slot) is not int or slot < 0 or slot in slots):
            raise ValueError("Invalid saved item stack")
        slots.add(slot)
        totals[item] = totals.get(item, 0) + count
    return totals


def validate(state, ingots=8):
    if type(ingots) is not int or ingots < 0:
        raise ValueError("Expected a nonnegative ingot count")
    if len(state["channels"]) != len(ROUTES):
        raise ValueError("Expected four XNet fixture channels")
    for index, (channel, route) in enumerate(zip(state["channels"], ROUTES)):
        _validate_route(index, channel, route)
    expected_output = {"minecraft:iron_ingot": ingots} if ingots else {}
    expected_items = {
        "raw": {"minecraft:cobblestone": 9},
        "fuel": {"minecraft:charcoal": 3},
        "furnace": {}, "hopper": {}, "furnator": {},
        "barrel": {"minecraft:iron_ingot": 8},
        **dict.fromkeys(CHESTS, expected_output),
    }
    for name, expected in expected_items.items():
        if _totals(state["items"][name]) != expected:
            raise ValueError(f"Unexpected inventory at {name}")
    if state["frequencies"] != dict.fromkeys(CHESTS, "public,271"):
        raise ValueError("Expected both DimStorage chests on public frequency 271")
    if state["items"]["output"] != state["items"]["mirror"]:
        raise ValueError("DimStorage inventory mirrors differ")
    if state["energy"] != {"basic": 0, "starter": 48000}:
        raise ValueError("Expected 48,000 FE transferred from the basic cell to the starter cell")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("world", type=Path, help="Workshop save directory after exiting the world")
    parser.add_argument("--ingots", type=int, default=8, help="expected ingots in linked storage")
    args = parser.parse_args()
    current = snapshot(args.world)
    validate(current, ingots=args.ingots)
    print(json.dumps(current, indent=2))
