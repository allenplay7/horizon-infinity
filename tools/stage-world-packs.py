"""Verify the five standalone ATM10 world packs. Optionally link into one fresh world."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import tempfile
from urllib.request import Request, urlopen
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
TARGET = (129, 0)


def fmt(value):
    if type(value) is int:
        return value, 0
    if isinstance(value, list) and len(value) == 2 and all(type(x) is int for x in value):
        return tuple(value)
    raise ValueError(f"Unsupported data format {value}")


def verify(path, pin):
    if path.is_symlink() or path.stat().st_size != pin["size"]:
        raise ValueError("Invalid file or size")
    data = path.read_bytes()
    if any(hashlib.new(h, data).hexdigest() != pin[h] for h in ("sha256", "sha512")):
        raise ValueError("World pack hash mismatch")
    with ZipFile(path) as z:
        entries = z.infolist()
        if len(entries) > 20000 or sum(e.file_size for e in entries) > 100 * 1024**2:
            raise ValueError("Oversized archive")
        names = set()
        for row in entries:
            name = row.filename
            if (name.casefold() in names or name.startswith("/") or "\\" in name or ":" in name
                    or ".." in PurePosixPath(name).parts or (row.external_attr >> 16) & 0o170000 == 0o120000
                    or name.lower().endswith((".class", ".dll", ".jar", ".wasm", ".exe", ".so"))):
                raise ValueError(f"Unexpected pack entry {name}")
            names.add(name.casefold())
        if z.testzip() or not any(n.startswith("data/") for n in names):
            raise ValueError("Invalid data pack")
        meta = json.loads(z.read("pack.mcmeta"))["pack"]
        if (not fmt(meta["min_format"]) <= TARGET <= fmt(meta["max_format"])
                or {k: v for k, v in meta.items() if k != "description"} != pin["format"]):
            raise ValueError("Unexpected pack format")
        return {n for n in names if n.startswith("data/") and not n.endswith("/")}


def obtain(cache, pin):
    url = pin["url"]
    base = f"https://cdn.modrinth.com/data/{pin['id']}/versions/{pin['version_id']}/"
    if not url.startswith(base) or not 0 < pin["size"] < 16 * 1024**2:
        raise ValueError("Unexpected download")
    path = cache / ("world-" + pin["version_id"] + ".zip")
    if path.exists():
        return path, verify(path, pin)
    with tempfile.TemporaryDirectory(dir=cache) as tmp:
        source = Path(tmp) / path.name
        with urlopen(Request(url, headers={"User-Agent":"allenplay7/horizon-infinity/0.1"}), timeout=45) as response:
            if not response.geturl().startswith("https://cdn.modrinth.com/"):
                raise ValueError("Unexpected redirect")
            source.write_bytes(response.read(pin["size"] + 1))
        entries = verify(source, pin)
        path.hardlink_to(source)
        return path, entries


def stage(world, cache, apply=False, verbose=True):
    if world.is_symlink() or world.exists() and any(world.iterdir()):
        raise ValueError("Use a fresh, empty world folder. Existing terrain must stay untouched.")
    cache.mkdir(parents=True, exist_ok=True)
    pins = json.loads((ROOT / "pack/world-packs.json").read_bytes())
    atm = {r["slug"] for r in json.loads((ROOT / "database/atm10-original.json").read_bytes())["files"]}
    owners = {}
    files = {}
    for slug, pin in pins.items():
        if slug not in atm or slug != pin["atm10_slug"]:
            raise ValueError("Missing ATM10 project")
        path, entries = obtain(cache, pin)
        for name in entries:
            if name in owners and "/tags/" not in name and name != "data/c/worldgen/structure_icons.json":
                raise ValueError(f"Overlapping resource {name} in {owners[name]} and {slug}")
            owners[name] = slug
        files[slug + ".zip"] = path
        if verbose:
            print(slug, pin["version"], pin["target"], len(entries), "data files")
    if apply:
        folder = world / "datapacks"
        folder.mkdir(parents=True)
        for name, path in files.items():
            (folder / name).hardlink_to(path)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("world", type=Path)
    parser.add_argument("--cache", type=Path, default=ROOT / ".cache")
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    stage(args.world, args.cache, args.apply)
