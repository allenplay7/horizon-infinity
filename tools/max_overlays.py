"""Match Max 119's startup diagnostics and cached resources to an enabled saved-world stack.

Read-only. Cache files describe the base before the world ZIPs. Checking their
overrides does not prove that a particular structure or ore vein generated.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
import runpy
from zipfile import BadZipFile, ZipFile

TOOLS = Path(__file__).resolve().parent
FUNGUS = runpy.run_path(str(TOOLS / "max_fungus.py"))
CONTENT = FUNGUS["CONTENT"]
FEATURES = CONTENT["FEATURES"]
SILVER = runpy.run_path(str(TOOLS / "workshop-silver.py"))
PAIR = runpy.run_path(str(TOOLS / "complete-workshop.py"))


def read(path):
    return json.loads(path.read_bytes())


def cache_for(home, log):
    # Never take a filesystem path from an untrusted log.
    keys = re.findall(r"content from \d+ mod\(s\) in .*[/\\]mod-content[/\\]([a-f0-9]{16})$", log, re.M)
    if len(keys) != 1 or "Horizon: live features ready" not in log:
        raise ValueError("Expected one client launch with its mod cache and live features")
    passes = re.findall(r"network recipes are built \((\d+) pack files, inert packs: (true|false)\)", log)
    if not passes or passes[-1][1] != "false" or not int(passes[-1][0]):
        raise ValueError("No active world recipe pass in the startup log")
    return home / ".horizon-cache/mod-content" / keys[0], int(passes[-1][0])


def checked_files(home, world, cache, legacy):
    pins = FUNGUS["world_pins"]()
    receipt = read(home / "Workshop" / PAIR["RECEIPT"])
    PAIR["verify_lock"](receipt | {"world": pins})
    if not legacy:
        pins[FUNGUS["NAME"]] = FUNGUS["SHA256"]
    if world.name == PAIR["WORLD"] and receipt["world"] != pins:
        raise ValueError("The installed world pack receipt differs from this Max edition")
    FUNGUS["verify_world"](world, pins)
    files, _, active = CONTENT["inventory"](home)
    if (active != files.keys() or
            {k: CONTENT["digest"](p.read_bytes()) for k, p in files.items()} != receipt["client"]):
        raise ValueError("The enabled archives differ from the Workshop receipt")
    mods = read(cache / "horizon-enabled-mods.json")
    shared = {key for key, side in mods.items() if side != "client"}
    if (len(mods) != 119 or mods.keys() != active | receipt["native"].keys() or len(shared) != 104 or
            shared != receipt["server"].keys() | receipt["native"].keys() or
            shared != set(read(cache / "biome-modifiers.json")["enabled_mods"])):
        raise ValueError("Expected the exact 119 client and 104 server mod IDs in this cache")
    return files


def world_documents(world):
    """Resolve effective JSON paths in the order recorded in level.dat."""
    docs = {}
    for entry in FUNGUS["ENABLED"](world)[1:]:
        with ZipFile(world / "datapacks" / entry.removeprefix("file/")) as archive:
            for name, path in FEATURES["HELPER_PATHS"](archive).items():
                if name.endswith(".json") and ("/recipe/" in name or "/worldgen/" in name or
                        "/loot_table/blocks/" in name):
                    docs[name] = json.loads(archive.read(path))
    return docs


def require(expected, docs):
    for name, value in expected.items():
        if docs.get(name) != value:
            raise ValueError(f"Missing or conflicting world override: {name}")


def check_ores(archive, cache, docs, items, log):
    fixes = FEATURES["fix_gems"](archive, FEATURES["HELPER_PATHS"](archive))
    require(fixes, docs)
    warnings = re.findall(r"mod silentgems: (data/[^:]+): not read:", log)
    if sorted(path.replace("/configured_feature/", "/feature/") for path in warnings) != sorted(fixes):
        raise ValueError("Silent Gems warning paths differ from the ore overlay")
    placements = read(cache / "placed_features.json")
    biomes = read(cache / "biomes.json")
    used = {key for biome in biomes.values() for group in json.loads(biome)["features"] for key in group}
    for name, feature in fixes.items():
        key = "silentgems:" + name.split("/feature/")[1][:-5]
        original = json.loads(archive.read(name.replace("/feature/", "/placed_feature/")))
        if (key not in used or json.loads(placements[key]) != original or
                any(target["state"] not in items for target in feature["targets"])):
            raise ValueError(f"Missing ore placement, biome reference or block item: {key}")
    return len(fixes)


def check_noises(archive, cache, docs, log):
    fixes = FEATURES["fix_noises"](archive, FEATURES["HELPER_PATHS"](archive))
    legacy = {n for n in archive.namelist() if n.startswith(("data/regions_unexplored/worldgen/noise/",
                                                            "data/regions_unexplored/worldgen/density_function/"))
              and n.endswith(".json")}
    if (legacy != fixes.keys() or
            not re.search(r"mod regions_unexplored: .*left out: .*base_octave", log) or
            any(k.startswith("regions_unexplored:") for k in read(cache / "noises.json"))):
        raise ValueError("Regions noise diagnostics or skipped input definitions changed")
    require(fixes, docs)
    return len(fixes)


def check_pools(files, cache, docs, legacy):
    cached = read(cache / "template_pools.json")
    oversized = {key for key, text in cached.items()
                 if any(e["weight"] > 150 for e in json.loads(text)["elements"])}
    for mod, count in CONTENT["POOLS"].items():
        with ZipFile(files[mod]) as archive:
            changes = FEATURES["repair_pools"](archive, FEATURES["HELPER_PATHS"](archive))
            if len(changes) != count:
                raise ValueError(f"Unexpected pool count for {mod}")
            require(changes, docs)
            for name in changes:
                key = mod + ":" + name.split("/template_pool/")[1][:-5]
                if key not in oversized or json.loads(cached[key]) != json.loads(archive.read(name)):
                    raise ValueError(f"Pool differs from cached input: {key}")
                oversized.remove(key)
            if mod == FUNGUS["KEY"] and not legacy:
                require(CONTENT["fungi"](archive), docs)
    if oversized:
        raise ValueError(f"Additional oversized template pool: {min(oversized)}")
    return sum(CONTENT["POOLS"].values())


def check_recipes(files, docs, items):
    SILVER["verify_inputs"](files["vastores"].read_bytes())
    SILVER["verify_anchor"](files["ae2_horizon"].read_bytes())
    require(SILVER["recipes"]() | SILVER["anchor_changes"]() | CONTENT["RECIPES"]["CHANGES"], docs)
    recipes = {key: row for key, row in docs.items() if "/recipe/" in key}
    if len(recipes) != 114:
        raise ValueError("Expected 114 world recipes")
    with ZipFile(files["cratedelight"]) as archive:
        for provider, names in CONTENT["OPTIONAL"].items():
            for name in names:
                path = f"data/cratedelight/recipe/{name}.json"
                raw = archive.read(path)
                if (provider + ":").encode() not in raw:
                    raise ValueError(f"Changed optional ingredient for {name}")
                recipes[path] = json.loads(raw)
    return check_recipe_items(recipes, items)


def check_recipe_items(recipes, items):
    # Check literal IDs, excluding selectors such as #c:ingots/silver.
    for key, row in recipes.items():
        fields = {k: v for k, v in row.items() if k not in ("type", "neoforge:conditions")}
        refs = set(re.findall(r'"([a-z0-9_.-]+:[a-z0-9_./-]+)"', json.dumps(fields)))
        if not refs or refs - items.keys():
            raise ValueError(f"Unknown recipe item in {key}: {sorted(refs - items.keys())}")
    return len(recipes)


def check_drops(docs, items):
    tables = [row for path, row in docs.items() if "/loot_table/blocks/" in path]
    drops = {name for row in tables for name in re.findall(r'"name": "([\w:/.-]+)"', json.dumps(row))}
    if len(tables) != 508 or len(drops) != 509 or drops - items.keys():
        raise ValueError("Block loot tables changed or refer to unknown items")
    return len(tables)


def diagnostics(log):
    ignored = Counter()
    rows = re.findall(r"data pack worldgen: file/(.+?): (.+?): (\d+) files the generator does not read", log)
    for pack, kind, count in set(rows):
        if "infinity" in pack:
            raise ValueError(f"Horizon ignored an Infinity overlay: {pack} {kind}")
        ignored[pack] += int(count)
    return dict(ignored_worldgen_files=dict(ignored),
                excluded_commands=sorted(set(re.findall(r"a client command was left out: `([^`]+)`", log))))


def audit(home, log, *, world="InfinityHarvest", legacy=False, tab_build=None, cold=False, registered=False):
    if not world or Path(world).name != world or world == "..":
        raise ValueError("Expected the saved world name")
    home = home.resolve(strict=True)
    cache, packed = cache_for(home, log)
    saved = home / "saves" / world
    if tab_build is None:
        if cold or registered:
            raise ValueError("A Modpacks trial needs its native receipt")
        files = checked_files(home, saved, cache, legacy)
    else:
        if legacy:
            raise ValueError("The Modpacks trial requires all 14 world packs")
        tab = runpy.run_path(str(TOOLS / "max_tab.py"))
        FUNGUS["verify_world"](saved, FUNGUS["world_pins"]() | {FUNGUS["NAME"]: FUNGUS["SHA256"]})
        target = "registered" if registered else "cold" if cold else "full"
        receipt = read(tab_build)
        if registered:
            check = runpy.run_path(str(TOOLS / "max_registered.py"))
            ids = tab["pins"](target)
            sources = tab["native_sources"](target)
            expected = {k: (ids[k]["version"], v) for k, v in sources.items()}
            check["check_receipt"](receipt, tab["LOCK"][target], expected)
        files = tab["runtime_files"](home, cache, receipt, target)
        runpy.run_path(str(TOOLS / "max_jade.py"))["session"](home, log)
    docs = world_documents(saved)
    items = read(cache / "items.json")
    gen = cache / "worldgen"
    with ZipFile(files["regions_unexplored"]) as archive:
        noises = check_noises(archive, gen, docs, log)
    with ZipFile(files["silentgems"]) as archive:
        ores = check_ores(archive, gen, docs, items, log)
    return dict(enabled_mods=119, server_mods=104, world_packs=len(FUNGUS["ENABLED"](saved)) - 1,
                cached_items=len(items), recipe_pass_files=packed, checked_recipes=check_recipes(files, docs, items),
                ore_features=ores, noises=noises, oversized_pools_fixed=check_pools(files, gen, docs, legacy),
                block_loot_tables=check_drops(docs, items),
                fungus_placements_fixed=0 if legacy else 2, **diagnostics(log))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("home", type=Path, help="Full Max instance after saving and closing the client")
    parser.add_argument("log", type=Path, help="Captured client console output for one session")
    parser.add_argument("--world", default="InfinityHarvest")
    parser.add_argument("--legacy", action="store_true", help="Inspect the older 13-ZIP world without fungus fixes")
    parser.add_argument("--tab-build", type=Path, help="Check Max with Jade against a native-mods.json build receipt")
    variant = parser.add_mutually_exclusive_group()
    variant.add_argument("--cold", action="store_true", help="Expect five mods rebuilt for fresh launcher profiles")
    variant.add_argument("--registered", action="store_true", help="Check the installed-mod build on 0ee5716")
    args = parser.parse_args()
    try:
        result = audit(args.home, args.log.read_text(encoding="utf-8-sig"), world=args.world,
                       legacy=args.legacy, tab_build=args.tab_build, cold=args.cold, registered=args.registered)
        print(json.dumps(result, indent=2, sort_keys=True))
    except (OSError, ValueError, KeyError, TypeError, BadZipFile) as exc:
        parser.error(str(exc))
