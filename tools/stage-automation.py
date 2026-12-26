"""Verify or stage the optional native Automation top-up for a stopped Harvest trial."""
import argparse
import json
from pathlib import Path
import re
import runpy
import tempfile
import tomllib
from zipfile import BadZipFile


ROOT = Path(__file__).resolve().parents[1]
HARVEST = runpy.run_path(str(ROOT / "tools/stage-harvest.py"))
CHECK = runpy.run_path(str(ROOT / "tools/check-trial.py"))


def source_plan(source, baseline, incoming, artifacts):
    expected = set(baseline) | set(incoming)
    directories = {}
    for entry in source.iterdir():
        if entry.is_symlink() or getattr(entry, "is_junction", lambda: False)():
            raise ValueError(f"unexpected redirect in native workspace: {entry.name}")
        if entry.is_dir():
            directories[entry.name] = HARVEST["ordinary_directory"](entry)
    unknown = set(directories) - expected
    missing = set(baseline) - directories.keys()
    if unknown or missing:
        raise ValueError(f"unexpected native sources {sorted(unknown)}; missing Harvest sources {sorted(missing)}")

    existing = {}
    for mod_id, pin in sorted(baseline.items()):
        directory = directories[mod_id]
        CHECK["source_hash"](directory, pin)
        manifest = tomllib.loads((directory / "horizon-mod.toml").read_text(encoding="utf-8"))
        native = pin["native"]
        commit = native if isinstance(native, str) else native.get("horizon", native.get("made_for"))
        if (manifest["id"], manifest["version"], manifest["native"]["horizon"]) != (
                mod_id, pin["version"], commit):
            raise ValueError(f"unexpected Harvest native pin: {mod_id}")
        existing[mod_id] = manifest

    for mod_id in sorted(incoming.keys() & directories.keys()):
        HARVEST["verify_existing_source"](directories[mod_id], artifacts[mod_id])
    return existing, sorted(incoming.keys() - directories.keys())


def stage(source, sdk_dir, archives=None, *, offline=False, apply=False, workshop=False, foundry_jei=False):
    read = HARVEST["read_json"]
    layer = "foundry-jei" if foundry_jei else "workshop" if workshop else "automation"
    lock = read(f"pack/{layer}.json")
    harvest = read("pack/harvest.json")
    if lock["schema"] != 1 or lock["experimental_only"] is not True:
        raise ValueError("invalid experimental Automation lock")
    sdk, surface = HARVEST["FIT"]["load_sdk"](sdk_dir)
    wanted = {"game": sdk["build"]["game"], "horizon": sdk["build"]["commit"],
              "mixins": sdk["mixins"]["rev"], "api": sdk["content_api"], "surface": sdk["surface"]["hash"]}
    if lock["target"] != wanted or harvest["target"] != wanted:
        raise ValueError("SDK does not match the locked Automation and Harvest target")
    _, baseline = CHECK["native_pins"](harvest=True, automation=workshop, workshop=foundry_jei)
    pins = lock["packages"]
    if (not pins or baseline.keys() & pins.keys()
            or any(not re.fullmatch(r"[a-z0-9_]+", key) or pin["kind"] != "native" or pin["side"] != "both"
                   for key, pin in pins.items())
            or len({pin["file"].casefold() for pin in pins.values()}) != len(pins)):
        raise ValueError("invalid Automation package set")
    selected = set(baseline) | set(pins)
    for consumer, providers in lock["recipe_dependencies"].items():
        if consumer not in selected or not set(providers) <= selected:
            raise ValueError(f"missing locked recipe package for {consumer}")

    source = HARVEST["ordinary_directory"](source)
    with tempfile.TemporaryDirectory(prefix="automation-review-", dir=source.parent) as temporary:
        scratch = Path(temporary)
        artifacts, manifests = {}, {}
        for mod_id, pin in sorted(pins.items()):
            valid = HARVEST["TRIAL"]["released_filename"](pin["url"])
            if valid != pin["file"] or not HARVEST["reviewed_archive"](mod_id, pin):
                raise ValueError(f"unexpected registry release target for {mod_id}")
            path = HARVEST["obtain"](pin, scratch, archives, offline)
            manifests[mod_id] = HARVEST["verify_archive"](path, mod_id, pin, sdk, surface)
            artifacts[mod_id] = path
        existing, additions = source_plan(source, baseline, manifests, artifacts)
        HARVEST["dependency_check"](existing, manifests)
        if apply:
            HARVEST["publish"](source, scratch, additions, artifacts, pins, [], [])

    return {
        "mode": "applied" if apply else "verified",
        "harvest_native_projects" if not (workshop or foundry_jei) else "base_native_projects": len(baseline),
        f"{layer}_native_projects": len(pins),
        "native_projects_to_add": additions,
        "packages": {mod_id: pin["version"] for mod_id, pin in sorted(pins.items())},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True, help="existing stopped Harvest native source directory")
    parser.add_argument("--sdk", type=Path, required=True, help="local pinned SDK directory")
    parser.add_argument("--archives", type=Path, help="prefer archives from this existing directory")
    parser.add_argument("--offline", action="store_true", help="require all archives locally")
    parser.add_argument("--apply", action="store_true", help="publish verified sources to the supplied workspace")
    parser.add_argument("--workshop", action="store_true", help="add Workshop to a complete Automation tree")
    args = parser.parse_args()
    try:
        report = stage(args.source, args.sdk, args.archives, offline=args.offline, apply=args.apply, workshop=args.workshop)
    except (OSError, ValueError, KeyError, TypeError, BadZipFile) as exc:
        parser.exit(1, f"Automation verification failed: {exc}\n")
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
