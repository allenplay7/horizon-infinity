"""Stage or reversibly replace the reviewed Full Outlands AE2 archive."""

import argparse
from contextlib import ExitStack
from hashlib import file_digest, sha256
import json
import os
from pathlib import Path
import re
import runpy
import stat
import tempfile
import tomllib
from zipfile import BadZipFile, ZipFile


TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parent
MOD_ID = "ae2_horizon"
BACKUP = ".infinity-ae2-stock.hmod"
CONTROLS_BACKUP = ".infinity-ae2-before-controls.hmod"
LOCK = ".infinity-ae2.lock"
CONTROLS_SUFFIX = "+infinity.7"
LEGACY_CONTROLS_SUFFIX = "+infinity.6"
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


def _controls(pin, *, legacy=False, missing=False):
    workshop = _reviewed(pin)
    filename = "outlands-controls-v6.json" if legacy else "outlands-controls.json"
    suffix = LEGACY_CONTROLS_SUFFIX if legacy else CONTROLS_SUFFIX
    try:
        reviewed = json.loads((ROOT / "pack" / filename).read_bytes())
    except FileNotFoundError:
        if missing:
            return None
        raise ValueError("Missing the reviewed Full Outlands AE2 controls pin") from None
    if (not isinstance(reviewed, dict) or reviewed.get("file") != workshop["file"]
            or reviewed.get("original") != pin["sha256"]
            or reviewed.get("version") != pin["version"] + suffix
            or reviewed.get("sha256") in (pin["sha256"], workshop["sha256"])
            or not all(isinstance(reviewed.get(key), str) and re.fullmatch(r"[0-9a-f]{64}", reviewed[key])
                       for key in ("sha256", "delta_sha256"))):
        raise ValueError("AE2 controls pin differs from the reviewed Full Outlands input")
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


def inspect(path: Path, pin: dict) -> tuple[str, str]:
    """Return the installed SHA-256 and version of an exact reviewed archive."""
    workshop = _reviewed(pin)
    path = _directory(path.parent) / path.name
    info = _ordinary(path, stat.S_ISREG)
    with path.open("rb") as stream:
        digest = file_digest(stream, "sha256").hexdigest()
        if digest == pin["sha256"]:
            version = pin["version"]
            if info.st_size != pin["size"]:
                raise ValueError(f"Unexpected stock AE2 archive size: {path}")
        elif digest == workshop["sha256"]:
            version = workshop["version"]
        else:
            for legacy in (False, True):
                controls = _controls(pin, legacy=legacy, missing=True)
                if controls is not None and controls["sha256"] == digest:
                    version = controls["version"]
                    break
            else:
                raise ValueError(f"Unrecognized AE2 archive: {path}")
        with ZipFile(stream) as archive:
            manifest = tomllib.loads(archive.read("horizon-mod.toml").decode())
    if (manifest.get("id") != MOD_ID or manifest.get("version") != version
            or manifest.get("api") != pin["api"] or manifest.get("side") != "both"
            or "wasm" not in manifest or "native" in manifest):
        raise ValueError(f"Unexpected AE2 manifest: {path}")
    return digest, version


def check(path: Path, pin: dict) -> str:
    return inspect(path, pin)[0]


def _controls_payload(stock, reviewed):
    delta = (ROOT / "integrations/terminal/ae2-controls.delta").read_bytes()
    if sha256(delta).hexdigest() != reviewed["delta_sha256"]:
        raise ValueError("AE2 controls delta differs from the reviewed pin")
    apply_delta = runpy.run_path(str(ROOT / "integrations/wasm/delta.py"))["apply_delta"]
    return apply_delta(stock, delta)


def resolve(cache: Path, pin: dict, *, controls=False) -> tuple[Path, str]:
    """Return the independently cached, reviewed AE2 file and its SHA-256."""
    reviewed = _controls(pin) if controls else _reviewed(pin)
    cache = _directory(cache, create=True)
    target = _directory(cache / "outlands-ae2" / reviewed["version"], create=True) / reviewed["file"]
    if _ordinary(target, stat.S_ISREG, missing=True) is not None:
        with target.open("rb") as stream:
            digest = file_digest(stream, "sha256").hexdigest()
        if digest == reviewed["sha256"]:
            return target, check(target, pin)

    stock = cache / reviewed["file"]
    _ordinary(stock, stat.S_ISREG, missing=True)
    stock = runpy.run_path(str(TOOLS / "build-pack.py"))["registry_file"](MOD_ID, pin, cache)
    if check(stock, pin) != reviewed["original"]:
        raise ValueError("Expected the bound stock AE2 cache archive")
    if controls:
        payload = _controls_payload(stock.read_bytes(), reviewed)
    else:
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


def _save_backup(path, installed, pin, digest):
    with tempfile.TemporaryDirectory(dir=path.parent) as scratch:
        staged = Path(scratch) / path.name
        staged.write_bytes(installed.read_bytes())
        if check(staged, pin) != digest:
            raise ValueError(f"AE2 archive changed before backup: {installed}")
        staged.replace(path)


def _backup(home, installed, pin, digest, restore):
    path = home / BACKUP
    if _ordinary(path, stat.S_ISREG, missing=True) is not None:
        if check(path, pin) != pin["sha256"]:
            raise ValueError(f"Expected the exact stock AE2 backup: {path}")
    elif digest != pin["sha256"]:
        if restore:
            raise ValueError(f"Missing verified stock AE2 backup: {path}")
    elif not restore:
        _save_backup(path, installed, pin, digest)
    return path


def _controls_backup(home, installed, pin, digest, *, require_existing=False):
    path = home / CONTROLS_BACKUP
    previous = None
    if _ordinary(path, stat.S_ISREG, missing=True) is not None:
        previous = check(path, pin)
        if previous not in (pin["sha256"], _reviewed(pin)["sha256"]):
            raise ValueError(f"Expected stock or terminal-patched AE2 in the controls backup: {path}")
    if require_existing:
        if previous is None:
            raise ValueError(f"Missing verified AE2 controls backup: {path}")
        return path, previous
    if previous != digest:
        _save_backup(path, installed, pin, digest)
    return path, digest


def repair(homes, cache, pin, *, restore=False, controls=False):
    """Switch the named stopped profiles together, rolling back failed replacements."""
    reviewed = _controls(pin) if controls and not restore else _reviewed(pin)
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
        active = {home: inspect(path, pin) for home, path in installed.items()}
        trial_versions = {pin["version"] + suffix for suffix in (CONTROLS_SUFFIX, LEGACY_CONTROLS_SUFFIX)}
        trials = {home for home, (_, version) in active.items() if version in trial_versions}
        if not controls:
            for home in homes:
                if home in trials:
                    raise ValueError(f"Run --undo-controls first for {home}")
        before = {home: digest for home, (digest, _) in active.items()}
        desired = pin["sha256"] if restore else reviewed["sha256"]
        if controls and restore:
            pending = [home for home in homes if home in trials]
        else:
            pending = [home for home in homes if before[home] != desired]
        if not pending:
            return 0
        # Keep the original pre-trial archive when switching between controls releases.
        trial_backups = {
            home: _controls_backup(home, installed[home], pin, before[home], require_existing=True)
            for home in pending if home in trials
        }
        if not restore:
            replacement, _ = resolve(cache, pin, controls=True) if controls else resolve(cache, pin)
        changes = []
        for home in pending:
            path = installed[home]
            if home in trial_backups:
                backup, previous = trial_backups[home]
            elif controls:
                backup, previous = _controls_backup(home, path, pin, before[home])
            else:
                backup = _backup(home, path, pin, before[home], restore)
                previous = pin["sha256"]
            target = previous if restore else desired
            scratch = Path(stack.enter_context(tempfile.TemporaryDirectory(dir=path.parent)))
            staged, original = scratch / "next.hmod", scratch / "before.hmod"
            staged.write_bytes((backup if restore else replacement).read_bytes())
            original.write_bytes(path.read_bytes())
            if check(staged, pin) != target or check(original, pin) != before[home]:
                raise ValueError(f"AE2 archive changed while staging {path}")
            changes.append((path, staged, original, before[home], target))

        changed = []
        try:
            for path, staged, original, initial, target in changes:
                if check(path, pin) != initial:
                    raise ValueError(f"AE2 archive changed before replacement: {path}")
                staged.replace(path)
                changed.append((path, original, initial, target))
                if check(path, pin) != target:
                    raise ValueError(f"AE2 replacement changed: {path}")
        except BaseException as cause:
            failures = []
            for path, original, initial, target in reversed(changed):
                try:
                    if check(path, pin) != target:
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
    action.add_argument("--controls", action="store_true", help="Install the current AE2 controls trial (+infinity.7) on the named stopped profiles")
    action.add_argument("--undo-controls", action="store_true", help="Restore each stopped profile's pre-trial AE2 archive")
    options = parser.parse_args()
    homes = [*options.client, *([options.server] if options.server else [])]
    if not homes:
        parser.error("Supply at least one --client or --server profile")
    pin = json.loads((ROOT / "pack/pack.lock.json").read_bytes())[MOD_ID]
    cache = Path(os.getenv("INFINITY_CACHE", ROOT / ".cache"))
    try:
        changed = repair(homes, cache, pin, restore=options.restore or options.undo_controls,
                         controls=options.controls or options.undo_controls)
    except (OSError, ValueError, KeyError, TypeError, RuntimeError, BadZipFile) as error:
        parser.exit(1, f"AE2 repair refused: {error}\n")
    print(f"{changed} of {len(homes)} profiles updated.")


if __name__ == "__main__":
    main()
