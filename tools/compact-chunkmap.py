"""Finish a stopped Chunk Map 0.3.0 journal, retaining originals outside the map."""

import argparse
from contextlib import ExitStack
import hashlib
import os
from pathlib import Path
import re
import runpy
import stat
import struct
import tempfile

PARK = runpy.run_path(str(Path(__file__).with_name("park-chunkmap.py")))
ordinary = PARK["ordinary"]
# Only the three tested dimensions and canonical numeric coordinates.
NAME = re.compile(r"t\.(-?(?:0|[1-9][0-9]{0,9}))\.(-?(?:0|[1-9][0-9]{0,9}))\.bin")
LAYER = re.compile(r"minecraft_(?:overworld|the_nether|the_end)(?:/caves/c-?[0-9]+_[0-9]+)?")
LIMIT = 64 * 1024 * 1024


def indexes(data):
    """Validate the CMR3 index and PackBits lengths without changing tile bytes."""
    if len(data) < 7 or data[:4] != b"CMR3":
        raise ValueError("Invalid CMR3 record")
    count = int.from_bytes(data[4:6], "little")
    i = 6 + count
    tiles = set(data[6:i])
    if not 1 <= count <= 64 or len(tiles) != count or max(tiles) > 63:
        raise ValueError("Invalid tile indexes")
    size = 0
    while i < len(data):
        n = data[i]
        if n == 128:
            raise ValueError("Unexpected PackBits header")
        i += n + 2 if n < 128 else 2
        size += n + 1 if n < 128 else 257 - n
    if i != len(data) or size != count * 256 * 6:
        raise ValueError("Invalid packed tile size")
    return tiles


def container(name):
    match = NAME.fullmatch(name)
    if not match:
        raise ValueError("Invalid region name")
    x, z = map(int, match.groups())
    if name != f"t.{x}.{z}.bin" or not all(-(2**31) <= a < 2**31 for a in (x, z)):
        raise ValueError("Invalid region coordinates")
    return f"p.{x >> 2}.{z >> 2}.bin"


def decode(data, name):
    if not data.startswith(b"CMJ1"):
        raise ValueError("Unexpected container format")
    regions = {}
    i = 4
    while i < len(data):
        if i + 8 > len(data):
            raise ValueError("Truncated container")
        a, b = struct.unpack_from("<II", data, i)
        i += 8
        if a > 64 or i + a + b > len(data):
            raise ValueError("Invalid container record")
        key = data[i:i+a].decode("ascii")
        if container(key) != name or key in regions:
            raise ValueError("Misplaced or duplicate region")
        packed = data[i+a:i+a+b]
        indexes(packed)
        regions[key] = packed
        i += a + b
    return regions


def encode(regions):
    parts = [b"CMJ1"]
    for name, data in sorted(regions.items()):
        parts.extend((struct.pack("<II", len(name), len(data)), name.encode("ascii"), data))
    return b"".join(parts)


def checked_child(root, parent):
    for part in parent.relative_to(root).parts:
        root = root / part
        ordinary(root, stat.S_ISDIR, optional=True)


def plan(live, segments, key):
    # Match load_journal: numeric segment order and a strictly newer container wins.
    pending = {}
    if sum(p.stat().st_size for p in segments) > LIMIT:
        raise ValueError("Journal exceeds the reviewed size limit")
    for path in segments:
        entries = []
        PARK["read_segment"](path, key, entries=entries)
        written = path.stat().st_mtime_ns // 1_000_000
        for relative, data in entries:
            layer, name = relative.rsplit("/", 1)
            if not LAYER.fullmatch(layer):
                raise ValueError("Unsupported map layer")
            dest = live / layer / container(name)
            checked_child(live, dest.parent)
            if ordinary(dest.parent / name, stat.S_ISREG, optional=True):
                raise ValueError("Found loose region files from a different format")
            if ordinary(dest, stat.S_ISREG, optional=True) and dest.stat().st_mtime_ns // 1_000_000 > written:
                continue
            tiles = indexes(data)
            updates = pending.setdefault(dest, {})
            if name in updates and not indexes(updates[name]) <= tiles:
                raise ValueError("An older journal segment contains additional explored tiles")
            updates[name] = data

    changes = {}
    total = 0
    for dest, updates in pending.items():
        old = None
        if ordinary(dest, stat.S_ISREG, optional=True):
            total += dest.stat().st_size
            if total > LIMIT:
                raise ValueError("Existing map files exceed the reviewed size limit")
            old = dest.read_bytes()
        current = decode(old, dest.name) if old is not None else {}
        for name, data in updates.items():
            if name in current and not indexes(current[name]) <= indexes(data):
                raise ValueError("A container holds extra explored tiles. Leave this map unchanged.")
            current[name] = data
        new = encode(current)
        if decode(new, dest.name) != current:
            raise ValueError("Container round trip failed")
        changes[dest] = (old, new)
    return changes, sum(map(len, pending.values()))


def snapshot(segments):
    state = []
    for path in segments:
        ordinary(path, stat.S_ISREG)
        with path.open("rb") as stream:
            state.append((path.name, path.stat().st_mtime_ns, hashlib.file_digest(stream, "sha256").digest()))
    return state


def commit(live, segments, changes, backup, initial):
    """Move originals into a new backup and roll back on any failed write."""
    backup.mkdir()
    with ExitStack() as undo:
        for dest, (old, new) in changes.items():
            checked_child(live, dest.parent)
            dest.parent.mkdir(parents=True, exist_ok=True)
            saved = backup / dest.relative_to(live)
            if ordinary(dest, stat.S_ISREG, optional=True):
                if old is None or old != dest.read_bytes():
                    raise ValueError("Map changed during recovery")
                saved.parent.mkdir(parents=True, exist_ok=True)
                dest.rename(saved)
                undo.callback(saved.rename, dest)
            elif old is not None:
                raise ValueError("Map file disappeared")
            with dest.open("xb") as stream:
                undo.callback(dest.unlink)
                stream.write(new)
                stream.flush()
                os.fsync(stream.fileno())
            if dest.read_bytes() != new:
                raise ValueError("Could not verify the installed map")
        if PARK["journal_paths"](live) != segments or snapshot(segments) != initial:
            raise ValueError("Journal changed during recovery")
        PARK["move_journal"](segments, backup)
        undo.pop_all()


def run(profile, key, *, apply=False, stopped=False):
    if apply and not stopped:
        raise ValueError("Close Horizon first, then confirm with --stopped")
    live, _, segments, parked = PARK["inspect"](profile, key)
    if parked:
        raise ValueError("There is a parked journal. Leave both sets of files separate.")
    backup = None
    with ExitStack() as stack:
        if apply:
            lock = profile / (PARK["PARK"] + ".lock")
            with lock.open("xb"):
                pass
            stack.callback(lock.unlink)
            live, _, segments, parked = PARK["inspect"](profile, key)
            if parked:
                raise ValueError("Found a parked journal")
        initial = snapshot(segments) if apply else None
        changes, count = plan(live, segments, key)
        if apply and segments:
            parent = Path(tempfile.mkdtemp(dir=profile, prefix=".infinity-chunkmap-originals-"))
            backup = parent / key
            commit(live, segments, changes, backup, initial)
    return len(segments), count, len(changes), backup


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile", type=Path)
    parser.add_argument("world", help="Chunk Map key from the client log, for example sp_InfinityOutlandsPlus")
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--stopped", action="store_true")
    args = parser.parse_args()
    try:
        n, records, files, backup = run(args.profile, args.world, apply=args.apply, stopped=args.stopped)
    except (ValueError, OSError) as error:
        parser.exit(1, f"Chunk Map recovery stopped: {error}\n")
    print(f"{n} journal segments, {records} pending regions, {files} map containers.")
    if backup:
        print("Compaction verified. Original files retained in", backup)
    else:
        print("No files changed.")


if __name__ == "__main__":
    main()
