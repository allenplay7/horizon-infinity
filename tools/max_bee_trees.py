"""Verify sanitized evidence from the isolated Orchard bee-tree server candidate.

With --world, remeasure the final plots from a stopped save. The recorded test
uses controlled placements and does not measure natural village decoration.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import runpy

ROOT = Path(__file__).resolve().parents[1]
TAB = runpy.run_path(str(ROOT / "tools/max_tab.py"))
ADDON = "infinity_local_world_registrations"
CANDIDATE_SHA = "7b461a7023b0e48bae3f65daffe122567b05f859f45e1a3f1b34ca052325f167"
TREES = {
    "repurposed_structures:azalea_bees_05": (48, "rooted_dirt", "oak_log",
                                            {"azalea_leaves", "flowering_azalea_leaves"}),
    "repurposed_structures:cherry_bees_05": (96, "dirt", "cherry_log", {"cherry_leaves"}),
}
PACKS = {"vanilla"} | {f"mod/{ADDON}:data/{ADDON}/datapacks/{name}"
                       for name in ("silent_gems_features", "powah_ore_loot")}
COORDS = {(x, 201, z) for x in range(48, 177, 16) for z, *_ in TREES.values()}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def coordinate(value):
    require(isinstance(value, list) and len(value) == 3 and all(type(n) is int for n in value),
            "invalid block coordinate")
    return tuple(value)


def in_plot(center, block):
    x, y, z = center
    u, v, w = block
    return x - 8 <= u <= x + 7 and y <= v <= 221 and z - 8 <= w <= z + 7


def inspect_plots(rows):
    """Check both rows of eight trees and each stone-bed control."""
    plots, nests, occupied = {}, set(), set()
    for row in rows:
        at = coordinate(row["xyz"])
        require(at in COORDS and at not in plots, f"unexpected or duplicate plot {at}")
        tree = row["tree"]
        require(tree in TREES, f"unknown tree {tree}")
        z, soil, wood, leaves = TREES[tree]
        require(at[2] == z, f"wrong tree row at {at}")
        plots[at] = row
        counts = row["counts"]
        require(isinstance(counts, dict)
                and all(type(n) is int and n > 0 for n in counts.values()), f"invalid counts at {at}")
        if at[0] == 176:
            require((row["ground"], row["after_soil"], row["base"]) == ("stone", "stone", None)
                    and not counts and row["nests"] == [], f"stone control had growth at {at}")
            continue
        require((row["ground"], row["after_soil"], row["base"]) == ("grass_block", soil, wood),
                f"wrong soil or trunk at {at}")
        require({wood} | leaves <= counts.keys() <= {wood, "bee_nest"} | leaves,
                f"wrong leaves or trunk counts at {at}")
        require(len(row["nests"]) == counts.get("bee_nest", 0) <= 1, f"nest count mismatch at {at}")
        for nest in row["nests"]:
            pos = coordinate(nest["at"])
            require(in_plot(at, pos) and pos not in nests, f"misplaced or duplicate nest at {pos}")
            nests.add(pos)
            bees = nest["bees"]
            require(type(bees) is int and 0 <= bees <= 3, f"invalid bee occupancy at {pos}")
            if bees:
                occupied.add(tree)
    require(plots.keys() == COORDS, "missing tree plots or controls")
    require(occupied == TREES.keys(), "both tree types must have an observed occupied nest")
    return plots, nests


def check_report(report):
    meta = TAB["metadata"]("orchard")
    base = TAB["pins"]("orchard")
    require(report["kind"] == "isolated server candidate" and report["base_target"] == "orchard"
            and (report["base_version"], report["base_pack_sha256"]) == (meta["version"], meta["sha256"]),
            "unexpected baseline or trial status")
    require(report["engine"].startswith("native-" + meta["sdk"][:7] + "-"), "wrong engine")
    require(report["world_registrations"] == {"base_sha256": base[ADDON]["sha256"],
                                              "candidate_version": "0.1.7", "candidate_sha256": CANDIDATE_SHA},
            "wrong isolated overlay")
    phases = report["phases"]
    require(set(phases) == {"stage", "reopen"}, "missing saved or reopened phase")
    results = {}
    for name, phase in phases.items():
        require((phase["enabled"], phase["wasm"], phase["exit"]) == (104, 16, 0), f"{name}: bad runtime")
        require(len(phase["packs"]) == len(PACKS) and set(phase["packs"]) == PACKS,
                f"{name}: wrong pack selection")
        require((phase["warnings_from"], phase["warnings_to"]) == (78, 76)
                and phase["removed"] == [[tree, tree] for tree in sorted(TREES)] and phase["added"] == [],
                f"{name}: warning changes differ from the two tree references")
        results[name] = inspect_plots(phase["plots"])
    (start, nests), (reopen, saved_nests) = results["stage"], results["reopen"]
    require(nests == saved_nests, "bee nest positions changed on reopen")
    for at, row in start.items():
        saved = reopen[at]
        # Logs persist. Leaves can decay and bees can leave nests between observations.
        require(all(count == saved["counts"].get(block) for block, count in row["counts"].items()
                    if block.endswith("_log")), f"trunk counts changed at {at}")
    return {"verified": True, "plots": len(start), "nests_retained": len(nests), "references_resolved": 2}


def check_world(phase, world):
    """Read the exact final plot bounds in a stopped server save."""
    nbt = runpy.run_path(str(ROOT / "integrations/materials/horizon_chunks.py"))
    require(set(nbt["world_packs"](world)) == PACKS, "wrong saved packs")
    chunks = {}

    def chunk(x, z):
        pos = (x // 16, z // 16)
        if pos not in chunks:
            raw = nbt["chunk_at"](world, "minecraft:overworld", pos)
            record = nbt["decode"](raw)
            require(record is not None and record[:2] == pos, f"wrong saved chunk {pos}")
            chunks[pos] = (record[2], nbt["block_entities"](raw))
        return chunks[pos]

    def block(x, y, z):
        sections, _ = chunk(x, z)
        states = sections.get(y // 16, {}).get("block_states", ())
        return states[x % 16 + 16 * (z % 16) + 256 * (y % 16)] if states else "minecraft:air"

    actual = []
    for row in phase["plots"]:
        x, y, z = row["xyz"]
        counts, nests = Counter(), []
        for u in range(x - 8, x + 8):
            for w in range(z - 8, z + 8):
                for v in range(y, 222):
                    name = block(u, v, w)
                    if name == "minecraft:air":
                        continue
                    counts[name.removeprefix("minecraft:")] += 1
                    if name == "minecraft:bee_nest":
                        data = chunk(u, w)[1].get((u, v, w))
                        require(data is not None, f"missing nest entity at {(u, v, w)}")
                        bees = data.get("bees", data.get("Bees", []))
                        require(isinstance(bees, list), f"invalid nest entity at {(u, v, w)}")
                        nests.append({"at": [u, v, w], "bees": len(bees)})
        trunk = block(x, y, z)
        actual.append({**row, "after_soil": block(x, y - 1, z).removeprefix("minecraft:"),
                       "base": None if trunk == "minecraft:air" else trunk.removeprefix("minecraft:"),
                       "counts": dict(counts), "nests": nests})
    found, positions = inspect_plots(actual)
    expected, recorded_positions = inspect_plots(phase["plots"])
    require(positions == recorded_positions, "saved nest locations differ from reopened evidence")
    for at, row in found.items():
        require(all(count == expected[at]["counts"].get(name) for name, count in row["counts"].items()
                    if name.endswith("_log")), f"saved trunk counts differ at {at}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, default=ROOT / "tests/max-bee-trees.json")
    parser.add_argument("--world", type=Path, help="Optional stopped test server world directory")
    args = parser.parse_args()
    report = json.loads(args.report.read_bytes())
    result = check_report(report)
    if args.world:
        check_world(report["phases"]["reopen"], args.world)
        result["saved_world_verified"] = True
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
