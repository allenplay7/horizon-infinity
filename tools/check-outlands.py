"""Verify a stopped Outlands profile against the reviewed eight- or nine-ZIP setup, without network access."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import runpy

ROOT = Path(__file__).resolve().parents[1]
COMPANION = "infinity_local_world_registrations"
SMALL_STRUCTURES = "supplement-small-structures.zip"
EXTRAS_RECEIPT = ".infinity-client-extras.json"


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
        if path.is_symlink() or not path.is_file():
            errors.append(f"Missing {name}")
        elif digest is not None and hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            errors.append(f"Different SHA-256 for {name}")
    for path in sorted(folder.iterdir()):
        manifest = "pack.mcmeta" if suffix == ".zip" else "horizon-mod.toml"
        if path.name not in wanted and (path.suffix.lower() == suffix or
                                        (path.is_dir() and (path / manifest).is_file())):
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


def has_small_structures(profile, server, world):
    path = (profile if server else profile / "saves") / world / "datapacks" / SMALL_STRUCTURES
    return path.exists() or path.is_symlink()


def world_pins():
    wanted = read("tests/structures.json")["outlands"]["world_zips"]
    wanted["infinity_features.zip"] = read("tests/outlands-review.json")["retest"]["feature_zip_sha256"]
    return wanted


def tracked_extras(profile, server, pins):
    path = profile / EXTRAS_RECEIPT
    if path.is_symlink():
        raise ValueError("Refusing a redirected client extras receipt")
    if not path.exists():
        return {}
    if server:
        raise ValueError("Client extras are prohibited on the server")
    receipt = json.loads(path.read_bytes())
    valid_keys = {"schema", "mods", "unterminated_flags_sha256", "fps_corner_seeded"}
    if (not isinstance(receipt, dict) or set(receipt) - valid_keys
            or type(receipt.get("schema")) is not int or receipt["schema"] != 1
            or not isinstance(receipt.get("mods"), dict) or not receipt["mods"]
            or "unterminated_flags_sha256" not in receipt
            or type(receipt.get("fps_corner_seeded", False)) is not bool
            or receipt.get("fps_corner_seeded") and "fps_overlay" not in receipt["mods"]):
        raise ValueError("Invalid client extras receipt")
    original = receipt["unterminated_flags_sha256"]
    if original is not None and (not isinstance(original, str) or re.fullmatch("[0-9a-f]{64}", original) is None):
        raise ValueError("Invalid client extras flag receipt")
    for key, record in receipt["mods"].items():
        pin = pins.get(key)
        if pin is None or record != {field: pin[field] for field in ("file", "version", "sha256")}:
            raise ValueError(f"Client extras receipt differs from the pin for {key}")
    return {key: pins[key] for key in receipt["mods"]}


def check(profile, server=False, world="InfinityOutlandsPlus", native_jei=False, small_structures=False, *, require_defaults=False):
    if not world or world in (".", "..") or any(c in world for c in "/\\:"):
        raise ValueError("Supply a world folder name only")
    pins = expected(server)
    if native_jei:
        viewer = runpy.run_path(str(ROOT / "tools/viewer-files.py"))
        viewer["check"](profile, True)
        del pins["jei_horizon"]
    extras_pins = read("pack/client-extras.json")["packages"]
    extras = tracked_extras(profile, server, extras_pins)
    archives = {pin["url"].split("/")[-1]: pin["sha256"] for pin in pins.values()}
    archives.update({pin["file"]: pin["sha256"] for pin in extras.values()})
    packs = (profile if server else profile / "saves") / world / "datapacks"
    wanted = world_pins()
    if require_defaults or small_structures or has_small_structures(profile, server, world):
        pin = read("pack/supplements.json")["packs"]["small-structures"]
        wanted[SMALL_STRUCTURES] = pin["sha256"]
    errors = audit_files(packs, wanted, ".zip")
    if require_defaults and not server:
        for name in sorted(extras_pins.keys() - extras.keys()):
            errors.append(f"Missing default client extra {name}")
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
    # Reject untracked extra flags, including a disabled or malformed entry.
    extra_flags = {key: [] for key in extras_pins}
    for line in lines:
        key, _, value = line.strip().partition(":")
        name = key.strip().removeprefix("mod.")
        if key.strip().startswith("mod.") and name in extra_flags:
            extra_flags[name].append(value.strip())
    for name, values in extra_flags.items():
        if name in extras and values != ["true"]:
            errors.append(f"Expected exactly one enabled client extra setting {name}")
        elif name not in extras and values:
            errors.append(f"Unexpected client extra setting {name}")
    return errors


def check_latest(profile, required=False):
    log = profile / "logs/latest.log"
    if not log.exists() and not log.is_symlink() and not required:
        print("No latest.log yet. Only files were checked. Run again after entering a world.")
        return 0
    if log.is_symlink() or not log.is_file():
        print("Expected a regular session log at", log)
        return 2
    try:
        if not log.stat().st_size:
            print("The latest session log is empty. Start a world before checking.")
            return 2
    except OSError as exc:
        print("Could not inspect latest.log", exc)
        return 2
    print("Checking the last recorded session. It may predate installation changes.")
    scan_log = runpy.run_path(str(ROOT / "tools/check-session.py"))["main"]
    return scan_log([str(log), "--kind", "trap", "--kind", "mod-load", "--kind", "error"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile", type=Path)
    parser.add_argument("--server", action="store_true")
    parser.add_argument("--world", default="InfinityOutlandsPlus")
    parser.add_argument("--native-jei", action="store_true", help="Expect the reversible native viewer layout")
    parser.add_argument("--small-structures", action="store_true", help="Require the complete nine-ZIP layout")
    parser.add_argument("--defaults", action="store_true", help="Require nine world ZIPs and all three extras on clients")
    logs = parser.add_mutually_exclusive_group()
    logs.add_argument("--files-only", action="store_true", help="Ignore the last recorded session")
    logs.add_argument("--last-session", action="store_true", help="Require logs/latest.log even on fresh profiles")
    args = parser.parse_args()
    try:
        errors = check(args.profile, args.server, args.world, args.native_jei, args.small_structures,
                       require_defaults=args.defaults)
    except (OSError, ValueError) as exc:
        parser.exit(2, str(exc) + "\n")
    if errors:
        parser.exit(1, "\n".join(errors) + "\n")
    if args.native_jei:
        print("Stock viewer parked. Use outlands-viewer.py --check for the native build receipt.")
    zip_count = 9 if has_small_structures(args.profile, args.server, args.world) else 8
    print(f"{len(expected(args.server)) - int(args.native_jei)} registry packages, companion, enabled settings and {zip_count} world ZIPs match.")
    extras = tracked_extras(args.profile, args.server, read("pack/client-extras.json")["packages"])
    if extras:
        print(f"{len(extras)} tracked client extras match.")
    if not args.files_only:
        raise SystemExit(check_latest(args.profile, args.last_session))


if __name__ == "__main__":
    main()
