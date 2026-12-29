"""Read-only registry readiness check for Max's twelve Infinity projects.

Use exact exported or cached .hmod files, one raw Horizon checker JSON per ID and
a verified public index. A plan describes ordering, never grants or licenses.
"""
import argparse
from graphlib import TopologicalSorter
from hashlib import file_digest, sha256
from io import BytesIO
import json
from pathlib import Path
import runpy
import tomllib
from zipfile import ZipFile


HERE = Path(__file__).resolve().parent
TAB = runpy.run_path(str(HERE / "max_tab.py"))
MODULES = runpy.run_path(str(HERE / "max_modules.py"))
IDS = MODULES["MODULES"] | {MODULES["WORLD_REGISTRATIONS"]}
TARGETS = (*MODULES["REFERENCE_TARGETS"], *TAB["TRIAL_TARGETS"])


def cached_modules(cache, pins):
    """Select the twelve module archives by digest from an exact Max cache."""
    by_hash = {pin["sha256"]: key for key, pin in pins.items()}
    if len(by_hash) != len(pins):
        raise ValueError("Max lock has ambiguous archive digests")
    archives = {}
    for path in sorted(cache.iterdir()):
        if path.suffix.lower() != ".hmod":
            continue
        if path.is_symlink() or not path.is_file():
            raise ValueError(f"Expected a regular cached archive: {path.name}")
        with path.open("rb") as stream:
            key = by_hash.get(file_digest(stream, "sha256").hexdigest())
        if key is None:
            raise ValueError(f"Cached archive does not match any selected Max pin: {path.name}")
        if key in archives:
            raise ValueError(f"Duplicate cached archives for {key}: {archives[key].name}, {path.name}")
        archives[key] = path
    if missing := IDS - archives.keys():
        raise ValueError(f"Missing exact cached modules: {', '.join(sorted(missing))}")
    return {key: archives[key] for key in sorted(IDS)}


def checked_dependencies(key, pin, payload, receipt):
    """Tie the checker's metadata to a particular reviewed archive."""
    if sha256(payload).hexdigest() != pin["sha256"] or pin["kind"] != "mod":
        raise ValueError(f"Archive differs from Max for {key}")
    with ZipFile(BytesIO(payload)) as archive:
        manifest = tomllib.loads(archive.read("horizon-mod.toml").decode())
    report = receipt["report"]
    expected = dict(id=key, kind="mod", version=pin["version"], sha256=pin["sha256"],
                    api=manifest["api"], side=manifest["side"], capabilities=manifest["capabilities"],
                    wasm="wasm" in manifest, requires=[], size=len(payload))
    if expected["wasm"]:
        provider = runpy.run_path(str(HERE / "max_references.py"))
        if key != provider["PROVIDER"] or pin["sha256"] not in provider["GEM_PROVIDERS"]:
            raise ValueError(f"Unexpected executable content for {key}")
        provider["verify_gem_provider"](payload)
    if (receipt.get("ok") is not True or any(report.get(k) != v for k, v in expected.items())
            or report.get("game") not in (None, "26.4.1")
            or manifest["id"] != key or manifest["version"] != pin["version"]):
        raise ValueError(f"Registry checker disagrees with {key}")
    deps = manifest.get("dependencies", {})
    rows = report.get("dependencies", [])
    # Horizon serializes these exact requirements through semver::VersionReq.
    # Its text drops build suffixes. Each archive still has a separate SHA lock.
    normalized = {k: rule.partition("+")[0] if rule.startswith("=") and "," not in rule else rule
                  for k, rule in deps.items()}
    if len(rows) != len(deps) or {r["id"]: r["version"] for r in rows} != normalized:
        raise ValueError(f"Checker dependency mismatch for {key}")
    originals = manifest.get("jar", [])
    jars = report.get("jars", [])
    if (len(originals) != (4 if key == MODULES["WORLD_REGISTRATIONS"] else 0)
            or len(jars) != len(originals) or not verified_references(originals, jars)):
        raise ValueError(f"Missing or mismatched original references for {key}")
    return deps


def verified_references(originals, jars):
    expected = sorted((dict(jar, status="verified") for jar in originals), key=lambda j: j["id"])
    return sorted(jars, key=lambda j: j["id"]) == expected


def range_available(project, rule, revoked):
    """A public version in range can still differ from the file Max tested."""
    if (project["id"], None) in revoked:
        return False
    for release in project["versions"]:
        if (project["id"], release["file"]["sha256"]) in revoked:
            continue
        try:
            if TAB["matches_version"](rule, release["version"]):
                return True
        except ValueError:
            continue
    return False


def plan(dependencies, pins, index):
    missing = TAB["blockers"](pins, index)
    projects = {p["id"]: p for p in index["projects"]}
    revoked = {(row["id"], row.get("sha256")) for row in index["revoked"]}
    graph = {}
    status = {}
    for key, deps in sorted(dependencies.items()):
        internal = sorted(deps.keys() & dependencies.keys())
        external = sorted(deps.keys() - dependencies.keys())
        graph[key] = internal
        for provider, rule in deps.items():
            if not TAB["dependency_fits"](dict(id=provider, version=rule, sha256=""), pins):
                raise ValueError(f"{key} needs {provider} {rule} outside Max")
        absent = [p for p in external if p not in projects or projects[p]["kind"] != pins[p]["kind"]
                  or not range_available(projects[p], deps[p], revoked)]
        status[key] = dict(catalog=missing.get(key, "matched"), modules=internal,
                           no_public_version_in_range=absent,
                           external_pin_gaps=[p for p in external if p in missing])
    for key in TopologicalSorter(graph).static_order():
        row = status[key]
        gaps = set(row["external_pin_gaps"])
        for dep in graph[key]:
            gaps.update(status[dep]["including_inherited"])
        row["including_inherited"] = sorted(gaps)

    # Keep each prerequisite in a strictly earlier batch. Prefer modules
    # needed by several others when more than three can be staged at once.
    batches = []
    pending = graph.keys() & missing.keys()
    while pending:
        ready = [k for k in pending if pending.isdisjoint(graph[k])]
        batch = sorted(ready, key=lambda k: (-sum(k in graph[p] for p in pending), k))[:3]
        batches.append(batch)
        pending.difference_update(batch)
    return dict(matched=len(pins) - len(missing), modules=status,
                invalid_module_versions={k: pins[k]["version"] for k in sorted(dependencies)
                                         if not TAB["registry_version"](pins[k]["version"])},
                proposed_order_after_clearance=batches)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", choices=TARGETS, default="intake")
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--modules", type=Path, help="Fresh max_modules.py export with <id>.hmod names")
    source.add_argument("--cache", type=Path, help="Directory of exact Max .hmod files with any filenames")
    parser.add_argument("--checks", type=Path, required=True, help="Raw checker outputs named <id>.json")
    parser.add_argument("--index", type=Path, required=True, help="Previously verified public Horizon index")
    args = parser.parse_args()
    pins = TAB["pins"](args.target)
    if args.cache is None:
        archives = {key: args.modules / f"{key}.hmod" for key in sorted(IDS)}
    else:
        try:
            archives = cached_modules(args.cache, pins)
        except (OSError, ValueError) as error:
            parser.error(str(error))
    raw = args.index.read_bytes()
    dependencies = {
        key: checked_dependencies(key, pins[key], path.read_bytes(),
                                  json.loads((args.checks / f"{key}.json").read_bytes()))
        for key, path in archives.items()
    }
    result = plan(dependencies, pins, json.loads(raw))
    print(json.dumps(dict(version=TAB["metadata"](args.target)["version"],
                          index_sha256=sha256(raw).hexdigest(), **result), indent=2))


if __name__ == "__main__":
    main()
