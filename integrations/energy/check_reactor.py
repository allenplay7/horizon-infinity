"""Read the closed Workshop reactor fixture before and after a client restart."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "materials"))
from horizon_chunks import block_entities, chunks, decode


def snapshot(world):
    raw = next((data for key, data in chunks(world, "overworld") if key == (5, 35)), None)
    if raw is None or (chunk := decode(raw)) is None or chunk[:2] != (5, 35):
        raise ValueError("Missing complete fixture chunk 5,35")
    entities = block_entities(raw)

    def entity(x, y, z, name):
        data = entities.get((x, y, z), {})
        if data.get("id") != name:
            raise ValueError(f"Expected {name} at {x} {y} {z}")
        return data

    controller = entity(81, 221, 560, "bigreactors:basic_reactorcontroller")
    access = entity(80, 221, 561, "bigreactors:basic_reactorsolidaccessport")
    for x, z in [(82, 561), (81, 562)]:
        entity(x, 221, z, "bigreactors:basic_reactorpowertapfe_active")
    builder = entity(83, 221, 561, "rftoolsbuilder:builder_block_entity")
    chest = entity(83, 222, 561, "minecraft:chest")
    cell = entity(81, 221, 563, "powah:energy_cell_starter")
    blocks = chunk[2][221 // 16]["block_states"]
    start = (221 % 16) * 256 + (561 % 16) * 16 + 86 % 16
    card = builder["cardData"]
    return {
        "reactor": {k: controller[k] for k in ("active", "insertion", "fuel", "waste")},
        "access_items": access.get("Items", []),
        "builder": {k: builder[k] for k in ("done", "cells", "placed", "energy", "energySpent", "cardItem")},
        "dimensions": card["dimension"], "offset": card["offset"],
        "chest_items": chest["Items"], "cell_fe": cell["energy"],
        "output": list(blocks[start:start + 3]),
    }


def validate(state):
    reactor, builder = state["reactor"], state["builder"]
    if (reactor["active"] != 1 or reactor["insertion"] != 100 or min(reactor["fuel"], reactor["waste"]) <= 0
            or reactor["fuel"] + reactor["waste"] != 2000 or state["access_items"]):
        raise ValueError("Unexpected reactor controls, fuel or waste")
    if (builder["done"] != 1 or builder["cells"] != 3 or builder["placed"] != 3
            or builder["energySpent"] != 1500 or builder["cardItem"] != "rftoolsbuilder:shape_card_def"
            or state["dimensions"] != [3, 1, 1] or state["offset"] != [4, 0, 0]):
        raise ValueError("Builder job or shape card changed")
    if state["chest_items"] or state["output"] != ["minecraft:magenta_wool"] * 3:
        raise ValueError("Unexpected input or output blocks")
    if state["cell_fe"] <= 0 or builder["energy"] <= 0:
        raise ValueError("Missing stored power")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("world", type=Path)
    parser.add_argument("--before", type=Path, help="JSON from the first closed save")
    args = parser.parse_args()
    current = snapshot(args.world)
    validate(current)
    if args.before and current != json.loads(args.before.read_bytes()):
        parser.error("Workshop reactor fixture changed across restart")
    print(json.dumps(current, indent=2))
