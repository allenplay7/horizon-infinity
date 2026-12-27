"""Compare matching, fully generated areas from two closed Workshop worlds."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZipFile

from horizon_chunks import chunks, decode, world_seed, world_packs


AREAS = {"overworld": (3, 34), "the_nether": (-41, 57), "the_end": (-3, -3)}
HEIGHTS = {"overworld": range(-4, 20), "the_nether": range(16), "the_end": range(24)}


def packs(world):
    names = world_packs(world)
    paths = {f"file/{p.name}": p for p in (world / "datapacks").glob("*.zip")}
    if len(paths) != 13 or len(names) != 14 or names[0] != "vanilla" or set(names[1:]) != paths.keys():
        raise ValueError("expected vanilla and exactly 13 active world ZIPs")
    return [(name, sha256(paths[name].read_bytes()).hexdigest()) for name in names[1:]]


def sample(world, dimension):
    x, z = AREAS[dimension]
    expected = {(x + dx, z + dz) for dx in range(7) for dz in range(7)}
    slots = {key: raw for key, raw in chunks(world, dimension) if key in expected}
    if slots.keys() != expected:
        raise ValueError(f"{dimension} has missing sample chunks: {sorted(expected - slots.keys())[:5]}")
    for key in sorted(expected):
        data = decode(slots.pop(key))
        if data is None or data[:2] != key or set(data[2]) != set(HEIGHTS[dimension]):
            raise ValueError(f"{dimension} chunk {key} has incomplete or misplaced terrain")
        for y in HEIGHTS[dimension]:
            yield key[0], y, key[1], data[2][y]


def ore(name):
    return name.endswith("_ore") or name == "minecraft:ancient_debris"


def compare(left, right):
    counts = Counter()
    changes = Counter()
    biomes = set()
    ores = [Counter(), Counter()]
    examples = {}
    for a, b in zip(left, right, strict=True):
        x, y, z, solo = a
        if a[:3] != b[:3]:
            raise ValueError("section coordinate mismatch")
        server = b[3]
        counts["positions"] += 4096
        biomes.update(solo["biomes"])
        biomes.update(server["biomes"])
        for index, values in enumerate((solo, server)):
            for name, n in Counter(values["block_states"]).items():
                if ore(name):
                    ores[index][name] += n
        for key in ("biomes", "block_states"):
            if solo[key] == server[key]:
                continue
            for i, (first, second) in enumerate(zip(solo[key], server[key], strict=True)):
                if first == second:
                    continue
                counts[key] += 1
                if key == "block_states" and (ore(first) or ore(second)):
                    counts["ore"] += 1
                pair = f"{key}: {first} -> {second}"
                changes[pair] += 1
                examples.setdefault(pair, [16*x + i%16, 16*y + i//256, 16*z + (i//16)%16])
    return {
        "positions": counts["positions"], "biomes_seen": sorted(biomes),
        "biome_differences": counts["biomes"], "block_id_differences": counts["block_states"],
        "ore_differences": counts["ore"], "changes": dict(sorted(changes.items())),
        "examples": dict(sorted(examples.items())),
        "solo_ores": dict(sorted(ores[0].items())), "server_ores": dict(sorted(ores[1].items())),
    }


def gem_evidence(overlay, dimension, area):
    '''Count matching output blocks for each of the overlay's ore definitions.'''
    prefix = f"data/silentgems/worldgen/feature/{dimension}/"
    expected = {"overworld": 11, "the_nether": 8, "the_end": 9}
    found = {}
    used = set()
    for entry in overlay.infolist():
        name = entry.filename
        if not name.startswith(prefix) or not name.endswith(".json"):
            continue
        feature = json.loads(overlay.read(entry))
        states = {t["state"] for t in feature["targets"]}
        if (feature["type"] != "minecraft:ore" or not states or used & states
                or any(not s.startswith("silentgems:") or not ore(s) for s in states)):
            raise ValueError("ambiguous ore definition: " + name)
        used.update(states)
        found[name[len(prefix):-5]] = [
            sum(area[key].get(s, 0) for s in states) for key in ("solo_ores", "server_ores")
        ]
    if len(found) != expected[dimension]:
        raise ValueError("unexpected Silent's Gems feature count")
    return dict(sorted(found.items()))


def survey(solo, server):
    if solo.samefile(server):
        raise ValueError("supply two different worlds")
    seed = world_seed(solo)
    if seed != world_seed(server):
        raise ValueError("world seeds differ")
    enabled = packs(solo)
    if enabled != packs(server):
        raise ValueError("enabled world ZIPs, order or bytes differ")
    dimensions = {}
    for dimension, start in AREAS.items():
        result = compare(sample(solo, dimension), sample(server, dimension))
        with ZipFile(solo / "datapacks/zzz_infinity_features.zip") as overlay:
            result["gem_targets_solo_server"] = gem_evidence(overlay, dimension, result)
        dimensions[dimension] = {"first_chunk": list(start), "chunks": 49, **result}
    return {"seed": seed, "world_packs_in_order": enabled, "dimensions": dimensions}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("solo", type=Path)
    parser.add_argument("server", type=Path)
    args = parser.parse_args()
    result = survey(args.solo, args.server)
    print(json.dumps(result, indent=2))
    if any(area["changes"] or any(min(n) == 0 for n in area["gem_targets_solo_server"].values())
           for area in result["dimensions"].values()):
        raise SystemExit(1)
