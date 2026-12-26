"""Manage optional client-only WASM add-ons in a stopped Horizon profile."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import runpy
import tempfile
import tomllib
from zipfile import BadZipFile, ZipFile

ROOT = Path(__file__).resolve().parents[1]
FRONTIER = runpy.run_path(str(ROOT / "tools/build-frontier.py"))
EXPAND = FRONTIER["EXPAND"]
HARVEST = runpy.run_path(str(ROOT / "tools/stage-harvest.py"))
RECEIPT = ".infinity-client-extras.json"
# Previously staged clients have a top-left map and only a boolean receipt.
FPS_CORNERS = {"top_left": 3, "bottom_right": 2}
FPS_ID = "fps_overlay"


def read_lock():
    lock = FRONTIER["BASE"]["read"]("pack/client-extras.json")
    if lock["schema"] != 1 or lock["horizon"] != FRONTIER["BUILD"] or lock["game"] != FRONTIER["GAME"]:
        raise ValueError("Client extra lock does not match the pinned Horizon target")
    return lock["packages"]


def fingerprint(pin):
    return {key: pin[key] for key in ("file", "version", "sha256")}


def verify_additions(cache, selected):
    read = FRONTIER["BASE"]["read"]
    registry = read("database/horizon-ports.json")
    sdk_pins = read("pack/frontier.json")["sdk_files"]
    calls = FRONTIER["load_sdk"](cache, "calls.json", sdk_pins["calls.json"])
    surface = FRONTIER["load_sdk"](cache, "surface.json", sdk_pins["surface.json"])
    allowed = {FRONTIER["BUILD"], *(calls["loads"]["sdks"] if calls["loads"]["unused_calls"] else [])}
    hashes = dict(FRONTIER["surface_hashes"](surface))
    incoming = []
    for mod_id, pin in selected.items():
        FRONTIER["check_registry"](mod_id, pin, registry[mod_id])
        if (pin["kind"], pin["side"], pin["file"]) != ("wasm", "client", EXPAND["download_name"](pin["url"])):
            raise ValueError(f"Unexpected client archive pin for {mod_id}")
        path = FRONTIER["BASE"]["registry_file"](mod_id, pin, cache)
        if path.is_symlink() or path.name != pin["file"]:
            raise ValueError(f"Unexpected cache path for {mod_id}")
        package = FRONTIER["check_archive"](mod_id, pin, path)
        with ZipFile(path) as archive:
            raw = archive.read("uses.json")
        if hashlib.sha256(raw).hexdigest() != pin["uses_sha256"]:
            raise ValueError(f"Client extra SDK metadata differs for {mod_id}")
        FRONTIER["check_sdk"](mod_id, json.loads(raw), pin["sdk"], allowed, hashes)
        incoming.append(package)
    return incoming


def atomic_write(path, content, scratch):
    pending = scratch / (path.name + ".pending")
    pending.write_bytes(content)
    pending.replace(path)


def fps_corner_action(profile, enabled, managed, remove):
    """Seed only the reviewed HUD layout, and only when the corner is unset."""
    folder = profile / "horizon-mods" / ".horizon-mod-data" / FPS_ID
    corner = folder / "corner"
    if remove and not managed.pop("fps_corner_seeded", False):
        return None
    for path in (folder.parent, folder, corner):
        if path.is_symlink() or path.resolve() != Path(os.path.abspath(path)):
            raise ValueError(f"Refusing redirected FPS setting: {path}")
    if remove:
        value = str(managed.pop("fps_corner", 3)).encode()
        return (corner, value) if corner.is_file() and corner.read_bytes() == value else None
    if corner.exists() or not enabled.get("chunkmap"):
        return None

    minimap = profile / "config" / "chunkmap-common.toml"
    if not minimap.is_file():
        return None
    try:
        settings = tomllib.loads(minimap.read_text("utf-8-sig"))
    except (UnicodeError, tomllib.TOMLDecodeError):
        return None
    position = settings.get("minimap_position")
    if not isinstance(position, str) or position not in FPS_CORNERS:
        return None

    legacy = profile / "horizon-extras.txt"
    if legacy.is_file() and any(
        line.split(":", 1)[0].strip() == "fpsCorner"
        for line in legacy.read_text("utf-8-sig", errors="replace").splitlines()
    ):
        return None
    managed["fps_corner_seeded"] = True
    value = FPS_CORNERS[position]
    managed["fps_corner"] = value
    return corner, str(value).encode()


def commit(profile, flags_path, before, after, managed, operations, remove, corner):
    receipt = profile / RECEIPT
    scratch = Path(tempfile.mkdtemp(prefix=".client-extras-", dir=profile))
    journal = []
    flags_written = False
    recovery_required = False
    try:
        (scratch / "horizon-mods.txt.original").write_bytes(before)
        for destination, source in operations:
            if remove:
                if destination.is_symlink() or FRONTIER["BASE"]["digest"](destination.read_bytes()) != source:
                    raise ValueError(f"Installed client extra changed: {destination.name}")
                backup = scratch / (destination.name + ".backup")
                destination.rename(backup)
                journal.append((destination, backup))
            else:
                destination.hardlink_to(source)
                journal.append((destination, None))
        if corner is not None:
            corner, value = corner
            if remove:
                if corner.is_symlink() or corner.read_bytes() != value:
                    raise ValueError("FPS corner changed while checking client extras")
                backup = scratch / "fps-corner.backup"
                corner.rename(backup)
                journal.append((corner, backup))
            else:
                corner.parent.mkdir(parents=True, exist_ok=True)
                with corner.open("xb") as stream:
                    journal.append((corner, None))
                    stream.write(value)
        if after != before:
            atomic_write(flags_path, after, scratch)
            flags_written = True
        if managed["mods"]:
            atomic_write(receipt, (json.dumps(managed, indent=2, sort_keys=True) + "\n").encode(), scratch)
        elif receipt.exists():
            receipt.unlink()
    except (OSError, ValueError, KeyboardInterrupt) as error:
        failures = []
        if flags_written:
            try:
                atomic_write(flags_path, before, scratch)
            except OSError:
                failures.append(flags_path.name)
        for destination, backup in reversed(journal):
            try:
                if backup is None:
                    destination.unlink()
                else:
                    destination.hardlink_to(backup)
                    backup.unlink()
            except OSError:
                failures.append(destination.name)
        if failures:
            recovery_required = True
            raise OSError(f"Recovery needed for {', '.join(failures)}. Backups retained in {scratch}") from error
        raise
    else:
        for _, backup in journal:
            if backup is not None:
                backup.unlink()
    finally:
        if not recovery_required and not any(scratch.glob("*.backup")):
            for entry in scratch.iterdir():
                entry.unlink()
            scratch.rmdir()


def plan(profile, names, *, remove=False, check=False, cache=None):
    mods = profile / "horizon-mods"
    flags = profile / "horizon-mods.txt"
    receipt = profile / RECEIPT
    if any(p.is_symlink() for p in (profile, mods, flags, receipt)):
        raise ValueError("Refusing redirected profile files")
    if not mods.is_dir() or not flags.is_file():
        raise ValueError("Supply the client game folder containing horizon-mods and horizon-mods.txt")
    pins = read_lock()
    before, enabled = HARVEST["read_flags"](flags)
    managed = json.loads(receipt.read_bytes()) if receipt.exists() else {
        "schema": 1, "mods": {}, "unterminated_flags_sha256": None,
    }
    if (managed["schema"] != 1
            or type(managed.get("fps_corner_seeded", False)) is not bool
            or "fps_corner" in managed and (not managed.get("fps_corner_seeded")
                or type(managed["fps_corner"]) is not int or managed["fps_corner"] not in FPS_CORNERS.values())
            or managed.get("fps_corner_seeded", False) and FPS_ID not in managed["mods"]
            or any(pins.get(k) is None or v != fingerprint(pins[k])
                                     for k, v in managed["mods"].items())):
        raise ValueError("Client extras receipt does not match the current pins")
    selection = list(names or (managed["mods"] if remove else pins))
    if len(selection) != len(set(selection)) or not set(selection) <= pins.keys():
        raise ValueError("Choose distinct known client extras")
    if not selection:
        return []
    operations = []
    if remove:
        for key in selection:
            if key not in managed["mods"]:
                raise ValueError(f"Not installed by this tool: {key}")
            path = mods / pins[key]["file"]
            if path.is_symlink() or FRONTIER["BASE"]["digest"](path.read_bytes()) != pins[key]["sha256"]:
                raise ValueError(f"Installed client extra changed: {key}")
            operations.append((path, pins[key]["sha256"]))
            del managed["mods"][key]
        kept = []
        for line in before.splitlines(keepends=True):
            match = HARVEST["FLAG"].fullmatch(line.decode("utf-8-sig").strip())
            if not match or match[1] not in selection:
                kept.append(line)
            elif line.startswith(b"\xef\xbb\xbf"):
                kept.append(b"\xef\xbb\xbf")
        after = b"".join(kept)
        if (not managed["mods"] and after.endswith(b"\n")
                and hashlib.sha256(after[:-1]).hexdigest() == managed["unterminated_flags_sha256"]):
            after = after[:-1]
    else:
        if (profile / "server.toml").exists() or any(path.is_symlink() for path in mods.glob("*.hmod")):
            raise ValueError("Supply a client profile with ordinary package files")
        existing = EXPAND["base_packages"](profile)
        if not any(package.manifest.get("side") == "client" for package in existing):
            raise ValueError("Expected a staged client profile with client packages")
        existing_ids = {package.id for package in existing}
        filenames = {path.name.casefold() for path in mods.iterdir()}
        for key in selection:
            if key in existing_ids or key in enabled or pins[key]["file"].casefold() in filenames:
                raise ValueError(f"Client extra already present or configured: {key}")
        cache = ROOT / ".cache" if cache is None else cache
        additions = verify_additions(cache, {key: pins[key] for key in selection})
        EXPAND["verify_side"]([p for p in existing if p.manifest["side"] != "server" and enabled.get(p.id, True)],
                              additions)
        for package in additions:
            path = package.path
            operations.append((mods / path.name, path))
            managed["mods"][package.id] = fingerprint(pins[package.id])
        after = before
        if before and not before.endswith(b"\n"):
            managed["unterminated_flags_sha256"] = hashlib.sha256(before).hexdigest()
            after += b"\n"
        after += "".join(f"mod.{key}:true\n" for key in selection).encode()

    corner = fps_corner_action(profile, enabled, managed, remove) if FPS_ID in selection else None
    if not check:
        commit(profile, flags, before, after, managed, operations, remove, corner)
    return selection


def stage(profile, names=(), *, remove=False, check=False, cache=None):
    if check:
        return plan(profile, names, remove=remove, check=True, cache=cache)
    if profile.is_symlink():
        raise ValueError("Refusing redirected profile")
    lock = profile / ".infinity-client-extras.lock"
    with lock.open("xb"):
        pass
    try:
        return plan(profile, names, remove=remove, cache=cache)
    finally:
        lock.unlink()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile", type=Path)
    parser.add_argument("mods", nargs="*", metavar="MOD_ID", help="omit to select all, or all managed add-ons when removing")
    parser.add_argument("--remove", action="store_true", help="remove only unchanged add-ons installed by this tool")
    parser.add_argument("--check", action="store_true", help="verify without making profile changes")
    args = parser.parse_intermixed_args()
    try:
        selected = stage(args.profile, args.mods, remove=args.remove, check=args.check)
    except (OSError, ValueError, KeyError, TypeError, BadZipFile) as error:
        parser.exit(1, f"Client extras: {error}\n")
    action = "Verified" if args.check else ("Removed" if args.remove else "Installed")
    print(f"{action}: {', '.join(selected) if selected else 'no managed add-ons'}")


if __name__ == "__main__":
    main()
