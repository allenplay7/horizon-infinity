"""Reversibly park the locked WASM JEI archive in a stopped Horizon profile."""

import codecs
import hashlib
import json
import os
from pathlib import Path
import stat
import tempfile
import tomllib
from zipfile import BadZipFile, ZipFile


ROOT = Path(__file__).resolve().parents[1]
MOD_ID = "jei_horizon"
FLAG = f"mod.{MOD_ID}"
KEEP = ".infinity-stock-jei.keep"
MANIFEST = "horizon-mod.toml"


def read(name):
    return json.loads((ROOT / name).read_bytes())


def wasm_pins(stock):
    original = {**stock, "file": stock["url"].rsplit("/", 1)[-1]}
    try:
        paged = read("pack/jei-batches.json")
    except FileNotFoundError:
        return (original,)
    return original, {field: paged[field] for field in ("file", "version", "sha256")}


def active_pins(mods, pins):
    active = [pin for pin in pins if (mods / pin["file"]).exists() or (mods / pin["file"]).is_symlink()]
    if len(active) > 1:
        raise ValueError("Two active JEI archives found. Keep only the original or the paged WASM viewer.")
    return active


def _entry(path, expected, missing=False):
    try:
        info = path.lstat()
    except FileNotFoundError:
        if missing:
            return None
        raise
    reparse = getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    if reparse or not expected(info.st_mode):
        raise ValueError(f"Unsafe file type or redirected path: {path}")
    return info


def _manifest(path):
    try:
        if path.is_dir():
            document = path / MANIFEST
            if _entry(document, stat.S_ISREG, missing=True) is None:
                return None
            return tomllib.loads(document.read_text(encoding="utf-8"))
        with ZipFile(path) as archive:
            if archive.namelist().count(MANIFEST) != 1:
                raise ValueError(f"Expected exactly one manifest in {path}")
            with archive.open(MANIFEST) as stream:
                return tomllib.load(stream)
    except (BadZipFile, UnicodeError, tomllib.TOMLDecodeError) as error:
        raise ValueError(f"Cannot read package manifest: {path}") from error


def _flags(path, native):
    before = path.read_bytes()
    bom = codecs.BOM_UTF8 if before.startswith(codecs.BOM_UTF8) else b""
    text = before[len(bom):].decode("utf-8")
    lines = text.splitlines(keepends=True)
    matches = []
    for index, line in enumerate(lines):
        key, separator, value = line.partition(":")
        if key.strip() == FLAG:
            matches.append((index, key, separator, value))
    expected, replacement = ("false", "true") if native else ("true", "false")
    if len(matches) != 1 or matches[0][2] != ":" or matches[0][3].strip() != expected:
        raise ValueError(f"Expected exactly one {FLAG}:{expected} in {path}")
    index, key, _, value = matches[0]
    first = len(value) - len(value.lstrip())
    lines[index] = key + ":" + value[:first] + replacement + value[first + len(expected):]
    return bom + "".join(lines).encode("utf-8")


def _inspect(home, native):
    home = home.absolute()
    for part in (*reversed(home.parents), home):
        _entry(part, stat.S_ISDIR)
    mods = home / "horizon-mods"
    _entry(mods, stat.S_ISDIR)
    flags = home / "horizon-mods.txt"
    info = _entry(flags, stat.S_ISREG)
    updated = _flags(flags, native)

    pins = wasm_pins(read("pack/pack.lock.json")[MOD_ID])
    active = active_pins(mods, pins)
    parked = home / KEEP
    if native and active:
        raise ValueError("An active WASM viewer exists alongside the native viewer. Move it out of horizon-mods.")
    current = parked if native else mods / (active or pins)[0]["file"]

    item = _entry(current, stat.S_ISREG)
    with current.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    pin = next((pin for pin in (pins if native else active) if digest == pin["sha256"]
                and item.st_size == pin.get("size", item.st_size)), None)
    if pin is None:
        raise ValueError(f"Viewer does not match the locked stock archive or the pinned paged archive: {current}")

    installed = mods / pin["file"]
    destination = installed if native else parked
    if _entry(destination, stat.S_ISREG, missing=True) is not None:
        raise ValueError(f"Unexpected viewer destination already exists: {destination}")

    manifest = _manifest(current)
    if (manifest.get("id") != MOD_ID or manifest.get("version") != pin["version"]
            or "wasm" not in manifest or "native" in manifest):
        raise ValueError(f"Expected the locked WASM viewer: {current}")

    for entry in mods.iterdir():
        if entry == installed:
            continue
        # The loader can see source directories with manifests as well as HMODs.
        _entry(entry, lambda mode: stat.S_ISREG(mode) or stat.S_ISDIR(mode))
        if entry.is_dir() or entry.suffix.lower() == ".hmod":
            other = _manifest(entry)
            if other is not None and other.get("id") in (MOD_ID, "jei_hzn"):
                raise ValueError(f"Unexpected second viewer package: {entry}")
    return flags, info.st_mode, updated, current, destination, pin["version"]


def check(home: Path, native: bool) -> str:
    """Validate the viewer state and report the active or parked WASM version."""
    return _inspect(home, native)[-1]


def switch(home: Path, native: bool) -> None:
    """Switch from the opposite state, leaving the archive bytes unchanged."""
    flags, mode, updated, current, destination, _ = _inspect(home, not native)
    temp = None
    try:
        with tempfile.NamedTemporaryFile(dir=flags.parent, prefix=".infinity-viewer-", delete=False) as stream:
            temp = Path(stream.name)
            stream.write(updated)
        temp.chmod(stat.S_IMODE(mode))
        current.rename(destination)
        try:
            os.replace(temp, flags)
        except BaseException:
            destination.rename(current)
            raise
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)
