"""Inspect the two CPU requests and shared Iron Furnace in a stopped Max QA world."""
import argparse
import hashlib
import json
from pathlib import Path
import runpy


ROOT = Path(__file__).resolve().parents[1]
CHUNKS = runpy.run_path(str(ROOT / "integrations/materials/horizon_chunks.py"))
IRON = "minecraft:iron_ingot"
RAW = "minecraft:raw_iron"
IRON_KEY = IRON + "|0|0|"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def snapshot(chunk, waiting):
    entities = CHUNKS["block_entities"](chunk)

    def entity(x, z, kind):
        row = entities.get((x, 200, z))
        require(row and row.get("id") == kind, f"Expected {kind} at {x}, 200, {z}")
        return row

    def items(x, z, kind):
        return entity(x, z, kind).get("Items", [])

    furnace = items(4, 2, "ironfurnaces:iron_furnace")
    require(furnace == ([dict(Slot=2, count=2, id=IRON)] if waiting else []),
            "Expected one shared furnace stack before release and no leftovers after")
    require(items(6, 2, "ae2:drive") == [dict(Slot=0, count=1, id="ae2:item_storage_cell_1k")]
            and not items(7, 2, "ae2:drive"), "Storage inputs or returns differ")
    entity(6, 1, "ae2:creative_energy_cell")
    pattern = {"grid": [{"count": 1, "id": RAW}] + [{}] * 8, "outputs": [{"count": 1, "id": IRON}, {}, {}]}
    require(items(5, 2, "ae2:pattern_provider") == [dict(
        Slot=0, id="ae2:processing_pattern", count=1, components={"minecraft:custom_data": {"ae2_pattern": pattern}}
    )], "Processing pattern or provider inventory changed")
    cpus, deliveries, buses = [], [], []
    for x in (5, 7):
        bus = entity(x, 3, "ae2:export_bus")
        require(bus.get("ae2_filter") == dict(count=1, id=IRON) and not bus.get("Items")
                and bus.get("ae2_bus_settings") == dict(cards=["ae2:crafting_card"], craft_only=1),
                "Unexpected crafting bus configuration or inventory")
        cpu = entity(x, 1, "ae2:1k_crafting_storage")
        require(not cpu.get("Items"), "Unexpected CPU inventory")
        if waiting:
            job = cpu.get("ae2_crafting_job")
            require(job and job.get("remaining") == 1 and job.get("output") == IRON_KEY
                    and job.get("pending") == [dict(count=1, key=IRON_KEY)]
                    and all(job.get(k) == [] for k in ("inventory", "tasks", "work"))
                    and job.get("sequence") == cpu.get("ae2_sequence") and int(job.get("sequence", 0)) > 0,
                    "Expected a dispatched job waiting for one iron ingot")
            buses.append(tuple(job.get("bus", ())))
        else:
            require("ae2_crafting_job" not in cpu, "CPU did not settle")
        cpus.append(int("ae2_crafting_job" in cpu))
        chest = items(x, 4, "minecraft:chest")
        require(chest == ([] if waiting else [dict(Slot=0, count=1, id=IRON)]),
                "Each destination must receive its own ingot once")
        deliveries.append(sum(s["count"] for s in chest))
    if waiting:
        require(sorted(buses) == [(5, 200, 3, 3, 0), (7, 200, 3, 3, 0)], "CPU requests share a destination")
    return dict(furnace=sum(s["count"] for s in furnace), pending=cpus, chests=deliveries,
                chunk_sha256=hashlib.sha256(chunk).hexdigest())


def closed_chunk(world):
    require((world / "level.dat").is_file(), "No saved level in the supplied directory")
    return CHUNKS["chunk_at"](world, "minecraft:overworld", (0, 0))


def check_report(report):
    build = runpy.run_path(str(ROOT / "tools/max_ae2_rebuild.py"))
    require(report["ae2"]["version"] == build["REBUILD_VERSION"]
            and report["ae2"]["sdk"] == build["REBUILD_SDK"]
            and report["ae2"]["base_sha256"] == build["PUBLIC_SHA256"]
            and report["ae2"]["sha256"] == "815e6a4014c5950042eb19b4ba126bfc0e868237e40a344f56b65acc0dd1d447",
            "Unexpected AE2 build")
    require(report["pack"]["version"] == "0.1.0-experimental.119.8.19"
            and report["pack"]["sha256"] == "585faaa8b1ce2f18b9a576174f340ca6f8feb600e1179c6a7e92dd8148e4101f",
            "Unexpected trial pack")
    require(report["server_mods"] == 104 and report["server_wasm"] == 16
            and report["clean_stops"] == 3, "Unexpected server set or shutdown count")
    require(report["initial_cell"] == {RAW: 2}, "Unexpected raw iron input")
    stages = report["stages"]
    require(set(stages) == {"waiting", "delivered", "confirmed"}, "Incomplete restart evidence")
    for phase, values in stages.items():
        waiting = phase == "waiting"
        require(values["pending"] == [int(waiting)] * 2, "Unexpected pending jobs")
        require(values["furnace"] == 2 * int(waiting)
                and values["chests"] == [int(not waiting)] * 2, "Output split or count differs")
        digest = values["chunk_sha256"]
        require(len(digest) == 64 and all(x in "0123456789abcdef" for x in digest), "Bad chunk hash")
    ticks = report["ticks"]
    require(ticks["waiting"] - ticks["configured"] == 480
            and ticks["restarted"] > ticks["waiting"]
            and ticks["delivered"] - ticks["restarted"] == 320
            and ticks["confirmed"] >= ticks["delivered"] + 320, "Unexpected tick sequence")
    require(report["unchanged_waiting_jobs"] == 2, "Pending requests changed after restart")
    return True


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, default=ROOT / "tests/max-ae2-foundry.json")
    parser.add_argument("--world", type=Path, help="Final stopped QA world")
    parser.add_argument("--waiting-chunk", type=Path, help="Raw chunk (0, 0) before output was enabled")
    parser.add_argument("--delivered-chunk", type=Path, help="Raw chunk (0, 0) immediately after delivery")
    args = parser.parse_args()
    report = json.loads(args.report.read_bytes())
    check_report(report)
    checked = []
    for phase, path in (("waiting", args.waiting_chunk), ("delivered", args.delivered_chunk), ("confirmed", args.world)):
        if path:
            raw = closed_chunk(path) if phase == "confirmed" else path.read_bytes()
            require(snapshot(raw, phase == "waiting") == report["stages"][phase], f"Changed {phase} snapshot")
            checked.append(phase)
    print(json.dumps({"verified": True, "checked_saves": checked, "final_chests": [1, 1]}))
