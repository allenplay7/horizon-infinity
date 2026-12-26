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

    pin = json.loads((ROOT / "pack/pack.lock.json").read_text(encoding="utf-8"))[MOD_ID]
    installed = mods / pin["url"].rsplit("/", 1)[-1]
    parked = home / KEEP
    current, destination = (parked, installed) if native else (installed, parked)
    if _entry(destination, stat.S_ISREG, missing=True) is not None:
        raise ValueError(f"Unexpected viewer destination already exists: {destination}")

    item = _entry(current, stat.S_ISREG)
    with current.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    if item.st_size != pin["size"] or digest != pin["sha256"]:
        raise ValueError(f"Viewer does not match the locked stock archive: {current}")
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
    return flags, info.st_mode, updated, current, destination


def check(home: Path, native: bool) -> None:
    """Validate the existing viewer state. The caller owns the profile lock."""
    _inspect(home, native)


def switch(home: Path, native: bool) -> None:
    """Switch from the opposite state, leaving the archive bytes unchanged."""
    flags, mode, updated, current, destination = _inspect(home, not native)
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
