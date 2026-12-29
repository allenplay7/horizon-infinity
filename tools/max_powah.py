"""Print a disposable server test or check the resulting saved chests.

The script only prints console commands. Run them in an isolated test world
with the Overworld chunks from (48,128) to (112,143) already loaded.
Stop and save the server before using --world."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import runpy

ROOT = Path(__file__).resolve().parents[1]
TAB = runpy.run_path(str(ROOT / "tools/max_tab.py"))
OVERWORLD = "minecraft:overworld"
Y = 202
Z = 128
ORDINARY = (112, Y, 128)
SILK = (112, Y, 136)
PICK = "minecraft:diamond_pickaxe"
SILK_PICK = PICK + "[enchantments={silk_touch:1}]"
ORE = (
    ("uraninite_ore_poor", 1), ("uraninite_ore", 2), ("uraninite_ore_dense", 4),
    ("deepslate_uraninite_ore_poor", 1), ("deepslate_uraninite_ore", 2),
    ("deepslate_uraninite_ore_dense", 4),
)
POSITIONS = {(48 + slot * 8, Y, Z): "powah:" + name for slot, (name, _) in enumerate(ORE)}
CONTROL = (96, Y, Z)
RAW = "powah:uraninite_raw"


def coords(position):
    return " ".join(map(str, position))


def commands():
    yield "say Max Powah loot check for six ore variants and one vanilla control"
    yield f"setblock {coords(ORDINARY)} minecraft:chest strict"
    yield f"setblock {coords(SILK)} minecraft:chest strict"
    for slot, (position, ore) in enumerate(POSITIONS.items()):
        yield f"setblock {coords(position)} {ore} strict"
        yield f"loot replace block {coords(ORDINARY)} container.{slot} 1 mine {coords(position)} {PICK}"
        yield f"loot replace block {coords(SILK)} container.{slot} 1 mine {coords(position)} {SILK_PICK}"
    yield f"setblock {coords(CONTROL)} minecraft:stone strict"
    yield f"loot replace block {coords(ORDINARY)} container.8 1 mine {coords(CONTROL)} {PICK}"
    yield f"loot replace block {coords(SILK)} container.8 1 mine {coords(CONTROL)} {SILK_PICK}"
    yield f"data get block {coords(ORDINARY)} Items"
    yield f"data get block {coords(SILK)} Items"
    yield "save-all flush"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def items(entity):
    identifier = entity.get("id", entity.get("Id"))
    require(identifier == "minecraft:chest", f"Unexpected container type {identifier}")
    rows = entity.get("Items")
    require(isinstance(rows, list), "Missing saved chest item list")
    result = {}
    for row in rows:
        slot = row.get("Slot", row.get("slot"))
        count = row.get("count", row.get("Count"))
        item = row.get("id")
        require(type(slot) is int and 0 <= slot < 27 and slot not in result
                and isinstance(item, str) and type(count) is int and count > 0, f"Malformed chest item: {row}")
        require(row.get("components", {}) == {}, f"Unexpected item components in slot {slot}")
        result[slot] = (item, count)
    return result


def expected_items():
    ordinary = {slot: (RAW, count) for slot, (_, count) in enumerate(ORE)}
    silk = {slot: ("powah:" + ore, 1) for slot, (ore, _) in enumerate(ORE)}
    ordinary[8] = ("minecraft:cobblestone", 1)
    silk[8] = ("minecraft:stone", 1)
    return ordinary, silk


def position_state(nbt, world, pos, cached):
    x, y, z = pos
    chunk = (x // 16, z // 16)
    if chunk not in cached:
        raw = nbt["chunk_at"](world, OVERWORLD, chunk)
        loaded = nbt["decode"](raw)
        require(loaded is not None and loaded[:2] == chunk, f"Wrong or incomplete fixture chunk: {chunk}")
        cached[chunk] = (raw, loaded[2])
    raw, sections = cached[chunk]
    blocks = sections[y // 16]["block_states"]
    return blocks[(x % 16) + (z % 16)*16 + (y % 16)*256], raw


def verify(world, target):
    nbt = runpy.run_path(str(ROOT / "integrations/materials/horizon_chunks.py"))
    level = nbt["_NBT"](nbt["_inflate"](nbt["_read_bounded"](world / "level.dat"), 1)).root()
    data = level["Data"]
    versions = {}
    for section, name in (("fml", "LoadingModList"), ("horizon", "ContentModList")):
        for row in data.get(section, level.get(section, {})).get(name, []):
            key, version = row["ModId"], row["ModVersion"]
            require(key not in versions or versions[key] == version, f"Conflicting saved version for {key}")
            versions[key] = version
    pins = TAB["pins"](target)
    provider = "infinity_local_world_registrations"
    expected_versions = {k: pins[k]["version"] for k in ("powah", provider)}
    require(all(versions.get(k) == v for k, v in expected_versions.items()), "Wrong saved mod versions")
    packs = nbt["world_packs"](world)
    root = f"mod/{provider}:data/{provider}/datapacks/"
    require(root + "silent_gems_features" in packs, "Missing required world data pack")
    if target in TAB["ORE_LOOT_TARGETS"]:
        require(root + "powah_ore_loot" in packs, "Missing required high-priority Powah data pack")
    cached = {}
    for loc, ore in {**POSITIONS, CONTROL: "minecraft:stone"}.items():
        actual, _ = position_state(nbt, world, loc, cached)
        require(actual == ore, f"Wrong saved source at {loc}: {actual}")
    findings = {}
    for label, pos, expected in zip(("ordinary", "silk_touch"), (ORDINARY, SILK), expected_items(), strict=True):
        actual, raw = position_state(nbt, world, pos, cached)
        require(actual == "minecraft:chest", f"Missing {label} chest at {pos}")
        got = items(nbt["block_entities"](raw)[pos])
        require(got == expected, f"{label} chest entries differ: expected {expected}, saved {got}")
        findings[label] = {"chest": pos, "slots": got}
    return {"verified": True, "world": world.name, "mods": expected_versions, "world_packs": packs,
            "ore_blocks": {",".join(map(str, k)): v for k, v in POSITIONS.items()},
            "vanilla_control": CONTROL, "results": findings,
            "source_chunks_sha256": {f"{x},{z}": sha256(raw).hexdigest() for (x, z), (raw, _) in cached.items()}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--world", type=Path, help="Stopped and saved disposable dedicated world")
    parser.add_argument("--target", choices=("garden", "juicer", *TAB["ORE_LOOT_TARGETS"]), default="orchard")
    args = parser.parse_args()
    if args.world:
        try:
            print(json.dumps(verify(args.world, args.target), indent=2))
        except (OSError, KeyError, ValueError) as exc:
            parser.exit(1, f"{exc}\n")
    else:
        print("\n".join(commands()))


if __name__ == "__main__":
    main()
