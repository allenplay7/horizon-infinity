"""Build the optional Horizon Infinity materials content package."""
import argparse
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import tomllib
from zipfile import BadZipFile, ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[2]
ADDON = Path(__file__).resolve().parent
ID = "infinity_materials"
VERSION = "0.1.0"
ARCHIVE = f"{ID}-{VERSION}.hmod"
SILVER = f"{ID}:silver_ingot"


@dataclass(frozen=True)
class Vein:
    size: int
    attempts: int
    min_y: int
    max_y: int
    air_discard: float


VEINS = {
    "fluorite": Vein(5, 2, -48, 24, 0.25),
    "lead": Vein(5, 2, -48, 16, 0.35),
    "osmium": Vein(6, 4, -56, 40, 0.20),
    "tin": Vein(5, 3, -24, 64, 0.15),
    "uranium": Vein(4, 1, -60, -16, 0.65),
}

MANIFEST = f'''id = "{ID}"
name = "Horizon Infinity Materials"
version = "{VERSION}"
description = "Optional material tags, Mekanism ore generation, and an obtainable silver ingot."
authors = ["Horizon Infinity contributors"]
api = "0.2"
side = "both"
capabilities = ["registries"]

[dependencies]
mekanism = "=0.4.0+hz.0342a42"

[incompatible]
mekanism_horizon = "*"
'''


def ore_ids(material):
    return [f"mekanism:{prefix}{material}_ore" for prefix in ("", "deepslate_")]


def feature_id(material):
    return f"{ID}:ore/{material}"


def solid_targets(material):
    return [
        {"target": {"predicate_type": "minecraft:tag_match", "tag": f"minecraft:{rock}_ore_replaceables"},
         "state": block_id}
        for rock, block_id in zip(("stone", "deepslate"), ore_ids(material), strict=True)
    ]


ATM_VERSION = "0.1.1-atm8.8"
ATM_ARCHIVE = f"{ID}-{ATM_VERSION}.hmod"


def atm_placements(data):
    settings = json.loads((ROOT / "database/atm-settings.json").read_bytes())
    world = settings["packages"]["mekanism"]["atm_values"]["overrides/config/Mekanism/world.toml"]
    features = data[f"data/{ID}/neoforge/biome_modifier/mekanism_ores.json"]["features"]
    features.clear()
    for material in VEINS:
        group = world[material]
        if not group["shouldGenerate"]:
            continue
        for band, vein in sorted(group.items()):
            if band == "shouldGenerate" or not vein["shouldGenerate"]:
                continue
            key = f"{material}/{band}"
            height = {"type": "minecraft:" + vein["shape"].lower()}
            if vein["shape"] == "TRAPEZOID":
                height["plateau"] = vein["plateau"]
            elif vein["shape"] != "UNIFORM":
                raise ValueError("unknown height distribution")
            for source, target in (("minInclusive", "min_inclusive"), ("maxInclusive", "max_inclusive")):
                anchor = vein[source]
                if anchor["type"] not in ("ABSOLUTE", "ABOVE_BOTTOM", "BELOW_TOP"):
                    raise ValueError("unknown vertical anchor")
                height[target] = {anchor["type"].lower(): anchor["value"]}
            features.append(feature_id(key))
            data[f"data/{ID}/worldgen/feature/ore/{key}.json"] = {
                "type": "minecraft:ore", "size": vein["maxVeinSize"],
                "discard_chance_on_air_exposure": vein["discardChanceOnAirExposure"],
                "targets": solid_targets(material),
            }
            data[f"data/{ID}/worldgen/placed_feature/ore/{key}.json"] = {
                "feature": feature_id(key),
                "placement": [
                    {"type": "minecraft:count", "count": vein["perChunk"]},
                    {"type": "minecraft:in_square"},
                    {"type": "minecraft:height_range", "height": height},
                    {"type": "minecraft:biome"},
                ],
            }


def package_entries(atm=False):
    entries = {"horizon-mod.toml": MANIFEST.encode()}
    data = {
        f"assets/{ID}/items/silver_ingot.json": {
            "model": {"type": "minecraft:model", "model": "minecraft:item/iron_ingot"},
        },
        f"assets/{ID}/lang/en_us.json": {f"item.{ID}.silver_ingot": "Silver Ingot"},
        f"data/{ID}/horizon/item/silver_ingot.json": {"template": "minecraft:iron_ingot"},
        f"data/{ID}/recipe/silver_ingot.json": {
            "type": "minecraft:crafting_shapeless",
            "category": "misc",
            "ingredients": ["minecraft:iron_ingot", "minecraft:iron_ingot", "minecraft:gold_ingot"],
            "result": {"count": 1, "id": SILVER},
        },
        "data/c/tags/item/ingots/silver.json": {"replace": False, "values": [SILVER]},
        f"data/{ID}/neoforge/biome_modifier/mekanism_ores.json": {
            "type": "neoforge:add_features",
            "biomes": "#minecraft:is_overworld",
            "features": [feature_id(material) for material in VEINS],
            "step": "underground_ores",
        },
    }
    for material, vein in VEINS.items():
        for registry in ("block", "item"):
            data[f"data/c/tags/{registry}/ores/{material}.json"] = {
                "replace": False, "values": ore_ids(material),
            }
        if atm:
            continue
        data[f"data/{ID}/worldgen/feature/ore/{material}.json"] = {
            "type": "minecraft:ore",
            "size": vein.size,
            "discard_chance_on_air_exposure": vein.air_discard,
            "targets": solid_targets(material),
        }
        data[f"data/{ID}/worldgen/placed_feature/ore/{material}.json"] = {
            "feature": feature_id(material),
            "placement": [
                {"type": "minecraft:count", "count": vein.attempts},
                {"type": "minecraft:in_square"},
                {"type": "minecraft:height_range", "height": {
                    "type": "minecraft:uniform",
                    "min_inclusive": {"absolute": vein.min_y},
                    "max_inclusive": {"absolute": vein.max_y},
                }},
                {"type": "minecraft:biome"},
            ],
        }
    if atm:
        atm_placements(data)
        entries["horizon-mod.toml"] = MANIFEST.replace(f'version = "{VERSION}"', f'version = "{ATM_VERSION}"').encode()
    entries.update({
        name: (json.dumps(doc, indent=2, sort_keys=True) + "\n").encode()
        for name, doc in data.items()
    })
    return entries


def verify_materials(mekanism, miner):
    package_names = set(mekanism.namelist())
    for material in VEINS:
        for ore in ore_ids(material):
            path = ore.partition(":")[2]
            block_name = f"data/mekanism/horizon/block/{path}.json"
            item_model = f"assets/mekanism/items/{path}.json"
            loot_table = f"data/mekanism/loot_table/blocks/{path}.json"
            if not {block_name, item_model, loot_table} <= package_names:
                raise ValueError(f"missing Mekanism block, item model, or loot table for {ore}")
            block = json.loads(mekanism.read(block_name))
            if block.get("item") is False:
                raise ValueError(f"{ore} has no default block item")
        recipe = json.loads(miner.read(
            f"data/infinity_nexus_miner/recipe/miner/mekanism/{material}_ore.json"
        ))
        if recipe["ingredient"] != f"#c:ores/{material}":
            raise ValueError(f"miner recipe no longer expects #c:ores/{material}")
        output_namespace, _, output_id = recipe["output"]["id"].partition(":")
        if output_namespace != "mekanism" or f"data/mekanism/horizon/item/{output_id}.json" not in package_names:
            raise ValueError(f"unrecognized Mekanism output for {material}")


def verify_profile(paths, pins, atm=False):
    found = set()
    providers = {}
    outputs = package_entries(atm)
    ore_states = {ore for material in VEINS for ore in ore_ids(material)}
    for path in sorted(set(paths)):
        with ZipFile(path) as archive:
            manifest = tomllib.loads(archive.read("horizon-mod.toml").decode())
            mod_id = manifest["id"]
            if mod_id not in pins or mod_id in found:
                raise ValueError(f"unexpected or duplicate mod {mod_id!r}")
            pin = pins[mod_id]
            with path.open("rb") as handle:
                digest = hashlib.file_digest(handle, "sha256").hexdigest()
            if digest != pin["sha256"] or manifest["version"] != pin["version"]:
                raise ValueError(f"{mod_id} differs from its lockfile")
            found.add(mod_id)
            names = set(archive.namelist())
            overlap = (names & outputs.keys()) - {"horizon-mod.toml"}
            if overlap:
                raise ValueError(f"{mod_id} already provides {', '.join(sorted(overlap))}")
            for name in names:
                if not name.startswith("data/") or not name.endswith(".json"):
                    continue
                if "/worldgen/" not in name and "/biome_modifier/" not in name:
                    continue
                body = archive.read(name).decode()
                if any(f'"{ore}"' in body for ore in ore_states):
                    raise ValueError(f"{mod_id} already uses a Mekanism ore in {name}")
            if mod_id in ("mekanism", "infinity_nexus_miner"):
                providers[mod_id] = path
    if found != pins.keys():
        raise ValueError(f"missing locked artifacts: {', '.join(sorted(pins.keys() - found))}")
    with ZipFile(providers["mekanism"]) as mekanism, ZipFile(providers["infinity_nexus_miner"]) as miner:
        verify_materials(mekanism, miner)


def build(path, atm=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(path, "w") as archive:
        for name, content in sorted(package_entries(atm).items()):
            info = ZipInfo(name)
            info.create_system = 0
            archive.writestr(info, content, compress_type=ZIP_DEFLATED, compresslevel=9)
    with ZipFile(path) as archive:
        if archive.testzip() is not None:
            raise ValueError("archive integrity check failed")
    with path.open("rb") as handle:
        digest = hashlib.file_digest(handle, "sha256").hexdigest()
    path.with_name(path.name + ".sha256").write_text(f"{digest}  {path.name}\n", encoding="ascii", newline="\n")
    return digest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("artifact_dirs", nargs="+", type=Path, metavar="ARTIFACT_DIR",
                        help="flat directories containing the native and WASM locked profile")
    parser.add_argument("--atm-ores", action="store_true", help="Use the ten ATM10 8.8 ore bands")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    args.output = args.output or ADDON / "build" / (ATM_ARCHIVE if args.atm_ores else ARCHIVE)
    if args.atm_ores and args.output.resolve() == (ADDON / "build" / ARCHIVE).resolve():
        parser.error("keep the locked Materials package intact")
    try:
        pins = {}
        for name in ("pack.lock.json", "native.lock.json"):
            pins.update(json.loads((ROOT / "pack" / name).read_bytes()))
        inputs = {path.resolve() for folder in args.artifact_dirs for path in folder.glob("*.hmod")}
        verify_profile(inputs, pins, args.atm_ores)
        print(f"{build(args.output, args.atm_ores)}  {args.output.name}")
    except (OSError, ValueError, KeyError, BadZipFile) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
