"""Upgrade or restore Infinity Core on stopped Full Outlands profiles together."""

import argparse
from contextlib import ExitStack
from hashlib import sha256
import json
import os
from pathlib import Path
import runpy
import stat
import tempfile
from zipfile import BadZipFile

TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parent
AE2 = runpy.run_path(str(TOOLS / "outlands-ae2.py"))
CHECK = runpy.run_path(str(TOOLS / "check-outlands.py"))
CORE = CHECK["OPTIONS"]["HARVEST"]


def read_core(path):
    if AE2["_ordinary"](path, stat.S_ISREG).st_size > 65536:
        raise ValueError(f"Unexpected Infinity Core archive size at {path}")
    data = path.read_bytes()
    if sha256(data).hexdigest() not in (CORE["ORIGINAL"], CORE["SHA256"]):
        raise ValueError(f"Unrecognized Infinity Core at {path}")
    return data


def repair(profiles, *, restore=False, world="InfinityOutlandsPlus", native_jei=False):
    """Preflight every host and client before touching any installed archive."""
    profiles = [(AE2["_directory"](path), server) for path, server in profiles]
    if not profiles or len({os.path.normcase(str(path)) for path, _ in profiles}) != len(profiles):
        raise ValueError("Supply distinct stopped Full Outlands profiles")
    original = (ROOT / "dist" / CORE["FILE"]).read_bytes()
    if sha256(original).hexdigest() != CORE["ORIGINAL"]:
        raise ValueError("The bundled Core differs from the original release")
    target = original if restore else CORE["payload"](original)
    stock = json.loads((ROOT / "pack/pack.lock.json").read_bytes())["ae2_horizon"]
    with ExitStack() as stack:
        changes = []
        compression = set()
        for home, server in sorted(profiles):
            lock = home / AE2["LOCK"]
            lock.touch(exist_ok=False)
            stack.callback(lock.unlink)
            # Shares the AE2 lock, path checks and Workshop exclusion.
            AE2["_archive"](home, stock)
            errors = CHECK["check"](home, server, world, native_jei)
            if errors:
                raise ValueError(f"{home}: " + ", ".join(errors))
            # check() has already verified the exact hashes and rejected duplicates.
            mods = home / "horizon-mods"
            compression.add(next((name for name in CHECK["COMPACT_FILES"] if (mods / name).is_file()), None))
            path = mods / CORE["FILE"]
            before = read_core(path)
            if before == target:
                continue
            scratch = Path(stack.enter_context(tempfile.TemporaryDirectory(dir=home)))
            new, old = scratch / "new", scratch / "old"
            new.write_bytes(target)
            old.write_bytes(before)
            if read_core(new) != target or read_core(old) != before:
                raise ValueError(f"Core staging failed for {home}")
            changes.append((path, new, old, before))
        if any(server for _, server in profiles) and len(compression) > 1:
            raise ValueError("Match Compact Blocks on host and clients before repairing Infinity Core")
        changed = []
        try:
            for path, new, old, before in changes:
                if read_core(path) != before:
                    raise ValueError(f"Core changed before replacement at {path}")
                new.replace(path)
                changed.append((path, old, before))
                if read_core(path) != target:
                    raise ValueError(f"Core replacement failed at {path}")
        except BaseException as error:
            failures = []
            for path, old, before in reversed(changed):
                try:
                    if read_core(path) != target:
                        raise ValueError(f"Core changed before rollback at {path}")
                    old.replace(path)
                    if read_core(path) != before:
                        raise ValueError(f"Rollback verification failed at {path}")
                except (OSError, ValueError) as cause:
                    failures.append(str(cause))
            if failures:
                raise RuntimeError("Keep profiles stopped. Rollback failed at " + ", ".join(failures)) from error
            raise
    return len(changed)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--client", action="append", default=[], type=Path, help="Stopped client home, repeatable")
    parser.add_argument("--server", type=Path, help="Stopped server home")
    parser.add_argument("--world", default="InfinityOutlandsPlus", help="World folder name for file checks")
    parser.add_argument("--native-jei", action="store_true", help="All named clients and the host use native JEI")
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--apply", action="store_true", help="Install the AE2 pickaxe repair")
    action.add_argument("--restore", action="store_true", help="Return to the original Core archive")
    args = parser.parse_args()
    profiles = [(home, False) for home in args.client]
    if args.server:
        profiles.append((args.server, True))
    try:
        count = repair(profiles, restore=args.restore, world=args.world, native_jei=args.native_jei)
    except (OSError, ValueError, KeyError, BadZipFile, RuntimeError) as error:
        parser.exit(2, f"{error}\n")
    print(f"Changed {count} of {len(profiles)} profiles. Use matching Core builds on every client and host.")


if __name__ == "__main__":
    main()
