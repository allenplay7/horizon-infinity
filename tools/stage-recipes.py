"""Check the Harvest recipes and optionally link them into a stopped disposable trial."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import runpy
import tempfile
import tomllib
from zipfile import ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
EXPAND = runpy.run_path(str(ROOT / "tools/expand.py"))
SOURCES = ["materials/occultism-dust-smelting", "energy"]
CASING = "powah:dielectric_casing"


def package(folder, *, manifest=None):
    buffer = io.BytesIO()
    with ZipFile(buffer, "w") as z:
        for path in [folder / "horizon-mod.toml", *sorted(folder.glob("data/*/recipe/*.json"))]:
            info = ZipInfo(path.relative_to(folder).as_posix())
            info.create_system = 0
            text = manifest if manifest is not None and info.filename == "horizon-mod.toml" else path.read_text("utf8")
            z.writestr(info, text.encode())
    return buffer.getvalue()


def occultism_dusts_update():
    folder = ROOT / "integrations/materials/occultism-dust-smelting"
    original = (folder / "horizon-mod.toml").read_text("utf8")
    manifest = tomllib.loads(original)
    if (manifest["id"], manifest["version"], manifest["dependencies"]) != (
            "infinity_occultism_dusts", "0.1.0", {"occultism_horizon": "=0.14.0-alpha.1"}):
        raise ValueError("Expected the historical Occultism Dusts manifest")
    revised = original.replace('version = "0.1.0"', 'version = "0.1.1"', 1)
    revised = revised.replace('occultism_horizon = "=0.14.0-alpha.1"',
                              'occultism_horizon = "=0.14.1-alpha.1"', 1)
    if tomllib.loads(revised) != manifest | {
        "version": "0.1.1", "dependencies": {"occultism_horizon": "=0.14.1-alpha.1"},
    }:
        raise ValueError("Could not update the exact Occultism dependency")
    data = package(folder, manifest=revised)
    lock_file = ROOT / "registry/max-occultism-art-trial.json"
    pin = json.loads(lock_file.read_bytes())[manifest["id"]]
    if pin != {"kind": "mod", "version": "0.1.1", "sha256": hashlib.sha256(data).hexdigest()}:
        raise ValueError("Occultism Dusts archive differs from the reviewed Max .36 lock")
    return data


def source_package(file):
    folder = file.parent
    manifest = tomllib.loads(file.read_text("utf8"))
    recipes, resources = [], {}
    for entry in folder.glob("data/*/recipe/**/*.json"):
        name = entry.relative_to(folder).as_posix()
        resources[name.casefold()] = False
        doc = json.loads(entry.read_bytes())
        result = doc.get("result")
        if result == CASING or isinstance(result, dict) and result.get("id") == CASING:
            raise ValueError(f"Existing casing recipe in {entry}")
        signature = EXPAND["AUDIT"]["recipe_signature"](doc)
        if signature:
            recipes.append((*signature, name))
    return EXPAND["Package"](folder, manifest, resources, recipes)


def deploy(source, homes, apply):
    native = [source_package(f) for f in source.glob("*/horizon-mod.toml")]
    for item in ("dielectric_casing", "dielectric_rod", "dielectric_rod_horizontal"):
        if not (source / f"powah/data/powah/horizon/item/{item}.json").is_file():
            raise ValueError(f"Missing Powah item {item}")
    if len(set(homes)) != len(homes):
        raise ValueError("Pass each home once")
    changes = []
    with tempfile.TemporaryDirectory(dir=source.parent) as tmp:
        additions = []
        for name in SOURCES:
            folder = ROOT / "integrations" / name
            manifest = tomllib.loads((folder / "horizon-mod.toml").read_text("utf8"))
            archive = Path(tmp) / f"{manifest['id']}-{manifest['version']}.hmod"
            data = package(folder)
            archive.write_bytes(data)
            additions.append(EXPAND["inspect"](archive))
            print(archive.name, hashlib.sha256(data).hexdigest())
        for home in homes:
            mods = home / "horizon-mods"
            flags = home / "horizon-mods.txt"
            before = flags.read_bytes()
            after = before
            existing = []
            for path in mods.glob("*.hmod"):
                pkg = EXPAND["inspect"](path)
                extra = next((a for a in additions if a.id == pkg.id), None)
                if not extra:
                    existing.append(pkg)
                elif path.name != extra.path.name or path.read_bytes() != extra.path.read_bytes():
                    raise ValueError(f"Conflicting installed version at {path}")
            EXPAND["verify_side"](native + existing, additions)
            for addon in additions:
                prefix = f"mod.{addon.id}:".encode()
                found = [s.strip() for s in before.splitlines() if s.strip().startswith(prefix)]
                if found and found != [prefix + b"true"]:
                    raise ValueError(f"Check disabled or duplicate setting in {flags}")
                if not found:
                    after += (b"" if after.endswith(b"\n") else b"\n") + prefix + b"true\n"
            changes.append((mods, flags, before, after))
        if apply:
            for mods, flags, before, after in changes:
                if flags.read_bytes() != before:
                    raise RuntimeError("Profile changed during verification")
                for addon in additions:
                    dest = mods / addon.path.name
                    if not dest.exists():
                        dest.hardlink_to(addon.path)
                if after != before:
                    flags.write_bytes(after)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, nargs="?")
    parser.add_argument("homes", nargs="*", type=Path)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--build-occultism-dusts", type=Path, metavar="OUTPUT",
                        help="Write the reviewed Occultism Dusts 0.1.1 archive without accessing profiles")
    args = parser.parse_args()
    if args.build_occultism_dusts is not None:
        if args.source is not None or args.homes or args.apply:
            parser.error("--build-occultism-dusts takes only an output path")
        data = occultism_dusts_update()
        with args.build_occultism_dusts.open("xb") as stream:
            stream.write(data)
        print(hashlib.sha256(data).hexdigest())
    else:
        if args.source is None or not args.homes:
            parser.error("source and at least one home are required")
        deploy(args.source.resolve(), [p.resolve() for p in args.homes], args.apply)
