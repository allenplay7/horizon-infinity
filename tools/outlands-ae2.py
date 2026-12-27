"""Stage or reversibly replace the reviewed Full Outlands AE2 archive."""

import argparse
from contextlib import ExitStack
from hashlib import file_digest, sha256
import json
import os
from pathlib import Path
import runpy
import stat
import tempfile
import tomllib
from zipfile import BadZipFile, ZipFile


TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parent
MOD_ID = "ae2_horizon"
BACKUP = ".infinity-ae2-stock.hmod"
LOCK = ".infinity-ae2.lock"
TERMINAL = json.loads((ROOT / "pack/workshop-terminal.json").read_bytes())


def _reviewed(pin):
    reviewed = TERMINAL["ae2"]
    filename = f"{MOD_ID}-{pin['version']}.hmod"
    if (pin["url"].rsplit("/", 1)[-1] != filename
            or reviewed["original_file"] != filename or reviewed["file"] != filename
            or pin["sha256"] != reviewed["original"]
            or reviewed["version"] != f"{pin['version']}+infinity.4"):
        raise ValueError("AE2 stock input differs from the reviewed Workshop pin")
    return reviewed


def _ordinary(path, kind, *, missing=False):
    try:
        info = path.lstat()
    except FileNotFoundError:
        if missing:
            return None
        raise
    if (getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
            or not kind(info.st_mode)):
        raise ValueError(f"Expected an ordinary local path: {path}")
    return info


def _directory(path, *, create=False):
    path = Path(os.path.abspath(path))
    for part in (*reversed(path.parents), path):
        if _ordinary(part, stat.S_ISDIR, missing=create) is None:
            part.mkdir(exist_ok=True)
            _ordinary(part, stat.S_ISDIR)
    return path


def check(path: Path, pin: dict) -> str:
    """Return the installed hash for exactly the bound stock or patched archive."""
    reviewed = _reviewed(pin)
    path = _directory(path.parent) / path.name
    info = _ordinary(path, stat.S_ISREG)
    with path.open("rb") as stream:
        digest = file_digest(stream, "sha256").hexdigest()
    if digest not in (pin["sha256"], reviewed["sha256"]):
        raise ValueError(f"Unrecognized AE2 archive: {path}")
    version = pin["version"] if digest == pin["sha256"] else reviewed["version"]
    if digest == pin["sha256"] and info.st_size != pin["size"]:
        raise ValueError(f"Unexpected stock AE2 archive size: {path}")
    with ZipFile(path) as archive:
        manifest = tomllib.loads(archive.read("horizon-mod.toml").decode())
    if (manifest.get("id") != MOD_ID or manifest.get("version") != version
            or manifest.get("api") != pin["api"] or manifest.get("side") != "both"
            or "wasm" not in manifest or "native" in manifest):
        raise ValueError(f"Unexpected AE2 manifest: {path}")
    return digest


def resolve(cache: Path, pin: dict) -> tuple[Path, str]:
    """Return the independently cached, reviewed AE2 file and its SHA-256."""
    reviewed = _reviewed(pin)
    cache = _directory(cache, create=True)
    target = _directory(cache / "outlands-ae2" / reviewed["version"], create=True) / reviewed["file"]
    if _ordinary(target, stat.S_ISREG, missing=True) is not None:
        with target.open("rb") as stream:
            digest = file_digest(stream, "sha256").hexdigest()
        if digest == reviewed["sha256"]:
            return target, check(target, pin)

    stock = cache / reviewed["original_file"]
    _ordinary(stock, stat.S_ISREG, missing=True)
    stock = runpy.run_path(str(TOOLS / "build-pack.py"))["registry_file"](MOD_ID, pin, cache)
    if check(stock, pin) != reviewed["original"]:
        raise ValueError("Expected the bound stock AE2 cache archive")
    payload = runpy.run_path(str(TOOLS / "workshop-terminal.py"))["ae2_payload"](stock.read_bytes(), TERMINAL)
    with tempfile.TemporaryDirectory(dir=target.parent) as scratch:
        staged = Path(scratch) / target.name
        staged.write_bytes(payload)
        if check(staged, pin) != reviewed["sha256"]:
            raise ValueError("Reconstructed AE2 archive differs from the reviewed patch")
        staged.replace(target)
    return target, reviewed["sha256"]


def _archive(home, pin):
    for receipt in (home / "Workshop/workshop-outlands.json", home.parent / "workshop-outlands.json",
                    home / "workshop-outlands.json"):
        if receipt.exists() or receipt.is_symlink():
            raise ValueError(f"Use the Workshop repair for {home}")
    flags = home / "horizon-mods.txt"
    _ordinary(flags, stat.S_ISREG)
    lines = flags.read_text("utf-8-sig").splitlines()
    for mod in (MOD_ID, "infinity_local_world_registrations"):
        values = [value.strip() for line in lines
                  for key, _, value in [line.partition(":")] if key.strip() == f"mod.{mod}"]
        if values != ["true"]:
            raise ValueError(f"Expected one enabled {mod} flag in the full Outlands profile {home}")
    mods = _directory(home / "horizon-mods")
    installed = mods / _reviewed(pin)["file"]
    for entry in mods.iterdir():
        if entry == installed:
            continue
        info = _ordinary(entry, lambda mode: stat.S_ISREG(mode) or stat.S_ISDIR(mode))
        if stat.S_ISDIR(info.st_mode):
            manifest = entry / "horizon-mod.toml"
            if _ordinary(manifest, stat.S_ISREG, missing=True) is None:
                continue
            data = tomllib.loads(manifest.read_text("utf-8"))
        elif entry.suffix.casefold() == ".hmod":
            with ZipFile(entry) as archive:
                member = archive.getinfo("horizon-mod.toml")
                if member.file_size > 65536:
                    raise ValueError(f"Unexpected manifest size inside {entry}")
                data = tomllib.loads(archive.read(member).decode())
        else:
            continue
        if data.get("id") == MOD_ID:
            raise ValueError(f"Unexpected second AE2 package: {entry}")
    return installed


def _backup(home, installed, pin, digest, restore):
    path = home / BACKUP
    if _ordinary(path, stat.S_ISREG, missing=True) is not None:
        if check(path, pin) != pin["sha256"]:
            raise ValueError(f"Expected the exact stock AE2 backup: {path}")
    elif digest != pin["sha256"]:
        if restore:
            raise ValueError(f"Missing verified stock AE2 backup: {path}")
    elif not restore:
        with tempfile.TemporaryDirectory(dir=home) as scratch:
            staged = Path(scratch) / path.name
            staged.write_bytes(installed.read_bytes())
            if check(staged, pin) != pin["sha256"]:
                raise ValueError(f"AE2 archive changed before backup: {installed}")
            staged.replace(path)
    return path


def repair(homes, cache, pin, *, restore=False):
    """Switch the named stopped profiles together, rolling back failed replacements."""
    reviewed = _reviewed(pin)
    desired = pin["sha256"] if restore else reviewed["sha256"]
    homes = tuple(_directory(home) for home in homes)
    if not homes or len({os.path.normcase(str(home)) for home in homes}) != len(homes):
        raise ValueError("Supply distinct stopped profile paths")
    with ExitStack() as stack:
        for home in sorted(homes):
            lock = home / LOCK
            with lock.open("x", encoding="ascii"):
                pass
            stack.callback(lock.unlink)
        installed = {home: _archive(home, pin) for home in homes}
        before = {home: check(path, pin) for home, path in installed.items()}
        pending = [home for home in homes if before[home] != desired]
        if not pending:
            return 0
        if not restore:
            replacement, _ = resolve(cache, pin)
        changes = []
        for home in pending:
            path = installed[home]
            backup = _backup(home, path, pin, before[home], restore)
            scratch = Path(stack.enter_context(tempfile.TemporaryDirectory(dir=path.parent)))
            staged, original = scratch / "next.hmod", scratch / "before.hmod"
            staged.write_bytes((backup if restore else replacement).read_bytes())
            original.write_bytes(path.read_bytes())
            if check(staged, pin) != desired or check(original, pin) != before[home]:
                raise ValueError(f"AE2 archive changed while staging {path}")
            changes.append((path, staged, original, before[home]))

        changed = []
        try:
            for path, staged, original, initial in changes:
                if check(path, pin) != initial:
                    raise ValueError(f"AE2 archive changed before replacement: {path}")
                staged.replace(path)
                changed.append((path, original, initial))
                if check(path, pin) != desired:
                    raise ValueError(f"AE2 replacement changed: {path}")
        except BaseException as cause:
            failures = []
            for path, original, initial in reversed(changed):
                try:
                    if check(path, pin) != desired:
                        raise ValueError(f"AE2 replacement changed before rollback: {path}")
                    original.replace(path)
                    if check(path, pin) != initial:
                        raise ValueError(f"Failed to verify AE2 rollback: {path}")
                except (OSError, ValueError, BadZipFile) as error:
                    failures.append(str(error))
            if failures:
                raise RuntimeError(f"{cause}. Keep the profiles stopped. Rollback failed: {', '.join(failures)}") from cause
            raise
        return len(changed)


def main():
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog="Stop the server and all guests first. Update the host and guests together.",
    )
    parser.add_argument("--client", type=Path, action="append", default=[], help="Stopped Outlands client home, repeatable")
    parser.add_argument("--server", type=Path, help="Stopped Outlands server home")
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--apply", action="store_true", help="Confirm the named profiles are stopped and patch AE2")
    action.add_argument("--restore", action="store_true", help="Confirm the named profiles are stopped and restore each stock backup")
    options = parser.parse_args()
    homes = [*options.client, *([options.server] if options.server else [])]
    if not homes:
        parser.error("Supply at least one --client or --server profile")
    pin = json.loads((ROOT / "pack/pack.lock.json").read_bytes())[MOD_ID]
    cache = Path(os.getenv("INFINITY_CACHE", ROOT / ".cache"))
    try:
        changed = repair(homes, cache, pin, restore=options.restore)
    except (OSError, ValueError, KeyError, RuntimeError, BadZipFile) as error:
        parser.exit(1, f"AE2 repair refused: {error}\n")
    print(f"{changed} of {len(homes)} profiles updated.")


if __name__ == "__main__":
    main()
