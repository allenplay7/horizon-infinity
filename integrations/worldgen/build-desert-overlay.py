"""Build an optional local desert-structure compatibility datapack from pinned inputs."""
import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import runpy
from zipfile import ZIP_DEFLATED, BadZipFile, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[2]
WORLD_VERIFY = runpy.run_path(str(ROOT / "tools/stage-world-packs.py"))["verify"]
FORMAT = (129, 0)
BIOME_TAG = "data/minecraft/tags/worldgen/biome/has_structure/"
DESERT_TAG = BIOME_TAG + "desert_pyramid.json"
YUNG_TAG = "data/betterdeserttemples/tags/worldgen/biome/has_structure/better_desert_temple.json"
YUNG_STRUCTURE = "data/betterdeserttemples/worldgen/structure/desert_temple.json"
VANILLA_STRUCTURE = "data/minecraft/worldgen/structure/desert_pyramid.json"
TOWNS_MIMIC = "data/towns_and_towers/worldgen/structure/mimic_desert.json"
EXPLORIFY_SHRINE = "data/explorify/tags/worldgen/biome/has_structure/desert_shrine.json"
SHARED_DESERT = "#minecraft:has_structure/desert_pyramid"
REGIONS_DESERTS = {
    "regions_unexplored:joshua_desert", "regions_unexplored:saguaro_desert", "regions_unexplored:outback",
}
TOWNS_OVERLAPS = {
    "desert_pyramid", "pillager_outpost", "village_desert", "village_plains",
    "village_savanna", "village_snowy", "village_taiga",
}


def read(relative):
    return json.loads((ROOT / relative).read_bytes())


def check_hmod(path, mod_id, pin):
    if path.is_symlink() or path.stat().st_size != pin["size"]:
        raise ValueError(f"{mod_id}: expected the pinned archive size")
    with path.open("rb") as stream:
        actual = hashlib.file_digest(stream, "sha256").hexdigest()
    if actual != pin["sha256"]:
        raise ValueError(f"{mod_id}: expected the pinned SHA-256")


def parse_format(value):
    if isinstance(value, int):
        return value, 0
    return tuple(value)


def effective_paths(archive):
    paths = {n: n for n in archive.namelist() if n.startswith("data/") and not n.endswith("/")}
    meta = json.loads(archive.read("pack.mcmeta"))
    for overlay in meta.get("overlays", {}).get("entries", []):
        if parse_format(overlay["min_format"]) <= FORMAT <= parse_format(overlay["max_format"]):
            prefix = overlay["directory"] + "/"
            for name in archive.namelist():
                if name.startswith(prefix + "data/") and not name.endswith("/"):
                    paths[name.removeprefix(prefix)] = name
    return paths


def read_tags(archive, paths):
    return {name: json.loads(archive.read(source))
            for name, source in paths.items() if name.startswith(BIOME_TAG) and name.endswith(".json")}


def optional_regions(document):
    values = document["values"]
    if document.get("replace", False) or document.get("remove") or not all(
        isinstance(value, str) and value.startswith("regions_unexplored:") for value in values
    ):
        raise ValueError("unexpected Regions Unexplored tag policy")
    return [{"id": value, "required": False} for value in sorted(set(values))]


def tag_id(value):
    return value if isinstance(value, str) else value["id"]


def apply_choices(regions, yung, towns=None):
    desert = optional_regions(regions[DESERT_TAG])
    if {entry["id"] for entry in desert} != REGIONS_DESERTS:
        raise ValueError("unexpected Regions Unexplored desert biomes")
    if yung[DESERT_TAG] != {"replace": True, "values": []}:
        raise ValueError("Better Desert Temples no longer suppresses the vanilla pyramid through this tag")
    # Keep the vanilla registry ID for locate/references, while its biome set can
    # never select a natural start. Shared biome tags can still serve other structures.
    entries = {
        "pack.mcmeta": {"pack": {"min_format": list(FORMAT), "max_format": list(FORMAT),
                                 "description": "Horizon Infinity desert structure compatibility"}},
        VANILLA_STRUCTURE: {
            "type": "minecraft:desert_pyramid", "biomes": [], "step": "surface_structures",
            "spawn_overrides": {},
        },
        YUNG_TAG: {"replace": False, "values": desert},
    }
    if towns is None:
        entries[DESERT_TAG] = {"replace": True, "values": []}
        return entries
    overlaps = {name for name in regions.keys() & towns.keys() if towns[name].get("replace", False)}
    expected = {BIOME_TAG + name + ".json" for name in TOWNS_OVERLAPS}
    if overlaps != expected:
        raise ValueError("the pinned set of replaced Towns and Towers biome tags changed")
    for name in sorted(overlaps):
        base = towns[name]
        if set(base) - {"replace", "values"}:
            raise ValueError(f"unexpected Towns and Towers tag policy at {name}")
        values = list(base["values"])
        seen = {tag_id(value) for value in values}
        values.extend(value for value in optional_regions(regions[name]) if value["id"] not in seen)
        entries[name] = {"replace": True, "values": values}
    return entries


def prepare(regions_path, yung_path, world_cache=None):
    content = read("database/content-catalog.json")["packages"]
    check_hmod(regions_path, "regions_unexplored", content["regions_unexplored"])
    check_hmod(yung_path, "betterdeserttemples", content["betterdeserttemples"])
    with ZipFile(regions_path) as regions_archive, ZipFile(yung_path) as yung_archive:
        regions_paths = effective_paths_if_datapack(regions_archive)
        yung_paths = effective_paths_if_datapack(yung_archive)
        regions = read_tags(regions_archive, regions_paths)
        yung = read_tags(yung_archive, yung_paths)
        if json.loads(yung_archive.read(YUNG_STRUCTURE))["biomes"] != "#betterdeserttemples:has_structure/better_desert_temple":
            raise ValueError("Better Desert Temples no longer uses the expected structure tag")
        for biome in REGIONS_DESERTS:
            namespace, name = biome.split(":")
            if f"data/{namespace}/worldgen/biome/{name}.json" not in regions_paths:
                raise ValueError(f"Regions Unexplored no longer provides {biome}")
        physical_paths = defaultdict(list)
        for owner, paths in (("regions_unexplored", regions_paths), ("betterdeserttemples", yung_paths)):
            for path in paths:
                physical_paths[path].append(owner)
    towns = None
    if world_cache is not None:
        for slug, pin in sorted(read("pack/world-packs.json").items()):
            path = world_cache / f"world-{pin['version_id']}.zip"
            WORLD_VERIFY(path, pin)
            with ZipFile(path) as archive:
                paths = effective_paths(archive)
                for name in paths:
                    physical_paths[name].append(slug)
                if slug == "towns-and-towers":
                    towns = read_tags(archive, paths)
                    if json.loads(archive.read(paths[TOWNS_MIMIC]))["biomes"] != SHARED_DESERT:
                        raise ValueError("Towns and Towers mimic no longer uses the shared desert tag")
                if slug == "explorify" and json.loads(archive.read(paths[EXPLORIFY_SHRINE]))["values"] != [SHARED_DESERT]:
                    raise ValueError("Explorify shrine no longer references the shared desert tag")
        if towns is None:
            raise ValueError("Towns and Towers is required for the combined-world profile")
    plan = apply_choices(regions, yung, towns)
    overlaps = {path: owners for path, owners in sorted(physical_paths.items()) if len(owners) > 1}
    return plan, overlaps


def effective_paths_if_datapack(archive):
    if "pack.mcmeta" in archive.namelist():
        return effective_paths(archive)
    return {n: n for n in archive.namelist() if n.startswith("data/") and not n.endswith("/")}


def write(output, entries):
    if output.suffix.lower() != ".zip":
        raise ValueError("output must have a .zip file extension")
    with output.open("xb") as destination, ZipFile(destination, "w") as archive:
        for name, document in sorted(entries.items()):
            info = ZipInfo(name)
            info.create_system = 0
            archive.writestr(info, json.dumps(document, indent=2, sort_keys=True) + "\n",
                             compress_type=ZIP_DEFLATED, compresslevel=9)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="new local datapack archive")
    parser.add_argument("--regions", required=True, type=Path, help="pinned Regions Unexplored HMOD")
    parser.add_argument("--desert-temples", required=True, type=Path, help="pinned Better Desert Temples HMOD")
    parser.add_argument("--world-cache", type=Path, help="opt into the five pinned standalone world packs")
    args = parser.parse_args()
    try:
        entries, overlaps = prepare(args.regions, args.desert_temples, args.world_cache)
        write(args.output, entries)
    except (OSError, ValueError, KeyError, TypeError, BadZipFile) as exc:
        parser.exit(1, f"Overlay verification failed: {exc}\n")
    print(json.dumps({"generated": sorted(entries), "input_overlaps": overlaps}, indent=2))


if __name__ == "__main__":
    main()
