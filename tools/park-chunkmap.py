"""Inspect or park one stopped Chunk Map 0.3.0 exploration journal."""

import argparse
from pathlib import Path
import re
import stat
import struct


WORLD_KEY = re.compile(r"(?:sp|mp)_[A-Za-z0-9_-]+")
SEGMENT = re.compile(r"pending\.(0|[1-9][0-9]{0,9})\.bin")
LAYER = r"[A-Za-z0-9_-]+"
REGION = re.compile(rf"{LAYER}(?:/caves/{LAYER})?/t\.-?[0-9]+\.-?[0-9]+\.bin")
MAX_SEGMENT = 64 * 1024**2
PARK = ".infinity-chunkmap-park"


def ordinary(path, kind, *, optional=False):
    try:
        info = path.lstat()
    except FileNotFoundError:
        if optional:
            return False
        raise
    if getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT or not kind(info.st_mode):
        raise ValueError(f"Unexpected file type or redirected path: {path}")
    return True


def journal_paths(folder, *, parked=False):
    if not ordinary(folder, stat.S_ISDIR, optional=parked):
        return []
    result = []
    for path in folder.iterdir():
        match = SEGMENT.fullmatch(path.name)
        if match is None or int(match[1]) > 0xFFFFFFFF:
            if parked:
                raise ValueError(f"Unexpected entry in parked journal folder: {path.name}")
            continue
        ordinary(path, stat.S_ISREG)
        result.append((int(match[1]), path))
    return [path for _, path in sorted(result)]


def read_segment(path, key, *, entries=None):
    """Validate record boundaries and scope. Journal paths are never opened."""
    with path.open("rb") as stream:
        data = stream.read(MAX_SEGMENT + 1)
    if len(data) > MAX_SEGMENT or not data.startswith(b"CMJ1"):
        raise ValueError(f"Unexpected journal format or size: {path.name}")
    prefix = f"worlds/{key}/"
    offset = 4
    count = 0
    while offset < len(data):
        if len(data) - offset < 8:
            raise ValueError(f"Truncated journal: {path.name}")
        path_size, region_size = struct.unpack_from("<II", data, offset)
        offset += 8
        path_end = offset + path_size
        end = path_end + region_size
        if end > len(data) or path_size > 512:
            raise ValueError(f"Invalid journal record size: {path.name}")
        region_path = data[offset:path_end].decode("ascii", errors="replace")
        if not region_path.startswith(prefix) or REGION.fullmatch(region_path.removeprefix(prefix)) is None:
            raise ValueError(f"Journal record outside the selected map: {path.name}")
        if data[path_end:path_end + min(region_size, 4)] != b"CMR3":
            raise ValueError(f"Unrecognized map-region record: {path.name}")
        if entries is not None:
            entries.append((region_path.removeprefix(prefix), data[path_end:end]))
        offset = end
        count += 1
    return len(data), count


def move_journal(source, destination):
    moved = []
    try:
        for original in source:
            ordinary(original, stat.S_ISREG)
            target = destination / original.name
            if ordinary(target, stat.S_ISREG, optional=True):
                raise ValueError(f"Journal destination appeared: {target}")
            original.rename(target)
            moved.append((original, target))
    except (OSError, ValueError, KeyboardInterrupt):
        for original, target in reversed(moved):
            if ordinary(original, stat.S_ISREG, optional=True):
                raise OSError(f"Journal rollback blocked; retained parked segment at {target}")
            target.rename(original)
        raise


def inspect(profile, world):
    if WORLD_KEY.fullmatch(world) is None:
        raise ValueError("Use the exact sp_ or mp_ map folder key from the Chunk Map log")
    profile = profile.absolute()
    for path in (*reversed(profile.parents), profile):
        ordinary(path, stat.S_ISDIR)
    live = profile
    for part in ("horizon-mod-data", "chunkmap", "worlds", world):
        live = live / part
        ordinary(live, stat.S_ISDIR)
    parking = profile / PARK
    ordinary(parking, stat.S_ISDIR, optional=True)
    parked = parking / world
    active_files = journal_paths(live)
    parked_files = journal_paths(parked, parked=True)
    return live, parked, active_files, parked_files


def operate(profile, world, *, action="check", stopped=False):
    if action == "check":
        _, _, active, parked = inspect(profile, world)
        return summary(active, world), summary(parked, world)
    if action not in ("park", "restore") or not stopped:
        raise ValueError("Close Horizon and confirm with --stopped before moving journals")

    # Check the input paths before acquiring a lock in the supplied profile.
    inspect(profile, world)
    lock = profile / (PARK + ".lock")
    with lock.open("xb"):
        pass
    try:
        live, parked, active_files, parked_files = inspect(profile, world)
        if active_files and parked_files:
            raise ValueError("Both journals exist. Leave the newly recorded and parked segments separate.")
        if action == "park" and active_files:
            summary(active_files, world)
            parked.mkdir(parents=True, exist_ok=True)
            move_journal(active_files, parked)
        elif action == "restore" and parked_files:
            summary(parked_files, world)
            move_journal(parked_files, live)
        return operate(profile, world)
    finally:
        lock.unlink()


def summary(paths, world):
    records = [read_segment(path, world) for path in paths]
    return len(paths), sum(size for size, _ in records), sum(count for _, count in records)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile", type=Path, help="Client game directory containing horizon-mod-data")
    parser.add_argument("world", help="Exact Chunk Map folder key from the log, such as sp_InfinityCamps")
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--park", action="store_const", const="park", dest="action")
    action.add_argument("--restore", action="store_const", const="restore", dest="action")
    parser.add_argument("--stopped", action="store_true", help="Confirm that this client is closed")
    args = parser.parse_args()
    try:
        active, parked = operate(args.profile, args.world, action=args.action or "check", stopped=args.stopped)
    except (OSError, ValueError) as error:
        parser.exit(1, f"Chunk Map journal: {error}\n")
    for label, (files, size, records) in (("Active", active), ("Parked", parked)):
        print(f"{label}: {files} segments, {size} bytes, {records} region records")


if __name__ == "__main__":
    main()
