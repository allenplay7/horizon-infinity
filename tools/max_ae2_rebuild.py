"""Check a same-source AE2 WASM rebuild against the signed preview.13.2 archive."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import runpy
import tomllib
from zipfile import BadZipFile, ZipFile


PUBLIC_SHA256 = "e59727172ba0e78b1485a800f57bfc94beb6c7e72cea38a3c349c199c1f18445"
PUBLIC_VERSION = "0.8.7-preview.13.2"
REBUILD_VERSION = "0.8.7-preview.13.3"
PUBLIC_SDK = "050b30414bdb49c022cc73e0bcdee6af25f6ea6a"
REBUILD_SDK = "a397caeaceaf33013856fcc42e439022effa5edb"
REBUILD_FILES = {"Cargo.toml", "Cargo.lock", "horizon-mod.toml", "uses.json", "mod.wasm"}
PACK_VERSION = "0.1.0-experimental.119.8.19"
PACK_SHA256 = "585faaa8b1ce2f18b9a576174f340ca6f8feb600e1179c6a7e92dd8148e4101f"
AE2 = "ae2_horizon"
CONSUMERS = {
    "infinity_core": ("0.1.2-ae2qa.1", (AE2,)),
    "infinity_expedition": ("0.1.1-ae2qa.1", (AE2,)),
    "infinity_expedition_core": ("0.1.2-ae2qa.1", ("infinity_core", "infinity_expedition")),
    "infinity_expedition_frontier": ("0.1.3-ae2qa.1", ("infinity_expedition",)),
    "infinity_expedition_harvest": ("0.1.2-ae2qa.1", ("infinity_expedition",)),
    "infinity_expedition_mechanical": ("0.1.1-ae2qa.1", ("infinity_expedition",)),
    "infinity_workshop_capstone": ("0.1.2-ae2qa.1", ("infinity_expedition",)),
}
UPDATED = {AE2: REBUILD_VERSION, **{key: row[0] for key, row in CONSUMERS.items()}}
FOLDERS = {"mod": "horizon-mods", "native-mod": "horizon-native-mods"}



def sha256(data):
    return hashlib.sha256(data).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def member_digests(archive):
    """Hash all ZIP members by path and refuse ambiguous archives."""
    digests = {}
    for info in archive.infolist():
        require(info.filename not in digests, f"Duplicate member: {info.filename}")
        digests[info.filename] = sha256(archive.read(info))
    return digests


def parse_toml(archive, name):
    return tomllib.loads(archive.read(name).decode("utf-8"))


def check_manifest(archive, version, sdk):
    manifest = parse_toml(archive, "horizon-mod.toml")
    require(manifest.get("id") == "ae2_horizon" and manifest.get("version") == version,
            "Unexpected AE2 manifest ID or version")
    manifest.pop("version")
    wasm = manifest.get("wasm")
    require(isinstance(wasm, dict) and isinstance(wasm.get("toolchain"), str) and wasm["toolchain"],
            "Missing generated WASM metadata")
    blob = archive.read("mod.wasm")
    require(blob.startswith(b"\x00asm\x01\x00\x00\x00"), "Invalid WASM header")
    require(wasm.get("sha512") == hashlib.sha512(blob).hexdigest(), "WASM SHA-512 mismatch")
    wasm.pop("sha512")
    wasm.pop("toolchain")
    uses = json.loads(archive.read("uses.json"))
    require(uses.get("schema") == 1 and uses.get("made_for") == sdk and isinstance(uses.get("entries"), list),
            "Uses metadata does not identify the expected SDK")
    return manifest


def check_cargo(archive, version, sdk):
    cargo = parse_toml(archive, "Cargo.toml")
    package = cargo["package"]
    require(package.get("name") == "ae2-horizon-drive" and package.get("version") == version,
            "Unexpected Cargo package ID or version")
    package.pop("version")
    require(package["metadata"]["horizon"].pop("sdk", None) == sdk, "Unexpected Cargo SDK pin")
    return cargo


def check_lock(baseline, candidate, reviewed_lock_sha256):
    def normalized(archive, version):
        lock = parse_toml(archive, "Cargo.lock")
        roots = [p for p in lock["package"] if p["name"] == "ae2-horizon-drive"]
        require(len(roots) == 1 and roots[0].get("version") == version,
                "Unexpected Cargo.lock AE2 package version")
        roots[0].pop("version")
        return lock, roots[0]

    before, before_root = normalized(baseline, PUBLIC_VERSION)
    after, after_root = normalized(candidate, REBUILD_VERSION)
    before_graph = before.pop("package")
    after_graph = after.pop("package")
    require(before == after and before_root == after_root, "Unexpected Cargo.lock format or AE2 root dependency")
    digest = sha256(candidate.read("Cargo.lock"))
    changed = before_graph != after_graph
    if changed:
        require(reviewed_lock_sha256 == digest,
                f"Cargo.lock dependency graph changed. Review the diff and pin candidate lock SHA-256 {digest}")
    return {"sha256": digest, "dependency_graph_changed": changed}


def compare(baseline, candidate, *, reviewed_lock_sha256=None):
    """Check an already-open authenticated baseline and candidate."""
    before = member_digests(baseline)
    after = member_digests(candidate)
    require(REBUILD_FILES <= before.keys(), "Incomplete AE2 archive")
    require(before.keys() == after.keys(), "AE2 member set changed")
    changed = {name for name in before if before[name] != after[name]}
    require(changed <= REBUILD_FILES, f"Unexpected AE2 member changes: {', '.join(sorted(changed - REBUILD_FILES))}")
    require("mod.wasm" in changed, "Candidate reused the public WASM binary")
    require(check_manifest(baseline, PUBLIC_VERSION, PUBLIC_SDK)
            == check_manifest(candidate, REBUILD_VERSION, REBUILD_SDK),
            "Unexpected AE2 manifest change")
    require(check_cargo(baseline, PUBLIC_VERSION, PUBLIC_SDK)
            == check_cargo(candidate, REBUILD_VERSION, REBUILD_SDK),
            "Unexpected Cargo.toml change")
    lock = check_lock(baseline, candidate, reviewed_lock_sha256)
    return {
        "candidate_version": REBUILD_VERSION,
        "candidate_sdk": REBUILD_SDK,
        "member_count": len(before),
        "changed": {name: {"public_sha256": before[name], "candidate_sha256": after[name]}
                    for name in sorted(changed)},
        "lock": lock,
        "wasm_sha512": hashlib.sha512(candidate.read("mod.wasm")).hexdigest(),
    }


def archive_sha256(stream):
    return hashlib.file_digest(stream, "sha256").hexdigest()


def lock_rows(rows):
    pins = {row["id"]: {field: row[field] for field in ("version", "sha256")} for row in rows}
    require(len(pins) == len(rows), "Duplicate mod in pack requirements")
    return pins


def check_consumer(key, package, baseline=None):
    version, parents = CONSUMERS[key]
    manifest = parse_toml(package, "horizon-mod.toml")
    require(manifest.get("id") == key and manifest.get("version") == version,
            f"Unexpected consumer identity: {key}")
    require(not {"native", "wasm"} & manifest.keys() and "mod.wasm" not in package.namelist(),
            f"Expected a data-only consumer: {key}")
    deps = manifest.get("dependencies", {})
    require({dep: rule for dep, rule in deps.items() if dep in UPDATED}
            == {dep: "=" + UPDATED[dep] for dep in parents},
            f"Unexpected relocked consumer dependencies: {key}")
    if baseline is not None:
        old = parse_toml(baseline, "horizon-mod.toml")
        old["version"] = version
        old["dependencies"].update({dep: "=" + UPDATED[dep] for dep in parents})
        require(manifest == old, f"Unexpected consumer manifest change: {key}")
        before = member_digests(baseline)
        after = member_digests(package)
        before.pop("horizon-mod.toml")
        after.pop("horizon-mod.toml")
        require(before == after, f"Unexpected consumer payload change: {key}")
    return deps


def check_index(index, expected, pack_id, pack_payload, paths, manifests, tab, check_local_format):
    pack_pin = {"kind": "modpack", "version": PACK_VERSION, "sha256": PACK_SHA256}
    problems = tab["blockers"]({**expected, pack_id: pack_pin}, index)
    require(not problems, f"Catalog disagrees with exact installed pins: {problems}")
    projects = {project["id"]: project for project in index["projects"]}
    releases = projects[pack_id]["versions"]
    require(len(releases) == 1 and releases[0]["file"]["size"] == len(pack_payload),
            "Unexpected catalog pack release")
    desired = {key: {field: pin[field] for field in ("version", "sha256")}
               for key, pin in expected.items()}
    require(lock_rows(releases[0]["requires"]) == desired, "Catalog pack requirements differ")
    for key, pin in expected.items():
        release = next(row for row in projects[key]["versions"] if row["version"] == pin["version"])
        payload = paths[key].read_bytes()
        require(len(payload) == release["file"]["size"], f"Catalog archive size differs: {key}")
        check_local_format(key, pin["kind"], release, payload)
        if key in manifests:
            rows = release.get("dependencies") or release.get("requires", [])
            declared = {row["id"]: row["version"] for row in rows}
            require(len(declared) == len(rows) and declared == manifests[key],
                    f"Catalog consumer dependencies differ: {key}")


def installed_release(home, candidate_digest, *, baseline_home=None, index=None):
    here = Path(__file__).resolve().parent
    tab = runpy.run_path(str(here / "max_tab.py"))
    old = tab["pins"]("apiary")
    pack_id = tab["PACK_ID"]
    path = home.parent / f"{pack_id}-{PACK_VERSION}.hpack"
    payload = path.read_bytes()
    require(sha256(payload) == PACK_SHA256, "Installed pack differs from checked AE2 trial")
    with ZipFile(path) as archive:
        manifest = parse_toml(archive, "horizon-modpack.toml")
    require(manifest["id"] == pack_id and manifest["version"] == PACK_VERSION,
            "Unexpected installed pack identity")
    rows = lock_rows(manifest["mods"])
    require(len(rows) == 119 and rows.keys() == old.keys(), "Expected all 119 Apiary IDs in the installed pack")
    expected = {key: {**pin, "kind": old[key]["kind"]} for key, pin in rows.items()}
    require({key for key in old if old[key] != expected[key]} == UPDATED.keys(),
            "Expected exactly AE2 and seven relocked data consumers")
    for key, version in UPDATED.items():
        require(expected[key]["kind"] == "mod" and expected[key]["version"] == version,
                f"Unexpected trial pin: {key}")
    require(expected[AE2]["sha256"] == candidate_digest, "Installed pack does not pin the verified AE2 rebuild")

    record = json.loads((home.parent / "pack.json").read_bytes())
    require((record["id"], record["version"], record["sha256"]) == (pack_id, PACK_VERSION, PACK_SHA256),
            "Installed launcher record differs from the reviewed pack")
    require(sorted(record["mods"]) == sorted(f'{key} {pin["version"]}' for key, pin in expected.items()),
            "Installed launcher record does not contain the exact mod versions")
    paths = {}
    for kind, folder in FOLDERS.items():
        installed = {file.stem: file for file in (home / folder).glob("*.hmod") if file.is_file()}
        require(set(installed) == {key for key, pin in expected.items() if pin["kind"] == kind},
                f"Unexpected installed file set: {kind}")
        paths.update(installed)
    for key, file in paths.items():
        with file.open("rb") as stream:
            require(archive_sha256(stream) == expected[key]["sha256"], f"Wrong installed mod bytes: {key}")

    manifests = {}
    for key in CONSUMERS:
        with ZipFile(paths[key]) as package:
            if baseline_home is None:
                manifests[key] = check_consumer(key, package)
            else:
                before = baseline_home / FOLDERS["mod"] / f"{key}.hmod"
                with before.open("rb") as stream:
                    require(archive_sha256(stream) == old[key]["sha256"], f"Wrong Apiary baseline bytes: {key}")
                    stream.seek(0)
                    with ZipFile(stream) as baseline:
                        manifests[key] = check_consumer(key, package, baseline)
    if index is not None:
        check_local_format = runpy.run_path(str(here / "max_import.py"))["check_local_format"]
        check_index(index, expected, pack_id, payload, paths, manifests, tab, check_local_format)
    return {
        "version": PACK_VERSION,
        "pack_sha256": PACK_SHA256,
        "verified_mods": len(paths),
        "unchanged_native": sum(pin["kind"] == "native-mod" for pin in expected.values()),
        "changed_from_apiary": sorted(UPDATED),
        "consumer_payloads_compared": len(CONSUMERS) if baseline_home is not None else 0,
        "catalog_checked": index is not None,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path, help="Exact signed public AE2 preview.13.2 archive")
    parser.add_argument("candidate", type=Path, help="Private AE2 preview.13.3 rebuild for a397cae")
    parser.add_argument("--reviewed-lock-sha256", help="Exact lock digest after a separate SDK graph review")
    parser.add_argument("--installed-home", type=Path, help="Closed, isolated Max 119.8.19 install home")
    parser.add_argument("--baseline-home", type=Path, help="Optional exact Apiary install home for consumer payload comparisons")
    parser.add_argument("--index", type=Path, help="Optional trial catalog to check against actual installed files")
    args = parser.parse_args()
    if args.installed_home is None and (args.baseline_home is not None or args.index is not None):
        parser.error("--baseline-home and --index require --installed-home")
    try:
        require(args.reviewed_lock_sha256 is None or re.fullmatch(r"[0-9a-f]{64}", args.reviewed_lock_sha256),
                "Invalid reviewed lock SHA-256")
        with args.baseline.open("rb") as baseline, args.candidate.open("rb") as candidate:
            require(archive_sha256(baseline) == PUBLIC_SHA256, "Baseline differs from signed AE2 preview.13.2")
            digest = archive_sha256(candidate)
            baseline.seek(0)
            candidate.seek(0)
            with ZipFile(baseline) as old, ZipFile(candidate) as new:
                report = compare(old, new, reviewed_lock_sha256=args.reviewed_lock_sha256)
        if args.installed_home is not None:
            index = json.loads(args.index.read_bytes()) if args.index is not None else None
            report["installed"] = installed_release(args.installed_home, digest,
                                                    baseline_home=args.baseline_home, index=index)
        print(json.dumps({"baseline_sha256": PUBLIC_SHA256, "candidate_sha256": digest, **report}, indent=2))
    except (BadZipFile, KeyError, OSError, TypeError, ValueError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
