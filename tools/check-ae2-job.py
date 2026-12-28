"""Report the AE2 job saved at a CPU block or on a stored or dropped CPU item in a stopped Horizon world."""

import argparse
from collections import Counter
from math import floor, isfinite
from pathlib import Path
import re
import struct
import sys
from typing import NamedTuple
import zlib


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "integrations/materials"))
from horizon_chunks import _NBT, _read_region, _region_folder, chunk_at, decode


STORAGE = {f"ae2:{size}k_crafting_storage" for size in (1, 4, 16, 64, 256)}
CPU_BLOCKS = STORAGE | {"ae2:crafting_unit", "ae2:crafting_accelerator", "ae2:crafting_monitor"}
CONTAINERS = {"minecraft:barrel": 27, "minecraft:chest": 27, "minecraft:hopper": 5}
HOPPER_CART = "minecraft:hopper_minecart"
HOPPER_CART_SLOTS = 5
JOB = "ae2_crafting_job"
ENTITY_DATA_VERSION = 5141
RESOURCE_ID = re.compile(r"(?:[a-z0-9_.-]+:)?[a-z0-9_./-]+")
ANCHOR_HINT = ("For a multiblock CPU, start with the member that sorts first by X, then Y, then Z. "
               "If the shape changed, check the original anchor.")


class _Tagged(NamedTuple):
    tag: int
    value: int | float | tuple


class _CpuNBT(_NBT):
    def value(self, tag, depth=0):
        value = super().value(tag, depth)
        return _Tagged(tag, value) if tag in (1, 3, 4, 6, 11) else value


def typed(value, tag):
    if not isinstance(value, _Tagged) or value.tag != tag:
        raise ValueError("Unexpected NBT tag type")
    return value.value


def saved_block(world, dimension, position, allowed):
    x, y, z = position
    point = x // 16, z // 16
    raw = chunk_at(world, dimension, point)
    column = decode(raw)
    if column is None or column[:2] != point or y // 16 not in column[2]:
        raise ValueError("Missing or invalid chunk section")
    index = (y % 16) * 256 + (z % 16) * 16 + x % 16
    block = column[2][y // 16]["block_states"][index]
    if block not in allowed:
        return block, None
    entities = _CpuNBT(raw).root().get("block_entities")
    if not isinstance(entities, list):
        raise ValueError("Missing block entity list")
    found = {}
    for entity in entities:
        if not isinstance(entity, dict):
            raise ValueError("Invalid block entity")
        coords = tuple(typed(entity[axis], 3) for axis in "xyz")
        if coords in found:
            raise ValueError("Duplicate block entity position")
        found[coords] = entity
    entity = found.get(position)
    if entity is not None and entity.get("id") != block:
        raise ValueError("Block and block entity IDs differ")
    return block, entity


def stored_cpu(block, entity, slot):
    if block not in CONTAINERS or not entity:
        raise ValueError("Expected a supported container")
    return cpu_in_slot(entity, slot, CONTAINERS[block])


def cpu_in_slot(container, slot, size):
    """Read one CPU stack. Refuse missing or ambiguous items."""
    if not 0 <= slot < size or not isinstance(container.get("Items"), list):
        raise ValueError("Expected a saved container slot")
    slots = {}
    for entry in container["Items"]:
        index = typed(entry["Slot"], 1)
        if index in slots or not 0 <= index < size:
            raise ValueError("Invalid container slot")
        slots[index] = entry
    return cpu_item(slots[slot])


def cpu_item(item):
    item_id = item["id"]
    if item_id not in CPU_BLOCKS or typed(item["count"], 3) != 1:
        raise ValueError("Expected one CPU item")
    components = item.get("components", {})
    if not isinstance(components, dict):
        raise ValueError("Invalid item components")
    data = components.get("minecraft:block_entity_data", {})
    if not isinstance(data, dict) or (data and data.get("id") != item_id):
        raise ValueError("Invalid CPU item component")
    if JOB not in data and (item_id not in STORAGE or data or components):
        raise ValueError("Unrecognized CPU item data")
    return item_id, data


def saved_entities(world, dimension, position):
    """Yield top-level entities in one saved entity column."""
    x, _, z = position
    point = x // 16, z // 16
    rx, rz = (coordinate // 32 for coordinate in point)
    folder = _region_folder(world, dimension).with_name("entities")
    records = list(_read_region(folder / f"r.{rx}.{rz}.mca", rx, rz, only=point))
    if not records:
        return
    root = _CpuNBT(records[0][1]).root()
    if typed(root["DataVersion"], 3) != ENTITY_DATA_VERSION or typed(root["Position"], 11) != point:
        raise ValueError("Unexpected entity chunk version or position")
    entities = root["Entities"]
    if not isinstance(entities, list):
        raise ValueError("Missing saved entity list")

    for entity in entities:
        kind = entity["id"]
        if not isinstance(kind, str) or not RESOURCE_ID.fullmatch(kind):
            raise ValueError("Invalid saved entity ID")
        yield kind, entity


def entity_block(entity, position):
    coords = entity["Pos"]
    if not isinstance(coords, list) or len(coords) != 3:
        raise ValueError("Invalid saved entity position")
    axes = [typed(coord, 6) for coord in coords]
    if not all(isfinite(coord) for coord in axes):
        raise ValueError("Invalid saved entity coordinates")
    x, y, z = (floor(axis) for axis in axes)
    if (x // 16, z // 16) != (position[0] // 16, position[2] // 16):
        raise ValueError("Entity is outside the saved entity chunk")
    return x, y, z


def loose_cpus(world, dimension, position):
    """Find top-level CPU drop candidates in one saved entity column."""
    found = []
    for kind, entity in saved_entities(world, dimension, position):
        if kind not in ("minecraft:item", "item"):
            continue
        item = entity["Item"]
        item_id = item["id"]
        if not isinstance(item_id, str) or not RESOURCE_ID.fullmatch(item_id):
            raise ValueError("Invalid saved item ID")
        if item_id not in CPU_BLOCKS:
            continue
        # Plain non-storage drops carry no saved job. Keep tagged members even
        # when their data is malformed so they cannot disappear from ambiguity checks.
        if (item_id not in STORAGE and item.keys() <= {"id", "count", "components"}
                and item.get("components", {}) == {} and typed(item["count"], 3) > 0):
            continue
        found.append((item, entity_block(entity, position), entity))
    return found


def key(value):
    if not isinstance(value, str):
        raise ValueError("Expected a saved resource key")
    parts = value.split("|", 3)
    if len(parts) != 4:
        raise ValueError("Incomplete saved resource key")
    name, first, second, _ = parts
    if name == "custom":
        if RESOURCE_ID.fullmatch(first) and RESOURCE_ID.fullmatch(second):
            return value
    elif RESOURCE_ID.fullmatch(name.removeprefix("fluid:")) and all(
        re.fullmatch(r"(?:0|-?[1-9][0-9]{0,9})", n) and -(2**31) <= int(n) < 2**31
        for n in (first, second)
    ):
        if not name.startswith("fluid:") or (first, second) == ("0", "0"):
            return value
    raise ValueError("Invalid saved resource key")


def counters(entries):
    if not isinstance(entries, list):
        raise ValueError("Expected a saved counter list")
    counts = {}
    for entry in entries:
        resource = key(entry["key"])
        count = typed(entry["count"], 4)
        if count <= 0 or resource in counts:
            raise ValueError("Nonpositive count or duplicate resource key")
        counts[resource] = count
    return counts


def job_details(job):
    if not isinstance(job, dict) or job.keys() - {
        "sequence", "output", "remaining", "inventory", "tasks", "work", "pending", "bus", "paused",
    }:
        raise ValueError("Unsupported saved job format")
    sequence = typed(job["sequence"], 4) if "sequence" in job else None
    remaining = typed(job["remaining"], 3)
    paused = typed(job.get("paused", _Tagged(1, 0)), 1)
    if remaining < 0 or paused not in (0, 1) or (sequence is not None and sequence < 0):
        raise ValueError("Invalid job sequence, remaining count or pause flag")
    output = key(job["output"])
    inventory = counters(job["inventory"])
    tasks = counters(job["tasks"])
    pending = counters(job.get("pending", []))
    if "bus" in job:
        bus = typed(job["bus"], 11)
        if len(bus) != 5 or not 0 <= bus[3] < 6:
            raise ValueError("Invalid requester")
    work = job.get("work", [])
    if not isinstance(work, list):
        raise ValueError("Expected a saved work list")
    machines = set()
    in_flight = Counter()
    for entry in work:
        machine = typed(entry["machine"], 11)
        if len(machine) != 3 or machine in machines or typed(entry["until"], 4) < 0:
            raise ValueError("Invalid or duplicate saved work")
        machines.add(machine)
        in_flight[key(entry["pattern"])] += 1
    if any(n > tasks.get(pattern, 0) for pattern, n in in_flight.items()):
        raise ValueError("Saved work does not match the queued tasks")
    if not remaining and (tasks or pending):
        raise ValueError("Zero remaining output with work still queued")
    returning = not (tasks or pending)
    if returning and not inventory:
        raise ValueError("Empty saved job")
    if returning:
        state = "return waiting (saved paused flag set)" if paused else "return waiting"
    else:
        state = "paused" if paused else "active"
    return (
        f"Saved AE2 job is {state}.",
        f"Job sequence {sequence if sequence is not None else 'not recorded'}.",
        f"Recorded remaining output {remaining}. Still to produce {max(0, remaining - inventory.get(output, 0))}.",
        f"Queued crafts {sum(tasks.values())} ({len(work)} in flight). Pending external units {sum(pending.values())}.",
        f"Held stock {sum(inventory.values())} raw units across {len(inventory)} resource types.",
    )


def check_job(world, dimension, position, slot=None):
    try:
        allowed = CPU_BLOCKS if slot is None else CONTAINERS
        block, cpu = saved_block(world, dimension, position, allowed)
    except FileNotFoundError:
        return 2, ("Cannot verify a saved CPU. The world or region is missing.",)
    except (OSError, ValueError, KeyError, TypeError, zlib.error):
        return 2, ("Cannot verify a saved CPU. Check the dimension, coordinates and chunk data.",)
    if slot is not None:
        try:
            block, cpu = stored_cpu(block, cpu, slot)
        except (ValueError, KeyError, TypeError):
            return 2, ("Cannot verify a single Crafting Storage item or job-bearing CPU item in this container slot.",)
        if JOB not in cpu:
            return 0, ("No saved AE2 job on the Crafting Storage item in this slot.",)
    if block not in CPU_BLOCKS or cpu is None:
        return 2, ("Cannot verify a saved CPU block and its block entity at those coordinates.", ANCHOR_HINT)
    if JOB not in cpu:
        if block not in STORAGE:
            return 2, ("This CPU member has no saved job. Use the job anchor or a crafting storage block.",)
        return 0, ("No saved AE2 job at this crafting storage block.", ANCHOR_HINT)
    return job_status(cpu)


def job_status(cpu):
    try:
        return 1, job_details(cpu[JOB])
    except (ValueError, KeyError, TypeError):
        return 2, ("Cannot verify a saved AE2 job. The job data is invalid or unsupported.",)


def check_cart_job(world, dimension, position, slot):
    if not 0 <= slot < HOPPER_CART_SLOTS:
        return 2, ("Hopper minecart slot must be between 0 and 4.",)
    try:
        carts = [entity for kind, entity in saved_entities(world, dimension, position)
                 if kind == HOPPER_CART and entity_block(entity, position) == position]
    except FileNotFoundError:
        return 2, ("Cannot verify a hopper minecart. The world or entity region is missing.",)
    except (OSError, ValueError, KeyError, TypeError, struct.error, zlib.error):
        return 2, ("Cannot verify a hopper minecart. Check the dimension, coordinates and entity chunk data.",)
    if not carts:
        return 2, ("No saved hopper minecart found at those block coordinates.",)
    if len(carts) != 1:
        return 2, ("Multiple saved hopper minecarts found at those block coordinates.",)
    try:
        if "LootTable" in carts[0]:
            raise ValueError("Pending loot replaces saved inventory")
        _, cpu = cpu_in_slot(carts[0], slot, HOPPER_CART_SLOTS)
    except (ValueError, KeyError, TypeError):
        return 2, ("Cannot verify a single Crafting Storage item or job-bearing CPU item in this hopper minecart slot.",)
    location = f"Hopper minecart at block {position}, slot {slot}."
    if JOB not in cpu:
        return 0, ("No saved AE2 job on the Crafting Storage item in this hopper minecart slot.", location)
    status, lines = job_status(cpu)
    return status, (*lines, location)


def check_loose_job(world, dimension, position):
    try:
        items = loose_cpus(world, dimension, position)
    except FileNotFoundError:
        return 2, ("Cannot verify loose items. The world or entity region is missing.",)
    except (OSError, ValueError, KeyError, TypeError, struct.error, zlib.error):
        return 2, ("Cannot verify loose items. Check the dimension, coordinates and entity chunk data.",)
    if not items:
        return 2, ("No dropped Crafting Storage item found and no other CPU job candidates in this saved entity chunk.",)
    if len(items) != 1:
        label = "Crafting Storage" if all(item["id"] in STORAGE for item, _, _ in items) else "AE2 CPU"
        return 2, (f"Multiple dropped {label} items found in this saved entity chunk.",)
    item, (x, y, z), entity = items[0]
    if "Owner" in entity:
        try:
            if len(typed(entity["Owner"], 11)) != 4:
                raise ValueError("Invalid pickup target length")
        except ValueError:
            return 2, ("Cannot verify loose items. The saved player pickup target has an invalid type or length.",)
        target = "Saved player pickup target present."
    else:
        target = "No saved player pickup target."
    label = "Crafting Storage" if item["id"] in STORAGE else item["id"].split(":", 1)[1].replace("_", " ").title()
    try:
        _, cpu = cpu_item(item)
    except (ValueError, KeyError, TypeError):
        return 2, (f"Cannot verify a single loose {label} item.",)
    location = f"Dropped {label} at block ({x}, {y}, {z})."
    if JOB not in cpu:
        return 0, ("No saved AE2 job on the dropped Crafting Storage item in this entity chunk.", location, target)
    status, lines = job_status(cpu)
    return status, (*lines, location, target)


def main(argv=None):
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog="Exit 0 for no saved job on a verified storage block or item, 1 for a saved job, "
        "or 2 if inconclusive. " + ANCHOR_HINT,
    )
    parser.add_argument("world", type=Path, help="stopped world directory")
    for axis in "xyz":
        parser.add_argument(axis, type=int, help=f"block {axis.upper()} coordinate")
    parser.add_argument("--dimension", default="minecraft:overworld", help="dimension resource ID")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--container-slot", type=int, metavar="N",
                      help="read one CPU item in a barrel, chest or hopper, starting at slot 0")
    mode.add_argument("--loose-item", action="store_true",
                      help="read one dropped CPU item in the X/Z chunk, at any Y")
    mode.add_argument("--hopper-cart-slot", type=int, metavar="N",
                      help="read one CPU item in a hopper minecart at the given block, slots 0 through 4")
    args = parser.parse_args(argv)
    point = args.x, args.y, args.z
    if args.loose_item:
        status, lines = check_loose_job(args.world, args.dimension, point)
    elif args.hopper_cart_slot is not None:
        status, lines = check_cart_job(args.world, args.dimension, point, args.hopper_cart_slot)
    else:
        status, lines = check_job(args.world, args.dimension, point, args.container_slot)
    print("\n".join(lines))
    return status


if __name__ == "__main__":
    raise SystemExit(main())
