"""Compare excluded supplements with vanilla, Workshop world data and an optional client.

Use --vanilla-jar PATH --workshop-datapacks PATH [--workshop-client PATH].
The client path is the stopped Workshop profile. Its solo world ZIPs are under
saves/InfinityHarvest/datapacks. Put each excluded archive from pack/supplements.json
in .cache/world-<version_id>.zip or set --cache. This command never downloads files.
"""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import runpy
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
STAGE = runpy.run_path(str(ROOT / "tools/stage-supplements.py"))
EXCLUDED = ("amplified-nether", "better-bites", "silly-eatables")
NETHER = "data/minecraft/worldgen/"
RECIPES = "data/{}/recipe/"


def verify(path, sha256, sha512=None):
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != sha256:
            raise ValueError(f"SHA-256 mismatch for {path.name}")
        if sha512 is not None:
            stream.seek(0)
            if hashlib.file_digest(stream, "sha512").hexdigest() != sha512:
                raise ValueError(f"SHA-512 mismatch for {path.name}")


def read_archive(archive, datapack=True):
    paths = (STAGE["OVERLAY"]["effective_paths"](archive) if datapack else
             {name: name for name in archive.namelist() if name.startswith("data/")
              and not name.endswith("/")})
    return ({name: archive.read(member) for name, member in paths.items()},
            {name for name in archive.namelist() if name.startswith("assets/")
             and not name.endswith("/")})


def read_supplement(cache, pin):
    path = cache / f"world-{pin['version_id']}.zip"
    if path.stat().st_size != pin["size"]:
        raise ValueError(f"Size mismatch for {path.name}")
    verify(path, pin["sha256"], pin["sha512"])
    with ZipFile(path) as archive:
        return read_archive(archive)


def recipe_index(resources):
    recipes = defaultdict(list)
    for path, content in resources.items():
        if path.split("/")[2:3] != ["recipe"] or not path.endswith(".json"):
            continue
        signature = STAGE["RECIPE"](json.loads(content))
        if signature is not None:
            inputs, result = signature
            recipes[inputs].append((path, result))
    return recipes


def overlaps(resources, assets, baseline, baseline_assets, baseline_recipes):
    shared = resources.keys() & baseline.keys()
    changed = sorted(path for path in shared if resources[path] != baseline[path]
                     and (not path.endswith(".json") or json.loads(resources[path]) != json.loads(baseline[path])))
    conflicts = sorted({
        (name, previous)
        for inputs, candidates in recipe_index(resources).items()
        for name, result in candidates
        for previous, before in baseline_recipes.get(inputs, ())
        if name != previous and result != before
    })
    return {
        "shared_data_paths": len(shared),
        "changed_data_by_registry": dict(sorted(Counter(path.split("/")[2] for path in changed).items())),
        "changed_recipe_paths": [path for path in changed if "/recipe/" in path],
        "same_input_different_output": conflicts,
        "shared_asset_paths": sorted(assets & baseline_assets),
    }


def recipe(data, namespace, name):
    return json.loads(data[f"{RECIPES.format(namespace)}{name}.json"])


def effects(result):
    consumable = result["components"]["minecraft:consumable"]
    return {effect["id"]: {"level": effect["amplifier"] + 1, "ticks": effect["duration"]}
            for action in consumable.get("on_consume_effects", [])
            if action["type"] == "minecraft:apply_effects" for effect in action["effects"]}


def shaped_ingredients(document):
    return dict(Counter(document["key"][char] for row in document["pattern"]
                        for char in row if char in document["key"]))


def nether_values(data):
    height = json.loads(data[f"{NETHER}noise_settings/nether.json"])["noise"]["height"]
    counts = {}
    for ore in ("ore_gold_nether", "ore_quartz_nether", "ore_debris_small"):
        modifiers = json.loads(data[f"{NETHER}placed_feature/{ore}.json"])["placement"]
        counts[ore] = next((modifier["count"] for modifier in modifiers
                            if modifier["type"].removeprefix("minecraft:") == "count"), 1)
    return {"noise_height": height, "placement_attempts": counts}


def examples(supplements, vanilla):
    amplified = supplements["amplified-nether"][0]
    bites = supplements["better-bites"][0]
    silly = supplements["silly-eatables"][0]
    soup = recipe(bites, "minecraft", "beetroot_soup")["result"]
    cake = json.loads(bites["data/minecraft/loot_table/blocks/cake.json"])
    whole, first_bite = cake["pools"][0]["entries"][0]["children"][:2]
    cotton = recipe(silly, "silly_eatables", "cotton_candy")
    beetroot = recipe(bites, "better_bites", "golden_beetroot")
    sugar = recipe(silly, "silly_eatables", "super_sugar")
    return {
        "amplified-nether": {"vanilla": nether_values(vanilla), "supplement": nether_values(amplified)},
        "better-bites": {
            "golden_beetroot": {"inputs": shaped_ingredients(beetroot), "effects": effects(beetroot["result"])},
            "beetroot_soup_max_stack": soup["components"]["minecraft:max_stack_size"],
            "whole_cake_drop_max_stack": whole["modifier"]["components"]["minecraft:max_stack_size"],
            "first_bite_drop_damage": first_bite["modifier"]["components"]["minecraft:damage"],
            "vanilla_cake_has_loot_pools": bool(json.loads(
                vanilla["data/minecraft/loot_table/blocks/cake.json"]).get("pools")),
            "new_vanilla_namespace_recipes": sorted(
                path for path in bites.keys() - vanilla.keys() if path.startswith(RECIPES.format("minecraft"))),
        },
        "silly-eatables": {
            "cotton_candy": {"inputs": shaped_ingredients(cotton),
                             "output": cotton["result"]["id"], "count": cotton["result"]["count"]},
            "super_sugar": {"inputs": shaped_ingredients(sugar), "effects": effects(sugar["result"])},
            "enchanted_golden_carrot": effects(
                recipe(silly, "silly_eatables", "enchanted_golden_carrot")["result"]),
        },
    }


def client_files(client, world):
    """Collect literal data and asset paths. Keep recipe inputs even when multiple mods use one path."""
    repair = runpy.run_path(str(ROOT / "tools/repair-workshop.py"))
    pair = repair["PAIR"]
    root = client / "Workshop"
    receipt = root / pair["RECEIPT"]
    pair["ordinary"](receipt)
    hashes = json.loads(receipt.read_bytes())["native"]
    projects = repair["WORKSHOP"]["installed_projects"](hashes)
    repair["verify_sources"](root / "native-source", projects)
    record = pair["inventory"](root, root, client=client)
    pair["verify_lock"](record | {"native": {k: p["sha256"] for k, p in projects.items()},
                                  "world": world})
    paths, assets, recipes = {}, set(), defaultdict(list)

    def add(data, names):
        paths.update(data)
        assets.update(names)
        for key, outputs in recipe_index(data).items():
            recipes[key].extend(outputs)

    archives = sorted((client / "horizon-mods").glob("*.hmod"))
    for path in archives + [client / "resourcepacks" / name for name in record["resources"]]:
        with ZipFile(path) as archive:
            add(*read_archive(archive, datapack=False))
    for name in projects:
        folder = root / "native-source" / name
        add({p.relative_to(folder).as_posix(): p.read_bytes() for p in (folder / "data").rglob("*") if p.is_file()},
            {p.relative_to(folder).as_posix() for p in (folder / "assets").rglob("*") if p.is_file()})
    counts = {"wasm": len(archives), "native": len(projects), "resources": len(record["resources"])}
    return counts, (paths, assets, recipes)


def audit(cache, vanilla_jar, workshop_datapacks, workshop_client=None):
    pins = STAGE["read_lock"]()
    supplements = {}
    for name in EXCLUDED:
        if pins[name]["status"] != "excluded":
            raise ValueError(f"{name} is no longer excluded")
        supplements[name] = read_supplement(cache, pins[name])

    with ZipFile(vanilla_jar) as archive:
        if json.loads(archive.read("version.json"))["id"] != "26.4.1":
            raise ValueError("Expected the Minecraft 26.4.1 client jar")
        vanilla, vanilla_assets = read_archive(archive, datapack=False)

    defaults = {}
    assets = set()
    world = json.loads((ROOT / "pack/workshop-outlands.json").read_bytes())["world"]
    silver = json.loads((ROOT / "pack/workshop-silver.json").read_bytes())
    recipe_file = workshop_datapacks / silver["file"]
    installed = hashlib.sha256(recipe_file.read_bytes()).hexdigest()
    if installed in (silver["sha256"], silver["silver_only"], silver["silver_anchors"]):
        world[silver["file"]] = installed
    for name, digest in world.items():
        path = workshop_datapacks / name
        verify(path, digest)
        with ZipFile(path) as archive:
            data, resource_paths = read_archive(archive)
            defaults.update(data)
            assets.update(resource_paths)

    vanilla_recipes = recipe_index(vanilla)
    default_recipes = recipe_index(defaults)
    facts = examples(supplements, vanilla)
    result = {
        "baseline": {"minecraft": "26.4.1", "workshop_world_zips": sorted(world),
                     "scope": "Resource paths and exact recipe input signatures. Mod archives and runtime behavior are outside this audit."},
        "supplements": {
            name: {"sha256": pins[name]["sha256"], "data_files": len(data),
                   "asset_files": len(resource_paths),
                   "recipes": sum("/recipe/" in path and path.endswith(".json") for path in data),
                   "vanilla": overlaps(data, resource_paths, vanilla, vanilla_assets, vanilla_recipes),
                   "workshop_world_zips": overlaps(data, resource_paths, defaults, assets, default_recipes),
                   "examples": facts[name]}
            for name, (data, resource_paths) in supplements.items()
        },
    }
    if workshop_client:
        counts, baseline = client_files(workshop_client, world)
        result["baseline"]["client"] = counts
        result["baseline"]["recipes_sha256"] = world[silver["file"]]
        result["baseline"]["scope"] = ("Static paths and exact recipe inputs. Runtime registrations, "
                                       "asset redirects and tag equivalences are outside this audit.")
        for name, (data, resource_paths) in supplements.items():
            result["supplements"][name]["client"] = overlaps(data, resource_paths, *baseline)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, default=ROOT / ".cache")
    parser.add_argument("--vanilla-jar", type=Path, required=True)
    parser.add_argument("--workshop-datapacks", type=Path, required=True)
    parser.add_argument("--workshop-client", type=Path, help="Full, stopped Workshop client directory")
    args = parser.parse_args()
    try:
        print(json.dumps(audit(args.cache, args.vanilla_jar, args.workshop_datapacks, args.workshop_client), indent=2, sort_keys=True))
    except (OSError, ValueError, KeyError) as error:
        parser.exit(1, f"{error}\n")
