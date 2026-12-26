"""Verify a stopped Outlands profile against the tested eight-ZIP setup, without network access."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import runpy

ROOT = Path(__file__).resolve().parents[1]
COMPANION = "infinity_local_world_registrations"


def read(path):
    return json.loads((ROOT / path).read_bytes())


def expected(server=False):
    extra = (read("pack/expansion.lock.json")["mods"] | read("pack/frontier.json")["packages"]
             | read("pack/outlands.json")["packages"])
    sides = read("database/dependencies.json") | extra
    pins = read("pack/pack.lock.json") | extra
    return {key: pin for key, pin in pins.items() if not server or sides[key]["side"] != "client"}


def audit_files(folder, wanted, suffix):
    errors = []
    if not folder.is_dir():
        return [f"Missing directory {folder}"]
    for name, digest in wanted.items():
        path = folder / name
        if not path.is_file():
            errors.append(f"Missing {name}")
        elif digest is not None and hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            errors.append(f"Different SHA-256 for {name}")
    for path in sorted(folder.iterdir()):
        if path.name not in wanted and (path.suffix.lower() == suffix or
                                        (suffix == ".zip" and path.is_dir() and (path / "pack.mcmeta").is_file())):
            errors.append(f"Extra package {path.name}")
    return errors


def audit_flags(lines, ids):
    flags = {}
    errors = []
    for line in lines:
        match = re.fullmatch(r"mod\.([^:]+):(true|false)", line.strip())
        if not match:
            continue
        name, value = match.groups()
        if name in flags:
            errors.append(f"Repeated mod setting {name}")
        flags[name] = value
    errors.extend(f"Disabled or missing setting {name}" for name in sorted(ids) if flags.get(name) != "true")
    return errors


def check(profile, server=False, world="InfinityOutlandsPlus"):
    if not world or world in (".", "..") or any(c in world for c in "/\\:"):
        raise ValueError("Supply a world folder name only")
    pins = expected(server)
    archives = {pin["url"].split("/")[-1]: pin["sha256"] for pin in pins.values()}
    packs = (profile if server else profile / "saves") / world / "datapacks"
    wanted = read("tests/structures.json")["outlands"]["world_zips"]
    wanted["infinity_features.zip"] = read("tests/outlands-review.json")["retest"]["feature_zip_sha256"]
    errors = audit_files(packs, wanted, ".zip")
    companion = COMPANION + ".hmod"
    if not errors:
        worker = runpy.run_path(str(ROOT / "tools/world-registrations.py"))
        payload, _ = worker["prepare_reviewed"](packs, read("pack/world-packs.json"))
        archives[companion] = hashlib.sha256(payload).hexdigest()
    else:
        # Do not parse unverified packs to reconstruct the companion.
        archives[companion] = None
    errors.extend(audit_files(profile / "horizon-mods", archives, ".hmod"))
    lines = (profile / "horizon-mods.txt").read_text(encoding="utf-8-sig").splitlines()
    errors.extend(audit_flags(lines, set(pins) | {COMPANION}))
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile", type=Path)
    parser.add_argument("--server", action="store_true")
    parser.add_argument("--world", default="InfinityOutlandsPlus")
    args = parser.parse_args()
    try:
        errors = check(args.profile, args.server, args.world)
    except (OSError, ValueError) as exc:
        parser.exit(2, str(exc) + "\n")
    if errors:
        parser.exit(1, "\n".join(errors) + "\n")
    print(f"{len(expected(args.server))} registry packages, companion, enabled settings and eight world ZIPs match.")
    print("Check the game log separately for runtime failures.")


if __name__ == "__main__":
    main()
