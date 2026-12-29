"""Reproduce the reviewed Regions tall-flower repair and inspect recorded server bindings."""
import argparse
from collections import Counter
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
import runpy
import tomllib
from zipfile import BadZipFile, ZipFile

ZIP = runpy.run_path(str(Path(__file__).with_name("max_hyacinth.py")))
PROVIDER = "regions_unexplored"
OLD_VERSION = "0.5.12+infinity.offset.hyacinth.1"
NEW_VERSION = "0.5.12+infinity.offset.hyacinth.flowers.2"
OLD_SHA = "f18fadeb244c59872b7cfa79fe3a45b697c99e90cea7ef257ce04f2a6bec628f"
NEW_SHA = "72877fe890bc00b0c0767c156b15118d8c3c98933ce3a375b3a84dd7ed72b711"
MANIFEST = "horizon-mod.toml"
CONFIGURED = f"{PROVIDER}:patch_tall_flowers"
PLACED = f"{PROVIDER}:tall_flowers"
FEATURE = f"data/{PROVIDER}/worldgen/feature/patch_tall_flowers.json"
PLACEMENT = f"data/{PROVIDER}/worldgen/placed_feature/tall_flowers.json"
FLOWERS = ("regions_unexplored:tassel", "regions_unexplored:day_lily", "regions_unexplored:meadow_sage",
           "minecraft:lilac", "minecraft:rose_bush", "minecraft:peony", "minecraft:lily_of_the_valley")
LOWER_AIR = {"type": "minecraft:block_predicate_filter", "predicate": {
    "type": "minecraft:matching_blocks", "blocks": "minecraft:air",
}}
FIELD_CHUNKS = ((9, 8), (9, 9), (10, 8), (10, 9))
FIELD_STATIONS = {(151, 159, 139): "minecraft:smithing_table",
                  (149, 159, 141): "minecraft:crafting_table"}
AIR = "minecraft:air"
UPPER_AIR = {"type": "minecraft:block_predicate_filter", "predicate": {
    "type": "minecraft:matching_block_tag", "tag": "minecraft:air", "offset": [0, 1, 0],
}}


def need(condition, message):
    if not condition:
        raise ValueError(message)


def block_state(flower):
    state = {"id": flower}
    if flower != FLOWERS[-1]:
        state["properties"] = {"half": "lower"}
    return state


def spread(radius):
    # 0ee5716 samples this symmetric zero-plateau form as nextInt(n+1) - nextInt(n+1).
    return {"type": "minecraft:trapezoid", "min": -radius, "max": radius, "plateau": 0}


def migrate(original):
    need(set(original) == {"type", "config"} and original["type"] == "minecraft:simple_random_selector",
         "Unexpected original tall-flower selector")
    config = original["config"]
    need(set(config) == {"features"} and len(config["features"]) == len(FLOWERS),
         "Unexpected tall-flower branch table")
    result = []
    for flower, branch in zip(FLOWERS, config["features"], strict=True):
        lily = flower == FLOWERS[-1]
        state = block_state(flower)
        patch = branch["feature"]["config"]
        # Check the whole legacy branch to avoid ignoring any unreviewed behavior.
        need(branch == {"placement": [], "feature": {
            "type": "minecraft:no_bonemeal_flower" if lily else "minecraft:random_patch",
            "config": {
                "tries": 96, "xz_spread": 7, "y_spread": 3,
                "feature": {"placement": [LOWER_AIR], "feature": {
                    "type": "minecraft:simple_block",
                    "config": {"to_place": {"type": "minecraft:simple_state_provider", "state": state}},
                }},
            },
        }}, f"Unexpected legacy tall-flower branch: {flower}")
        placement = [
            {"type": "minecraft:count", "count": patch["tries"]},
            {"type": "minecraft:offset", "x": spread(patch["xz_spread"]),
             "y": spread(patch["y_spread"]), "z": spread(patch["xz_spread"])},
            LOWER_AIR,
        ]
        if not lily:
            # Legacy SimpleBlock requires empty space above a double plant.
            # The native generic placement otherwise permits some replaceables.
            placement.append(UPPER_AIR)
        inner = {"feature": {"type": "minecraft:simple_block", "to_place": state}, "placement": placement}
        # Sequence executes this one placed patch without an extra nextInt(1).
        result.append({"feature": {"type": "minecraft:sequence", "features": [inner]}, "placement": []})
    return {"type": "minecraft:simple_random_selector", "features": result}


def build(original):
    ZIP["checked"](original, OLD_SHA, "Original Regions provider")
    with ZipFile(BytesIO(original)) as archive:
        text = archive.read(MANIFEST)
        manifest = tomllib.loads(text.decode())
        need((manifest["id"], manifest["version"]) == (PROVIDER, OLD_VERSION), "Wrong Regions manifest")
        need(json.loads(archive.read(PLACEMENT))["feature"] == CONFIGURED, "Wrong placed-feature reference")
        feature = migrate(json.loads(archive.read(FEATURE)))
        payload = (json.dumps(feature, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode()
        edits = {MANIFEST: ZIP["update_version"](text, OLD_VERSION, NEW_VERSION), FEATURE: payload}
        candidate = ZIP["rewrite"](archive, edits)
    try:
        return ZIP["checked"](candidate, NEW_SHA, "Reproduced Regions provider")
    except ValueError as error:
        raise ValueError(f"{error}. Run the exact rebuild with CPython 3.14 and zlib-ng 2.2.4.") from error


def read(path):
    return json.loads(path.read_bytes())


def decode(value):
    return json.loads(value) if isinstance(value, str) else value


def check_bound(candidate, cache, log, *, garden_home=None):
    digest = NEW_SHA
    if garden_home is not None:
        refs = runpy.run_path(str(Path(__file__).with_name("max_references.py")))
        digest = refs["SIGNED_REGIONS"]
        fixed = refs["garden_records"](garden_home)[FEATURE]
        with ZipFile(BytesIO(candidate)) as archive:
            need(migrate(json.loads(archive.read(FEATURE))) == fixed, "Wrong tall flower pack conversion")
    ZIP["checked"](candidate, digest, "Selected Regions provider")
    keys = re.findall(r"content from \d+ mod\(s\) in .*[/\\]mod-content[/\\]([a-f0-9]{16})$", log, re.M)
    need(set(keys) == {cache.name}, "Server log does not identify the supplied mod-content cache")
    need("Preparing level" in log and "[Server thread/INFO]: Done (" in log,
         "The dedicated server did not finish startup")
    shutdown = log.rfind("Stopping server")
    need(shutdown >= 0 and "Saving players" in log[shutdown:], "Expected a stopped dedicated server receipt")
    with ZipFile(BytesIO(candidate)) as archive:
        entries = (("features", CONFIGURED, FEATURE), ("placed_features", PLACED, PLACEMENT))
        for bundle, key, member in entries:
            actual = decode(read(cache / "worldgen" / f"{bundle}.json")[key])
            need(actual == json.loads(archive.read(member)), f"Bound {key} differs from the candidate")
            need(f"feature {key} cannot be placed:" not in log, f"Dedicated log still rejects {key}")
    biome = decode(read(cache / "worldgen/biomes.json")[f"{PROVIDER}:flower_fields"])
    need(any(PLACED in step for step in biome["features"]), "Flower Fields lost the placed-feature link")
    air = decode(read(cache / "worldgen/block_tags.json")["minecraft:air"])
    need(set(air["values"]) == {"minecraft:air", "minecraft:cave_air", "minecraft:void_air"},
         "The native upper-air tag has changed")
    return {"verified": True, "cache": cache.name, "configured": CONFIGURED, "placed": PLACED,
            "provider_sha256": digest}



def palette_state(value):
    if isinstance(value, str):
        return value, None
    name = value.get("id", value.get("", value.get("Name")))
    need(isinstance(name, str) and bool(name), "Invalid saved block state")
    props = value.get("properties", value.get("Properties", {}))
    return name, props.get("half")


def read_field_chunks(world, nbt):
    """Read block properties without losing the upper/lower palette distinction."""
    blocks, hashes = {}, {}
    for cx, cz in FIELD_CHUNKS:
        raw = nbt["chunk_at"](world, "minecraft:overworld", (cx, cz))
        root = nbt["_NBT"](raw).root()
        need(root.get("status", root.get("Status")) in {"full", "minecraft:full"}
             and (root["xPos"], root["zPos"]) == (cx, cz),
             f"Wrong or incomplete field chunk {(cx, cz)}")
        hashes[str((cx, cz))] = sha256(raw).hexdigest()
        sections = [section for section in root["sections"] if section["Y"] in (9, 10)]
        need(len(sections) == 2 and {section["Y"] for section in sections} == {9, 10},
             f"Missing or repeated field sections in chunk {(cx, cz)}")
        for section in sections:
            container = section["block_states"]
            states = [palette_state(value) for value in container["palette"]]
            # The existing decoder returns palette IDs without properties. Use
            # synthetic IDs to retain each palette index, then map back to states.
            indexed = dict(container, palette=[f"slot:{i}" for i in range(len(states))])
            indices = nbt["_palette"](indexed, biome=False)
            for i, index in enumerate(indices):
                position = (16 * cx + i % 16, 16 * section["Y"] + i // 256,
                            16 * cz + (i // 16) % 16)
                blocks[position] = states[int(index.removeprefix("slot:"))]
    return blocks, hashes


def check_beds(blocks):
    counts, under_glass, paired = Counter(), Counter(), Counter()
    stations = {}
    doubles, lily = set(FLOWERS[:-1]), FLOWERS[-1]
    for x in range(145, 176):
        for z in range(129, 160):
            location = (x, 159, z)
            lower, half = blocks[location]
            lower_soil = {"minecraft:grass_block"}
            if FIELD_STATIONS.get(location) == lower:
                # The workstation shades the grass beneath it on the reopened save.
                lower_soil.add("minecraft:dirt")
            need(blocks[(x, 158, z)][0] in lower_soil and blocks[(x, 163, z)][0] == "minecraft:grass_block",
                 f"Incorrect soil at {(x, z)}")
            need(blocks[(x, 165, z)] == ("minecraft:glass", None), f"Incorrect glass ceiling at {(x, z)}")
            upper = blocks[(x, 160, z)]
            if lower in doubles:
                # Saved default lower states may omit the half property.
                need(half in (None, "lower") and upper == (lower, "upper"),
                     f"Unpaired double flower at {location}")
                paired[str((x // 16, z // 16))] += 1
                counts[lower] += 1
            else:
                allowed = {AIR, lily}
                if location in FIELD_STATIONS:
                    allowed.add(FIELD_STATIONS[location])
                need(lower in allowed and half is None and upper == (AIR, None),
                     f"Unexpected open-bed block or upper half at {location}")
                if lower == lily:
                    counts[lily] += 1
                elif lower != AIR:
                    stations[str(location)] = lower
            covered, half = blocks[(x, 164, z)]
            need(covered in {AIR, lily} and half is None, f"Unexpected flower under glass at {(x, z)}")
            if covered == lily:
                under_glass[lily] += 1
    need(counts.keys() == set(FLOWERS), "Expected all seven reviewed flower types in the open bed")
    need(paired.keys() == {str(chunk) for chunk in FIELD_CHUNKS}, "Expected paired flowers in all four chunks")
    need(under_glass[lily] > 0, "Expected lily of the valley under glass")
    return {"open": dict(counts), "under_glass": dict(under_glass), "paired": paired.total(),
            "paired_per_chunk": dict(paired), "stations": stations}


def check_field(world, log):
    shutdown = log.rfind("Stopping server")
    world_marker = f"Saving chunks for level 'ServerLevel[{world.name}]'/minecraft:overworld"
    need(shutdown >= 0 and world_marker in log[shutdown:], "No final Overworld save for the supplied field")
    chunks = Path(__file__).resolve().parents[1] / "integrations/materials/horizon_chunks.py"
    blocks, hashes = read_field_chunks(world, runpy.run_path(str(chunks)))
    return {"world": world.name, "chunk_sha256": hashes, **check_beds(blocks)}

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    assemble = actions.add_parser("build", help="Build the pinned candidate without replacing existing output")
    assemble.add_argument("--input", type=Path, required=True, help="Original Regions archive from Max 119.8.4")
    assemble.add_argument("--output", type=Path, required=True, help="New candidate .hmod")
    verify = actions.add_parser("check", help="Check the installed candidate, bound bundles and dedicated log")
    verify.add_argument("--input", type=Path, required=True, help="Installed candidate Regions .hmod")
    verify.add_argument("--cache", type=Path, required=True, help="Resolved mod-content hash directory")
    verify.add_argument("--log", type=Path, required=True)
    verify.add_argument("--world", type=Path, help="Optional stopped MaxFlowers fixture world")
    args = parser.parse_args(argv)
    try:
        source = args.input.read_bytes()
        if args.action == "build":
            candidate = build(source)
            with args.output.open("xb") as output:
                output.write(candidate)
            result = {"output": str(args.output), "sha256": NEW_SHA}
        else:
            log = args.log.read_text(encoding="utf-8-sig")
            result = check_bound(source, args.cache, log)
            if args.world is not None:
                result["field"] = check_field(args.world, log)
    except (KeyError, OSError, TypeError, ValueError, BadZipFile) as error:
        parser.exit(1, f"Tall Flowers verification failed: {error}\n")
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
