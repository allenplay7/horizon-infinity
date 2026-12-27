"""Report the AE2 job saved at one CPU block in a stopped Horizon world."""

import argparse
from collections import Counter
from pathlib import Path
import re
import sys
from typing import NamedTuple
import zlib


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "integrations/materials"))
from horizon_chunks import _NBT, chunk_at, decode


STORAGE = {f"ae2:{size}k_crafting_storage" for size in (1, 4, 16, 64, 256)}
CPU_BLOCKS = STORAGE | {"ae2:crafting_unit", "ae2:crafting_accelerator", "ae2:crafting_monitor"}
JOB = "ae2_crafting_job"
RESOURCE_ID = re.compile(r"(?:[a-z0-9_.-]+:)?[a-z0-9_./-]+")
ANCHOR_HINT = ("For a multiblock CPU, start with the member that sorts first by X, then Y, then Z. "
               "If the shape changed, check the original anchor.")


class _Tagged(NamedTuple):
    tag: int
    value: int | tuple


class _CpuNBT(_NBT):
    def value(self, tag, depth=0):
        value = super().value(tag, depth)
        return _Tagged(tag, value) if tag in (1, 3, 4, 11) else value


def typed(value, tag):
    if not isinstance(value, _Tagged) or value.tag != tag:
        raise ValueError("Unexpected NBT tag type")
    return value.value


def saved_cpu(world, dimension, position):
    x, y, z = position
    point = x // 16, z // 16
    raw = chunk_at(world, dimension, point)
    column = decode(raw)
    if column is None or column[:2] != point or y // 16 not in column[2]:
        raise ValueError("Missing or invalid chunk section")
    index = (y % 16) * 256 + (z % 16) * 16 + x % 16
    block = column[2][y // 16]["block_states"][index]
    if block not in CPU_BLOCKS:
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
    cpu = found.get(position)
    if cpu is not None and cpu.get("id") != block:
        raise ValueError("Block and block entity IDs differ")
    return block, cpu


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


def check_job(world, dimension, position):
    try:
        block, cpu = saved_cpu(world, dimension, position)
    except FileNotFoundError:
        return 2, ("Cannot verify a saved CPU. The world or region is missing.",)
    except (OSError, ValueError, KeyError, TypeError, zlib.error):
        return 2, ("Cannot verify a saved CPU. Check the dimension, coordinates and chunk data.",)
    if block not in CPU_BLOCKS or cpu is None:
        return 2, ("Cannot verify a saved CPU block and its block entity at those coordinates.", ANCHOR_HINT)
    if JOB not in cpu:
        if block not in STORAGE:
            return 2, ("This CPU member has no saved job. Use the job anchor or a crafting storage block.",)
        return 0, ("No saved AE2 job at this crafting storage block.", ANCHOR_HINT)
    try:
        return 1, job_details(cpu[JOB])
    except (ValueError, KeyError, TypeError):
        return 2, ("Cannot verify a saved AE2 job. The job data is invalid or unsupported.",)


def main(argv=None):
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog="Exit 0 for no saved job at a verified crafting storage block, 1 for a saved job, "
        "or 2 if inconclusive. " + ANCHOR_HINT,
    )
    parser.add_argument("world", type=Path, help="stopped world directory")
    for axis in "xyz":
        parser.add_argument(axis, type=int, help=f"block {axis.upper()} coordinate")
    parser.add_argument("--dimension", default="minecraft:overworld", help="dimension resource ID")
    args = parser.parse_args(argv)
    status, lines = check_job(args.world, args.dimension, (args.x, args.y, args.z))
    print("\n".join(lines))
    return status


if __name__ == "__main__":
    raise SystemExit(main())
