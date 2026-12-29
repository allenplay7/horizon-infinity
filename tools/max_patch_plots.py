"""Verify observed data from the isolated World Registrations 0.1.8 plant trial.

Optional world checking is read-only and needs the stopped lab save. These are
controlled placements into prepared plots, not natural decoration samples.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import runpy

ROOT = Path(__file__).resolve().parents[1]
FEATURES = runpy.run_path(str(ROOT / "tools/max_patch_features.py"))
TAB = runpy.run_path(str(ROOT / "tools/max_tab.py"))
ADDON = "infinity_local_world_registrations"
PACKS = {"vanilla"} | {f"mod/{ADDON}:data/{ADDON}/datapacks/{pack}"
                       for pack in ("silent_gems_features", "powah_ore_loot")}
WARNINGS = sorted([f"repurposed_structures:{placed}", f"minecraft:patch_{feature}"]
                  for feature, (_, _, ids) in FEATURES["CASES"].items() for placed in ids)
LAYOUT = (
    ("brown_mushroom_normal", "open", "mycelium", 2),
    ("dense_dead_bush", "open", "sand", 4),
    ("patch_cactus_decorated", "open", "sand", 4),
    ("patch_crimson_roots", "open", "crimson_nylium", 1),
    ("patch_dead_bush", "open", "sand", 18),
    ("patch_grass_taiga", "open", "grass_block", 1),
    ("patch_large_fern", "open", "grass_block", 3),
    ("red_mushroom_normal", "open", "mycelium", 2),
    ("patch_large_fern", "roof", "grass_block", 3),
    ("patch_cactus_decorated", "stone", "stone", 4),
    ("patch_dead_bush", "stone", "stone", 12),
    ("patch_grass_taiga", "stone", "stone", 1),
)
SPECIES = {
    "brown_mushroom_normal": {"brown_mushroom"},
    "red_mushroom_normal": {"red_mushroom"},
    "dense_dead_bush": {"dead_bush"},
    "patch_dead_bush": {"dead_bush"},
    "patch_cactus_decorated": {"cactus"},
    "patch_crimson_roots": {"crimson_roots"},
    "patch_grass_taiga": {"short_grass", "fern"},
    "patch_large_fern": {"large_fern"},
}
PHASES = ("stage", "repeat", "reopen")
CELLS = 17 * 17


def require(condition, message):
    if not condition:
        raise ValueError(message)


def positive_histogram(values):
    return isinstance(values, dict) and all(type(count) is int and count > 0 for count in values.values())


def check_beds(rows, phase):
    require(len(rows) == len(LAYOUT), "expected all 12 positions")
    for i, (row, (name, mode, ground, attempts)) in enumerate(zip(rows, LAYOUT, strict=True)):
        xyz = [48 + 40 * (i % 4), 201, (48, 96, 136)[i // 4]]
        require((row["placed"], row["mode"], row["ground"], row["attempts"], row["xyz"])
                == (f"repurposed_structures:{name}", mode, ground, attempts, xyz), f"wrong plot {i}")
        fell = phase == "stage" and ground == "sand"
        require(row["soils"] == {"air" if fell else ground: CELLS}, f"{phase}: wrong substrate at {xyz}")
        plants, heights = row["plants"], row["heights"]
        require(positive_histogram(plants) and positive_histogram(heights), f"bad counts at {xyz}")
        if fell or mode != "open":
            require(not plants and not heights, f"{phase}: control plot grew at {xyz}")
            continue
        require(plants.keys() == SPECIES[name], f"{phase}: wrong species at {xyz}")
        allowed = {"1", "2", "3"} if name == "patch_cactus_decorated" else (
            {"2"} if name == "patch_large_fern" else {"1"})
        require(heights.keys() == allowed and sum(heights.values()) == sum(plants.values()) <= CELLS,
                f"{phase}: wrong column heights or pairing at {xyz}")


def check_report(report):
    require(report["kind"] == "isolated server candidate" and report["base_target"] == "apiary",
            "expected an isolated Apiary server candidate")
    meta, pins = TAB["metadata"]("apiary"), TAB["pins"]("apiary")
    require((report["base_version"], report["base_pack_sha256"]) == (meta["version"], meta["sha256"])
            and pins[ADDON]["sha256"] == FEATURES["PROVIDER_17"]
            and report["engine"].startswith("native-" + meta["sdk"][:7] + "-"),
            "wrong Apiary lock or engine")
    require(report["trial_sha256"] == FEATURES["TRIAL_18"] and report["overlay_members"] == 15,
            "wrong isolated World Registrations candidate")
    phases = report["phases"]
    require(set(phases) == set(PHASES), "expected all three saved observations")
    for phase in PHASES:
        data = phases[phase]
        require((data["mods"], data["wasm"], data["exit"]) == (104, 16, 0), f"{phase}: invalid runtime")
        require((data["before"], data["after"]) == (76, 68) and data["removed"] == WARNINGS and data["added"] == [],
                f"{phase}: wrong warning delta")
        check_beds(data["beds"], phase)
    stage, repeat, reopen = (phases[phase]["beds"] for phase in PHASES)
    changed = [row["placed"] for row, after in zip(stage, repeat, strict=True) if row != after]
    expected = [row["placed"] for row in stage if row["ground"] == "sand"]
    require(changed == expected, "repeat must change just the three sand plots")
    require(reopen == repeat, "plot observations changed after reopen")
    return {"verified": True, "positive_plots": 8, "empty_controls": 4,
            "supported_sand_retries": len(changed), "references_resolved": len(WARNINGS)}


def check_world(phase, world):
    """Check actual roof, floor, paired fern halves, and column counts in a stopped save."""
    reader = runpy.run_path(str(ROOT / "integrations/materials/horizon_chunks.py"))
    palette_state = runpy.run_path(str(ROOT / "tools/max_tall_flowers.py"))["palette_state"]
    require(set(reader["world_packs"](world)) == PACKS, "wrong saved pack selection")
    chunks = {}

    def block(x, y, z):
        pos = (x // 16, z // 16)
        if pos not in chunks:
            raw = reader["chunk_at"](world, "minecraft:overworld", pos)
            root = reader["_NBT"](raw).root()
            require(root.get("status", root.get("Status")) in ("full", "minecraft:full")
                    and (root["xPos"], root["zPos"]) == pos, f"wrong or incomplete chunk {pos}")
            sections = [section for section in root["sections"] if section["Y"] == 12]
            require(len(sections) == 1, f"missing or duplicate plot section {pos}")
            container = sections[0]["block_states"]
            states = [palette_state(value) for value in container["palette"]]
            indexed = dict(container, palette=[f"slot:{i}" for i in range(len(states))])
            chunks[pos] = [states[int(index.removeprefix("slot:"))]
                           for index in reader["_palette"](indexed, biome=False)]
        name, half = chunks[pos][x % 16 + (z % 16) * 16 + (y % 16) * 256]
        return name.removeprefix("minecraft:"), half

    for bed in phase["beds"]:
        x, y, z = bed["xyz"]
        soils, plants, heights = Counter(), Counter(), Counter()
        for u in range(x - 8, x + 9):
            for w in range(z - 8, z + 9):
                soils[block(u, y - 1, w)[0]] += 1
                if bed["ground"] == "sand":
                    require(block(u, y - 2, w)[0] == "stone", f"missing sand support at {(u, y - 2, w)}")
                col = [block(u, v, w) for v in range(y, 208)]
                at = (u, y, w)
                if bed["mode"] == "roof":
                    require(col[1][0] == "stone", f"missing control roof at {at}")
                    col[1] = ("air", None)
                name = col[0][0]
                height = sum(kind != "air" for kind, _ in col)
                require(all(kind == name for kind, _ in col[:height])
                        and all(kind == "air" for kind, _ in col[height:]), f"unexpected saved column at {at}")
                if height:
                    require(name != "air", f"floating column at {at}")
                    if name == "large_fern":
                        require(height == 2 and col[0][1] in (None, "lower")
                                and col[1][1] == "upper", f"bad saved fern halves at {at}")
                    plants[name] += 1
                    heights[str(height)] += 1
        require((soils, plants, heights) == (bed["soils"], bed["plants"], bed["heights"]),
                f"saved plot differs from reopen observation at {(x, y, z)}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, default=ROOT / "tests/max-patch-plots.json")
    parser.add_argument("--world", type=Path, help="Optional stopped test world")
    args = parser.parse_args()
    report = json.loads(args.report.read_bytes())
    result = check_report(report)
    if args.world:
        check_world(report["phases"]["reopen"], args.world)
        result["saved_world_verified"] = True
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
