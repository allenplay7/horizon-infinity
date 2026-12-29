"""Reproduce and verify the isolated 0.1.8 World Registrations feature trial.

The builder reads only the seven digest-locked entries from a caller-supplied
vanilla JAR. It emits new compatibility wrappers pointing into stock Horizon
and never extracts or stores vanilla source files.
"""
from argparse import ArgumentParser
from copy import copy
import hashlib
from io import BytesIO
import json
from pathlib import Path
import runpy
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

PROVIDER_17 = "7b461a7023b0e48bae3f65daffe122567b05f859f45e1a3f1b34ca052325f167"
TRIAL_18 = "cb6860b04a28a0bf460ae2dd06f09e885668fe8beee42d359960a030b722e186"
SIGNED_RS = "3b3819935dbcc8e66c290b725deda7b0db0ff48d633905b6c79a8d80739c9a1b"
PREFIX = "data/infinity_local_world_registrations/datapacks/silent_gems_features/"
RS = "data/repurposed_structures/worldgen/"
VANILLA = "data/minecraft/worldgen/"
CASES = {
    "brown_mushroom": (96, "ec2b89257ca12e23d4ce2901239491324454302e83693a3e2be032852e294b8a",
                       {"brown_mushroom_normal": None}),
    "red_mushroom": (96, "a82af090ef36c0caf652ab2d3186320f2521ee45a717fbf5e918b7c894f5dcc4",
                     {"red_mushroom_normal": None}),
    "dead_bush": (4, "6b46e97accf6a055b7619f22e63bea06dd512121227347a63327b6837adfe99d",
                  {"patch_dead_bush": None, "dense_dead_bush": 8}),
    "crimson_roots": (96, "bcd0f0775c83656c9eabf5978b8713ff7e67aa80deb3ae52640219173172e727",
                      {"patch_crimson_roots": 5}),
    "taiga_grass": (32, "3516a1efc8fe15523ef0e2d5a78dc2a360bdec7b4b54a942db8f68fbbce7b0e8",
                    {"patch_grass_taiga": 7}),
    "large_fern": (96, "9ef07c1359f7d4283207c5b869d00b737f5a7dbc68e9bc00acf303101b760d21",
                    {"patch_large_fern": None}),
    "cactus": (10, "00021e27b0d6cd5b0dbacdbbc1554476524351b148d8d4f4e8dba7693eb78629",
                {"patch_cactus_decorated": None}),
}
AIR = {"type": "minecraft:matching_blocks", "blocks": "minecraft:air"}
UPPER_AIR = {"type": "minecraft:matching_block_tag", "tag": "minecraft:air", "offset": [0, 1, 0]}
MAX_MEMBER_BYTES = 65_536
MANIFEST = "horizon-mod.toml"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def json_file(directory, name):
    """Read an expected regular data file from the external prepared directory."""
    path = directory / name
    require(not directory.is_symlink() and not directory.is_junction()
            and not path.is_symlink() and not path.is_junction() and path.is_file(),
            f"Missing or invalid prepared feature {name}")
    with path.open("rb") as stream:
        data = stream.read(MAX_MEMBER_BYTES + 1)
    require(len(data) <= MAX_MEMBER_BYTES, f"Oversized prepared feature {name}")
    return json.loads(data)


def read_pinned_vanilla(vanilla, name, expected):
    """A compatible cached JAR must supply the exact 1.21.1 member bytes."""
    path = VANILLA + f"configured_feature/patch_{name}.json"
    matches = [member for member in vanilla.infolist() if member.filename == path]
    require(len(matches) == 1, f"Missing or duplicate vanilla source patch {name}")
    require(matches[0].file_size <= MAX_MEMBER_BYTES, f"Oversized vanilla source patch {name}")
    with vanilla.open(matches[0]) as stream:
        data = stream.read(MAX_MEMBER_BYTES + 1)
    require(len(data) <= MAX_MEMBER_BYTES and digest(data) == expected,
            f"Unexpected pinned 1.21.1 source patch {name}")
    return json.loads(data)


def state(raw):
    if isinstance(raw, str):
        return {"id": raw}
    answer = {"id": raw.get("id", raw.get("Name"))}
    if "properties" in raw or "Properties" in raw:
        answer["properties"] = raw.get("properties", raw.get("Properties"))
    return answer


def legacy_provider(raw):
    if raw["type"] == "minecraft:simple_state_provider" and set(raw) == {"type", "state"}:
        return state(raw["state"])
    require(raw["type"] == "minecraft:weighted_state_provider" and set(raw) == {"type", "entries"},
          "Unexpected legacy state provider")
    return {"type": "minecraft:weighted", "entries": [
        {"data": state(entry["data"]), "weight": entry["weight"]} for entry in raw["entries"]
    ]}


def new_provider(raw):
    if raw.get("type") == "minecraft:weighted":
        return {"type": raw["type"], "entries": [
            {"data": state(entry["data"]), "weight": entry["weight"]} for entry in raw["entries"]
        ]}
    return state(raw)


def spread(radius):
    return {"type": "minecraft:trapezoid", "min": -radius, "max": radius, "plateau": 0}


def filter_at(predicate):
    return {"type": "minecraft:block_predicate_filter", "predicate": predicate}


def cactus_child(old):
    # The modern cactus has a flower layer. Recreate only the audited old
    # single-column mechanics using stock vanilla block/codec identifiers.
    cactus = {"id": "minecraft:cactus", "properties": {"age": "0"}}
    height = {"type": "minecraft:biased_to_bottom", "min_inclusive": 1, "max_inclusive": 3}
    original_cactus = {"Name": cactus["id"], "Properties": cactus["properties"]}
    legacy_column = {"type": "minecraft:block_column", "config": {
        "direction": "up", "prioritize_tip": False, "allowed_placement": AIR,
        "layers": [{"height": height, "provider": {"type": "minecraft:simple_state_provider",
                                                   "state": original_cactus}}],
    }}
    legacy_survival = {"type": "minecraft:all_of", "predicates": [
        AIR, {"type": "minecraft:would_survive", "state": original_cactus},
    ]}
    require(old == {"feature": legacy_column, "placement": [filter_at(legacy_survival)]},
          "Unexpected cactus column or survival predicate")
    child = {"type": "minecraft:block_column", "direction": "up", "prioritize_tip": False,
             "allowed_placement": AIR, "layers": [{"height": height, "provider": cactus}]}
    survival = {"type": "minecraft:all_of", "predicates": [
        AIR, {"type": "minecraft:would_survive", "state": cactus},
    ]}
    return child, [filter_at(survival)]


def wrapper(name, old, prepared):
    tries = CASES[name][0]
    require(set(old) == {"type", "config"} and old["type"] == "minecraft:random_patch", f"Wrong patch type {name}")
    config = old["config"]
    require(set(config) == {"tries", "xz_spread", "y_spread", "feature"}
          and (config["tries"], config["xz_spread"], config["y_spread"]) == (tries, 7, 3),
          f"Wrong patch parameters for {name}")
    inner = config["feature"]
    placement = [{"type": "minecraft:count", "count": tries},
                 {"type": "minecraft:offset", "x": spread(7), "y": spread(3), "z": spread(7)}]
    if name == "cactus":
        child, filters = cactus_child(inner)
    else:
        modern = json_file(prepared, f"{name}.json")
        feature = inner["feature"]
        require(set(inner) == {"feature", "placement"} and inner["placement"] == [filter_at(AIR)]
              and set(feature) == {"type", "config"} and feature["type"] == "minecraft:simple_block"
              and set(feature["config"]) == {"to_place"}
              and modern["type"] == "minecraft:simple_block"
              and set(modern) == {"type", "to_place"}
              and legacy_provider(feature["config"]["to_place"]) == new_provider(modern["to_place"]),
              f"Stock child does not match legacy patch child: {name}")
        child = f"minecraft:{name}"
        filters = [filter_at(AIR)]
        if name == "large_fern":
            filters.append(filter_at(UPPER_AIR))
    return {"type": "minecraft:overlay", "features": [
        {"feature": child, "placement": placement + filters},
    ]}


def encoded(document):
    return (json.dumps(document, indent=2, sort_keys=True) + "\n").encode()


def expected_members():
    configured = (RS + f"feature/vanilla_compat/patch_{name}.json" for name in CASES)
    placed = (RS + f"placed_feature/{name}.json" for _, _, records in CASES.values() for name in records)
    return {PREFIX + path for path in (*configured, *placed)}


def records(vanilla, rs, prepared):
    files = {}
    for name, (_, expected, placed_names) in CASES.items():
        original = read_pinned_vanilla(vanilla, name, expected)
        derived_name = "vanilla_compat/patch_" + name
        configured = RS + f"feature/{derived_name}.json"
        require(configured not in rs.namelist(), f"Collision for {derived_name}")
        files[PREFIX + configured] = encoded(wrapper(name, original, prepared))
        for placed, count in placed_names.items():
            path = RS + f"placed_feature/{placed}.json"
            old = json.loads(rs.read(path))
            target = f"minecraft:patch_{name}"
            require(old == {"feature": target, "placement": [] if count is None else [
                {"count": count, "type": "minecraft:count"},
            ]}, f"Changed signed RS placed input: {placed}")
            files[PREFIX + path] = encoded({**old, "feature": f"repurposed_structures:{derived_name}"})
    return files


def bump_version(raw):
    before = b'version = "0.1.7"'
    require(raw.count(before) == 1, "Wrong baseline manifest version")
    return raw.replace(before, b'version = "0.1.8"', 1)


def pack(baseline, files):
    stream = BytesIO()
    compressor = runpy.run_path(str(Path(__file__).with_name("locked_compression.py")))["locked_compression"]
    with compressor(), ZipFile(BytesIO(baseline)) as original, ZipFile(stream, "w") as candidate:
        names = original.namelist()
        require(len(set(names)) == len(names) and not set(names).intersection(files),
                "Unexpected base member set or collision")
        for member in original.infolist():
            raw = original.read(member)
            if member.filename == MANIFEST:
                raw = bump_version(raw)
            candidate.writestr(copy(member), raw)
        for name, data in sorted(files.items()):
            member = ZipInfo(name, date_time=(2026, 12, 29, 0, 0, 0))
            member.compress_type = ZIP_DEFLATED
            member.external_attr = 0o100644 << 16
            candidate.writestr(member, data)
    return stream.getvalue()


def verify_trial(baseline, candidate):
    """Verify the archived trial identity, exact scope, and inherited contents."""
    require(digest(baseline) == PROVIDER_17, "Expected exact Apiary World Registrations 0.1.7")
    require(digest(candidate) == TRIAL_18, "Unexpected 0.1.8 trial digest")
    with ZipFile(BytesIO(baseline)) as original, ZipFile(BytesIO(candidate)) as modified:
        before, after = set(original.namelist()), set(modified.namelist())
        require(len(after) == len(modified.namelist()) and after == before | expected_members()
                and not before.intersection(expected_members()), "Unexpected 0.1.8 archive members")
        require(modified.read(MANIFEST) == bump_version(original.read(MANIFEST)), "Changed trial manifest")
        require(all(modified.read(name) == original.read(name) for name in before - {MANIFEST}),
                "Changed inherited World Registrations member")
        require(modified.testzip() is None, "Corrupt 0.1.8 trial member")


def build_trial(baseline, signed_rs, vanilla, prepared):
    require(digest(baseline) == PROVIDER_17, "Expected exact Apiary World Registrations 0.1.7")
    require(digest(signed_rs) == SIGNED_RS, "Expected signed Repurposed Structures 0.1.11")
    with ZipFile(BytesIO(signed_rs)) as rs:
        payload = pack(baseline, records(vanilla, rs, prepared))
    if digest(payload) != TRIAL_18:
        raise ValueError("Trial output digest differs. Use matching CPython 3.14 and zlib-ng 2.2.4.")
    verify_trial(baseline, payload)
    return payload


def main():
    parser = ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    build = modes.add_parser("build", help="Reproduce the isolated trial offline")
    build.add_argument("--baseline", required=True, type=Path, help="Exact Apiary 0.1.7 HMOD")
    build.add_argument("--rs", required=True, type=Path, help="Signed Repurposed Structures 0.1.11 HMOD")
    build.add_argument("--vanilla", required=True, type=Path, help="Local vanilla JAR with the seven pinned inputs")
    build.add_argument("--prepared", required=True, type=Path, help="Prepared Horizon worldgen/feature directory")
    build.add_argument("--output", required=True, type=Path, help="New output path for the trial HMOD")
    verify = modes.add_parser("verify", help="Check the exact isolated trial against the 0.1.7 baseline")
    verify.add_argument("--baseline", required=True, type=Path)
    verify.add_argument("--candidate", required=True, type=Path)
    args = parser.parse_args()
    baseline = args.baseline.read_bytes()
    if args.mode == "build":
        with ZipFile(args.vanilla) as vanilla:
            payload = build_trial(baseline, args.rs.read_bytes(), vanilla, args.prepared)
        with args.output.open("xb") as stream:
            stream.write(payload)
    else:
        verify_trial(baseline, args.candidate.read_bytes())
    print(f"Verified isolated World Registrations 0.1.8 trial SHA-256 {TRIAL_18}")


if __name__ == "__main__":
    main()
