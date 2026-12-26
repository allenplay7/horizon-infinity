"""Generate local Horizon self-drop compatibility data from verified mod archives."""

import json
from pathlib import Path
from zipfile import ZipFile


SOURCES = {
    "ae2_horizon": ("ae2", 90),
    "refined_storage_horizon": ("refined_storage_horizon", 370),
    "infinity_nexus_miner": ("infinity_nexus_miner", 41),
}
EXPLOSION = "minecraft:survives_explosion"
STORAGE_BLOCKS = {
    f"refined_storage_horizon:bloque_{kind}_{size}"
    for kind, sizes in (("almacen", ("1k", "4k", "16k", "64k", "creativo")),
                        ("fluido", ("64k", "256k", "1024k", "4096k", "creativo")))
    for size in sizes
}


def _repair(table: dict, item: str, member: str) -> bytes | None:
    pools = table.get("pools", [])
    legacy = any(condition.get("condition") == EXPLOSION
                 for pool in pools for condition in pool.get("conditions", []))
    if not legacy:
        return None
    expected = {"rolls": 1, "entries": [{"type": "minecraft:item", "name": item}],
                "conditions": [{"condition": EXPLOSION}]}
    allowed = {"type", "pools", "random_sequence"}
    sequence = f"{item.split(':', 1)[0]}:blocks/{item.split(':', 1)[1]}"
    if (set(table) - allowed or table.get("type") != "minecraft:block" or len(pools) != 1
            or table.get("random_sequence", sequence) != sequence):
        raise ValueError(f"Review unexpected self-drop table: {member}")
    pool = pools[0]
    if any(pool.get(key) != value for key, value in expected.items()):
        raise ValueError(f"Review unexpected self-drop pool: {member}")
    if (set(pool) - (expected.keys() | {"bonus_rolls"}) or type(pool["rolls"]) not in (int, float)
            or type(pool.get("bonus_rolls", 0)) not in (int, float) or pool.get("bonus_rolls", 0) != 0):
        raise ValueError(f"Review unexpected self-drop rolls: {member}")
    pool["conditions"] = [{"type": EXPLOSION}]
    if item in STORAGE_BLOCKS:
        # Horizon can spill the disk separately. The player harvest hook replaces
        # this marker with the actual disk only if it travels inside the block.
        pool["entries"][0]["modifier"] = {
            "type": "minecraft:set_components",
            "components": {"minecraft:custom_data": {"rsh_vacio": 1}},
        }
    return (json.dumps(table, indent=2, sort_keys=True) + "\n").encode("utf-8")


def repairs(sources: dict[str, Path]) -> dict[str, bytes]:
    """Convert only reviewed legacy direct self-drops from the caller's verified archives."""
    if sources.keys() != SOURCES.keys():
        raise ValueError("Expected verified AE2, Refined Storage and Infinity Nexus Miner archives")
    result = {}
    for mod_id, (namespace, expected_count) in SOURCES.items():
        prefix = f"data/{namespace}/loot_table/blocks/"
        with ZipFile(sources[mod_id]) as archive:
            members = sorted(name for name in archive.namelist() if name.startswith(prefix) and name.endswith(".json"))
            if len(set(members)) != len(members):
                raise ValueError(f"Duplicate block loot files in {mod_id}")
            count = 0
            for name in members:
                item = f"{namespace}:{name[len(prefix):-5]}"
                payload = _repair(json.loads(archive.read(name)), item, name)
                if payload is not None:
                    result[name] = payload
                    count += 1
        if count != expected_count:
            raise ValueError(f"Expected {expected_count} reviewed self-drops in {mod_id}, found {count}")
    return dict(sorted(result.items()))
