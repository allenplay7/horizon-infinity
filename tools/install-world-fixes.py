"""Stage the two local fixes from the verified Harvest world trial."""

import argparse
from collections import defaultdict
import errno
import hashlib
import io
import json
import os
from pathlib import Path
import runpy
import shutil
import tempfile
import tomllib
from zipfile import BadZipFile, ZIP_DEFLATED, ZipFile, ZipInfo

TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parent
FEATURES = runpy.run_path(str(ROOT / "integrations/features/build-feature-overlay.py"))
LOOT = runpy.run_path(str(ROOT / "integrations/loot/build-powah-loot.py"))
HARVEST = runpy.run_path(str(TOOLS / "stage-harvest.py"))
FEATURE_NAME = "zzz_infinity_features.zip"
LOOT_NAME = LOOT["FILENAME"]


def read(path):
    return json.loads((ROOT / path).read_bytes())


def digest(payload):
    return hashlib.sha256(payload).hexdigest()


def verified_world_hashes():
    world = read("tests/combined-trial.json")["world"]
    return {name: world[name] for name in (LOOT_NAME, FEATURE_NAME)}


def world_folder(server, name):
    if name is None:
        config = server / "server.toml"
        if config.is_symlink():
            raise ValueError("Refusing symlink server.toml")
        name = tomllib.loads(config.read_text("utf-8-sig"))["world"]["name"]
    if not isinstance(name, str) or not name or name in {".", ".."} or any(
        character in name for character in ("/", "\\", ":", "\x00")
    ):
        raise ValueError("Choose a single new world folder name")
    world = server / name
    if world.resolve() != world:
        raise ValueError("World path escapes the server profile")
    if world.exists():
        HARVEST["ordinary_directory"](world)
    return world


def existing_target(path, expected):
    if path.is_symlink():
        raise ValueError(f"Refusing symlink destination: {path.name}")
    if not path.exists():
        return False
    if not path.is_file() or HARVEST["AUDIT"]["file_digest"](path) != expected:
        raise ValueError(f"Existing {path.name} differs from the validated trial artifact")
    return True


def local_world_packs(datapacks, cache):
    world = read("pack/world-packs.json")
    verified = {}
    for slug, pin in sorted(world.items()):
        name = f"{slug}.zip"
        staged = datapacks / name
        path = staged if staged.exists() or staged.is_symlink() else cache / f"world-{pin['version_id']}.zip"
        if not path.exists() and not path.is_symlink():
            raise ValueError(f"Missing locked world pack {name}. Stage the five world packs first.")
        FEATURES["HELPERS"]["WORLD_VERIFY"](path, pin)
        verified[slug] = path
    return verified


def installed_content(server):
    catalog = read("database/content-catalog.json")["packages"]
    locks = {key: pin for key, pin in catalog.items() if pin["status"] == "feasible" or key == "regions_unexplored"}
    locks.update({key: pin for key, pin in read("pack/frontier.json")["packages"].items()
                  if pin["kind"] == "data"})
    flags_path = server / "horizon-mods.txt"
    if flags_path.is_symlink() or not flags_path.is_file():
        raise ValueError("Expected a local horizon-mods.txt")
    _, flags = HARVEST["read_flags"](flags_path)
    mods = HARVEST["ordinary_directory"](server / "horizon-mods")
    found = {}
    other = {}
    for path in sorted(mods.glob("*.hmod")):
        if path.is_symlink():
            raise ValueError(f"Refusing symlink input: {path.name}")
        with ZipFile(path) as archive:
            member = archive.getinfo("horizon-mod.toml")
            if member.file_size > 64 * 1024:
                raise ValueError(f"Manifest is too large: {path.name}")
            manifest = tomllib.loads(archive.read(member).decode())
        key = manifest["id"]
        if flags.get(key) is not True:
            continue
        if key in found or key in other:
            raise ValueError(f"Duplicate installed module ID: {key}")
        if key in locks:
            FEATURES["HELPER_CHECK"](path, key, locks[key])
            found[key] = path
        else:
            other[key] = path
    needed = {"silentgems", "repurposed_structures", "regions_unexplored"}
    if not needed <= found.keys():
        raise ValueError(f"Missing enabled Harvest inputs: {', '.join(sorted(needed - found.keys()))}")
    return found, other


def feature_entries(found, other, world_packs, datapacks):
    entries = FEATURES["prepare"](found["silentgems"], found["repurposed_structures"], found["regions_unexplored"])
    owners = defaultdict(list)
    repaired = {}
    for key, path in sorted((found | world_packs).items()):
        with ZipFile(path) as archive:
            paths = FEATURES["HELPER_PATHS"](archive)
            for name in paths:
                if FEATURES["is_template_pool"](name):
                    owners[name].append(key)
            repaired.update(FEATURES["repair_pools"](archive, paths))
    for name in repaired:
        if len(owners[name]) != 1:
            raise ValueError(f"Ambiguous repaired pool {name}: {', '.join(owners[name])}")
    entries.update(repaired)

    targets = set(entries) - {"pack.mcmeta"}
    reviewed_zip_names = {f"{slug}.zip" for slug in world_packs} | {FEATURE_NAME, LOOT_NAME}
    additional = list(other.values())
    if datapacks.is_dir():
        additional.extend(path for path in datapacks.glob("*.zip") if path.name not in reviewed_zip_names)
        for path in datapacks.iterdir():
            if path.is_dir() and (path / "pack.mcmeta").is_file():
                overlap = next((name for name in sorted(targets) if (path / name).exists()), None)
                if overlap:
                    raise ValueError(f"{path.name} also supplies {overlap}")
    for path in additional:
        if path.is_symlink():
            raise ValueError(f"Refusing symlink input: {path.name}")
        with ZipFile(path) as archive:
            overlap = targets & FEATURES["HELPER_PATHS"](archive).keys()
        if overlap:
            raise ValueError(f"{path.name} also supplies {min(overlap)}")
    return entries


def feature_bytes(entries):
    output = io.BytesIO()
    with ZipFile(output, "w") as archive:
        for name, doc in sorted(entries.items()):
            info = ZipInfo(name)
            info.create_system = 0
            archive.writestr(info, json.dumps(doc, indent=2, sort_keys=True) + "\n",
                             compress_type=ZIP_DEFLATED, compresslevel=9)
    return output.getvalue()


def loot_bytes(powah, source, cache):
    path = powah if powah is not None else cache / "powah.hmod"
    if powah is not None or path.exists():
        if path.is_symlink():
            raise ValueError("Refusing symlink Powah archive")
        return LOOT["build"](path)
    if source is None:
        raise ValueError("Supply the verified Powah .hmod with --powah or its native build parent with --source")
    root = HARVEST["ordinary_directory"](source)
    home = HARVEST["ordinary_directory"](root / "powah")
    pin = read("pack/harvest.json")["packages"]["powah"]
    manifest_path = home / "horizon-mod.toml"
    if manifest_path.is_symlink():
        raise ValueError("Refusing symlink Powah manifest")
    manifest = tomllib.loads(manifest_path.read_text("utf-8"))
    if (manifest["id"], manifest["version"], manifest["native"]["horizon"]) != (
        "powah", pin["version"], pin["native"]["made_for"]
    ):
        raise ValueError("Powah source identity differs from the Harvest lock")
    files = {"pack.mcmeta": json.dumps(LOOT["META"]).encode()}
    for ore, count in LOOT["COUNTS"].items():
        name = f"{LOOT['DIRECTORY']}/{ore}.json"
        source_file = home / name
        if source_file.resolve() != source_file or source_file.stat().st_size > 128 * 1024:
            raise ValueError(f"Unexpected Powah table {name}")
        table = LOOT["repair"](json.loads(source_file.read_bytes()), ore, count)
        files[name] = (json.dumps(table, indent=2) + "\n").encode()
    for notice in pin["notices"]:
        path = home / notice
        if path.resolve() != path or path.stat().st_size > 128 * 1024:
            raise ValueError(f"Unexpected Powah notice {notice}")
        files[notice] = path.read_bytes()
    output = io.BytesIO()
    with ZipFile(output, "w") as archive:
        for name, payload in sorted(files.items()):
            entry = ZipInfo(name)
            entry.external_attr = 0o100644 << 16
            archive.writestr(entry, payload, compress_type=ZIP_DEFLATED)
    return output.getvalue()


def cache_artifact(cache, name, payload, expected):
    target = cache / f"{expected}-{name}"
    if existing_target(target, expected):
        return target
    with tempfile.TemporaryDirectory(dir=cache) as directory:
        pending = Path(directory) / name
        pending.write_bytes(payload)
        try:
            target.hardlink_to(pending)
        except FileExistsError:
            if not existing_target(target, expected):
                raise
    return target


def publish_link(source, target):
    try:
        target.hardlink_to(source)
        return "hardlink"
    except OSError as exc:
        if exc.errno not in (errno.EXDEV, errno.ENOTSUP) and getattr(exc, "winerror", None) not in (17, 50):
            raise
    with source.open("rb") as incoming, target.open("xb") as output:
        try:
            shutil.copyfileobj(incoming, output)
        except OSError:
            output.close()
            target.unlink()
            raise
    return "copy"


def stage(server, cache, *, world_name=None, source=None, powah=None, apply=False):
    server = HARVEST["ordinary_directory"](server)
    world = world_folder(server, world_name)
    datapacks = world / "datapacks"
    if datapacks.exists() or datapacks.is_symlink():
        HARVEST["ordinary_directory"](datapacks)
    expected = verified_world_hashes()
    existing = {name: existing_target(datapacks / name, sha) for name, sha in expected.items()}
    if apply and not all(existing.values()) and any(
        (world / name).exists() for name in ("level.dat", "level.dat_old", "region", "DIM-1", "DIM1", "dimensions")
    ):
        raise ValueError("Use a new world before first start. Existing terrain stays untouched.")
    world_packs = local_world_packs(datapacks, cache)
    if apply and any(path.parent != datapacks for path in world_packs.values()):
        raise ValueError("Stage all five world packs into the target world before applying fixes")

    payloads = {}
    if not existing[LOOT_NAME]:
        payloads[LOOT_NAME] = loot_bytes(powah, source, cache)
    if not existing[FEATURE_NAME]:
        known, other = installed_content(server)
        payloads[FEATURE_NAME] = feature_bytes(feature_entries(known, other, world_packs, datapacks))
    for name, payload in payloads.items():
        if digest(payload) != expected[name]:
            raise ValueError(f"Generated {name} differs from the verified Harvest result")

    actions = {name: "already staged" if existing[name] else "ready to stage" for name in expected}
    if apply and payloads:
        cache.mkdir(parents=True, exist_ok=True)
        sources = {name: cache_artifact(cache, name, payload, expected[name]) for name, payload in payloads.items()}
        written = []
        try:
            for name, path in sources.items():
                target = datapacks / name
                actions[name] = publish_link(path, target)
                written.append(target)
                if not existing_target(target, expected[name]):
                    raise ValueError(f"Published file is missing: {name}")
        except (OSError, ValueError):
            for target in reversed(written):
                if existing_target(target, expected[target.name]):
                    target.unlink()
            raise
    return {
        "world": str(world), "mode": "applied" if apply else "preflight",
        "artifacts": {name: {"sha256": sha, "action": actions[name]} for name, sha in expected.items()},
    }



def install(server, source, datapacks, *, apply=False, cache=None, powah=None):
    """Preflight or stage into a server world before its first startup."""
    server = Path(server).resolve(strict=True)
    requested = Path(datapacks)
    if requested.is_symlink():
        raise ValueError("Refusing symlink datapacks directory")
    datapacks = requested.resolve()
    if datapacks.name != "datapacks" or datapacks.parent.parent != server:
        raise ValueError("Expected SERVER/WORLD/datapacks")
    cache = Path(cache or os.getenv("INFINITY_CACHE", ROOT / ".cache")).resolve()
    return stage(server, cache, world_name=datapacks.parent.name, source=None if source is None else Path(source),
                 powah=None if powah is None else Path(powah), apply=apply)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--server", type=Path, required=True, help="Stopped Harvest server home")
    parser.add_argument("--world", help="New local world folder, defaulting to server.toml")
    parser.add_argument("--source", type=Path, help="Harvest native source root containing the Powah source")
    parser.add_argument("--powah", type=Path, help="Original pinned Powah .hmod, if available")
    parser.add_argument("--cache", type=Path, default=Path(os.getenv("INFINITY_CACHE", ROOT / ".cache")))
    parser.add_argument("--apply", action="store_true", help="Stage newly generated archives after preflight")
    args = parser.parse_args()
    try:
        report = stage(args.server, args.cache.resolve(), world_name=args.world, source=args.source,
                       powah=args.powah, apply=args.apply)
    except (OSError, ValueError, TypeError, KeyError, BadZipFile) as exc:
        parser.exit(1, f"Harvest world fixes refused: {exc}\n")
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
