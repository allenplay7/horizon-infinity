"""Check or link optional publisher datapacks into a fresh Workshop world."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
import runpy
from zipfile import BadZipFile, ZipFile

ROOT = Path(__file__).resolve().parents[1]
WORLD = runpy.run_path(str(ROOT / "tools/stage-world-packs.py"))
OVERLAY = runpy.run_path(str(ROOT / "integrations/worldgen/build-desert-overlay.py"))
RECIPE = runpy.run_path(str(ROOT / "tools/audit-native.py"))["recipe_signature"]


def read_lock():
    lock = json.loads((ROOT / "pack/supplements.json").read_bytes())
    frontier = json.loads((ROOT / "pack/frontier.json").read_bytes())
    if (lock["schema"] != 1 or tuple(lock["format"]) != WORLD["TARGET"]
            or any(lock[key] != frontier[key] for key in ("horizon", "game"))):
        raise ValueError("Unexpected supplementary data target")
    return lock["packs"]


def index_data(names, read, owner):
    resources, recipes = {}, defaultdict(list)
    for name in names:
        parts = name.split("/")
        if len(parts) < 4 or parts[0] != "data" or not parts[-1]:
            continue
        key = name.casefold()
        if key in resources:
            raise ValueError(f"Duplicate resource {key} in {owner}")
        additive = False
        if name.endswith(".json") and parts[2] in {"tags", "recipe"}:
            document = json.loads(read(name))
            if parts[2] == "tags":
                additive = isinstance(document.get("values"), list) and not document.get("replace", False)
            elif document.get("type") not in {"stonecutting", "minecraft:stonecutting"}:
                signature = RECIPE(document)
                if signature:
                    recipes[signature[0]].append((signature[1], name))
        resources[key] = additive
    return resources, recipes


def archive_index(path, datapack=False):
    with ZipFile(path) as archive:
        names = OVERLAY["effective_paths"](archive) if datapack else {name: name for name in archive.namelist()}
        return index_data(names, lambda name: archive.read(names[name]), path.name)


def check_structure_graph(path):
    with ZipFile(path) as archive:
        paths = OVERLAY["effective_paths"](archive)
        if any(name.startswith("assets/") or "/assets/" in name or name.endswith(".mcfunction")
               for name in archive.namelist()):
            raise ValueError("Supplement requires a resource or function layer")

        def require(identifier, registry, suffix=".json"):
            namespace, separator, key = identifier.partition(":")
            if not separator or f"data/{namespace}/{registry}/{key}{suffix}" not in paths:
                raise ValueError(f"Unknown {registry} identifier {identifier}")

        for name, member in paths.items():
            if not name.endswith(".json") or "/worldgen/" not in name:
                continue
            document = json.loads(archive.read(member))
            if "/worldgen/structure_set/" in name:
                for entry in document["structures"]:
                    require(entry["structure"], "worldgen/structure")
            elif "/worldgen/structure/" in name:
                if document["type"] != "minecraft:jigsaw":
                    raise ValueError(f"Unsupported structure type in {name}")
                require(document["start_pool"], "worldgen/template_pool")
            elif "/worldgen/template_pool/" in name:
                if document["fallback"] != "minecraft:empty":
                    require(document["fallback"], "worldgen/template_pool")
                for entry in document["elements"]:
                    if not 1 <= entry["weight"] <= 150:
                        raise ValueError(f"Template pool weight outside target bounds in {name}")
                    element = entry["element"]
                    if element["element_type"] != "minecraft:single_pool_element":
                        raise ValueError(f"Unsupported template pool element in {name}")
                    require(element["location"], "structure", ".nbt")


def check_conflicts(new, previous, label, owner):
    resources, recipes = new
    other_resources, other_recipes = previous
    for name in sorted(resources.keys() & other_resources.keys()):
        if not (resources[name] and other_resources[name]):
            raise ValueError(f"{label} conflicts with {owner} at {name}")
    for key in recipes.keys() & other_recipes.keys():
        for result, name in recipes[key]:
            for other_result, other_name in other_recipes[key]:
                if result != other_result:
                    raise ValueError(f"{label} recipe {name} conflicts with {owner} recipe {other_name}")


def preflight_small_structures(cache):
    pin = read_lock()["small-structures"]
    if pin["status"] != "fresh-world-trial" or pin["dependencies"]:
        raise ValueError("Review Small Structures before staging it")
    cache.mkdir(parents=True, exist_ok=True)
    path, _ = WORLD["obtain"](cache, pin)
    check_structure_graph(path)


def stage(profile, world, native_source, names, *, apply=False, cache=None, stock_outlands=False):
    if world.is_symlink() or world.exists() and not world.is_dir():
        raise ValueError("World path must be an ordinary directory")
    if apply and world.exists() and any(p.name != "datapacks" for p in world.iterdir()):
        raise ValueError("Apply only before the world has been started")
    datapacks = world / "datapacks"
    if datapacks.is_symlink():
        raise ValueError("World datapacks directory cannot be a symlink")
    packs = read_lock()
    if not names or len(names) != len(set(names)) or not set(names) <= packs.keys():
        raise ValueError("Select distinct, known supplements")
    for name in names:
        if packs[name]["status"] != "fresh-world-trial":
            raise ValueError(f"{name}: {packs[name]['reason']}")
        if packs[name]["dependencies"]:
            raise ValueError(f"Supplement has unverified dependencies: {name}")

    if stock_outlands and (native_source is not None or tuple(names) != ("small-structures",)):
        raise ValueError("The stock Outlands variant supports only Small Structures")
    native_manifests = [] if native_source is None else sorted(native_source.glob("*/horizon-mod.toml"))
    archives = sorted((profile / "horizon-mods").glob("*.hmod"))
    if not archives or (not stock_outlands and not native_manifests):
        raise ValueError("Supply the staged Workshop profile and its native source tree")
    baseline = [(path.name, archive_index(path)) for path in archives]
    for manifest in native_manifests:
        directory = manifest.parent
        files = (p.relative_to(directory).as_posix() for p in (directory / "data").rglob("*") if p.is_file())
        baseline.append((directory.name, index_data(files, lambda p: (directory / p).read_bytes(), directory.name)))
    if stock_outlands:
        verifier = runpy.run_path(str(ROOT / "tools/check-outlands.py"))
        wanted = verifier["world_pins"]()
        verifier["select_feature_pin"](datapacks, wanted, require_defaults=False)
        problems = verifier["audit_files"](datapacks, wanted, ".zip")
        if problems:
            raise ValueError("Small Structures requires the complete eight-ZIP Outlands baseline. "
                             + "; ".join(problems))
    if datapacks.exists():
        for path in sorted(datapacks.iterdir()):
            if path.suffix.lower() != ".zip" or not path.is_file() or path.is_symlink():
                raise ValueError(f"Unexpected baseline datapack entry: {path.name}")
            baseline.append((path.name, archive_index(path, datapack=True)))

    cache = ROOT / ".cache" if cache is None else cache
    cache.mkdir(parents=True, exist_ok=True)
    plan = {}
    for name in names:
        destination = datapacks / f"supplement-{name}.zip"
        if destination.exists() or destination.is_symlink():
            raise ValueError(f"Supplement already present: {destination.name}")
        path, _ = WORLD["obtain"](cache, packs[name])
        check_structure_graph(path)
        index = archive_index(path, datapack=True)
        for owner, previous in baseline:
            check_conflicts(index, previous, name, owner)
        baseline.append((name, index))
        plan[destination] = path

    if apply:
        datapacks.mkdir(parents=True, exist_ok=True)
        linked = []
        try:
            for destination, path in plan.items():
                destination.hardlink_to(path)
                linked.append(destination)
        except OSError:
            for destination in linked:
                destination.unlink()
            raise
    return {destination.name: path.name for destination, path in plan.items()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile", type=Path, help="staged solo or dedicated Workshop profile")
    parser.add_argument("world", type=Path, help="world directory holding the staged baseline datapacks")
    parser.add_argument("--native-source", type=Path, help="defaults to the profile's sibling native-source directory")
    parser.add_argument("--pack", action="append", required=True, help="supplement ID, for example small-structures")
    parser.add_argument("--apply", action="store_true", help="hard-link the verified ZIP before first world start")
    args = parser.parse_args()
    try:
        plan = stage(args.profile, args.world, args.native_source or args.profile.parent / "native-source",
                     args.pack, apply=args.apply)
    except (OSError, ValueError, KeyError, TypeError, BadZipFile) as error:
        parser.exit(1, f"Supplement verification failed: {error}\n")
    print(json.dumps(plan, indent=2))


if __name__ == "__main__":
    main()
