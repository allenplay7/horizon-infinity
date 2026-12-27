"""Verify the first End dragon victory in a closed Workshop world."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "materials"))
from horizon_chunks import _NBT, _inflate, _read_bounded, _read_region, block_entities, chunks, decode


FIGHT_FILE = Path("dimensions/minecraft/the_end/data/minecraft/ender_dragon_fight.dat")
END_REGION = Path("dimensions/minecraft/the_end/region")
PORTAL = "minecraft:end_portal"
BEDROCK = "minecraft:bedrock"
EGG = "minecraft:dragon_egg"
GATEWAY = "minecraft:end_gateway"


def _gateway_ring(x, z):
    # Horizon floors each coordinate of the radius-96 ring independently.
    return 94 ** 2 <= x * x + z * z <= 98 ** 2


def _ring_gateways(key, sections, raw):
    blocks = sections.get(75 // 16, {}).get("block_states", ())
    layer = (75 % 16) * 256
    cx, cz = key
    gateways = {}
    for index, block in enumerate(blocks[layer:layer + 256]):
        x, z = cx * 16 + index % 16, cz * 16 + index // 16
        if block == GATEWAY and _gateway_ring(x, z):
            gateways[x, 75, z] = None
    if gateways:
        entities = block_entities(raw)
        for position in gateways:
            entity = entities.get(position, {})
            if entity.get("id") in (GATEWAY, "end_gateway"):
                gateways[position] = entity
    return gateways


def _saved_chunks(world, keys):
    regions = {(cx // 32, cz // 32) for cx, cz in keys}
    for rx, rz in sorted(regions):
        path = world / END_REGION / f"r.{rx}.{rz}.mca"
        if not path.is_file():
            continue
        for key, raw in _read_region(path, rx, rz):
            if key not in keys:
                continue
            chunk = decode(raw)
            if chunk is not None:
                if chunk[:2] != key:
                    raise ValueError(f"End chunk coordinates disagree with region slot {key}")
                yield key, chunk[2], raw


def _gateway_exit(entity):
    target = entity.get("exit_portal", entity.get("ExitPortal"))
    if isinstance(target, dict):
        target = tuple(target.get(axis) for axis in "XYZ")
    if (isinstance(target, (list, tuple)) and len(target) == 3
            and all(type(n) is int and -limit <= n < limit
                    for n, limit in zip(target, (30_000_000, 20_000_000, 30_000_000)))):
        return tuple(target)
    return None


def gateway_links(world):
    """Return saved inner-ring gateways with target, return target and verification status."""
    world = Path(world)
    if not (world / "level.dat").is_file():
        raise ValueError("World directory has no level.dat")
    ring = {(x // 16, z // 16) for x in range(-98, 99) for z in range(-98, 99)
            if _gateway_ring(x, z)}
    records = []
    targets = {}
    for key, sections, raw in _saved_chunks(world, ring):
        for source, entity in _ring_gateways(key, sections, raw).items():
            target = _gateway_exit(entity) if entity is not None else None
            status = "missing inner gateway block entity" if entity is None else "unpaired"
            if target is not None:
                status = "missing destination gateway block"
                x, _, z = target
                targets.setdefault((x // 16, z // 16), []).append(len(records))
            records.append({"source": source, "destination": target, "return": None, "status": status})
    for key, sections, raw in _saved_chunks(world, targets):
        for index in targets[key]:
            record = records[index]
            x, y, z = record["destination"]
            blocks = sections.get(y // 16, {}).get("block_states")
            if not blocks or blocks[(y % 16) * 256 + (z % 16) * 16 + x % 16] != GATEWAY:
                continue
            entity = block_entities(raw).get((x, y, z), {})
            if entity.get("id") not in (GATEWAY, "end_gateway"):
                record["status"] = "missing destination gateway block entity"
                continue
            record["return"] = _gateway_exit(entity)
            if record["return"] is None:
                record["status"] = "destination gateway has no return link"
            elif record["return"] != record["source"] or _gateway_ring(x, z):
                record["status"] = "destination does not link back from the outer End"
            else:
                record["status"] = "paired"
    return sorted(records, key=lambda record: record["source"])


def snapshot(world):
    """Read the saved fight state and the blocks at its podium and gateway ring."""
    world = Path(world)
    data = _NBT(_inflate(_read_bounded(world / FIGHT_FILE), 1)).root().get("data")
    if not isinstance(data, dict):
        raise ValueError("Missing End dragon fight data")
    origin = data.get("exit_portal_location")
    if (not isinstance(origin, tuple) or len(origin) != 3
            or any(type(value) is not int for value in origin)
            or origin[::2] != (0, 0) or not 1 <= origin[1] < 252):
        raise ValueError("Missing or invalid End exit podium location")
    pending = data.get("horizon_pending_gateways", ())
    if not isinstance(pending, tuple) or len(pending) % 3:
        raise ValueError("Invalid pending End gateway positions")
    y = origin[1]
    portal_cells = {(x, y, z) for x in range(-2, 3) for z in range(-2, 3)
                    if 0 < x * x + z * z < 6.25}
    filled = set()
    podium_center = None
    egg = None
    gateways = []
    for key, raw in chunks(world, "minecraft:the_end"):
        cx, cz = key
        if not (-7 <= cx <= 6 and -7 <= cz <= 6):
            continue
        chunk = decode(raw)
        if chunk is None:
            continue
        if chunk[:2] != key:
            raise ValueError(f"End chunk coordinates disagree with region slot {key}")
        gateways.extend(position for position, entity in _ring_gateways(key, chunk[2], raw).items()
                        if entity is not None)
        for sy, section in chunk[2].items():
            if sy != y // 16 and key != (0, 0):
                continue
            blocks = section["block_states"]
            if -1 <= cx <= 0 and -1 <= cz <= 0 and sy == y // 16:
                for x, _, z in portal_cells:
                    if (x // 16, z // 16) == key:
                        index = (y % 16) * 256 + (z % 16) * 16 + x % 16
                        if blocks[index] == PORTAL:
                            filled.add((x, y, z))
            if key == (0, 0):
                if sy == y // 16:
                    podium_center = blocks[(y % 16) * 256]
                for local_y in range(16):
                    height = sy * 16 + local_y
                    if height == y + 4 and blocks[local_y * 256] == EGG:
                        egg = (0, height, 0)
    return {
        "dragon_killed": data.get("dragon_killed", 0),
        "previously_killed": data.get("previously_killed", 0),
        "needs_state_scanning": data.get("needs_state_scanning", 1),
        "respawn_stage": data.get("respawn_stage"),
        "exit_portal_location": origin,
        "active_portal_blocks": len(filled),
        "podium_center": podium_center,
        "dragon_egg": egg,
        "remaining_gateway_slots": data.get("gateways"),
        "pending_gateways": [pending[i:i + 3] for i in range(0, len(pending), 3)],
        "saved_gateways": sorted(gateways),
    }


def validate(state):
    """Require the completed first victory, portal, egg and placed gateway."""
    if (state["dragon_killed"] != 1 or state["previously_killed"] != 1
            or state["needs_state_scanning"] != 0 or state["respawn_stage"] is not None):
        raise ValueError("End fight has no completed and settled dragon victory")
    if state["podium_center"] != BEDROCK or state["active_portal_blocks"] != 20:
        raise ValueError("Expected all 20 active exit portal blocks around the bedrock center")
    if state["dragon_egg"] is None:
        raise ValueError("Expected the first dragon egg above the exit podium")
    remaining = state["remaining_gateway_slots"]
    if (not isinstance(remaining, (list, tuple)) or len(remaining) != 19
            or any(type(slot) is not int for slot in remaining)
            or len(set(remaining)) != 19 or set(remaining) - set(range(20))):
        raise ValueError("Expected the first kill to consume one of 20 gateway slots")
    if state["pending_gateways"]:
        raise ValueError(f"End gateway placement remains queued at {state['pending_gateways']}")
    if len(state["saved_gateways"]) != 1:
        raise ValueError("Expected one saved inner-ring End gateway block and block entity")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("world", type=Path)
    parser.add_argument("--links", action="store_true",
                        help="report saved End gateway links and return paths")
    args = parser.parse_args()
    try:
        if args.links:
            links = gateway_links(args.world)
            if not links:
                print("No saved inner-ring End gateways found.")
            for link in links:
                source, target = link["source"], link["destination"]
                if link["status"] == "paired":
                    print(f"{source} <-> {target} (paired)")
                elif target is None:
                    print(f"{source} ({link['status']})")
                else:
                    back = f", saved return {link['return']}" if link["return"] is not None else ""
                    print(f"{source} -> {target} ({link['status']}{back})")
        else:
            state = snapshot(args.world)
            print(json.dumps(state, indent=2), flush=True)
            validate(state)
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")
