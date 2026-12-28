"""Test registry changes without replacing installed mods, locks or published artifacts."""
import argparse
from collections import Counter
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import re
import runpy
import subprocess
import tempfile
import tomllib
from zipfile import BadZipFile, ZipFile

TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parent
REGISTRY_URL = "https://github.com/horizon-rust/horizon-mods/releases/download/"
builder = runpy.run_path(str(TOOLS / "build-pack.py"))
audit = runpy.run_path(str(TOOLS / "audit-native.py"))
load = builder["read"]
watch = runpy.run_path(str(TOOLS / "watch.py"))


def registry_pins(pins, ports):
    # Extra metadata in expansion locks does not belong in the registry validator.
    return {key: next((v for v in ports.get(key, {}).get("versions", [])
                       if v["sha256"] == pin["sha256"]), pin) for key, pin in pins.items()}


def dependency_issues(package, pins):
    issues = []
    for dependency, rule in package.get("dependencies", {}).items():
        optional = isinstance(rule, dict) and rule.get("optional")
        requirement = rule["version"] if isinstance(rule, dict) else rule
        if dependency not in pins:
            if not optional:
                issues.append("missing " + dependency)
        elif not audit["version_matches"](requirement, pins[dependency]["version"]):
            issues.append("incompatible " + dependency)
    for other, rule in package.get("incompatible", {}).items():
        requirement = rule["version"] if isinstance(rule, dict) else rule
        if other in pins and (requirement == "*" or audit["version_matches"](requirement, pins[other]["version"])):
            issues.append("conflict " + other)
    return issues


def check_manifest(key, release, pins, scratch):
    path = builder["registry_file"](key, release, scratch)
    package, findings, _, _ = audit["inspect"](path, None, audit["TARGET"])
    if package["id"] != key or package["version"] != release["version"]:
        raise ValueError("Archive identity differs from the registry")
    issues = [code for level, code, _ in findings if level == "error"]
    if release["game"] != audit["TARGET"]["game"]:
        issues.append("different-game-target")
    if pins is not None:
        issues.extend(dependency_issues(package, pins))
    if issues:
        raise ValueError(", ".join(issues))
    if key == "ae2_horizon":
        stock = load("pack/pack.lock.json")[key]
        cache = Path(os.environ.get("INFINITY_CACHE", ROOT / ".cache"))
        baseline = builder["registry_file"](key, stock, cache)
        compare_ae2_progression(baseline, path)
    return package


def role_pins(pins):
    if {pin["side"] for pin in pins.values()} - {"both", "client", "server"}:
        raise ValueError("Invalid staged package side")
    return {role: {key: pin for key, pin in pins.items() if pin["side"] in (role, "both")}
            for role in ("client", "server")}


def listed_profile_label(version):
    candidate = re.fullmatch(r"\d+\.\d+\.\d+-rc\.(\d+)", version)
    return f"Outlands RC{candidate[1]}" if candidate else f"Outlands {version}"


def staged_profiles(root=ROOT, *, native_caches=()):
    def read(path):
        return json.loads((root / path).read_bytes())

    layers = (read("pack/expansion.lock.json")["mods"] | read("pack/frontier.json")["packages"]
              | read("pack/outlands.json")["packages"])
    declared = read("database/dependencies.json")
    outlands = {key: pin | {"side": declared[key]["side"]}
                for key, pin in read("pack/pack.lock.json").items()} | layers
    patches = read("pack/miner-inventory.json")
    for path in ("jei-batches", "miner-power", "map-scan", "waila-replies", "tool-wear"):
        patch = read(f"pack/{path}.json")
        patches[patch["id"]] = patch
    for key, patch in patches.items():
        stock = outlands[key]
        if any(patch["source"][field] != stock[field] for field in ("version", "sha256")):
            raise ValueError(f"Full Outlands patch source differs from its pin: {key}")
        outlands[key] = stock | {"version": patch["version"], "sha256": patch["sha256"],
                                "source_pin": (stock["version"], stock["sha256"])}
    outlands.update(read("pack/client-extras.json")["packages"])
    compact = read("pack/compression.json")["inputs"]["compact_blocks"]
    content = read("pack/content.lock.json")
    helper = runpy.run_path(str(root / "tools/workshop-update-lock.py"))
    _, core = helper["core_metadata"](root)
    local = {key: content[key] for key in ("infinity_expedition", "infinity_expedition_core")}
    local[helper["CORE"]["KEY"]] = core
    local["compact_blocks"] = compact
    local["infinity_local_world_registrations"] = {"version": "0.1.0"}
    outlands.update({key: pin | {"side": "both"} for key, pin in local.items()})

    manifest = tomllib.loads((root / "registry/horizon-modpack.toml").read_text("utf-8"))
    listed_sides = read("registry/sides.json")
    if listed_sides.keys() != {pin["id"] for pin in manifest["mods"]}:
        raise ValueError("Listed archive and side table differ")
    listed = {pin["id"]: pin | {"side": listed_sides[pin["id"]]} for pin in manifest["mods"]}
    artifacts = helper["runtime"]()
    workshop = helper["verify"](read("pack/workshop-update-roles.json"), artifacts)
    native, verified_native = helper["native_inputs"](artifacts, native_caches)
    for key, runtime in workshop.items():
        # Native build receipts hash source trees. Match the registry archive
        # using its own identity, never the compiled project's source digest.
        if key in native:
            upstream = native[key]
            runtime["source_pin"] = upstream["version"], upstream["sha256"]
            runtime["kind"] = "native"
            runtime["archive_source_verified"] = key in verified_native
        elif key == "ae2_horizon":
            stock = outlands[key]
            runtime["source_pin"] = stock["version"], stock["sha256"]
        elif key == "vaststar":
            runtime["source_pin"] = runtime["version"], read("pack/workshop-outlands.json")["client"][key]
        elif key in outlands and runtime["sha256"] == outlands[key].get("sha256"):
            if "source_pin" in outlands[key]:
                runtime["source_pin"] = outlands[key]["source_pin"]
    # A manifest belongs to the exact runtime archive. Reuse it in other
    # editions only when the installed bytes match.
    for edition in (outlands, listed):
        for key, pin in edition.items():
            reviewed = workshop.get(key)
            if reviewed and reviewed["sha256"] == pin.get("sha256"):
                if any(reviewed[field] != pin[field] for field in ("side", "version")):
                    raise ValueError(f"Conflicting metadata for identical archive: {key}")
                for field in ("dependencies", "incompatible"):
                    if field in reviewed:
                        pin[field] = reviewed[field]
    sides = role_pins(workshop)
    for side, packages in sides.items():
        for key, pin in packages.items():
            issues = dependency_issues(pin, packages)
            if issues:
                raise ValueError(f"Workshop {side} {key}: {', '.join(issues)}")
    return {"Full Outlands": role_pins(outlands), listed_profile_label(manifest["version"]): role_pins(listed),
            "Workshop": sides}


def matches(pin, old):
    identity = old["version"], old["sha256"]
    return identity in ((pin["version"], pin.get("sha256")), pin.get("source_pin"))


def staged_contexts(profiles, key, old):
    for label, sides in profiles.items():
        for role, pins in sides.items():
            pin = pins.get(key)
            if pin and matches(pin, old):
                yield f"{label} {role}", pins


def ae2_progression_paths():
    route = runpy.run_path(str(ROOT / "progression/outlands-survival.py"))
    paths = {f"recipe/{source[4:]}" for source in route["KIT_STEPS"].values()
             if source and source.startswith("ae2:")}
    paths.update({
        "recipe/network/blocks/crank",
        "recipe/network/blocks/crystal_processing_charger",
        "recipe/network/blocks/energy_energy_acceptor",
        "recipe/network/blocks/energy_energy_cell",
        "recipe/network/blocks/energy_vibration_chamber",
        "recipe/misc/deconstruction_certus_quartz_block",
        "tags/item/all_certus_quartz",
        "loot_table/blocks/quartz_cluster",
        "loot_table/blocks/quartz_block",
        "loot_table/blocks/damaged_budding_quartz",
        "loot_table/blocks/mysterious_cube",
    })
    paths.update({
        "recipe/network/blocks/pattern_providers_interface",
        "recipe/network/cells/item_storage_cell_4k",
        "recipe/network/cells/item_storage_cell_16k",
        "recipe/network/cells/item_storage_components_cell_4k_part",
        "recipe/network/cells/item_storage_components_cell_16k_part",
        "recipe/network/crafting/1k_cpu_crafting_storage",
        "recipe/network/crafting/4k_cpu_crafting_storage",
        "recipe/network/crafting/cpu_crafting_unit",
        "recipe/network/crafting/molecular_assembler",
        "recipe/network/crafting/patterns_blank",
        "recipe/network/parts/terminals_crafting",
        "recipe/network/parts/terminals_pattern_encoding",
        # Inscriber conversions are defined in mod code. Check their staged item definitions.
        "horizon/item/calculation_processor",
        "horizon/item/calculation_processor_press",
        "horizon/item/printed_calculation_processor",
        "horizon/item/printed_silicon",
        "horizon/item/silicon",
        "horizon/item/silicon_press",
        "horizon/item/crafting_pattern",
    })
    return sorted(f"data/ae2/{path}.json" for path in paths)


def compare_ae2_progression(baseline, candidate):
    """Compare staged recipe, loot, tag and item definitions without running mod code."""
    def unique(pairs):
        row = dict(pairs)
        if len(row) != len(pairs):
            raise ValueError("Duplicate AE2 JSON key")
        return row

    def read(archive, name):
        if archive.getinfo(name).file_size > 1024 * 1024:
            raise ValueError(f"Oversized AE2 definition: {name}")
        try:
            value = json.loads(archive.read(name), object_pairs_hook=unique)
            return json.dumps(value, sort_keys=True, allow_nan=False)
        except (ValueError, RecursionError) as error:
            raise ValueError(f"Invalid AE2 definition: {name}") from error

    paths = ae2_progression_paths()
    with ZipFile(baseline) as old, ZipFile(candidate) as new:
        old_names, new_names = Counter(old.namelist()), Counter(new.namelist())
        for name in paths:
            if old_names[name] != 1 or new_names[name] != 1:
                raise ValueError(f"Missing or duplicate AE2 definition: {name}")
            if read(old, name) != read(new, name):
                raise ValueError(f"AE2 progression changed: {name}. Recheck the staged Survival route.")
    return len(paths)


def check_roles(package, key, contexts, candidates, sources=None):
    """A batch can change only the archives that actually ship together on this side."""
    checked = []
    failures = []
    for role, staged in contexts:
        replacements = {
            name: pin for name, pin in candidates.items()
            if name in staged and (sources is None or matches(staged[name], sources[name]))
        }
        proposed = staged | replacements
        issues = dependency_issues(package, proposed)
        # Keep existing consumers in view. A candidate can drop its own
        # dependency checks while another installed mod still pins its API.
        for other, installed in staged.items():
            if other in replacements:
                continue
            rules = {field: {key: installed[field][key]} for field in ("dependencies", "incompatible")
                     if key in installed.get(field, {})}
            if not rules:
                continue
            issues.extend(f"{other} reports {issue}" for issue in dependency_issues(rules, proposed))
        side = staged[key]["side"]
        if package["side"] != side:
            issues.append(f"side changes from {side} to {package['side']}")
        if staged[key].get("kind") == "native" and package.get("kind") != "native":
            issues.append("candidate must supply a native source project")
        if issues:
            failures.append(f"{role}: {', '.join(issues)}")
        checked.append(role)
    if failures:
        raise ValueError("; ".join(failures))
    return checked


def review(key, release, registry, contexts, scratch):
    pins = registry | {key: release} if key in registry else None
    package = check_manifest(key, release, pins, scratch)
    contexts = list(contexts)
    checked = check_roles(package, key, contexts, {key: release})
    if checked:
        scope = "Candidate dependencies and conflicts checked for " + ", ".join(checked) + "."
    else:
        scope = "Archive manifest checked. No exact staged role was identified for dependency review."
    native = [staged[key] for _, staged in contexts if staged[key].get("kind") == "native"]
    if native:
        if all(pin["archive_source_verified"] for pin in native):
            scope += " The cached Workshop input matches the reviewed original source tree."
        else:
            scope += " Workshop source identity was checked against the lock metadata."
    if key in ("compact_blocks", "vastcompressed"):
        check_compression(key, release, scratch)
        if key not in registry:
            return scope + " Both Outlands and Workshop compression ZIPs reproduced."
    if key not in registry:
        return scope + " Rebuild both sides before gameplay review."
    result = build_review(pins, {key}, scratch)
    if checked:
        result += " " + scope
    if key == "ae2_horizon":
        result += " AE2 Survival recipe, tag, drop and item definitions matched. Retest inscribing and autocrafting."
    return result


def check_compression(key, release, scratch):
    recipes = runpy.run_path(str(ROOT / "integrations/recipes/compact.py"))
    lock = load("pack/compression.json")
    paths, packages = {}, {}
    ports = load("database/horizon-ports.json")
    cache = Path(os.environ.get("INFINITY_CACHE", ROOT / ".cache"))
    for mod in ("compact_blocks", "vastcompressed"):
        stock = recipes["CATALOG"][mod]
        if stock["sha256"] != lock["inputs"][mod]["sha256"]:
            raise ValueError("Compression input differs from the lock")
        pin = stock | {"kind": "data"}
        if mod == key:
            pin.update(release)
        recipes["FRONTIER"]["check_registry"](mod, pin, ports[mod])
        path = builder["registry_file"](mod, pin, scratch if mod == key else cache)
        packages[mod] = recipes["EXPAND"]["inspect"](path, mod, pin)
        paths[mod] = path
    for valor, expected in ((False, lock["overlay"]["sha256"]),
                            (True, load("tests/late-crafts.json")["world_overlay_sha256"])):
        payload, _ = recipes["assemble"](paths["compact_blocks"], paths["vastcompressed"],
                                         packages["compact_blocks"], with_valor=valor)
        if hashlib.sha256(payload).hexdigest() != expected:
            raise ValueError("Compression overlay differs from the reviewed build")


def build_review(pins, changed, scratch):
    # Only changed archives and the test pack are written to scratch.
    report = io.StringIO()
    with contextlib.redirect_stdout(report):
        builder["build"](pins, candidate=(changed, scratch))
    return report.getvalue().strip().splitlines()[-1]


def tracked_pins(root=ROOT):
    # Only the original 20 packages can be rebuilt by build-pack.py. All other
    # profiles use manifest review, including distinct versions of the same ID.
    registry, trial, extras = {}, {}, []
    for pin in watch["load_pins"](root):
        profiles = set(pin["profiles"])
        if profiles == {"content"} and pin.get("status") != "feasible":
            continue
        group = registry if profiles & {"registry", "expanded"} else trial
        key = pin["id"]
        if key in group:
            extras.append(pin)
        else:
            group[key] = pin
    return registry, trial, extras


def related_groups(changed, dependencies):
    edges = {key: set() for key in changed}
    for key in changed:
        for dependency in dependencies.get(key, {}).get("dependencies", {}):
            if dependency in edges:
                edges[key].add(dependency)
                edges[dependency].add(key)
    while edges:
        pending = {min(edges)}
        group = set()
        while pending:
            key = pending.pop()
            group.add(key)
            pending.update(edges.pop(key) - group)
        if len(group) > 1:
            yield sorted(group)


REVIEW_ERRORS = (OSError, ValueError, KeyError, TypeError, BadZipFile, subprocess.SubprocessError)


class OfflineArchiveMissing(ValueError):
    pass


def failure(error):
    if isinstance(error, OfflineArchiveMissing):
        return {"status": "Offline review incomplete", "result": str(error)}
    detail = str(error)[:350] if isinstance(error, (ValueError, KeyError)) else type(error).__name__
    return {"status": "Static checks failed", "result": detail}


def compression_evidence(record, key, release):
    evidence = "tests/compression-update.json"
    run = load(evidence)
    lock = load("pack/compression.json")
    if not all(release[field] == run[key][field] for field in ("version", "sha256")):
        return
    other = "vastcompressed" if key == "compact_blocks" else "compact_blocks"
    if (lock["inputs"][other]["sha256"] != run[other]["sha256"]
            or lock["overlay"] != run["overlay"] or lock["tiers"] != len(run["tier_order"])):
        return
    expected = {material: [9] * lock["tiers"] for material in lock["materials"]}
    if (run["recovered_per_tier"] == expected and run["restart"]["unpacked"] == [9, 81, 729]
            and run["restart"]["final_inventory"]["counts"] == {"minecraft:tuff": 729}):
        record["status"] = "Outlands server test passed"
        record["evidence"] = evidence
        if key == "compact_blocks":
            compression_followups(record, run, lock)


def compression_followups(record, run, lock):
    """Attach the separate upgrade and Workshop results only to their tested inputs."""
    migration = "tests/compression-migration.json"
    workshop = "tests/compression-workshop.json"
    upgrade, guest = load(migration), load(workshop)
    expected = {material: run["tier_order"] for material in lock["materials"]}
    pairs = len(expected) * lock["tiers"]
    before = upgrade["before"]
    baseline = run["compared_with"]
    if (baseline == lock["inputs"]["compact_blocks"] and before["archive"] == baseline["sha256"]
            and before["placed"] == pairs and before["chest"] and before["hotbar"]
            and upgrade["after_reopen"] == before | {"archive": run["compact_blocks"]["sha256"]}):
        record["migration_evidence"] = migration
        record["status"] += ". Outlands migration passed"
    overlay = "zzz_infinity_endgame.zip"
    if (all(guest[key] == run[key] for key in ("compact_blocks", "vastcompressed", "minecraft", "horizon"))
            and guest["overlay"] == {"file": overlay, "sha256": load("pack/workshop-outlands.json")["world"][overlay]}
            and guest["completed_tiers"] == expected and guest["pairs"] == pairs
            and guest["stonecutter_exchanges"] == 2 * pairs
            and guest["unpack_input"] == {"compact_blocks:triple_compact_tuff": 1}
            and guest["unpack"] == {"compact_blocks:double_compact_tuff": 9}
            and guest["after_rejoin"] == guest["crafted"] == {"vaststar:valor_core": 1, "minecraft:glass_bottle": 1}):
        record["workshop_evidence"] = workshop
        record["status"] += ". Workshop recipe test passed"


def apply_gameplay_evidence(batch, candidates):
    evidence = "tests/miner-update.json"
    run = load(evidence)
    if not run.get("packages") or not all(
        key in candidates and all(candidates[key][field] == pin[field] for field in ("version", "sha256"))
        for key, pin in run["packages"].items()
    ):
        return
    if any(row["recovered"] != row["loaded"] or row["machines_recovered"] != 1 for row in run["checks"]):
        batch["status"] = "Gameplay checks failed"
        batch["evidence"] = evidence
        batch["reason"] = run["decision"]


def evaluate(ports, registry, trial, extras=(), *, profiles=None):
    with tempfile.TemporaryDirectory() as folder:
        return review_all(ports, registry, trial, extras, Path(folder), profiles=profiles)


def review_all(ports, registry, trial, extras, scratch, *, profiles=None):
    results = {}
    rebuild = registry_pins(registry, ports)
    profiles = staged_profiles() if profiles is None else profiles
    groups = [("registry", registry), ("trial", trial)]
    groups.extend(("trial", {pin["id"]: pin}) for pin in extras)
    seen = set()
    for profile, group in groups:
        for key, old in sorted(group.items()):
            artifact = key, old["version"], old["sha256"]
            if artifact in seen:
                continue
            seen.add(artifact)
            versions = ports.get(key, {}).get("versions", [])
            if versions and all(old[k] == versions[0][k] for k in ("sha256", "version")):
                continue
            record = {"pinned": old["version"], "profile": profile}
            if "profiles" in old:
                record["profiles"] = old["profiles"]
            if key in results:
                results[key].setdefault("alternates", []).append(record)
            else:
                results[key] = record
            if not versions:
                record["status"] = "Unavailable"
                continue
            new = versions[0]
            record.update(version=new["version"], sha256=new["sha256"])
            if not old.get("url") or old["url"].startswith(REGISTRY_URL):
                if not any(v["sha256"] == old["sha256"] for v in versions):
                    record["pin_warning"] = "Pinned archive absent from the active registry"
            else:
                record["note"] = "Independent upstream pin. Registry differences can be older builds."
            try:
                public = rebuild if profile == "registry" else {}
                record["result"] = review(key, new, public, staged_contexts(profiles, key, old), scratch)
                record["status"] = "Requires gameplay review"
                if key in ("compact_blocks", "vastcompressed"):
                    compression_evidence(record, key, new)
            except REVIEW_ERRORS as error:
                record.update(failure(error))

    changed = {key for key, row in results.items() if row["profile"] == "registry" and "sha256" in row}
    for group in related_groups(changed, load("database/dependencies.json")):
        candidates = {key: ports[key]["versions"][0] for key in group}
        pins = rebuild | candidates
        batch = {"packages": group}
        try:
            for key, new in candidates.items():
                package = check_manifest(key, new, pins, scratch)
                contexts = staged_contexts(profiles, key, registry[key])
                check_roles(package, key, contexts, candidates, registry)
            batch["result"] = build_review(pins, group, scratch)
            batch["status"] = "Requires gameplay review"
            apply_gameplay_evidence(batch, candidates)
        except REVIEW_ERRORS as error:
            batch.update(failure(error))
        for key in group:
            results[key]["together"] = batch
    return results


@contextlib.contextmanager
def offline_archives(caches):
    def cached(key, pin, cache):
        url = pin["url"]
        if not url.startswith(REGISTRY_URL) or not re.fullmatch(
                r"[A-Za-z0-9_+%.-]+/[A-Za-z0-9_+%.-]+[.]hmod", url.removeprefix(REGISTRY_URL)):
            raise ValueError("Untrusted registry archive URL")
        filename = url.rsplit("/", 1)[-1]
        for directory in (cache, *caches):
            path = directory / filename
            if (not path.is_symlink() and path.is_file() and path.stat().st_size == pin["size"]
                    and audit["file_digest"](path) == pin["sha256"]):
                return path
        raise OfflineArchiveMissing(f"Exact cached archive missing for {key} {pin['version']}")

    original = builder["registry_file"]
    globals_ = builder["inspect"].__globals__
    original_inspect = globals_["registry_file"]
    builder["registry_file"] = globals_["registry_file"] = cached
    try:
        yield
    finally:
        builder["registry_file"], globals_["registry_file"] = original, original_inspect


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true", help="Read exact candidate archives only from local caches")
    parser.add_argument("--archive-cache", type=Path, action="append", default=[],
                        help="Additional offline cache directory (repeatable)")
    parser.add_argument("--output", type=Path, default=ROOT / "database/candidates.json")
    args = parser.parse_args(argv)
    if args.archive_cache and not args.offline:
        parser.error("--archive-cache requires --offline")
    cache = Path(os.getenv("INFINITY_CACHE", ROOT / ".cache"))
    source = offline_archives([cache, *args.archive_cache]) if args.offline else contextlib.nullcontext()
    profiles = staged_profiles(native_caches=[cache, *args.archive_cache] if args.offline else ())
    with source:
        report = evaluate(load("database/horizon-ports.json"), *tracked_pins(), profiles=profiles)
    args.output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf8", newline="\n")
    print(len(report), "registry differences inspected")


if __name__ == "__main__":
    main()
