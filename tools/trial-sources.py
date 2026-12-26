"""Stage the pinned native gameplay trials into one reviewed source tree."""

import argparse
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import tempfile
import tomllib
from urllib.parse import unquote, urlsplit
import zipfile


LOCK = Path(__file__).resolve().parents[1] / "pack" / "next-trials.json"
MAX_BUNDLE_BYTES = 512 * 1024**2
SAFE_ID = re.compile(r"[a-z0-9_]+")
RELEASE_PATH = re.compile(
    r"/[A-Za-z0-9_-]+/[A-Za-z0-9_.-]+/releases/download/"
    r"[A-Za-z0-9_.+-]+/[A-Za-z0-9_.+-]+\.hmod"
)
WINDOWS_DEVICES = re.compile(r"(?i)(?:AUX|CLOCK\$|CON|NUL|PRN|COM[1-9¹²³]|LPT[1-9¹²³])")


def released_filename(url):
    parsed = urlsplit(url)
    path = unquote(parsed.path)
    if (
        parsed.scheme != "https" or parsed.netloc != "github.com"
        or parsed.query or parsed.fragment or not RELEASE_PATH.fullmatch(path)
        or any(part in {".", ".."} for part in path.split("/"))
    ):
        raise ValueError(f"Expected a pinned GitHub release URL: {url}")
    return PurePosixPath(path).name


def verified_archive(entry, archives):
    name = released_filename(entry["url"])
    local = None if archives is None else archives / name
    if local is not None and local.is_file():
        if local.stat().st_size > MAX_BUNDLE_BYTES:
            raise ValueError(f"Oversized archive: {name}")
        data = local.read_bytes()
    else:
        data = subprocess.run(
            ["curl", "--proto", "=https", "--proto-redir", "=https", "-fsSL",
             "--max-filesize", str(MAX_BUNDLE_BYTES), "--retry", "3", "--max-time", "90", entry["url"]],
            capture_output=True,
            check=True,
        ).stdout
    if hashlib.sha256(data).hexdigest() != entry["sha256"]:
        raise ValueError(f"SHA-256 mismatch: {name}")
    return zipfile.ZipFile(io.BytesIO(data))


def check_paths(archive):
    entries = archive.infolist()
    if sum(entry.file_size for entry in entries) > MAX_BUNDLE_BYTES:
        raise ValueError("Oversized uncompressed source bundle")
    paths = {}
    for entry in entries:
        name = entry.filename.rstrip("/")
        parts = name.split("/")
        key = name.casefold()
        kind = stat.S_IFMT(entry.external_attr >> 16)
        invalid = any(
            not part or part in {".", ".."} or part.rstrip(". ") != part
            or WINDOWS_DEVICES.fullmatch(part.split(".")[0])
            or any(ord(c) < 32 or c in '\\:<>|"*?' for c in part)
            for part in parts
        )
        if entry.orig_filename != entry.filename or invalid or key in paths:
            raise ValueError(f"Unsafe source path: {entry.orig_filename!r}")
        if kind not in (0, stat.S_IFREG, stat.S_IFDIR) or (kind == stat.S_IFDIR and not entry.is_dir()):
            raise ValueError(f"Unsupported source entry: {entry.filename!r}")
        paths[key] = entry.is_dir()
    for name in paths:
        if any(paths.get(parent.as_posix()) is False for parent in PurePosixPath(name).parents):
            raise ValueError(f"Source file shadows a directory: {name!r}")


def unpack(archive, destination, mod_id, entry, target):
    check_paths(archive)
    manifest = tomllib.loads(archive.read("horizon-mod.toml").decode("utf-8"))
    # A Rust crate version or code license can differ from the published mod's
    # version and combined code-and-art license.
    cargo = tomllib.loads(archive.read("Cargo.toml").decode("utf-8"))
    license_notice = any(
        "/" not in name and name.upper().startswith(("LICENSE", "COPYING", "NOTICE"))
        for name in archive.namelist()
    )
    expected = {
        "id": mod_id, "version": entry["version"], "api": target["api"], "side": entry["side"],
    }
    native = manifest.get("native", {})
    if (
        any(manifest.get(key) != value for key, value in expected.items())
        or native.get("horizon") != target["horizon"]
        or native.get("game") != target["game"]
        or any(native.get(key) != value for key, value in entry["native"].items())
        or not cargo.get("package", {}).get("name")
        or (manifest.get("license") is not None and manifest["license"] != entry["license"])
        or not license_notice
        or manifest.get("dependencies", {}) != entry["dependencies"]
        or manifest.get("incompatible", {}) != entry["incompatible"]
    ):
        raise ValueError(f"Pinned native manifest mismatch: {mod_id}")
    destination.mkdir()
    archive.extractall(destination)


def stage(destination, archives=None):
    destination = destination.resolve(strict=True)
    if not destination.is_dir():
        raise ValueError("Supply an existing native source directory")
    lock = json.loads(LOCK.read_bytes())
    candidates = {
        mod_id: entry for mod_id, entry in lock["candidates"].items()
        if entry["kind"] == "native"
    }
    if not lock["experimental_only"] or not candidates:
        raise ValueError("Missing experimental native trial pins")
    for mod_id in candidates:
        if not SAFE_ID.fullmatch(mod_id):
            raise ValueError(f"Invalid source directory name: {mod_id!r}")
        present = destination / mod_id
        if present.exists() or present.is_symlink():
            raise FileExistsError(f"The source directory already exists: {present}")
    with tempfile.TemporaryDirectory(prefix="trial-sources-", dir=destination.parent) as temporary:
        temporary = Path(temporary)
        for mod_id, entry in candidates.items():
            with verified_archive(entry, archives) as archive:
                unpack(archive, temporary / mod_id, mod_id, entry, lock["target"])
        promoted = []
        try:
            for mod_id in candidates:
                (temporary / mod_id).rename(destination / mod_id)
                promoted.append(mod_id)
        except OSError:
            for mod_id in reversed(promoted):
                (destination / mod_id).rename(temporary / mod_id)
            raise
    print(f"Staged {len(candidates)} verified native sources in {destination}")
    for mod_id, entry in candidates.items():
        print(f"{mod_id} {entry['version']}  {entry['sha256']}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path, help="Existing native source directory")
    parser.add_argument("--archives", type=Path, help="Read existing named release archives when present")
    arguments = parser.parse_args()
    try:
        stage(arguments.destination, arguments.archives)
    except (OSError, ValueError, subprocess.CalledProcessError, zipfile.BadZipFile) as error:
        parser.exit(1, f"Staging failed: {error}\n")
