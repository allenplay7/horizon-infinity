"""Read the completed two-guest Workshop storage and Lootr test from closed saves."""
import argparse
from hashlib import md5
import json
from pathlib import Path
from uuid import UUID

from horizon_chunks import _NBT, _inflate, _read_bounded, _read_region, block_entities, chunks, decode


RECORD = Path(__file__).resolve().parents[2] / "tests/workshop-pair.json"


def guest_id(name):
    # Java's UUID.nameUUIDFromBytes for this offline loopback fixture only.
    return UUID(bytes=md5(("OfflinePlayer:" + name).encode(), usedforsecurity=False).digest(), version=3)


def inventory(items):
    result = {}
    for item in items:
        key = str(item["Slot"])
        if key in result or item["count"] <= 0:
            raise ValueError("Duplicate or invalid inventory stack")
        result[key] = [item["id"], item["count"]]
    return result


def require(condition, message):
    if not condition:
        raise ValueError(message)


def check(world, run):
    key = (18, 18)
    raw = next((r for pos, r in chunks(world, "overworld") if pos == key), None)
    if raw is None or (chunk := decode(raw)) is None or chunk[:2] != key:
        raise ValueError("Missing Workshop pair fixture chunk")
    entities = block_entities(raw)

    def block(x, z, name):
        b = entities.get((x, 206, z), {})
        require(b.get("id") == name, f"Expected {name} at {x},206,{z}")
        return b

    mirrors = [block(x, 297, "enderstorage:ender_chest") for x in (293, 297)]
    require(mirrors[0]["uid"] != mirrors[1]["uid"], "Expected two distinct chests")
    for mirror in mirrors:
        require(mirror["frequency"] == run["enders"]["frequency"] and not mirror.get("Items"),
                "Wrong frequency or nonempty EnderStorage mirror")
    require(not block(295, 298, "minecraft:chest")["Items"], "Vanilla chest not empty")
    loot = block(295, 292, "lootr:personal_loot")
    expected = run["lootr"]
    require((loot["lootr_table"], loot["lootr_table_seed"]) == (expected["template"], expected["table_seed"]),
            "Unexpected personal loot table or seed")
    owners = [guest_id(player) for player in run["players"]]
    keys = ["lootr_player_" + owner.hex for owner in owners]
    require(set(keys) == {k for k in loot if k.startswith("lootr_player_")}, "Wrong Lootr owners")
    shard = run["enders"]["item"]
    for i, owner in enumerate(owners):
        menu = expected["after_restart"][i]
        stored = {str(int(k) + 300): [v["id"], v["count"]] for k, v in loot[keys[i]].items()}
        require(stored == {k: v for k, v in menu.items() if int(k) >= 300}, "Private loot changed")
        barrel = block(292 + 6 * i, 295, "minecraft:barrel")
        require(inventory(barrel["Items"]) == {k: v for k, v in menu.items() if int(k) < 36},
                "Withdrawn loot missing from guest barrel")
        player = _NBT(_inflate(_read_bounded(world / f"players/data/{owner}.dat"), 1)).root()
        require(player["playerGameType"] == 0, "Expected Survival")
        bag = {"0": [shard, 37]} if i == 1 else {}
        require(inventory(player["Inventory"]) == bag, "Unexpected final inventory")
        stats = json.loads(_read_bounded(world / f"players/stats/{owner}.json"))
        require(stats["stats"]["minecraft:custom"]["lootr:looted"] == 1, "Repeat Lootr credit")
    region = world / "dimensions/minecraft/overworld/entities/r.0.0.mca"
    for slot, payload in _read_region(region, 0, 0):
        if slot == key:
            for entry in _NBT(payload).root()["Entities"]:
                require(entry.get("Item", {}).get("id") != shard, "Shard item entity remains in test chunk")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("world", type=Path)
    check(parser.parse_args().world, json.loads(RECORD.read_bytes()))
    print("Both claims, barrels, saved stats, Survival inventories and storage mirrors match.")
