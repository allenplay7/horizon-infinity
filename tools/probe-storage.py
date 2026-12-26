"""Probe transfer from Foundry through a hopper and ME storage to an output barrel.

Run setup and allow about 25 seconds at 20 TPS for the Foundry work. Then run
enable-import, verify-import, enable-export and verify-export in that order.
Each stage requires both fixture clients through the native probe's guard.
"""
import argparse
import importlib.util
from pathlib import Path
import re
import subprocess
import sys


SPEC = importlib.util.spec_from_file_location(
    "probe_native", Path(__file__).with_name("probe-native.py")
)
native = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(native)

FEED = "34 70 7"
FURNACE = "34 69 7"
HOPPER = "34 68 7"
TRANSFER = "35 68 7"
IMPORT = "36 68 7"
IN_CABLE = "37 68 7"
CONTROLLER = "38 68 7"
POWER = "38 69 7"
DRIVE = "39 68 7"
OUT_CABLE = "40 68 7"
EXPORT = "41 68 7"
OUTPUT = "42 68 7"

CELL = "ae2:item_storage_cell_1k"
STOCK = 'Items[{Slot:0b}].components."minecraft:custom_data"."ae2:cell"'
INGOT = "minecraft:iron_ingot"
BATCH = 2


def expect_block(console, position, state):
    console.expect(f"execute if block {position} {state}", native.CONDITIONAL_PASS)


def expect_empty(console, position):
    console.expect(f"execute unless data block {position} Items[0]", native.CONDITIONAL_PASS)


def require_only(console, position, item, count):
    native.require_item(console, position, 0, item, count)
    console.expect(f"execute unless data block {position} Items[1]", native.CONDITIONAL_PASS)


def require_grid(console):
    expect_block(console, CONTROLLER, "ae2:controller[state=online]")
    expect_block(console, DRIVE, "ae2:drive[powered=true]")
    require_only(console, DRIVE, CELL, 1)


def expect_stock(console):
    output = console.expect(f"data get block {DRIVE} {STOCK}", r"block data|commands\.data\.block\.query")
    # This AE2 build persists one encoded item key per cell type and parallel long amounts.
    keys = re.search(r'\bk\s*:\s*\[\s*["\']minecraft:iron_ingot\|0\|0\|[0-9a-f]*["\']\s*\]', output)
    counts = re.search(rf"\ba\s*:\s*\[L;\s*{BATCH}L\s*\]", output)
    if keys is None or counts is None:
        raise native.ProbeError(f"Expected exactly {BATCH} iron ingots in the ME cell, got {output!r}")
    print(output)


def setup(console):
    positions = (
        FEED, FURNACE, HOPPER, TRANSFER, IMPORT, IN_CABLE, CONTROLLER, POWER,
        DRIVE, OUT_CABLE, EXPORT, OUTPUT,
    )
    for position in positions:
        console.setblock(position, "minecraft:air", may_already_match=True)
    console.setblock(TRANSFER, "minecraft:chest[type=single]")
    console.setblock(HOPPER, "minecraft:hopper[facing=east]")
    console.setblock(FEED, f"minecraft:barrel{native.items_nbt(0, 'raw_iron', BATCH)}")
    coal = native.an_item(1, "coal", 1)
    console.setblock(FURNACE, f"{native.FOUNDRY_ID}{{Items:[{coal}],AutoInput:1,AutoOutput:1}}")
    console.setblock(IN_CABLE, "ae2:fluix_glass_cable")
    console.setblock(CONTROLLER, "ae2:controller")
    console.setblock(DRIVE, f"ae2:drive{native.items_nbt(0, CELL, 1)}")
    console.setblock(OUT_CABLE, "ae2:fluix_glass_cable")
    console.setblock(OUTPUT, "minecraft:barrel")
    console.setblock(POWER, "ae2:creative_energy_cell")
    print("Fixtures placed. Wait about 25 seconds before enable-import.")


def verify_source(console):
    expect_block(console, FEED, "minecraft:barrel")
    expect_block(console, FURNACE, native.FOUNDRY_ID)
    expect_block(console, HOPPER, "minecraft:hopper[facing=east]")
    expect_block(console, TRANSFER, "minecraft:chest[type=single]")
    expect_empty(console, FEED)
    expect_empty(console, HOPPER)
    console.expect(f"execute unless data block {FURNACE} Items[{{Slot:0b}}]",
                   native.CONDITIONAL_PASS)
    console.expect(f"execute unless data block {FURNACE} Items[{{Slot:2b}}]",
                   native.CONDITIONAL_PASS)


def enable_import(console):
    verify_source(console)
    require_grid(console)
    require_only(console, TRANSFER, INGOT, BATCH)
    expect_block(console, IMPORT, "minecraft:air")
    console.expect(f"execute unless data block {DRIVE} {STOCK}", native.CONDITIONAL_PASS)
    console.setblock(IMPORT, "ae2:import_bus[facing=west]")
    print("Foundry delivered two iron ingots through the hopper. Import Bus enabled.")


def verify_import(console):
    verify_source(console)
    require_grid(console)
    expect_block(console, IMPORT, "ae2:import_bus[facing=west,linked=true]")
    expect_empty(console, TRANSFER)
    expect_stock(console)
    print("The Import Bus moved the entire Foundry batch into the powered ME cell.")


def enable_export(console):
    verify_import(console)
    expect_block(console, EXPORT, "minecraft:air")
    expect_block(console, OUTPUT, "minecraft:barrel")
    expect_empty(console, OUTPUT)
    console.setblock(EXPORT, f'ae2:export_bus[facing=east]{{ae2_filter:{{id:"{INGOT}",count:1}}}}')
    print("Export Bus enabled with an iron ingot filter.")


def verify_export(console):
    verify_source(console)
    require_grid(console)
    expect_block(console, IMPORT, "ae2:import_bus[facing=west,linked=true]")
    expect_block(console, EXPORT, "ae2:export_bus[facing=east,linked=true]")
    expect_block(console, OUTPUT, "minecraft:barrel")
    expect_empty(console, TRANSFER)
    require_only(console, OUTPUT, INGOT, BATCH)
    console.expect(f"execute unless data block {DRIVE} {STOCK}", native.CONDITIONAL_PASS)
    print("The Export Bus delivered exactly two iron ingots to the output barrel. The ME cell is empty.")


def status(console):
    for position in (FEED, FURNACE, HOPPER, TRANSFER, IMPORT, CONTROLLER, DRIVE, EXPORT, OUTPUT):
        print(f"{position} | {console.run(f'data get block {position}')}")


PHASES = {
    "setup": setup,
    "enable-import": enable_import,
    "verify-import": verify_import,
    "enable-export": enable_export,
    "verify-export": verify_export,
    "status": status,
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=PHASES)
    parser.add_argument("--dir", type=Path, required=True)
    parser.add_argument("--server", type=Path, required=True)
    args = parser.parse_args()
    try:
        console = native.Console(args.server, native.guard(args.dir))
        native.player_uuids(console)
        PHASES[args.phase](console)
    except (native.ProbeError, OSError, ValueError, subprocess.TimeoutExpired) as exc:
        print(f"Storage probe failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
