"""Read the marked two-player Harvest fixture. Never place or modify any blocks."""
import argparse
import json
from pathlib import Path
import re
import runpy

probe = runpy.run_path(str(Path(__file__).with_name("probe-content.py")))


def inspect(console):
    probe["NATIVE"]["player_uuids"](console)
    evidence = {}
    for z, metal in enumerate(("iron", "copper", "gold")):
        output = console.query(f"data get block 10 70 {z}")
        if not (f'minecraft:{metal}_ingot' in output and 'Slot: 2b' in output
                and f'"infinity_occultism_dusts:{metal}_ingot_from_occultism_dust": 1' in output):
            raise ValueError(f"Expected the {metal} compatibility recipe and its output")
        evidence[metal] = output
    for name, coord, expected in (
        ("furnator","12 70 0","powah:furnator_starter"),
        ("cell","14 70 0","powah:energy_cell_starter"),
        ("touching","14 70 1","refined_storage_horizon:controlador_red"),
        ("via_cable","16 70 0","refined_storage_horizon:controlador_red"),
    ):
        result = console.query("data get block " + coord)
        if expected not in result:
            raise ValueError(f"Missing {name}")
        evidence[name] = result
    energy = re.search(r"\benergy: (\d+)", evidence["touching"])
    if not energy or int(energy[1]) < 1 or "fallos_energia: 0" not in evidence["touching"]:
        raise ValueError("Direct controller has no usable power")
    return evidence


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--dir", type=Path, required=True)
    p.add_argument("--server", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    home = probe["guard"](args.dir)
    if args.server.name.lower() not in {"horizon-server", "horizon-server.exe"}:
        p.error("Expected the dedicated supervisor")
    report = inspect(probe["Console"](args.server, home))
    with args.output.open("x", encoding="utf8") as destination:
        json.dump(report, destination, indent=2)
        destination.write("\n")
    print("Three smelts retained and regular controller charged")
