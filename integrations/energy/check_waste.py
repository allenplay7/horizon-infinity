"""Verify the closed Workshop reactor waste and power fixture."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "materials"))
from horizon_chunks import block_entities, chunks, decode


CASING = "bigreactors:basic_reactorcasing"
FUEL_ROD = "bigreactors:basic_reactorfuelrod"
CONTROL_ROD = "bigreactors:basic_reactorcontrolrod"
PARTS = {
    (13, 221, 2): "bigreactors:basic_reactorcontroller",
    (11, 221, 4): "bigreactors:basic_reactorsolidaccessport",
    (15, 221, 4): "bigreactors:basic_reactorpowertapfe_active",
    (16, 221, 4): "powah:energy_cell_basic",
}
INITIAL_FUEL = 32_000
WASTE_PER_INGOT = 1_000


def snapshot(world):
    """Read the fixture's two Overworld chunks after the game has closed."""
    sections, entities = {}, {}
    for key, raw in chunks(Path(world), "overworld"):
        if key not in {(0, 0), (1, 0)}:
            continue
        chunk = decode(raw)
        if chunk is None or chunk[:2] != key or 221 // 16 not in chunk[2]:
            raise ValueError(f"Missing complete fixture section in chunk {key}")
        sections[key] = chunk[2]
        entities.update(block_entities(raw))
        if len(sections) == 2:
            break
    if len(sections) != 2:
        raise ValueError("Missing fixture chunks (0, 0) or (1, 0)")

    def block_at(x, y, z):
        column = sections[x // 16, z // 16]
        if y // 16 not in column:
            raise ValueError(f"Missing fixture section at y={y}")
        return column[y // 16]["block_states"][(y % 16) * 256 + (z % 16) * 16 + x % 16]

    for pos, name in PARTS.items():
        if block_at(*pos) != name or entities.get(pos, {}).get("id") != name:
            raise ValueError(f"Expected {name} at {pos}")

    for x in range(11, 16):
        for y in range(220, 225):
            for z in range(2, 7):
                pos = (x, y, z)
                interior_column = 11 < x < 15 and 2 < z < 6
                expected = CASING
                if interior_column and 220 < y < 224:
                    expected = FUEL_ROD
                elif interior_column and y == 224:
                    expected = CONTROL_ROD
                if block_at(*pos) != PARTS.get(pos, expected):
                    raise ValueError(f"Unexpected reactor block at {pos}")

    controller = entities[13, 221, 2]
    return {
        "reactor": {key: controller.get(key) for key in ("active", "insertion", "fuel", "waste", "wasteeject")},
        "access_items": entities[11, 221, 4].get("Items", []),
        "cell_fe": entities[16, 221, 4].get("energy"),
    }


def validate(state):
    """Require an idle, automatically ejecting reactor with conserved fuel and waste."""
    reactor = state["reactor"]
    if reactor["active"] not in (0, 1) or reactor["insertion"] != 100 or reactor["wasteeject"] != "Automatic":
        raise ValueError("Expected full rod insertion and automatic waste ejection")

    items = state["access_items"]
    if not isinstance(items, list) or len(items) != 1 or not isinstance(items[0], dict):
        raise ValueError("Expected only the cyanite stack in the access port")
    output = items[0]
    ingots = output.get("count")
    if (output.get("Slot") != 1 or output.get("id") != "bigreactors:cyanite_ingot"
            or type(ingots) is not int or not 2 <= ingots <= INITIAL_FUEL // WASTE_PER_INGOT):
        raise ValueError("Expected at least two cyanite ingots in access port slot 1")

    fuel, waste = reactor["fuel"], reactor["waste"]
    if (type(fuel) is not int or type(waste) is not int or fuel < 0 or not 0 <= waste < WASTE_PER_INGOT
            or fuel + waste + ingots * WASTE_PER_INGOT != INITIAL_FUEL):
        raise ValueError("Fuel, remaining waste and ejected cyanite must account for 32,000 mB")
    if type(state["cell_fe"]) is not int or state["cell_fe"] <= 0:
        raise ValueError("Missing stored power in the Powah cell")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("world", type=Path, help="path to the closed world save")
    args = parser.parse_args()
    try:
        state = snapshot(args.world)
        validate(state)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print(json.dumps(state, indent=2))
