"""Offline preflight for a stopped Max trial using the reviewed Workshop engine.

Read the launcher's own permission and installed build. Never grant trust, change
version pins, build code, or write to a game or launcher profile. The optional
archive audit concerns packages only, not a world's data packs or runtime behavior.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
import runpy
import tomllib
from zipfile import BadZipFile, ZipFile


TOOLS = Path(__file__).resolve().parent
WORKSHOP = runpy.run_path(str(TOOLS / "install-workshop.py"))
NATIVE = WORKSHOP["NATIVE"]
CHECK = WORKSHOP["tool"]("check-trial")
API = f'native-1/{NATIVE["SDK_COMMIT"]}/{NATIVE["MIXINS_COMMIT"]}'
PATCHES = {"horizon_patch", "horizon_registry_deps"}


def regular(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"Expected a regular file at {path}")
    return path


def verify_libraries(folder, receipt, expected):
    """Require a one-to-one match. Sets alone hide duplicate or extra patch DLLs."""
    want = {("mod", key) for key in expected} | {("patch", key) for key in PATCHES}
    rows = receipt["libraries"]
    keys = {(row["kind"], row["mod"]) for row in rows}
    files = {row["file"].casefold() for row in rows}
    if keys != want or len(rows) != len(want) or len(files) != len(rows):
        raise ValueError("Unexpected or duplicate Max native libraries")
    for row in rows:
        if not re.fullmatch(r"[A-Za-z0-9_.-]+\.dll", row["file"]):
            raise ValueError("Invalid Max native library name")
        regular(folder / row["file"])


def verify_build(versions, tag):
    """Check a local native engine, independently of the user's selected instance."""
    if not re.fullmatch(r"native-0342a42-[0-9a-f]{12}", tag):
        raise ValueError("Expected an explicit Workshop native version tag")
    versions = NATIVE["directory"](Path(versions))
    if not WORKSHOP["consent"](versions):
        raise ValueError("Native permission is off in this launcher")
    WORKSHOP["prepared_resources"](versions)
    folder = NATIVE["directory"](versions / tag)
    record = json.loads(regular(folder / "native-mods.json").read_bytes())
    hashes = {m["id"]: m["sha256"] for m in record["mods"]}
    if len(hashes) != 33 or len(record["mods"]) != 33:
        raise ValueError("Expected exactly 33 distinct Workshop native projects")
    expected = WORKSHOP["installed_projects"](hashes)
    verify_libraries(folder, record, expected)
    # The shared verifier checks the base, SDK, mixins, target, external source
    # marker, exclusions, versions, mod hashes and every DLL against the receipt.
    WORKSHOP["verify_engine"](versions, tag, expected)
    verify_trees(folder, hashes, expected)
    atm_seeds, safe_quarry = WORKSHOP["native_options"](hashes)
    return {"build": tag, "base": record["base"], "native": len(expected),
            "libraries": len(record["libraries"]), "atm_seeds": atm_seeds,
            "safe_quarry": safe_quarry, "mek_upgrades": WORKSHOP["mek_option"](hashes)}


def verify_trees(folder, hashes, expected):
    # Also check the installed trees. Contents such as models and recipes can
    # change on disk even if both the DLL and the build receipt still match.
    sources = NATIVE["directory"](folder / "horizon-native-mods")
    if {p.name for p in sources.iterdir()} != set(expected):
        raise ValueError("Installed native projects differ from the Max receipt")
    _, pins = CHECK["native_pins"](foundry_jei=True)
    options = {"native_sources": hashes}
    for name in ("SEEDS", "QUARRY"):
        pins = CHECK["variant_pins"](pins, options, WORKSHOP[name])
    pins = CHECK["mekanism_pins"](pins, WORKSHOP["MEK"], options)
    for key, pin in expected.items():
        source = NATIVE["directory"](sources / key)
        rules = pins[key] | {"source_sha256": pin["sha256"]} if "source_sha256" in pins[key] else None
        if CHECK["source_hash"](source, rules) != pin["sha256"]:
            raise ValueError(f"Changed installed native project: {key}")


def verify_archives(home, expected):
    """Count a package once and only when enabled and pinned."""
    home = NATIVE["directory"](Path(home))
    mods = NATIVE["directory"](home / "horizon-mods")
    flags = regular(home / "horizon-mods.txt").read_text("utf-8-sig").splitlines()
    seen = set()
    for path in mods.iterdir():
        if path.suffix.casefold() != ".hmod":
            continue
        with ZipFile(regular(path)) as archive:
            key = tomllib.loads(archive.read("horizon-mod.toml").decode())["id"]
        if key in seen or key not in expected or NATIVE["sha"](path) != expected[key]:
            raise ValueError(f"Unexpected, duplicate or changed archive: {key}")
        flag = f"mod.{key}:"
        if [f for f in flags if f.startswith(flag)] != [flag + "true"]:
            raise ValueError(f"Missing or conflicting enablement for {key}")
        seen.add(key)
    if missing := expected.keys() - seen:
        raise ValueError("Missing archives: " + ", ".join(sorted(missing)))
    return len(seen)


def registry_report(index):
    """Report SDK matches, not patched source equivalence or approval to run."""
    projects = {p["id"]: p for p in index["projects"]}
    if index["schema"] != 1 or len(projects) != len(index["projects"]):
        raise ValueError("Unsupported or ambiguous Horizon index")
    revoked = {(r["id"], r.get("sha256")) for r in index["revoked"]}
    matches = {}
    latest = Counter()
    for key in sorted(WORKSHOP["projects"]()):
        project = projects.get(key, {})
        versions = [v for v in project.get("versions", [])
                    if project["kind"] == "native-mod" and (key, None) not in revoked
                    and (key, v["file"]["sha256"]) not in revoked]
        latest[versions[0]["api"] if versions else "unavailable"] += 1
        matches[key] = [v["version"] for v in versions
                        if v["api"] == API and v["game"] == "26.4.1"]
    return {"generated": index.get("generated"), "target_api": API,
            "matching_sdk_count": sum(bool(v) for v in matches.values()),
            "matching_sdk_versions": matches, "latest_apis": dict(latest)}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--versions", type=Path, help="Launcher versions directory")
    parser.add_argument("--build", help="Installed native version tag")
    parser.add_argument("--home", type=Path, help="Also check the 86 stopped client archives")
    parser.add_argument("--index", type=Path, help="Local copy of Horizon's public index")
    args = parser.parse_args(argv)
    if bool(args.versions) != bool(args.build) or (args.home and not args.build):
        parser.error("Use --versions and --build together for installed checks")
    if not (args.build or args.index):
        parser.error("Supply --index or a build to check")
    try:
        result = verify_build(args.versions, args.build) if args.build else {}
        if args.home:
            pins = WORKSHOP["tool"]("workshop-update-lock")["runtime"](
                **{key: result[key] for key in ("atm_seeds", "safe_quarry", "mek_upgrades")})
            result["archives"] = verify_archives(args.home, pins["client"])
            result["total"] = result["native"] + result["archives"]
        if args.index:
            result["registry"] = registry_report(json.loads(args.index.read_bytes()))
        print(json.dumps(result, indent=2, sort_keys=True))
    except (KeyError, TypeError, ValueError, OSError, BadZipFile) as error:
        parser.exit(1, f"Max check failed: {error}\n")


if __name__ == "__main__":
    main()
