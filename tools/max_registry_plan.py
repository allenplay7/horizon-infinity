"""Read-only release plan for a full Max archive and a verified Horizon index.

Use an index retrieved after Horizon verify-list, with the digest from its signed
envelope. This tool compares pins and reports where publisher action is needed.
It does not sign files, authenticate envelopes, or evaluate distribution rights.
"""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
import runpy
import tomllib
from urllib.parse import urlsplit
from zipfile import ZipFile


IMPORT = runpy.run_path(str(Path(__file__).with_name("max_import.py")))
TAB = IMPORT["TAB"]
PACK = TAB["PACK_ID"]
MANIFEST = "horizon-modpack.toml"
SHA = re.compile("[0-9a-f]{64}")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def lock(manifest, kinds):
    require(manifest["id"] == PACK and manifest["game"] == "26.4.1" and manifest["format"] == 1,
            "Expected the Max pack for 26.4.1")
    pins = {}
    for row in manifest["mods"]:
        key = row["id"]
        require(key in kinds and key not in pins, f"Unexpected or duplicate Max ID: {key}")
        require(SHA.fullmatch(row["sha256"]) and row["version"], f"Invalid lock: {key}")
        pins[key] = dict(kind=kinds[key], version=row["version"], sha256=row["sha256"])
    require(pins.keys() == kinds.keys(), "Incomplete Max lock")
    return pins


def require_remote(row, key):
    url = urlsplit(row["file"].get("url", ""))
    require(url.scheme == "https" and url.hostname, f"Local or missing public download URL: {key}")


def releases(index, pins, gaps):
    files = {}
    for project in index["projects"]:
        key = project["id"]
        if key in pins and key not in gaps:
            row, = [entry for entry in project["versions"] if entry["version"] == pins[key]["version"]]
            require_remote(row, key)
            require(row["file"]["sha256"] == pins[key]["sha256"], f"Unexpected digest: {key}")
            require(not project.get("key") or row["file"].get("signature"),
                    f"Public release missing publisher signature: {key}")
            files[key] = row["file"]
    require(set(files) == pins.keys() - gaps.keys(), "Incomplete public release list")
    return files


def classify(pins, index):
    gaps = TAB["blockers"](pins, index)
    projects = {p["id"]: p for p in index["projects"]}
    exact = releases(index, pins, gaps)
    missing = {}
    for key, why in sorted(gaps.items()):
        project = projects.get(key, {})
        missing[key] = dict(reason=why, version=pins[key]["version"],
                            owners=project.get("owners", []),
                            publisher_signature_required=bool(project.get("key")))
    return {
        "expected": len(pins),
        "matched": len(exact),
        "signed_matches": sum(bool(item.get("signature")) for item in exact.values()),
        "reasons": dict(Counter(gaps.values())),
        "build_suffixes": sorted(key for key, row in pins.items() if "+" in row["version"]),
        "occupied_versions": sorted(key for key, why in gaps.items() if why == "sha256"),
        "owner_signatures": sorted(key for key, row in missing.items() if row["publisher_signature_required"]),
        "missing": missing,
    }


def check_install(home, pins, index, report, pack_bytes):
    registered = runpy.run_path(str(Path(__file__).with_name("max_registered.py")))
    record = registered["read"](home.parent / "pack.json")
    require(record["id"] == PACK and record["sha256"] == sha256(pack_bytes).hexdigest()
            and record["version"] == report["version"], "Installed Max record differs")
    require(sorted(record["mods"]) == sorted(f'{key} {p["version"]}' for key, p in pins.items()),
            "Installed version list differs")
    require(registered["registered_archive"](home, record) == pack_bytes, "Registered Max archive differs")
    require(not any(TAB["override_differences"](home, pack_bytes).values()), "Changed or missing overrides")
    for kind, folder in (("mod", "horizon-mods"), ("native-mod", "horizon-native-mods")):
        paths = {p.stem: p for p in (home / folder).glob("*.hmod")}
        require(paths.keys() == {k for k, pin in pins.items() if pin["kind"] == kind},
                f"Installed file set differs in {folder}")
        for key, path in paths.items():
            require(sha256(path.read_bytes()).hexdigest() == pins[key]["sha256"], f"Changed file: {key}")
            with ZipFile(path) as archive:
                require(archive.namelist().count("horizon-mod.toml") == 1, f"Ambiguous manifest: {key}")
                mod = tomllib.loads(archive.read("horizon-mod.toml").decode())
            require((mod["id"], mod["version"]) == (key, pins[key]["version"]),
                    f"Installed mod manifest differs: {key}")
    TAB["check_wasm_dependencies"](home, pins)
    public = releases(index, pins, report["missing"])
    rows = json.loads((home / "mod-browser.json").read_bytes())["entries"]
    require(len(rows) == len(pins) and {e["project"] for e in rows} == set(pins),
            "Missing, duplicate or unrelated launcher entries")
    count = IMPORT["verify_download_trust"](home, public)
    require(count == report["signed_matches"], "Signature count differs")
    return dict(verified_files=len(pins), public_verdicts=len(public), signatures_verified=count)


def pack_problem(pins, pack_pin, index):
    reason = TAB["blockers"]({**pins, PACK: pack_pin}, index).get(PACK)
    if reason:
        return reason
    project, = [p for p in index["projects"] if p["id"] == PACK]
    release, = [v for v in project["versions"] if v["version"] == pack_pin["version"]]
    require_remote(release, PACK)
    requires = release.get("requires", [])
    expected = {k: (v["version"], v["sha256"]) for k, v in pins.items()}
    actual = {r["id"]: (r.get("version"), r.get("sha256")) for r in requires}
    if len(requires) != len(pins) or actual != expected:
        return "requires"
    if project.get("key") and not release["file"].get("signature"):
        return "signature"
    return None


def plan(archive, index_path, digest, home=None):
    raw = index_path.read_bytes()
    require(sha256(raw).hexdigest() == digest, "Index differs from supplied digest")
    index = json.loads(raw)
    data = archive.read_bytes()
    with ZipFile(archive) as package:
        names = package.namelist()
        require(len(names) == len(set(names)) and MANIFEST in names and package.testzip() is None,
                "Duplicate, missing or corrupt pack member")
        manifest = tomllib.loads(package.read(MANIFEST).decode())
    pins = lock(manifest, {k: p["kind"] for k, p in TAB["pins"]("apiary").items()})
    report = classify(pins, index)
    pack_pin = dict(kind="modpack", version=manifest["version"], sha256=sha256(data).hexdigest())
    pack_gap = pack_problem(pins, pack_pin, index)
    report.update(version=manifest["version"], pack_sha256=pack_pin["sha256"], public_index_sha256=digest,
                  pack_gap=pack_gap, public_matches_all=not (pack_gap or report["missing"]))
    if home is not None:
        report["installed"] = check_install(home, pins, index, report, data)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("index", type=Path)
    parser.add_argument("--index-sha256", required=True)
    parser.add_argument("--installed-home", type=Path)
    parser.add_argument("--require-public", action="store_true",
                        help="Fail if Max itself or any locked mod is absent or incompatible.")
    args = parser.parse_args()
    result = plan(args.archive, args.index, args.index_sha256, args.installed_home)
    print(json.dumps(result, indent=2, sort_keys=True))
    if args.require_public and not result["public_matches_all"]:
        raise SystemExit(1)
