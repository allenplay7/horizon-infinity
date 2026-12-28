"""Stage local content repairs in a NEW Max profile, or verify the result offline.

The launcher registry files stay intact. The destination is a standalone test
profile, not a published pack. No worlds, cache, native code or player records
are copied. Workshop's native build and its resource/world packs are separate.
"""
import argparse
from copy import copy
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import re
import runpy
import shutil
import stat
import tempfile
import tomllib
from zipfile import BadZipFile, ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
FEATURES = runpy.run_path(str(ROOT / "integrations/features/build-feature-overlay.py"))
NOISE = runpy.run_path(str(ROOT / "integrations/worldgen/build-regions-noise.py"))
RECIPES = runpy.run_path(str(ROOT / "integrations/recipes/resolve-regions.py"))
MODEL = runpy.run_path(str(ROOT / "tools/check-workshop-atlases.py"))
POOLS = {"repurposed_structures": 60, "betterdeserttemples": 1, "betterjungletemples": 1}
OPTIONAL = {
    "farmersdelight": ("pumpkin_slice_crate", "pumpkin_slices"),
    "expandeddelight": ("ground_cinnamon", "ground_cinnamon_bag", "peanut_crate",
                        "peanuts", "salt", "salt_bag"),
}
TARGETS = set(POOLS) | {"regions_unexplored", "cratedelight"}
RECEIPT = "max-content.json"
MANIFEST = "horizon-mod.toml"


def locked_pins():
    base = tomllib.loads((ROOT / "registry/horizon-modpack.toml").read_text(encoding="utf8"))
    pins = {row["id"]: row["sha256"] for row in base["mods"]}
    editions = json.loads((ROOT / "registry/editions.json").read_bytes())
    for name in ("plus", "max"):
        pins.update({key: pin["sha256"] for key, pin in editions[name]["add"].items()})
    return {k: pins[k] for k in TARGETS}


def digest(data):
    return sha256(data).hexdigest()


def plain(path):
    flags = path.lstat()
    if path.is_symlink() or getattr(flags, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        raise ValueError(f"Refusing linked path {path}")
    return path


def inventory(profile):
    mods = plain(plain(profile) / "horizon-mods")
    flags = plain(profile / "horizon-mods.txt").read_bytes()
    enabled = {}
    for row in flags.decode("utf-8-sig").splitlines():
        if row.startswith("mod."):
            key, _, value = row[4:].partition(":")
            if value not in ("true", "false") or key in enabled:
                raise ValueError(f"Invalid or duplicate setting for {key}")
            enabled[key] = value == "true"
    files = {}
    for path in sorted(mods.glob("*.hmod")):
        with ZipFile(plain(path)) as archive:
            if archive.getinfo(MANIFEST).file_size > 1024 * 1024:
                raise ValueError("Oversized mod manifest")
            key = tomllib.loads(archive.read(MANIFEST).decode())["id"]
        if key in files or not re.fullmatch("[a-z0-9_]{1,64}", key):
            raise ValueError(f"Duplicate or invalid mod ID {key}")
        files[key] = path
    missing = TARGETS - {k for k in files if enabled.get(k)}
    if missing:
        raise ValueError(f"Missing enabled content: {', '.join(sorted(missing))}")
    return files, flags, {key for key in files if enabled.get(key)}


def fungi(archive):
    # The 26.4.1 block-state decoder uses a lowercase id for would_survive.
    # Keep the existing placement predicate, fungus feature and block type.
    result = {}
    for variant in ("warped", "crimson"):
        block = f"minecraft:{variant}_fungus"
        name = f"data/repurposed_structures/worldgen/placed_feature/huge_{variant}_fungus.json"
        doc = json.loads(archive.read(name))
        pred = doc["placement"][0]["predicate"]
        if (doc["feature"] != block or pred.get("type") != "minecraft:would_survive"
                or pred.get("state") != {"Name": block}):
            raise ValueError(f"Unexpected fungus placement in {name}")
        pred["state"] = {"id": block}
        result[name] = doc
    return result


def changes(key, archive, providers):
    update, omit = {}, set()
    if key in POOLS:
        update = FEATURES["repair_pools"](archive, FEATURES["HELPER_PATHS"](archive))
        if len(update) != POOLS[key]:
            raise ValueError(f"Unexpected pool count for {key}")
        if key == "repurposed_structures":
            update.update(fungi(archive))
    elif key == "regions_unexplored":
        for path, (original, replacement) in NOISE["NOISES"].items():
            if json.loads(archive.read(path)) != original:
                raise ValueError(f"Unexpected noise in {path}")
            update[path] = replacement
        for path, replacement in RECIPES["CHANGES"].items():
            if json.loads(archive.read(path))["result"]["id"] != replacement["result"]["id"]:
                raise ValueError(f"Changed region recipe in {path}")
            update[path] = replacement
        if MODEL["CRYSTALITE"] in archive.namelist():
            raise ValueError("Blue Crystalite already has a model")
        update[MODEL["CRYSTALITE"]] = MODEL["CRYSTAL_MODEL"]
    elif key == "cratedelight":
        # Remove both directions of each impossible exchange. The eight
        # originals stay intact when Workshop supplies both dependencies.
        for provider, recipes in OPTIONAL.items():
            if provider in providers:
                continue
            for recipe in recipes:
                path = f"data/cratedelight/recipe/{recipe}.json"
                if (provider + ":").encode() not in archive.read(path):
                    raise ValueError(f"Unexpected optional recipe {path}")
                omit.add(path)
    return update, omit


def repaired(key, data, providers):
    raw = BytesIO()
    with ZipFile(BytesIO(data)) as source, ZipFile(raw, "w") as out:
        names = set(source.namelist())
        if len(names) != len(source.namelist()):
            raise ValueError("Duplicate archive member")
        manifest = source.read(MANIFEST)
        info = tomllib.loads(manifest.decode())
        if info["id"] != key:
            raise ValueError(f"Wrong archive identity for {key}")
        update, omit = changes(key, source, providers)
        if not update and not omit:
            return data, {}
        version = f'version = "{info["version"]}"'.encode()
        if manifest.count(version) != 1 or "+" in info["version"]:
            raise ValueError(f"Unexpected version for {key}")
        suffix = "max.2" if key == "repurposed_structures" else "max.1"
        if omit:
            suffix += f".{len(omit)}"
        local = info["version"] + "+" + suffix
        edits = {name: (json.dumps(document, sort_keys=True, indent=2) + "\n").encode()
                 for name, document in update.items()}
        edits[MANIFEST] = manifest.replace(version, f'version = "{local}"'.encode())
        out.comment = source.comment
        for member in source.infolist():
            name = member.filename
            if name not in omit:
                out.writestr(copy(member), edits[name] if name in edits else source.read(member))
        for name in sorted(edits.keys() - names):
            if name != MODEL["CRYSTALITE"]:
                raise ValueError(f"Unexpected new member {name}")
            out.writestr(ZipInfo(name), edits[name], compress_type=ZIP_DEFLATED)
    return raw.getvalue(), dict(version=local, replaced=sorted(update), omitted=sorted(omit))


def assemble(source, folder, edition, check):
    files, flags, providers = inventory(source)
    if edition == "workshop":
        if "infinity_workshop" not in providers:
            raise ValueError("Workshop mode requires the enabled Workshop companion")
        providers.update(OPTIONAL)
    elif edition != "max":
        raise ValueError("Unknown edition")
    mods = folder / "horizon-mods"
    if check:
        existing, current, _ = inventory(folder)
        if current != flags or {p.name for p in existing.values()} != {p.name for p in files.values()}:
            raise ValueError("Profile archive set or flags changed")
    else:
        mods.mkdir()
        (folder / "horizon-mods.txt").write_bytes(flags)
    pins = locked_pins()
    records = {}
    for key, path in files.items():
        data = path.read_bytes()
        before = digest(data)
        details = {}
        if key in pins:
            if before != pins[key]:
                raise ValueError(f"Expected the exact published archive for {key}")
            data, details = repaired(key, data, providers)
        target = mods / path.name
        if check:
            if plain(target).read_bytes() != data:
                raise ValueError(f"Profile mismatch for {key}")
        else:
            with target.open("xb") as out:
                out.write(data)
        records[key] = dict(file=path.name, source=before, sha256=digest(data), **details)
    if not check:
        for key, fields in json.loads((ROOT / "registry/settings.json").read_bytes()).items():
            if key in providers:
                storage = mods / ".horizon-mod-data" / key
                storage.mkdir(parents=True)
                for field, value in fields.items():
                    (storage / field).write_bytes(json.dumps(value).encode())
    receipt = dict(format=1, edition=edition, flags=digest(flags), mods=records)
    if check:
        if json.loads(plain(folder / RECEIPT).read_bytes()) != receipt:
            raise ValueError("Content receipt mismatch")
    else:
        (folder / RECEIPT).write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n",
                                      encoding="utf8", newline="\n")
    return receipt


def stage(source, destination, *, edition="max", check=False):
    source = Path(source).resolve(strict=True)
    destination = Path(destination).absolute()
    if destination.resolve().is_relative_to(source) or source.is_relative_to(destination.resolve()):
        raise ValueError("Use a separate profile outside the source")
    if check:
        return assemble(source, plain(destination), edition, True)
    if os.path.lexists(destination):
        raise ValueError("Refusing an existing destination")
    destination.parent.mkdir(parents=True, exist_ok=True)
    draft = Path(tempfile.mkdtemp(prefix="max-build-", dir=destination.parent))
    try:
        result = assemble(source, draft, edition, False)
        if os.path.lexists(destination):
            raise ValueError("Destination appeared during staging")
        draft.rename(destination)
        return result
    finally:
        if draft.exists():
            shutil.rmtree(draft)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--edition", choices=("max", "workshop"), default="max",
                        help="Workshop keeps optional food recipes supplied by its native build")
    parser.add_argument("--check", action="store_true", help="Compare mod files and receipt offline")
    args = parser.parse_args()
    try:
        report = stage(args.source, args.destination, edition=args.edition, check=args.check)
    except (ValueError, KeyError, OSError, BadZipFile) as exc:
        parser.error(str(exc))
    changed = [k for k, row in report["mods"].items() if row["source"] != row["sha256"]]
    print("Verified" if args.check else "Staged", len(report["mods"]), "archives. Local repairs:",
          ", ".join(sorted(changed)))


if __name__ == "__main__":
    main()
