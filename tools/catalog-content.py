"""Inventory registry content packages and plan a static batch for the Horizon trial."""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import re
import runpy
import tomllib
from urllib.error import URLError
from urllib.parse import unquote, urlsplit
from urllib.request import Request, urlopen
from zipfile import BadZipFile, ZipFile

ROOT = Path(__file__).resolve().parents[1]
AUDIT = runpy.run_path(str(ROOT / "tools/audit-native.py"))
PATHS = runpy.run_path(str(ROOT / "tools/trial-sources.py"))
GAMES = {"26.3", "26.4", "26.4.1"}
TARGET = {"game": "26.4.1", "horizon": "0342a42bd8279d6d5ba4b06ef6f3271b797f5667", "api": "0.2"}
MAX_COMPRESSED = 16 * 1024**2
MAX_TOTAL = 640 * 1024**2
MAX_PAYLOAD = 96 * 1024**2
EXTENSIONS = {".dll", ".so", ".dylib", ".exe", ".jar", ".class", ".wasm", ".rs", ".a", ".lib", ".rlib"}
LEGACY_WORLDGEN = re.compile(r"^data/[^/]+/worldgen/(?:configured_feature|configured_carver)/")
ATLAS = re.compile(r"^assets/minecraft/atlases/[^/]+\.json$")


def read(relative):
    return json.loads((ROOT / relative).read_bytes())


def base_profile():
    layers = [
        ("pack/pack.lock.json", None), ("pack/expansion.lock.json", "mods"),
        ("pack/field-trial.json", None), ("pack/frontier.json", "packages"),
        ("pack/content.lock.json", None), ("pack/native.lock.json", None),
        ("pack/next-trials.json", "candidates"), ("pack/harvest.json", "packages"),
    ]
    selected = {}
    for name, field in layers:
        doc = read(name)
        selected.update(doc[field] if field else doc)
    return selected


def registry_name(url, mod_id, version):
    value = urlsplit(url)
    path = PurePosixPath(unquote(value.path))
    if value.scheme != "https" or value.netloc != "github.com" or value.query or value.fragment or (
        tuple(path.parts[:5]) != ("/", "horizon-rust", "horizon-mods", "releases", "download")
        or len(path.parts) != 7
        or path.parts[5] != f"{mod_id}-{version}"
        or not re.fullmatch(r"[A-Za-z0-9_.+-]+\.hmod", path.name)
    ):
        raise ValueError("unexpected registry release URL")
    return path.name


def inventory(archive):
    names = [entry.filename for entry in archive.infolist() if not entry.is_dir()]
    areas = Counter()
    namespaces = {"assets": set(), "data": set()}
    resources = {}
    types = set()
    requires = set()
    legacy = []
    structures = []
    recipes = {}
    for name in names:
        parts = PurePosixPath(name).parts
        if len(parts) < 4 or parts[0] not in namespaces:
            continue
        tree, namespace, category = parts[:3]
        areas[f"{tree}/{category}"] += 1
        namespaces[tree].add(namespace)
        if LEGACY_WORLDGEN.match(name):
            legacy.append(name)
        if tree == "data" and category == "worldgen" and parts[3] in ("structure", "structure_set"):
            structures.append(f"{parts[3]} {namespace}:" + "/".join(parts[4:]).removesuffix(".json"))
        data = archive.read(name)
        additive = False
        if name.lower().endswith(".json"):
            try:
                document = json.loads(data)
            except ValueError as exc:
                raise ValueError(f"{name}: {exc}") from exc
            if isinstance(document, dict):
                if tree == "data" and category == "tags":
                    additive = isinstance(document.get("values"), list) and not document.get("replace", False)
                if ATLAS.fullmatch(name):
                    additive = isinstance(document.get("sources"), list)
                if tree == "data" and category in ("recipe", "recipes"):
                    if isinstance(document.get("type"), str):
                        types.add(document["type"])
                    signature = AUDIT["recipe_signature"](document)
                    if signature:
                        recipes[name] = signature
                    for condition_type in ("conditions", "neoforge:conditions", "forge:conditions"):
                        rules = document.get(condition_type, [])
                        if isinstance(rules, list):
                            requires.update(rule["modid"] for rule in rules
                                            if isinstance(rule, dict) and isinstance(rule.get("modid"), str))
        resources[name.casefold()] = hashlib.sha256(data).hexdigest(), additive
    return ({
        "asset_files": sum(n for kind, n in areas.items() if kind.startswith("assets/")),
        "data_files": sum(n for kind, n in areas.items() if kind.startswith("data/")),
        "namespaces": {k: sorted(v) for k, v in namespaces.items()},
        "categories": dict(sorted(areas.items())),
        "recipe_types": sorted(types),
        "conditional_recipe_mod_ids": sorted(requires),
        "legacy_worldgen_paths": sorted(legacy),
        "structure_ids": sorted(structures),
    }, resources, recipes)


def archive_bytes(mod_id, version, caches, offline):
    filename = registry_name(version["url"], mod_id, version["version"])
    size = version["size"]
    if not isinstance(size, int) or not 0 < size <= MAX_COMPRESSED:
        raise ValueError("release size is absent or exceeds the per-archive limit")
    for folder in caches:
        path = folder / filename
        if path.is_file() and path.stat().st_size == size:
            payload = path.read_bytes()
            if hashlib.sha256(payload).hexdigest() == version["sha256"]:
                return filename, payload
    if offline:
        raise ValueError("no local archive with the pinned hash")
    request = Request(version["url"], headers={"User-Agent": "Horizon-Infinity-Content-Catalog/1"})
    for attempt in range(2):
        try:
            with urlopen(request, timeout=20) as response:
                if not response.geturl().startswith("https://"):
                    raise ValueError("release download left HTTPS")
                payload = response.read(size + 1)
            break
        except (URLError, TimeoutError):
            if attempt == 1:
                raise
    if len(payload) != size or hashlib.sha256(payload).hexdigest() != version["sha256"]:
        raise ValueError("release size or SHA-256 differs from the snapshot")
    return filename, payload


def inspect_release(task, caches, offline):
    mod_id, registry, pin = task
    record = {"id": mod_id, "name": registry["name"], "source": registry.get("source"),
              "license": registry.get("license"), **pin}
    try:
        filename, data = archive_bytes(mod_id, pin, caches, offline)
        with ZipFile(io.BytesIO(data)) as archive:
            PATHS["check_paths"](archive)
            if sum(entry.file_size for entry in archive.infolist()) > MAX_PAYLOAD:
                raise ValueError("uncompressed package exceeds the inspection limit")
            manifest = tomllib.loads(archive.read("horizon-mod.toml").decode("utf-8-sig"))
            if (manifest["id"], manifest["version"], manifest["api"]) != (mod_id, pin["version"], pin["api"]):
                raise ValueError("package identity, version or API differs from registry")
            side = manifest.get("side", "client")
            if side not in ("client", "server", "both"):
                raise ValueError("invalid mod side")
            record.update(file=filename, side=side, manifest_license=manifest.get("license"),
                          dependencies=AUDIT["rule_table"](manifest, "dependencies"),
                          incompatible=AUDIT["rule_table"](manifest, "incompatible"),
                          conflicts=AUDIT["rule_table"](manifest, "conflicts"),
                          declared_namespaces=manifest.get("namespaces", []),
                          external_jars=manifest.get("jar", []))
            names = archive.namelist()
            code = [name for name in names if PurePosixPath(name).suffix.lower() in EXTENSIONS or
                    PurePosixPath(name).name == "Cargo.toml" or re.search(r"\.so\.\d+$", name.lower())]
            if "native" in manifest or "wasm" in manifest or code:
                record.update(kind="code", code_members=sorted(code)[:12])
                return record, {}, {}
            record.update(kind="content", assets=None, blockers=[], warnings=[])
            try:
                record["assets"], paths, recipes = inventory(archive)
            except (ValueError, TypeError, KeyError) as exc:
                record["blockers"].append(f"Packaged data could not be inspected: {exc}")
                return record, {}, {}
            if record["external_jars"]:
                record["blockers"].append("Requires separate Java asset jar access and explicit jar-layer setup.")
            if record["assets"]["legacy_worldgen_paths"]:
                record["warnings"].append("Legacy configured-feature/carver paths need a runtime load check.")
            if pin["game"] != TARGET["game"]:
                record["warnings"].append(f"Published for {pin['game']}; needs an exact 26.4.1 runtime check.")
            if not record["assets"]["asset_files"] and not record["assets"]["data_files"] and not record["external_jars"]:
                record["blockers"].append("Archive has no assets/ or data/ payload.")
            return record, paths, recipes
    except (ValueError, KeyError, TypeError, AttributeError, OSError, BadZipFile, RuntimeError) as exc:
        record.update(kind="unverified", error=str(exc))
        return record, {}, {}


def rules(record, field):
    for mod_id, rule in record.get(field, {}).items():
        if isinstance(rule, dict):
            yield mod_id, rule["version"], rule.get("optional", False), rule.get("side", "both")
        else:
            yield mod_id, rule, False, "both"


def sides(scope):
    return {"client", "server"} if scope in ("both", "common", None) else {scope}


def version_matches(requirement, actual):
    try:
        return AUDIT["version_matches"](requirement, actual)
    except (TypeError, ValueError):
        return None


# The published descriptions identify these as the content half of a native pair.
# A manifest with no [dependencies] table does not imply independent gameplay.
NATIVE_PARTNERS = {
    "arsenal": "arsenal_core",
    "deepbore_quarry": "deepbore_quarry_native",
    "vastpacks": "vastpacks_native",
    "vaststar": "vastadventures",
    "voltz": "voltz_core",
    "wayfarer_stones": "wayfarer_stones_native",
}


def dep_blockers(record, available, registry):
    blockers = []
    partner = NATIVE_PARTNERS.get(record["id"])
    if partner and partner not in available:
        blockers.append(f"Publisher requires the separate native component {partner} for gameplay.")
    for dependency, requirement, optional, side in rules(record, "dependencies"):
        if optional or not sides(record["side"]) & sides(side):
            continue
        provider = available.get(dependency)
        if provider is None:
            category = registry.get(dependency, {}).get("kind")
            classification = "native project" if category == "native-mod" else "mod"
            blockers.append(f"Requires absent {classification} {dependency} {requirement}.")
        elif version_matches(requirement, provider["version"]) is not True:
            blockers.append(f"Requires {dependency} {requirement}; planned version is {provider['version']}.")
        elif not sides(record["side"]) & sides(side) <= sides(provider.get("side")):
            blockers.append(f"Requires {dependency} on a side its planned package does not cover.")
    return blockers


def conflict(left, right, manifests):
    for a, b in ((left, right), (right, left)):
        if a not in manifests or b not in manifests:
            continue
        for field in ("incompatible", "conflicts"):
            for mod_id, requirement, _, side in rules(manifests[a], field):
                if mod_id == b and sides(manifests[a]["side"]) & sides(manifests[b]["side"]) & sides(side):
                    if requirement == "*" or version_matches(requirement, manifests[b]["version"]) is not False:
                        return f"Manifest conflict with {b if a == left else a} ({a} declares {b} {requirement})."
    return None


def catalog(inspected, registry, profile, rows, native_source):
    content = defaultdict(list)
    releases = defaultdict(list)
    observed = {}
    for result, paths, recipes in inspected:
        key = result["id"]
        releases[key].append({k: result[k] for k in ("version", "game", "sha256", "kind", "error") if k in result})
        if result["kind"] == "content":
            content[key].append((result, paths, recipes))
        if result.get("side") and profile.get(key, {}).get("sha256") == result["sha256"]:
            observed[key] = (result, paths, recipes)
    direct = defaultdict(set)
    for row in rows:
        for mod_id in row.get("ports", []):
            direct[mod_id].add(row["slug"])
    records = {}
    data = {}
    for key, options in sorted(content.items()):
        planned = profile.get(key)
        chosen = next((option for option in options if planned and option[0]["sha256"] == planned["sha256"]), None)
        if chosen is None:
            chosen = options[0]
        record, paths, recipes = chosen
        record["already_in_profile"] = planned is not None and planned["sha256"] == record["sha256"]
        record["atm10"] = sorted(direct[key])
        if planned and not record["already_in_profile"]:
            record["blockers"].append(f"The trial pins {key} {planned['version']}; this is a different archive.")
        if record["api"] != TARGET["api"]:
            record["blockers"].append(f"Content API {record['api']} differs from the target API.")
        if chosen != options[0]:
            record["warnings"].append("Selected the existing trial pin ahead of other content releases.")
        records[key] = record
        data[key] = (paths, recipes)
    base = {mod_id: dict(pin) | {"side": pin.get("side", "both")} for mod_id, pin in profile.items()}
    for key, (info, paths, recipes) in observed.items():
        base[key].update(info)
        data.setdefault(key, (paths, recipes))
    if native_source:
        for folder in sorted(native_source.iterdir()):
            manifest = folder / "horizon-mod.toml"
            if not manifest.is_file():
                continue
            native = tomllib.loads(manifest.read_text("utf-8"))
            key = native["id"]
            if key not in base or native["version"] != base[key]["version"]:
                continue
            base[key].update(native)
            paths = {}
            for folder_name in ("data", "assets"):
                for path in (folder / folder_name).rglob("*"):
                    if path.is_file():
                        name = path.relative_to(folder).as_posix().casefold()
                        additive = False
                        if "/tags/" in name or ATLAS.fullmatch(name):
                            doc = json.loads(path.read_bytes())
                            additive = not doc.get("replace", False)
                        paths[name] = AUDIT["file_digest"](path), additive
            data[key] = paths, {}
    incoming = set(records) - set(base)
    manifests = base | {key: records[key] for key in incoming}
    available = base | {key: records[key] for key in incoming if not records[key]["blockers"]}
    changed = True
    while changed:
        changed = False
        for key in sorted(incoming & available.keys()):
            blockers = dep_blockers(records[key], available, registry)
            if blockers:
                records[key]["blockers"].extend(blockers)
                del available[key]
                changed = True
    selected = set(base)
    resources = defaultdict(list)
    recipes_by_input = defaultdict(list)
    namespaces = defaultdict(list)

    def own(key):
        paths, recipes = data.get(key, ({}, {}))
        for name, (digest, additive) in paths.items():
            resources[name].append((key, digest, additive))
        for name, (signature, result) in recipes.items():
            recipes_by_input[signature].append((key, name, result))
        manifest = manifests[key]
        for namespace in {key, *manifest.get("declared_namespaces", manifest.get("namespaces", []))}:
            if namespace not in ("c", "minecraft", "horizon"):
                namespaces[namespace].append(key)

    for key in sorted(selected):
        own(key)
    for key in sorted(incoming & available.keys(), key=lambda item: (not records[item]["atm10"], item)):
        record = records[key]
        collisions = defaultdict(list)
        for name, (digest, additive) in data[key][0].items():
            for other, previous, mergeable in resources[name]:
                if not sides(record["side"]) & sides(manifests[other]["side"]):
                    continue
                if digest != previous and not (additive and mergeable):
                    collisions[other].append(name)
        for other, clashes in sorted(collisions.items()):
            paths = ", ".join(sorted(clashes)[:3])
            record["blockers"].append(f"Overlaps {other} at {len(clashes)} non-mergeable resource paths: {paths}.")
        for other in sorted(selected):
            message = conflict(key, other, manifests)
            if message:
                record["blockers"].append(message)
        for namespace in sorted({key, *record["declared_namespaces"]}):
            for owner in namespaces.get(namespace, []):
                if owner != key and sides(record["side"]) & sides(manifests[owner]["side"]):
                    record["blockers"].append(f"Declared namespace {namespace} is already owned by {owner}.")
        if record["blockers"]:
            continue
        examples = set()
        deterministic = set()
        for name, (signature, result) in data[key][1].items():
            for other, earlier, previous in recipes_by_input[signature]:
                if result != previous and sides(record["side"]) & sides(manifests[other]["side"]):
                    target = examples if signature.startswith('["stonecutting",') else deterministic
                    target.add(f"{other}: {name} / {earlier}")
        if deterministic:
            record["blockers"].append(f"{len(deterministic)} conflicting outputs share a non-choice recipe input: "
                                      + "; ".join(sorted(deterministic)[:3]))
            continue
        if examples:
            record["warnings"].append(f"{len(examples)} selectable stonecutting alternatives: "
                                      + "; ".join(sorted(examples)[:3]))
        selected.add(key)
        own(key)
    while True:
        removed = set()
        providers = {key: manifests[key] for key in selected}
        for key in sorted(selected & incoming):
            blockers = dep_blockers(records[key], providers, registry)
            if blockers:
                records[key]["blockers"].extend(blockers)
                removed.add(key)
        if not removed:
            break
        selected -= removed
    for key, record in records.items():
        providers = sorted({other for other, _, _, _ in rules(record, "dependencies") if other in direct})
        record["indirect_atm10"] = [
            {"via": other, "projects": sorted(direct[other])} for other in providers if direct[other]
        ]
        record["alternatives"] = sorted(other for other in records.keys() - {key}
                                        if direct[other] & direct[key])
        record["status"] = "blocked" if record["blockers"] else "feasible"
    excluded = {}
    for key, item in sorted(registry.items()):
        if key in records:
            continue
        if item["kind"] != "mod":
            excluded[key] = "Registry classifies this project as native; code projects are outside the content batch."
        elif key not in releases:
            excluded[key] = "No release for 26.3, 26.4 or 26.4.1 in the snapshot."
        elif any(row["kind"] == "unverified" for row in releases[key]):
            excluded[key] = "One or more target-range releases could not be verified; see release_inventory."
        else:
            excluded[key] = "Verified target-range releases contain executable code."
    return records, releases, excluded


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", action="append", type=Path, default=[], help="existing folder of named .hmod archives")
    parser.add_argument("--offline", action="store_true", help="use the supplied caches exclusively")
    parser.add_argument("--native-source", type=Path, help="existing extracted trial native projects for resource checks")
    parser.add_argument("--output", type=Path, default=ROOT / "database/content-catalog.json")
    args = parser.parse_args()
    registry = read("database/horizon-ports.json")
    profile = base_profile()
    tasks = [(key, item, pin) for key, item in sorted(registry.items()) if item["kind"] == "mod"
             for pin in item["versions"] if pin["game"] in GAMES]
    if sum(pin.get("size") or 0 for _, _, pin in tasks) > MAX_TOTAL:
        parser.error("registry selection exceeds the total scan budget")
    with ThreadPoolExecutor(max_workers=8) as workers:
        inspected = list(workers.map(lambda task: inspect_release(task, args.cache, args.offline), tasks))
    records, releases, excluded = catalog(
        inspected, registry, profile, read("database/compatibility.json"), args.native_source
    )
    results = Counter(result["kind"] for result, _, _ in inspected)
    report = {
        "schema": 1,
        "target": TARGET,
        "published_games": sorted(GAMES),
        "status_scope": "Read-only, greedy content batch against planned E3, field and Harvest pins. "
                        "No runtime, Java jar, save, codec or script behavior was verified.",
        "packages": records,
        "release_inventory": releases,
        "excluded": excluded,
        "summary": {
            "registry_projects": len(registry), "native_registry_records_excluded": sum(
                item["kind"] != "mod" for item in registry.values()),
            "planned_profile_projects": len(profile), "eligible_releases": len(tasks),
            "verified_content_releases": results["content"], "verified_code_releases": results["code"],
            "unverified_releases": results["unverified"], "content_projects": len(records),
            "feasible": sum(r["status"] == "feasible" for r in records.values()),
            "blocked": sum(r["status"] == "blocked" for r in records.values()),
            "already_in_profile": sum(r["already_in_profile"] for r in records.values()),
            "new_feasible": sum(r["status"] == "feasible" and not r["already_in_profile"] for r in records.values()),
        },
    }
    args.output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(report["summary"], sort_keys=True))


if __name__ == "__main__":
    main()
