"""Align a fresh Workshop plus Outlands late-crafts stage to ATM10 8.8 Mekanism ores."""
import argparse
import json
from pathlib import Path
import runpy
import tempfile
import tomllib
from zipfile import BadZipFile, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
COMBINED = runpy.run_path(str(ROOT / "tools/stage-combined.py"))
TRIAL = runpy.run_path(str(ROOT / "tools/check-trial.py"))
MATERIALS = runpy.run_path(str(ROOT / "integrations/materials/build-materials.py"))
MATERIALS_SHA = "86395e56e55c9f9295daf2c1aff39af7723bb394333487bad6885e5671cef0bf"
CAPSTONE_SHA = "8b077c5d6e2c7246feebbf6ac1750d096963795fd93233894578d6f49e176be9"
MEK = runpy.run_path(str(ROOT / "tools/workshop-mekanism.py"))


def read(relative):
    return json.loads((ROOT / relative).read_bytes())


def prestart(stage):
    if any(p.is_symlink() or not p.is_dir() for p in [stage, *(stage / side for side in ("client", "server"))]):
        raise ValueError("Expected a real staged Workshop root with client and server folders")
    server_world = stage / "server" / COMBINED["WORLD"]
    saves = stage / "client/saves"
    if saves.is_symlink():
        raise ValueError("Refusing redirected saves directory")
    for world in [server_world, *(saves.iterdir() if saves.is_dir() else ())]:
        if world.is_symlink() or not world.is_dir() or any(p.name != "datapacks" for p in world.iterdir()):
            raise ValueError(f"Stop before first world start: {world}")
    datapacks = server_world / "datapacks"
    overlay = datapacks / "zzz_infinity_endgame.zip"
    if (datapacks.is_symlink() or overlay.is_symlink()
            or COMBINED["digest"](overlay) != read("tests/late-crafts.json")["world_overlay_sha256"]):
        raise ValueError("The server must already contain the locked late-crafts datapack")


class SourceContents:
    """Read the verified Mekanism source with the Materials builder's archive interface."""

    def __init__(self, directory):
        self.directory = directory

    def namelist(self):
        return [p.relative_to(self.directory).as_posix() for p in self.directory.rglob("*") if p.is_file()]

    def read(self, name):
        return (self.directory / name).read_bytes()


def check_material_sources(hashes, recorded):
    # client_layers binds the selected digest and SDK report. Check the exact
    # reviewed source set again before reading its block, loot and item data.
    if hashes != recorded or hashes.get("mekanism") not in (MEK["STOCK"], MEK["CANDIDATE"]):
        raise ValueError("Native source hashes differ from verified Workshop inputs")


def verify_inputs(stage, *, source_root=None):
    trial = read("tests/late-crafts.json")
    catalog = read("database/content-catalog.json")["packages"]
    content_lock = read("pack/content.lock.json")
    additions = COMBINED["outlands_pins"]()
    additions[COMBINED["CAPSTONE"]] = {"version": "0.1.0", "side": "both", "sha256": COMBINED["CAPSTONE_HASH"]}
    for key in ("compact_blocks", "vaststar"):
        pin = catalog[key]
        if pin["sha256"] != trial["pins"][key]:
            raise ValueError(f"Late-crafts pin changed for {key}")
        additions[key] = pin

    for side in ("client", "server"):
        folder = stage / side / "horizon-mods"
        if folder.is_symlink() or any(p.is_symlink() for p in folder.glob("*.hmod")):
            raise ValueError(f"Refusing redirected {side} package files")
    profiles = COMBINED["verify_profiles"](
        stage, read("tests/combined-trial.json"), workshop=True, foundry_jei=True, outlands=additions,
    )
    source_root = stage if source_root is None else source_root
    native = source_root / "native-source"
    target, pins = TRIAL["native_pins"](foundry_jei=True)
    pins = TRIAL["client_layers"](native, pins)
    receipt = json.loads((source_root / "combined.json").read_bytes())
    if (native.is_symlink() or {p.name for p in native.iterdir() if p.is_dir()} != pins.keys()
            or len(pins) != trial["native_projects"] or receipt["target"] != target):
        raise ValueError("Native source tree or target is not the reviewed Workshop set")
    hashes = {}
    for key, pin in pins.items():
        source = native / key
        manifest = tomllib.loads((source / "horizon-mod.toml").read_text("utf8"))
        if source.is_symlink() or (manifest["id"], manifest["version"]) != (key, pin["version"]):
            raise ValueError(f"Native manifest differs for {key}")
        hashes[key] = TRIAL["source_hash"](source, pin)
    check_material_sources(hashes, receipt["native_sources"])

    miner_pin = read("pack/pack.lock.json")["infinity_nexus_miner"]
    originals = []
    for side, packages in profiles.items():
        if len(packages) != trial[side]["hmods"]:
            raise ValueError(f"Unexpected {side} package count")
        folder = stage / side / "horizon-mods"
        with ZipFile(folder / miner_pin["url"].rsplit("/", 1)[-1]) as miner:
            MATERIALS["verify_materials"](SourceContents(native / "mekanism"), miner)
        for key, filename in (
            (MATERIALS["ID"], content_lock[MATERIALS["ID"]]["file"]),
            (COMBINED["CAPSTONE"], COMBINED["CAPSTONE_PATH"].name),
        ):
            path = folder / filename
            if COMBINED["digest"](path) != packages[key]["sha256"]:
                raise ValueError(f"Unexpected filename or archive hash for {side} {key}")
            originals.append((side, path, packages[key]["sha256"]))
    return originals


def build_replacements(scratch, capstone):
    materials = scratch / MATERIALS["ATM_ARCHIVE"]
    if MATERIALS["build"](materials, atm=True) != MATERIALS_SHA:
        raise ValueError("Generated ATM8.8 Materials differs from the verified build")
    revised = scratch / capstone.name
    with ZipFile(capstone) as original, ZipFile(revised, "x") as archive:
        for name in sorted(original.namelist()):
            content = original.read(name)
            if name == "horizon-mod.toml":
                old = b'infinity_materials = "=0.1.0"'
                if content.count(old) != 1:
                    raise ValueError("Expected the original exact Capstone Materials dependency")
                content = content.replace(old, f'infinity_materials = "={MATERIALS["ATM_VERSION"]}"'.encode())
            entry = ZipInfo(name)
            entry.create_system = 0
            archive.writestr(entry, content)
    if COMBINED["digest"](revised) != CAPSTONE_SHA:
        raise ValueError("Generated Capstone differs from the verified dependency update")
    return {"infinity_materials": materials, COMBINED["CAPSTONE"]: revised}


def replace_pair(plan, scratch):
    """Publish both sides or restore every archive to its original name."""
    moved = []
    try:
        for side, original, artifact, expected in plan:
            destination = original.with_name(artifact.name)
            if (original.is_symlink() or COMBINED["digest"](original) != expected
                    or destination != original and (destination.exists() or destination.is_symlink())):
                raise ValueError(f"Archive changed during preflight: {original}")
            backup = scratch / f"{side}-{original.name}.original"
            original.rename(backup)
            moved.append((original, backup, None))
            destination.hardlink_to(artifact)
            moved[-1] = (original, backup, destination)
    except (OSError, ValueError, KeyboardInterrupt) as error:
        failed = []
        for original, backup, destination in reversed(moved):
            try:
                if destination is not None:
                    destination.unlink()
                original.hardlink_to(backup)
                backup.unlink()
            except OSError:
                failed.append(str(original))
        if failed:
            raise OSError(f"Restore failed for {', '.join(failed)}. Originals retained in {scratch}") from error
        raise
    for _, backup, _ in moved:
        backup.unlink()


def align(stage, *, apply=False, source_root=None):
    prestart(stage)
    originals = verify_inputs(stage) if source_root is None else verify_inputs(stage, source_root=source_root)
    scratch = Path(tempfile.mkdtemp(prefix=".align-ores-", dir=stage.parent))
    try:
        capstone = next(path for side, path, _ in originals
                        if side == "client" and path.name == COMBINED["CAPSTONE_PATH"].name)
        artifacts = build_replacements(scratch, capstone)
        replacements = {MATERIALS["ARCHIVE"]: artifacts[MATERIALS["ID"]],
                        capstone.name: artifacts[COMBINED["CAPSTONE"]]}
        plan = [(side, original, replacements[original.name], pin) for side, original, pin in originals]
        if apply:
            lock = stage / ".align-ores.lock"
            with lock.open("xb"):
                pass
            try:
                prestart(stage)
                replace_pair(plan, scratch)
            finally:
                lock.unlink()
        return {key: COMBINED["digest"](path) for key, path in artifacts.items()}
    finally:
        if not any(scratch.glob("*.original")):
            for path in scratch.iterdir():
                path.unlink()
            scratch.rmdir()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="unstarted combined stage root after compact.py")
    parser.add_argument("--apply", action="store_true", help="replace the locked Materials and Capstone on both sides")
    args = parser.parse_args()
    try:
        result = align(args.root, apply=args.apply)
    except (BadZipFile, OSError, KeyError, ValueError) as error:
        parser.exit(1, f"Ore alignment failed: {error}\n")
    print("Applied" if args.apply else "Verified; use --apply to stage", json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
