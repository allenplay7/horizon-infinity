"""Generate local worldgen compatibility data for the pinned E3 and Harvest profiles."""

import argparse
import json
import math
from pathlib import Path
import runpy
from zipfile import BadZipFile, ZipFile

HELPERS = runpy.run_path(str(Path(__file__).resolve().parents[1] / "worldgen/build-desert-overlay.py"))
FORMAT = list(HELPERS["FORMAT"])


def fix_gems(archive, paths):
    source = "data/silentgems/worldgen/configured_feature/"
    target = "data/silentgems/worldgen/feature/"
    configs = {}
    for name, member in sorted(paths.items()):
        if not name.startswith(source) or not name.endswith(".json"):
            continue
        relative = name.removeprefix(source)
        feature_id = f"silentgems:{relative.removesuffix('.json')}"
        config = json.loads(archive.read(member))
        placed = json.loads(archive.read(paths[f"data/silentgems/worldgen/placed_feature/{relative}"]))
        if config["type"] != "minecraft:ore" or placed["feature"] != feature_id or target + relative in paths:
            raise ValueError(f"Unexpected Silent Gems feature pair: {feature_id}")
        configs[target + relative] = config
    if len(configs) != 28:
        raise ValueError("Expected 28 Silent Gems ore definitions")
    return configs


def fix_pools(archive, paths):
    source = "data/repurposed_structures/worldgen/template_pool/"
    pools = {}
    for name, member in sorted(paths.items()):
        if not name.startswith(source) or not name.endswith(".json"):
            continue
        pool = json.loads(archive.read(member))
        if not any(entry["weight"] > 150 for entry in pool["elements"]):
            continue
        if not name.startswith(source + "mineshafts/"):
            raise ValueError(f"Unexpected overweight pool: {name}")
        entries = []
        for entry in pool["elements"]:
            weight = entry["weight"]
            if type(weight) is not int or weight < 1:
                raise ValueError(f"Invalid pool weight at {name}")
            full, remainder = divmod(weight, 150)
            entries.extend(dict(entry, weight=150) for _ in range(full))
            if remainder:
                entries.append(dict(entry, weight=remainder))
        pools[name] = dict(pool, elements=entries)
    if len(pools) != 60:
        raise ValueError("Expected 60 Repurposed Structures mineshaft pools")
    return pools


def fix_noises(archive, paths):
    prefix = "data/regions_unexplored/worldgen/noise/"
    revised = {}
    for name, expected_count in (("shield", 3), ("weighted", 1)):
        path = prefix + name + ".json"
        noise = json.loads(archive.read(paths[path]))
        octave, amplitudes = noise["firstOctave"], noise["amplitudes"]
        if amplitudes != [1.0] * expected_count or set(noise) != {"firstOctave", "amplitudes"}:
            raise ValueError(f"Unexpected legacy Regions Unexplored noise: {name}")
        # Match the pinned port-pack parity conversion for all-one octave modifiers.
        layers = [2.0 ** -index for index in range(expected_count)]
        deviation = math.sqrt(sum((0.2702247831245211 * layer) ** 2 for layer in layers))
        normalized = sum(layers) / (3 * deviation * math.sqrt(2))
        legacy = 0.5 / (3 * 0.1 * (1 + 1 / expected_count))
        converted = {"base_octave": octave, "base_amplitude": legacy / normalized}
        if expected_count > 1:
            converted["octave_count"] = expected_count
        revised[path] = converted
    return revised


def prepare(silentgems, repurposed, regions=None):
    frontier = HELPER_READ("pack/frontier.json")["packages"]
    inputs = [
        (silentgems, "silentgems", frontier["silentgems"], fix_gems),
        (repurposed, "repurposed_structures", frontier["repurposed_structures"], fix_pools),
    ]
    if regions is not None:
        catalog = HELPER_READ("database/content-catalog.json")["packages"]
        inputs.append((regions, "regions_unexplored", catalog["regions_unexplored"], fix_noises))
    entries = {"pack.mcmeta": {"pack": {
        "description": "Horizon Infinity local worldgen compatibility",
        "min_format": FORMAT, "max_format": FORMAT,
    }}}
    for path, mod_id, pin, repair in inputs:
        HELPER_CHECK(path, mod_id, pin)
        with ZipFile(path) as archive:
            entries.update(repair(archive, HELPER_PATHS(archive)))
    return entries


HELPER_READ = HELPERS["read"]
HELPER_CHECK = HELPERS["check_hmod"]
HELPER_PATHS = HELPERS["effective_paths_if_datapack"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="new local datapack .zip")
    parser.add_argument("--silentgems", type=Path, required=True)
    parser.add_argument("--repurposed", type=Path, required=True)
    parser.add_argument("--regions", type=Path, help="include the optional Harvest noise compatibility")
    args = parser.parse_args()
    try:
        entries = prepare(args.silentgems, args.repurposed, args.regions)
        HELPERS["write"](args.output, entries)
    except (OSError, ValueError, KeyError, TypeError, BadZipFile) as exc:
        parser.exit(1, f"Overlay verification failed: {exc}\n")
    print(f"Wrote {len(entries) - 1} worldgen entries to {args.output}")


if __name__ == "__main__":
    main()
