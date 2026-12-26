"""Plan and opt in to all compatible locked data content on a stopped Harvest trial."""

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
import runpy
from subprocess import CalledProcessError
import tempfile
import tomllib
from zipfile import BadZipFile, ZipFile

ROOT = Path(__file__).resolve().parents[1]
HARVEST = runpy.run_path(str(ROOT / "tools/stage-harvest.py"))
EXPAND = runpy.run_path(str(ROOT / "tools/expand.py"))
BASE = runpy.run_path(str(ROOT / "tools/build-pack.py"))
RECIPES = runpy.run_path(str(ROOT / "tools/stage-recipes.py"))
AUDIT = EXPAND["AUDIT"]
read = BASE["read"]
GAME = "26.4.1"
BUILD = "0342a42bd8279d6d5ba4b06ef6f3271b797f5667"
REQUIRED = {"additional_lights", "betterfortresses"}
DATA_GAMES = {"26.3", "26.4", GAME}
FILE_RUNTIME = re.compile(r"\.(?:wasm|jar|class|dll|exe|so(?:\.\d+)*|dylib|rs|rlib|a|lib)$", re.I)
ATLAS = re.compile(r"^assets/minecraft/atlases/[^/]+\.json$")


@dataclass
class Profile:
    side: str
    path: Path
    packages: dict
    flags: dict
    flag_bytes: bytes


def serves(manifest, side):
    return manifest["side"] in {"both", side}


def inspect_candidate(mod_id, pin, path):
    if not re.fullmatch(r"[a-z0-9_]+", mod_id) or pin.get("id", mod_id) != mod_id:
        raise ValueError("invalid module ID")
    if (
        pin["kind"] != "content" or pin["game"] not in DATA_GAMES
        or pin["api"] != "0.2" or pin["side"] not in {"both", "server", "client"}
        or pin["file"] != EXPAND["download_name"](pin["url"])
        or not pin["url"].startswith(f'{HARVEST["FIT"]["REGISTRY"]}/{mod_id}-{pin["version"]}/')
        or not 0 < pin["size"] <= HARVEST["MAX_BYTES"]
        or path.stat().st_size != pin["size"]
        or AUDIT["file_digest"](path) != pin["sha256"]
    ):
        raise ValueError("archive does not match the data-only registry pin")
    pin_for_expand = pin | {"kind": "data"}
    with ZipFile(path) as archive:
        if any(FILE_RUNTIME.search(member) for member in archive.namelist()):
            raise ValueError("executable payload in a content archive")
    package = runtime_package(path, mod_id, pin_for_expand)
    if package.manifest.get("internals"):
        raise ValueError("uses game internals")
    for key in ("dependencies", "incompatible", "conflicts"):
        rules = AUDIT["rule_table"](package.manifest, key)
        if key in pin and rules != pin[key]:
            raise ValueError(f"{key} differs from the audited manifest")
    return package


def mergeable_atlas(document):
    sources = document.get("sources")
    return isinstance(sources, list) and all(
        isinstance(source, dict) and isinstance(source.get("type"), str)
        and source["type"].removeprefix("minecraft:") != "filter"
        for source in sources
    )


def runtime_package(path, mod_id=None, pin=None):
    package = EXPAND["inspect"](path, mod_id, pin)
    with ZipFile(path) as archive:
        for name in archive.namelist():
            if ATLAS.fullmatch(name):
                document = json.loads(archive.read(name))
                package.resources[name.casefold()] = mergeable_atlas(document)
            elif re.fullmatch(r"data/[^/]+/recipes/.+\.json", name):
                signature = AUDIT["recipe_signature"](json.loads(archive.read(name)))
                if signature:
                    package.recipes.append((*signature, name))
    return package


def native_package(folder):
    manifest = tomllib.loads((folder / "horizon-mod.toml").read_text("utf8"))
    resources, recipes = {}, []
    for root in (folder / "data", folder / "assets"):
        for entry in root.rglob("*"):
            if not entry.is_file():
                continue
            if entry.is_symlink():
                raise ValueError(f"refusing symlink native resource {entry}")
            parts = entry.relative_to(folder).parts
            if len(parts) < 4:
                continue
            name = "/".join(parts)
            additive = False
            if parts[0] == "data" and parts[2] in ("tags", "recipe", "recipes") and entry.suffix == ".json":
                document = json.loads(entry.read_bytes())
                if parts[2] == "tags":
                    additive = isinstance(document.get("values"), list) and not document.get("replace", False)
                else:
                    signature = AUDIT["recipe_signature"](document)
                    if signature:
                        recipes.append((*signature, name))
            if ATLAS.fullmatch(name):
                additive = mergeable_atlas(json.loads(entry.read_bytes()))
            resources[name.casefold()] = additive
    return EXPAND["Package"](folder, manifest, resources, recipes)


def native_base(source, pins):
    source = HARVEST["ordinary_directory"](source)
    packages = {}
    for folder in source.iterdir():
        if not folder.is_dir():
            continue
        HARVEST["ordinary_directory"](folder)
        package = native_package(folder)
        pin = pins.get(folder.name)
        native = package.manifest.get("native", {})
        lock = pin["native"] if pin else {}
        commit = lock if isinstance(lock, str) else lock.get("horizon", lock.get("made_for"))
        if (
            pin is None or package.id != folder.name
            or package.manifest["version"] != pin["version"] or native.get("horizon") != commit
        ):
            raise ValueError(f"unexpected Harvest native source identity: {folder.name}")
        packages[package.id] = package
    if packages.keys() != pins.keys():
        raise ValueError(f"missing Harvest native sources: {', '.join(sorted(pins.keys() - packages.keys()))}")
    return packages


def read_profile(side, home, required, optional, catalog):
    home = HARVEST["ordinary_directory"](home)
    folder = HARVEST["ordinary_directory"](home / "horizon-mods")
    flag_path = home / "horizon-mods.txt"
    if flag_path.is_symlink():
        raise ValueError(f"refusing symlink flag file: {flag_path}")
    original, flags = HARVEST["read_flags"](flag_path)
    packages = {}
    for path in folder.glob("*.hmod"):
        if path.is_symlink():
            raise ValueError(f"refusing symlink archive: {path}")
        package = runtime_package(path)
        pin = required.get(package.id) or optional.get(package.id) or catalog.get(package.id)
        if (
            package.id in packages or pin is None or package.manifest.get("native") is not None
            or package.manifest["version"] != pin["version"] or AUDIT["file_digest"](path) != pin["sha256"]
            or side == "server" and not serves(package.manifest, side)
        ):
            raise ValueError(f"unexpected, duplicate, or changed package in {home}: {package.id}")
        packages[package.id] = package
    missing = {key for key, pin in required.items() if serves(pin, side)} - packages.keys()
    if missing:
        raise ValueError(f"{home} lacks Harvest packages: {', '.join(sorted(missing))}")
    return Profile(side, home, packages, flags, original)


def version_matches(requirement, version):
    return requirement == "*" or AUDIT["version_matches"](requirement, version)


def missing_requirements(package, enabled):
    failures = {}
    for other, rule in AUDIT["rule_table"](package.manifest, "dependencies").items():
        optional = isinstance(rule, dict) and rule.get("optional", False)
        version = rule["version"] if isinstance(rule, dict) else rule
        existing = enabled.get(other)
        if existing is None and not optional:
            failures[other] = f"{package.id} needs {other} {version}"
        elif existing is not None and not version_matches(version, existing.manifest["version"]):
            failures[other] = f"{package.id} needs {other} {version}, found {existing.manifest['version']}"
    return failures


def cross_conflict(package, enabled, reconciled=False):
    for other in enabled.values():
        for source, target in ((package, other), (other, package)):
            for field in ("incompatible", "conflicts"):
                rule = AUDIT["rule_table"](source.manifest, field).get(target.id)
                if rule is not None:
                    version = rule["version"] if isinstance(rule, dict) else rule
                    if version_matches(version, target.manifest["version"]):
                        return f"{source.id} declares {target.id} incompatible"
        for name in sorted(package.resources.keys() & other.resources.keys()):
            if (reconciled and {package.id, other.id} == {"betterdeserttemples", "regions_unexplored"}
                    and name == "data/minecraft/tags/worldgen/biome/has_structure/desert_pyramid.json"):
                continue
            if not (package.resources[name] and other.resources[name]):
                return f"duplicate resource or registration {name} from {other.id}"
        if package.path.name.casefold() == other.path.name.casefold():
            return f"archive filename already used by {other.id}"
    known = defaultdict(list)
    for other in enabled.values():
        for signature, output, name in other.recipes:
            known[signature].append((other.id, output, name))
    for signature, output, name in package.recipes:
        # The stonecutter displays multiple results as separate choices.
        if signature.startswith('["stonecutting",'):
            continue
        for owner, prior_output, prior_name in known.get(signature, []):
            if prior_output != output:
                return f"conflicting recipe outputs for {name} and {owner}/{prior_name}"
    return None


def select_packages(candidates, records, profiles, native, priority, reconciled=False):
    """Choose one consistent set across profiles. Existing enabled packages win."""
    enabled = [
        {key: p for key, p in native.items() if serves(p.manifest, prof.side)}
        | {key: p for key, p in prof.packages.items()
           if prof.flags.get(key) is True and serves(p.manifest, prof.side)}
        for prof in profiles
    ]
    selected = {}
    rejected = {}
    pending = dict(sorted(candidates.items(), key=lambda item: priority(item[0])))
    while pending:
        advanced = False
        waits = {}
        for key, package in list(pending.items()):
            missing = []
            reject = None
            alternatives = set(records[key].get("alternatives", []))
            alternatives.update(other for other in records if key in records[other].get("alternatives", []))
            for alt in sorted(alternatives):
                if any(
                    serves(package.manifest, profile.side) and alt in side
                    for profile, side in zip(profiles, enabled)
                ):
                    reject = f"alternative already selected: {alt}"
                    break
            for profile, side in zip(profiles, enabled):
                if reject or not serves(package.manifest, profile.side):
                    continue
                installed = profile.packages.get(key)
                if installed and records[key]["sha256"] != AUDIT["file_digest"](installed.path):
                    reject = f"{profile.path.name} already pins a different version"
                    break
                if profile.flags.get(key) is False:
                    reject = f"{profile.path.name} explicitly disables {key}"
                    break
                required = missing_requirements(package, side)
                for dep, message in required.items():
                    if dep not in pending or dep in side or not serves(pending[dep].manifest, profile.side):
                        reject = f"{profile.path.name}: {message}"
                        break
                    missing.append(f"{profile.path.name}: {message}")
                if reject:
                    break
                others = {mod_id: other for mod_id, other in side.items() if mod_id != key}
                conflict = cross_conflict(package, others, reconciled)
                if conflict:
                    reject = f"{profile.path.name}: {conflict}"
                    break
                pending_side = side | {key: package}
                for other in others.values():
                    incompatibility = missing_requirements(other, pending_side).get(key)
                    if incompatibility:
                        reject = f"{profile.path.name}: {incompatibility}"
                        break
            if reject:
                rejected[key] = reject
            elif missing:
                waits[key] = missing
                continue
            else:
                selected[key] = package
                for profile, side in zip(profiles, enabled):
                    if serves(package.manifest, profile.side):
                        side[key] = package
            del pending[key]
            advanced = True
        if not advanced:
            for key, reasons in waits.items():
                rejected[key] = "unresolved dependency cycle or blocked dependencies: " + "; ".join(dict.fromkeys(reasons))
            break
    return selected, rejected


def obtain(mod_id, pin, cache, archives, offline):
    filename = EXPAND["download_name"](pin["url"])
    if filename != pin["file"] or not 0 < pin["size"] <= HARVEST["MAX_BYTES"]:
        raise ValueError("invalid locked filename or archive size")
    for directory in (archives, cache):
        path = directory / filename if directory else None
        if (path and path.is_file() and not path.is_symlink()
                and path.stat().st_size == pin["size"] and AUDIT["file_digest"](path) == pin["sha256"]):
            return path
    if offline:
        raise ValueError(f"missing verified offline archive {filename}")
    return BASE["registry_file"](mod_id, pin, cache)


def expected_base():
    extra = read("pack/expansion.lock.json")["mods"]
    dependencies = read("database/dependencies.json")
    original = {k: pin | {"side": dependencies[k]["side"]} for k, pin in read("pack/pack.lock.json").items()}
    harvest = read("pack/harvest.json")["packages"]
    native = read("pack/native.lock.json") | {
        k: p for k, p in read("pack/next-trials.json")["candidates"].items() if p["kind"] == "native"
    } | {k: p for k, p in harvest.items() if p["kind"] == "native"}
    if len(native) != 23:
        raise ValueError("the locked Harvest base must contain 23 native projects")
    runtime = original | extra | read("pack/field-trial.json") | {
        k: p | {"side": "both"} for k, p in read("pack/content.lock.json").items()
    } | {k: p for k, p in harvest.items() if p["kind"] == "content"}
    optional = {}
    for relative in RECIPES["SOURCES"]:
        folder = ROOT / "integrations" / relative
        manifest = tomllib.loads((folder / "horizon-mod.toml").read_text("utf8"))
        optional[manifest["id"]] = {
            "version": manifest["version"], "sha256": BASE["digest"](RECIPES["package"](folder))
        }
    return native, runtime, optional


def stage(catalog_path, source, homes, cache, archives=None, *, offline=False, apply=False,
          atm10_only=False, excluded=(), world=None):
    document = json.loads(catalog_path.read_bytes())
    if document["schema"] != 1 or any(document["target"][k] != v for k, v in {"game": GAME, "horizon": BUILD}.items()):
        raise ValueError("catalog does not match the pinned Horizon trial target")
    records = document["packages"].copy()
    frontier = read("pack/frontier.json")["packages"]
    for key in REQUIRED:
        reviewed = records.get(key, {})
        if "sha256" in reviewed and reviewed["sha256"] != frontier[key]["sha256"]:
            raise ValueError(f"catalog has a different pin for required Frontier addition {key}")
        records[key] = reviewed | frontier[key] | {"kind": "content", "status": reviewed.get("status", "feasible")}
    native_pins, required, optional = expected_base()
    native = native_base(source, native_pins)
    profiles = [read_profile(side, home, required, optional, records) for side, home in homes]
    if {p.side for p in profiles} != {"client", "server"} or len({p.path for p in profiles}) != len(profiles):
        raise ValueError("pass each stopped profile once, including one server and a client")
    linked, ignored, candidates, rejected = {}, {}, {}, {}
    eligible = {}
    for key, pin in sorted(records.items()):
        if key in required or key in native or key in optional:
            ignored[key] = "installed Harvest pin is retained"
            continue
        if pin["status"] != "feasible" and not (key == "regions_unexplored" and world is not None):
            rejected[key] = "; ".join(map(str, pin.get("blockers") or ["blocked by the catalog"]))
            continue
        if key in excluded:
            ignored[key] = "excluded explicitly, for example when a standalone datapack covers this content"
            continue
        if atm10_only and key not in REQUIRED and not (pin.get("atm10") or pin.get("indirect_atm10")):
            ignored[key] = "outside requested ATM10 scope"
            continue
        eligible[key] = pin
    filenames = Counter(pin.get("file", "").casefold() for pin in eligible.values())

    def preflight(item):
        key, pin = item
        try:
            if filenames[pin["file"].casefold()] != 1:
                raise ValueError("catalog archive filename collides with another eligible package")
            path = obtain(key, pin, cache, archives, offline)
            candidate = inspect_candidate(key, pin, path)
        except (KeyError, OSError, ValueError, BadZipFile, CalledProcessError) as exc:
            return key, None, str(exc)
        return key, candidate, None

    with ThreadPoolExecutor(max_workers=4) as pool:
        for key, candidate, reason in pool.map(preflight, eligible.items()):
            if reason is not None:
                rejected[key] = reason
            else:
                candidates[key] = candidate
    priority = lambda k: (k not in REQUIRED, not bool(records[k].get("atm10")), k)
    if world is not None:
        world_tool = runpy.run_path(str(ROOT / "tools/stage-world-packs.py"))
        overlay = runpy.run_path(str(ROOT / "integrations/worldgen/build-desert-overlay.py"))
        if not {"regions_unexplored", "betterdeserttemples"} <= candidates.keys():
            raise ValueError(f"Missing desert integration packages. Check exclusions and downloads: {rejected}")
        # Confirm these exact pins and all seven biome tag interactions before selection.
        world_tool["stage"](world, cache, False, verbose=False)
        entries, _ = overlay["prepare"](candidates["regions_unexplored"].path,
                                        candidates["betterdeserttemples"].path, cache)
    selected, conflicts = select_packages(candidates, records, profiles, native, priority, world is not None)
    rejected.update(conflicts)
    for profile in profiles:
        additions, pending_flags = [], []
        for key, pkg in selected.items():
            if not serves(pkg.manifest, profile.side):
                continue
            if key not in profile.packages:
                additions.append((pkg.path, profile.path / "horizon-mods" / records[key]["file"], records[key]["sha256"]))
            if key not in profile.flags:
                pending_flags.append(key)
        suffix = b"\r\n" if b"\r\n" in profile.flag_bytes else b"\n"
        updated = profile.flag_bytes
        if pending_flags:
            if updated and not updated.endswith(b"\n"):
                updated += suffix
            updated += b"".join(f"mod.{key}:true".encode() + suffix for key in sorted(pending_flags))
        linked[str(profile.path)] = (additions, (profile.path / "horizon-mods.txt", profile.flag_bytes, updated))
    needed = REQUIRED | ({"regions_unexplored", "betterdeserttemples"} if world is not None else set())
    missing = sorted(needed - selected.keys())
    if apply and not missing:
        if world is not None:
            world_tool["stage"](world, cache, True, verbose=False)
            overlay["write"](world / "datapacks/zz_infinity_deserts.zip", entries)
            recipes = runpy.run_path(str(ROOT / "integrations/recipes/resolve-regions.py"))
            recipes["write"](candidates["regions_unexplored"].path, world / "datapacks/zz_infinity_regions_recipes.zip")
        with tempfile.TemporaryDirectory(prefix="content-trial-", dir=source.parent) as folder:
            HARVEST["publish"](
                source, Path(folder), [], {}, records,
                [link for additions, _ in linked.values() for link in additions],
                [edit for _, edit in linked.values()],
            )
    return {
        "mode": "applied" if apply and not missing else "preflight",
        "required_blockers": missing,
        "retained_or_excluded": ignored,
        "rejected": rejected,
        "selected": {
            group: {key: records[key]["version"] for key in selected if category(key, records[key]) == group}
            for group in ("frontier", "atm10", "other_content")
        },
        "new_archives_by_profile": {path: len(actions[0]) for path, actions in linked.items()},
    }


def category(key, pin):
    if key in REQUIRED:
        return "frontier"
    if pin.get("atm10") or pin.get("indirect_atm10"):
        return "atm10"
    return "other_content"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, default=ROOT / "database/content-catalog.json")
    parser.add_argument("--stage", type=Path, help="Existing stopped stage-trial.py directory")
    parser.add_argument("--source", type=Path, help="Existing shared Harvest native-source directory")
    parser.add_argument("--client", type=Path, action="append", help="Stopped disposable client. Repeat as needed.")
    parser.add_argument("--server", type=Path, help="Stopped disposable dedicated server")
    parser.add_argument("--archives", type=Path, help="Prefer verified archives from this directory")
    parser.add_argument("--offline", action="store_true", help="Use local verified archives only")
    parser.add_argument("--apply", action="store_true", help="Hardlink additions and append flags to the stopped profiles")
    parser.add_argument("--atm10-only", action="store_true", help="Exclude unrelated catalog content")
    parser.add_argument("--exclude", action="append", default=[], metavar="MOD_ID",
                        help="Omit a known overlap such as a separately installed datapack. Repeat as needed.")
    parser.add_argument("--world", type=Path, help="New empty world for five packs and the desert integration")
    args = parser.parse_args()
    if args.stage:
        if args.source or args.server or args.client:
            parser.error("use --stage or supply --source, --server and --client")
        source = args.stage / "native-source"
        homes = [("server", args.stage / "server"), ("client", args.stage / "client")]
    else:
        if not (args.source and args.server and args.client):
            parser.error("supply --stage or --source, --server and at least one --client")
        source = args.source
        homes = [("server", args.server), *(("client", home) for home in args.client)]
    cache = Path(os.getenv("INFINITY_CACHE", ROOT / ".cache"))
    try:
        report = stage(args.catalog, source, homes, cache, args.archives,
                       offline=args.offline, apply=args.apply, atm10_only=args.atm10_only, excluded=args.exclude, world=args.world)
    except (OSError, ValueError, KeyError, TypeError, BadZipFile) as exc:
        parser.exit(1, f"Content trial verification failed: {exc}\n")
    print(json.dumps(report, indent=2, sort_keys=True))
    if report["required_blockers"]:
        parser.exit(1, "Resolve required Frontier blockers before applying the content trial.\n")


if __name__ == "__main__":
    main()
