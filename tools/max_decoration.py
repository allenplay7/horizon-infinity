"""Verify recorded automatic decoration in a controlled Flat Flower Fields world."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
import runpy

HERE = Path(__file__).resolve().parent
DIMENSION = "minecraft:overworld"
BIOME = "regions_unexplored:flower_fields"
MARKERS = {"regions_unexplored:tassel", "regions_unexplored:day_lily", "regions_unexplored:meadow_sage"}
DOUBLES = MARKERS | {"minecraft:lilac", "minecraft:rose_bush", "minecraft:peony"}
LILY = "minecraft:lily_of_the_valley"
FLOWERS = DOUBLES | {LILY}
ARTIFICIAL = re.compile(r'\b(?:logged in with entity id|changed the block at|placed ".+" at|'
                        r'failed to place feature|successfully filled|filled \d+ blocks|'
                        r'cloned \d+ blocks|biome set)\b', re.I)


def need(condition, message):
    if not condition:
        raise ValueError(message)


def check_log(world_name, log):
    shutdown = log.rfind("Stopping server")
    saved = f"Saving chunks for level 'ServerLevel[{world_name}]'/{DIMENSION}"
    need(f'Preparing level "{world_name}"' in log and shutdown >= 0 and saved in log[shutdown:],
         "Expected a clean dedicated startup and final Overworld save for this fixture")
    need(ARTIFICIAL.search(log) is None, "The recorded session contains a guest join or assisted placement")


def world_settings(world, nbt):
    source = world / "data/minecraft/world_gen_settings.dat"
    root = nbt["_NBT"](nbt["_inflate"](nbt["_read_bounded"](source), 1)).root()["data"]
    generator = root["dimensions"][DIMENSION]["generator"]
    settings = generator["settings"]
    need(generator["type"] == "minecraft:flat" and isinstance(settings, dict)
         and settings["biome"] == BIOME and settings["features"] in (True, 1),
         "Expected a fixed Flower Fields flat world with biome decoration enabled")
    need(nbt["world_packs"](world) == ["vanilla"], "Unexpected world datapack in the controlled fixture")
    need(type(root["seed"]) is int, "Missing world seed")
    return root["seed"], generator


def flower_cells(raw, sections, cx, cz, nbt, palette_state):
    found = {}
    for section in nbt["_NBT"](raw).root()["sections"]:
        height = section["Y"]
        container = section.get("block_states")
        if container is None:
            continue
        palette = [palette_state(state) for state in container["palette"]]
        if not any(name in FLOWERS for name, _ in palette):
            continue
        indexed = dict(container, palette=[f"slot:{i}" for i in range(len(palette))])
        indices = nbt["_palette"](indexed, biome=False)
        biomes = sections[height]["biomes"]
        for i, ref in enumerate(indices):
            name, half = palette[int(ref.removeprefix("slot:"))]
            if name in FLOWERS:
                position = (16 * cx + i % 16, 16 * height + i // 256, 16 * cz + i // 16 % 16)
                found[position] = (name, half, biomes[i])
    return found


def count_flowers(cells):
    pairs, singles, invalid = Counter(), Counter(), Counter()
    examples = {}
    for position, (name, half, biome) in cells.items():
        if biome != BIOME:
            continue
        x, y, z = position
        if name == LILY:
            if half is None:
                singles[name] += 1
                examples.setdefault(name, {"position": position, "biome": biome})
            else:
                invalid["single_with_half"] += 1
        elif half == "upper":
            lower = cells.get((x, y - 1, z))
            if lower not in ((name, None, BIOME), (name, "lower", BIOME)):
                invalid["unmatched_upper"] += 1
        elif half in (None, "lower") and cells.get((x, y + 1, z)) == (name, "upper", BIOME):
            pairs[name] += 1
            examples.setdefault(name, {"lower": position, "upper": (x, y + 1, z), "biome": biome})
        else:
            invalid["unmatched_lower"] += 1
    return pairs, singles, invalid, examples


def scan(world, limit, nbt, palette_state):
    pair_totals, single_totals, bad = Counter(), Counter(), Counter()
    examples, sample_hashes = {}, {}
    full_chunks, flower_chunks, marker_chunks = 0, 0, 0
    for point, raw in nbt["chunks"](world, DIMENSION):
        decoded = nbt["decode"](raw)
        if decoded is None:
            continue
        cx, cz, sections = decoded
        need((cx, cz) == point, "Saved chunk coordinates do not match its region slot")
        full_chunks += 1
        if any(BIOME in section["biomes"] for section in sections.values()):
            flower_chunks += 1
            cells = flower_cells(raw, sections, cx, cz, nbt, palette_state)
            pairs, singles, invalid, samples = count_flowers(cells)
            pair_totals.update(pairs)
            single_totals.update(singles)
            bad.update(invalid)
            marker_chunks += bool(MARKERS & pairs.keys())
            if samples.keys() - examples.keys():
                sample_hashes[str(point)] = sha256(raw).hexdigest()
                for flower, sample in samples.items():
                    examples.setdefault(flower, dict(sample, chunk=point))
        if full_chunks >= limit:
            break
    need(full_chunks > 0 and full_chunks == flower_chunks, "Incomplete controlled Flower Fields biome evidence")
    need(pair_totals.keys() == DOUBLES and single_totals.keys() == {LILY},
         "Expected all seven naturally decorated flower types")
    need(not bad, f"Found invalid or cross-biome flower halves: {dict(bad)}")
    return {"full_chunks": full_chunks, "flower_fields_chunks": flower_chunks,
            "marker_chunks": marker_chunks, "paired_flowers": dict(pair_totals), "single_flowers": dict(single_totals),
            "paired_total": pair_totals.total(), "invalid_halves": bad.total(),
            "examples": examples, "sample_chunk_sha256": sample_hashes}


def verify(world, profile, log_path, prior_paths, jars, limit):
    checker = runpy.run_path(str(HERE / "max_registered.py"))
    tall = runpy.run_path(str(HERE / "max_tall_flowers.py"))
    nbt = runpy.run_path(str(HERE.parents[0] / "integrations/materials/horizon_chunks.py"))
    log_hashes = []
    log = None
    for path in (*prior_paths, log_path):
        raw = path.read_bytes()
        log = raw.decode("utf-8-sig")
        check_log(world.name, log)
        log_hashes.append(sha256(raw).hexdigest())
    tab = checker["TAB"]
    lock = tab["metadata"]("flowers")
    checker["check_overrides"](profile, lock)
    server = checker["check_server"](profile, tab["pins"]("flowers"), world.parent, log,
                                    target="flowers", server_jars=jars)
    seed, generator = world_settings(world, nbt)
    scan_result = scan(world, limit, nbt, tall["palette_state"])
    return {"verified": True, "target": "flowers", "version": lock["version"], "pack_sha256": lock["sha256"],
            "sdk": lock["sdk"], "provider_sha256": server["tall_flowers"]["provider_sha256"],
            "world": world.name, "seed": seed, "generator": generator, "biome": BIOME,
            "session_log_sha256": log_hashes, "server": server, **scan_result}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--decorated-world", type=Path, required=True, help="Stopped isolated controlled Flat world")
    parser.add_argument("--profile", type=Path, required=True, help="Reviewed Flowers import's home folder")
    parser.add_argument("--log", type=Path, required=True, help="Final dedicated server log")
    parser.add_argument("--prior-log", type=Path, action="append", default=[], help="Earlier stopped log for this world")
    parser.add_argument("--jars", type=Path, required=True, help="Dedicated server's external JAR store")
    parser.add_argument("--limit", type=int, default=512, help="Max full chunks to decode")
    args = parser.parse_args(argv)
    try:
        need(args.limit > 0, "Limit must be positive")
        result = verify(args.decorated_world, args.profile, args.log, args.prior_log, args.jars, args.limit)
    except (OSError, KeyError, TypeError, ValueError) as error:
        parser.exit(1, f"Flower Fields verification failed: {error}\n")
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
