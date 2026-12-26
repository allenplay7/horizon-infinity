"""Exercise the native Infinity preview over an explicitly marked local server.

Python 3.11+. Run marker-text --dir DIR to print the required marker content.
Write that line to DIR/.infinity-disposable-test after confirming DIR is disposable.
Use --server with the path to horizon-server.exe for each live phase.
"""
import argparse
from pathlib import Path
import re
import subprocess
import sys
import time
import tomllib
from uuid import UUID


MARKER = ".infinity-disposable-test"
WORLD = "InfinityLocal"
PLAYERS = {"TestOne", "TestTwo"}
LOOTR = "4 64 3"
CUBE = "7 64 0"
CABLE = "8 64 0"
SMELTER = "9 64 0"
FOUNDRY = "9 65 3"
FOUNDRY_INPUT = "9 66 3"
FOUNDRY_OUTPUT = "9 64 3"
HEAT_GENERATOR = "7 64 6"
HEAT_CABLE = "8 64 6"
ENRICHMENT = "9 64 6"
ENRICHMENT_OUTPUT = "10 64 6"
SMELTER_ID = "mekanism:energized_smelter"
FOUNDRY_ID = "ironfurnaces:iron_furnace"
CONDITIONAL_PASS = r"Test passed|commands\.execute\.conditional\.pass"


class ProbeError(RuntimeError):
    pass


def marker_text(directory):
    return f"Disposable Horizon Infinity fixture v1 | {directory.resolve()} | {WORLD}"


def guard(directory):
    directory = directory.resolve(strict=True)
    marker = directory / MARKER
    if marker.resolve().parent != directory or not marker.is_file():
        raise ProbeError(f"Missing local marker {marker}. Use the marker-text phase.")
    if marker.read_text(encoding="utf-8-sig").strip() != marker_text(directory):
        raise ProbeError("The disposable marker must match this server directory and world.")
    with (directory / "server.toml").open("rb") as file:
        settings = tomllib.load(file)
    if settings.get("server", {}).get("bind") not in {"127.0.0.1", "::1"}:
        raise ProbeError("The test server must bind to loopback in server.toml.")
    if settings.get("world", {}).get("name") != WORLD:
        raise ProbeError(f"The configured test world must be {WORLD}.")
    world = directory / WORLD
    level = world / "level.dat"
    if world.resolve() != world or level.resolve() != level or not level.is_file():
        raise ProbeError("The disposable world and level.dat must exist inside the server directory.")
    properties = directory / "server.properties"
    if properties.is_file():
        values = dict(
            line.strip().split("=", 1)
            for line in properties.read_text(encoding="utf-8-sig").splitlines()
            if "=" in line and not line.lstrip().startswith("#")
        )
        if values.get("level-name") != WORLD or values.get("server-ip") not in {"127.0.0.1", "::1"}:
            raise ProbeError("Generated server.properties disagrees with the test world or bind address.")
    return directory


class Console:
    def __init__(self, executable, directory):
        self.executable = executable.resolve(strict=True)
        self.directory = directory

    def run(self, command):
        result = subprocess.run(
            [str(self.executable), "--dir", str(self.directory), "cmd", command],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=20,
            check=False,
        )
        output = result.stdout.strip()
        if result.returncode:
            raise ProbeError(f"{command}: {result.stderr.strip() or output}")
        return output

    def expect(self, command, pattern):
        output = self.run(command)
        if not re.search(pattern, output, re.IGNORECASE | re.MULTILINE):
            raise ProbeError(f"{command}: expected {pattern!r}, got {output!r}")
        return output

    def setblock(self, pos, state, *, may_already_match=False):
        replies = r"Changed the block|commands\.setblock\.success"
        if may_already_match:
            replies += r"|Could not set the block|commands\.setblock\.failed"
        self.expect(f"setblock {pos} {state}", replies)


def player_uuids(console):
    output = console.expect("list uuids", r"players online|commands\.list\.players")
    entries = re.findall(r"\b(\w+)\s*\(([a-fA-F0-9-]{32,36})\)", output)
    if len(entries) != 2 or {name for name, _ in entries} != PLAYERS:
        raise ProbeError(f"Expected exactly {', '.join(sorted(PLAYERS))} online, got {output!r}")
    ids = {UUID(value).hex for _, value in entries}
    if len(ids) != 2:
        raise ProbeError("The two clients must have distinct UUIDs.")
    return ids


def an_item(slot, item, count):
    item_id = item if ":" in item else f"minecraft:{item}"
    return f'{{Slot:{slot}b,id:"{item_id}",count:{count}}}'


def items_nbt(slot, item, count):
    return f"{{Items:[{an_item(slot, item, count)}]}}"


def require_item(console, pos, slot, item, count):
    command = f"execute if data block {pos} {items_nbt(slot, item, count)}"
    console.expect(command, CONDITIONAL_PASS)


def setup_machines(console):
    for position in (CUBE, CABLE, SMELTER, FOUNDRY, FOUNDRY_INPUT, FOUNDRY_OUTPUT):
        console.setblock(position, "minecraft:air", may_already_match=True)
    console.setblock(SMELTER, f"{SMELTER_ID}[facing=north]{items_nbt(0, 'raw_iron', 2)}")
    require_item(console, SMELTER, 0, "raw_iron", 2)
    console.setblock(FOUNDRY_OUTPUT, "minecraft:barrel")
    console.setblock(FOUNDRY_INPUT, f"minecraft:barrel{items_nbt(0, 'raw_copper', 2)}")
    fuel = an_item(1, "coal", 1)
    console.setblock(FOUNDRY, f"{FOUNDRY_ID}{{Items:[{fuel}],AutoInput:1,AutoOutput:1}}")
    time.sleep(1)
    require_item(console, SMELTER, 0, "raw_iron", 2)
    console.setblock(CABLE, "mekanism:basic_universal_cable[west=true,east=true]")
    console.setblock(CUBE, "mekanism:creative_energy_cube[facing=east]")
    print("Machine fixtures ready. Allow approximately 30 seconds at 20 TPS before verify-machines.")


def setup_survival_power(console):
    for position in (HEAT_GENERATOR, HEAT_CABLE, ENRICHMENT, ENRICHMENT_OUTPUT):
        console.setblock(position, "minecraft:air", may_already_match=True)
    console.setblock(ENRICHMENT_OUTPUT, "minecraft:barrel")
    # Native routing uses three bits per item port, then six energy inputs, then eject.
    # The default output is the right face, which points east when the front faces south.
    ports = (1, 4, 1, 2, 1, 1)
    routing = (1 << 24) | (63 << 18)
    for index, port in enumerate(ports):
        routing |= port << (3 * index)
    feedstock = an_item(0, "raw_iron", 3)
    console.setblock(ENRICHMENT, "mekanism:enrichment_chamber[facing=south]"
                     f"{{Items:[{feedstock}],mekanism_routing:{routing}}}")
    require_item(console, ENRICHMENT, 0, "raw_iron", 3)
    console.setblock(HEAT_CABLE, "mekanism:basic_universal_cable[west=true,east=true]")
    fuel = items_nbt(0, "coal", 64)
    console.setblock(HEAT_GENERATOR, f"mekanismgenerators:heat_generator[facing=east]{fuel}")
    print("Survival fuel fixture ready. Allow approximately 35 seconds at 20 TPS before verify-survival-power.")


def verify_survival_power(console):
    require_item(console, ENRICHMENT_OUTPUT, 0, "mekanism:dust_iron", 4)
    for position in (HEAT_GENERATOR, ENRICHMENT):
        console.expect(f"execute unless data block {position} Items[0]", CONDITIONAL_PASS)
        print(console.expect(f"data get block {position}", r"block data|commands\.data\.block\.query"))
    console.expect(f"execute unless data block {ENRICHMENT_OUTPUT} Items[1]", CONDITIONAL_PASS)
    print("The heat generator consumed coal and powered enrichment through the cable.")
    print("The enrichment chamber routed exactly four iron dust to its output barrel.")


def setup_lootr(console):
    console.setblock("4 65 3", "minecraft:air", may_already_match=True)
    console.setblock(LOOTR, "minecraft:air", may_already_match=True)
    console.setblock(LOOTR, 'minecraft:chest[facing=north,type=single]'
                     '{LootTable:"minecraft:chests/simple_dungeon",LootTableSeed:41L}')
    preparation = console.run(f"lootr prepare {LOOTR}")
    if "Prepared Lootr at" not in preparation and "already a Lootr container" not in preparation:
        raise ProbeError(f"Lootr preparation failed: {preparation!r}")
    console.expect(f"lootr status {LOOTR}", r": 0 claims,")
    print(f"Both players should separately open the chest at {LOOTR}.")
    print("Have TestOne remove the contents and then check that TestTwo still sees personal loot.")


def verify_machines(console):
    require_item(console, SMELTER, 1, "iron_ingot", 2)
    require_item(console, FOUNDRY_OUTPUT, 0, "copper_ingot", 2)
    for position in (SMELTER, FOUNDRY_OUTPUT):
        console.expect(f"execute unless data block {position} Items[1]", CONDITIONAL_PASS)
    console.expect(f"execute unless data block {FOUNDRY_INPUT} Items[0]", CONDITIONAL_PASS)
    console.expect(f"data get block {SMELTER} energy", r":\s*[1-9][0-9]*\s*$")
    for title, position in (
        ("Mekanism smelter", SMELTER),
        ("Foundry furnace", FOUNDRY),
        ("Foundry input barrel", FOUNDRY_INPUT),
        ("Foundry output barrel", FOUNDRY_OUTPUT),
    ):
        data = console.expect(f"data get block {position}", r"block data|commands\.data\.block\.query")
        if re.search(r"\bid\s*:\s*['\"]?minecraft:raw_(?:iron|copper)\b", data):
            raise ProbeError(f"{title} still has raw input: {data}")
        print(data)
    print("Mekanism produced two iron ingots through the cable. Foundry delivered two copper ingots to its output barrel.")


def verify_lootr(console, online):
    status = console.expect(f"lootr status {LOOTR}", r": 2 claims,")
    output = console.expect(f"lootr openers {LOOTR}", r": 2 saved claim markers, 2 shown\.")
    owners = {UUID(value).hex for value in re.findall(r"Claim owner UUID: ([0-9a-f]{32})\b", output)}
    if owners != online:
        raise ProbeError(f"The saved Lootr owners do not match the two fixture clients: {output!r}")
    print(status)
    print("Lootr recorded a separate claim for both connected players.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=(
        "marker-text", "setup-machines", "setup-lootr", "verify-machines", "verify-lootr", "save",
        "setup-survival-power", "verify-survival-power",
    ))
    parser.add_argument("--dir", type=Path, required=True, help="Isolated server directory")
    parser.add_argument("--server", type=Path, help="Path to horizon-server.exe")
    args = parser.parse_args()
    if args.phase == "marker-text":
        print(marker_text(args.dir))
        return 0
    if args.server is None:
        parser.error("--server is required for live phases")
    try:
        console = Console(args.server, guard(args.dir))
        online = player_uuids(console)
        if args.phase == "setup-machines":
            setup_machines(console)
        elif args.phase == "setup-lootr":
            setup_lootr(console)
        elif args.phase == "verify-machines":
            verify_machines(console)
        elif args.phase == "verify-lootr":
            verify_lootr(console, online)
        elif args.phase == "setup-survival-power":
            setup_survival_power(console)
        elif args.phase == "verify-survival-power":
            verify_survival_power(console)
        else:
            print(console.expect("save-all flush", r"Saved the game|commands\.save\.success"))
    except (ProbeError, OSError, ValueError, subprocess.TimeoutExpired) as exc:
        print(f"Probe failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
