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


def package(folder):
    buffer = io.BytesIO()
    with ZipFile(buffer, "w") as z:
        for path in [folder / "horizon-mod.toml", *sorted(folder.glob("data/*/recipe/*.json"))]:
            info = ZipInfo(path.relative_to(folder).as_posix())
            info.create_system = 0
            z.writestr(info, path.read_text("utf8").encode())
    return buffer.getvalue()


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
    parser.add_argument("source", type=Path)
    parser.add_argument("homes", nargs="+", type=Path)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    deploy(args.source.resolve(), [p.resolve() for p in args.homes], args.apply)
