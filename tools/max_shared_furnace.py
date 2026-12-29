"""Check two simultaneous Max guests against the closed Foundry world and QA receipts.

The test uses one charge of eight raw iron, a single piece of coal, two online
players and one output slot. The saved inventories and recipe credit are read
directly from the world when --world is supplied. No world data is modified.
"""
import argparse
from hashlib import sha256
import json
import math
from pathlib import Path
import runpy

ROOT = Path(__file__).resolve().parents[1]
TAB = runpy.run_path(str(ROOT / "tools/max_tab.py"))
CHUNK = runpy.run_path(str(ROOT / "integrations/materials/horizon_chunks.py"))
IRON = "minecraft:iron_ingot"
RAW = "minecraft:raw_iron"
BATCH = 8
FURNACE = "ironfurnaces:iron_furnace"
PHASES = ("empty", "ignition", "before", "after", "retry", "rechecked", "final-both")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def id_hash(ids):
    return sha256(json.dumps(sorted(ids), separators=(",", ":")).encode()).hexdigest()


def check_report(report):
    """Verify synchronization, ownership, empty retries and independent HUDs."""
    target = report["target"]
    require(target in TAB["ORE_LOOT_TARGETS"], "unsupported shared-furnace release")
    meta = TAB["metadata"](target)
    pins = TAB["pins"](target)
    require((report["version"], report["pack_sha256"]) == (meta["version"], meta["sha256"]),
            "record does not describe the reviewed launcher archive")
    require(report["simultaneous"] is True and report["transport"] == "loopback", "expected overlapping guests")
    require(all(report[k] is True for k in ("source_world_unchanged", "solo_unchanged",
                                           "server_properties_restored")), "QA source or profile changed")
    require(report["engine"].startswith("native-" + meta["sdk"][:7] + "-"), "unexpected engine")
    fixture = report["fixture"]
    require(fixture["input"] == {RAW: BATCH, "minecraft:coal": 1} and fixture["block"] == FURNACE,
            "unexpected furnace or supplies")
    require(len(report["guests"]) == 2 and len({p["entity_id"] for p in report["guests"]}) == 2,
            "two distinct players required")
    require(set(report["commands"]) == {"take", "repeat"}, "both pickup attempts required")
    for action in report["commands"].values():
        # These are controller invocation intervals, not arrival times at the server.
        require(action["overlap_ns"] > 0 and 0 <= action["start_gap_ns"] < 50_000_000,
                "pickup requests did not overlap within a nominal tick")
    require(len(pins) == 119, "expected complete Max lock")
    server_ids = set(pins) - set(report["client_only"])
    require(report["server"] == dict(loaded=104, wasm=16, exit=0, ids_sha256=id_hash(server_ids)),
            "unexpected dedicated set")
    require(set(report["client_only"]) <= pins.keys()
            and len(set(report["client_only"])) == len(report["client_only"]) == 15
            and not {"jei_hzn", "jade_horizon", "ironfurnaces_foundry"}.intersection(report["client_only"]),
            "unexpected side split")
    paid = []
    for i, player in enumerate(report["guests"]):
        require(player["runtime"] == dict(loaded=119, wasm=31, ids_sha256=id_hash(pins), exit=0),
                "unexpected client set")
        states = player["states"]
        require(set(states) == set(PHASES), "missing observation")
        require(all(s["roster"] == 2 and s["decode_errors"] == 0 for s in states.values()),
                "player missing or network decode failure")
        require(not states["empty"]["slots"] and states["empty"]["inventory"] == (fixture["input"] if i == 0 else {}),
                "unexpected initial inventory")
        require(states["ignition"]["slots"] == {"300": [RAW, BATCH]}
                and states["before"]["slots"] == {"302": [IRON, BATCH]}, "viewers disagree on shared slots")
        require(all(states[k]["xp"] == 0 for k in PHASES[:3]) and
                not states["ignition"]["inventory"] and not states["before"]["inventory"], "credit before take")
        post = states["after"]
        require(not post["slots"] and all(states[k] == post for k in PHASES[4:]),
                "output or credit changed on retry or menu reopen")
        require(player["saved"] == dict(gamemode=0, inventory=post["inventory"],
                                         xp=post["xp"], position=player["position"]),
                "saved player differs from live session")
        if post["inventory"] == {IRON: BATCH}:
            require(post["xp"] in (math.floor(0.7 * BATCH), math.ceil(0.7 * BATCH)),
                    "output collector did not get one XP payout")
            paid.append(i)
        else:
            require(post["inventory"] == {} and post["xp"] == 0, "second player received items or XP")
    require(len(paid) == 1 and report["saved_furnace"] == {"items": [], "recipes_used": {}},
            "lost or duplicated output or residual furnace credit")
    for key in ("r", "u"):
        view = report["jei_" + key]
        require(view["key"] == key and view["item"] == IRON and view["other_screen"] == "Iron Furnace"
                and view["screen_sha256"] != view["other_sha256"], "not independent JEI and furnace menus")
    require(set(report["jade_toggle"]) == {"quiet", "restored"}, "missing tooltip check")
    for view in report["jade_toggle"].values():
        require(view["title_pixels"] >= 25 and view["mod_name_pixels"] >= 25 and view["panel_pixels"] >= 350,
                "no visible Jade toggle")
    hud = report["other_hud"]
    require(hud["matching"] == hud["pixels"] > 0 and len(hud["blue_text"]) == 3
            and min(hud["blue_text"]) >= 25, "other player's tooltip changed or was absent")
    return paid[0]


def check_world(report, world):
    """Inspect a stopped test server. Older players can remain at the original center pad."""
    require((world / "level.dat").is_file(), "missing world metadata")
    pos = tuple(report["fixture"]["furnace"])
    chunk = CHUNK["chunk_at"](world, "minecraft:overworld", (pos[0] // 16, pos[2] // 16))
    furnace = CHUNK["block_entities"](chunk).get(pos)
    require(furnace and furnace["id"] == FURNACE, "saved iron furnace missing")
    require(not furnace.get("Items") and not furnace.get("RecipesUsed"), "saved furnace retains output or XP")
    positions = {tuple(p["position"]): p["saved"] for p in report["guests"]}
    require(len(positions) == 2, "expected distinct test positions")
    seen = set()
    for path in (world / "players/data").glob("*.dat"):
        player = CHUNK["_NBT"](CHUNK["_inflate"](path.read_bytes(), 1)).root()
        here = tuple(player.get("Pos", []))
        if here not in positions:
            continue
        require(here not in seen, "ambiguous test position")
        seen.add(here)
        inventory = {}
        for item in player["Inventory"]:
            count = item["count"]
            require(type(count) is int and count > 0, "invalid saved stack")
            inventory[item["id"]] = inventory.get(item["id"], 0) + count
        require(positions[here] == dict(position=list(here), gamemode=player["playerGameType"],
                                        xp=player["XpTotal"], inventory=inventory), "closed player data differs")
    require(seen == set(positions), "missing test player in stopped world")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    parser.add_argument("--world", type=Path, help="Closed copy of the two-guest test world")
    args = parser.parse_args()
    evidence = json.loads(args.report.read_bytes())
    index = check_report(evidence)
    if args.world:
        check_world(evidence, args.world)
    print(json.dumps(dict(collector=index + 1, payout=evidence["guests"][index]["saved"]["xp"],
                          world_checked=args.world is not None)))
