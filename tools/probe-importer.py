"""Exercise a disposable, powered Outlands test network across a restart.

This changes inventories and steps a frozen server. Read the fixture instructions in
integrations/energy/controller/README.md first. Never use a player's world.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import time
import tomllib


ROOT = Path(__file__).resolve().parents[1]
MINER = "273 195 259"
DRIVE = "273 196 261"
CONTROLLER = "273 196 259"
GRID = "273 196 260"
PORT = "273 195 260"
AMOUNT = 'Items[0].components."minecraft:custom_data".ayudantes_disk_items[0].n'


def require(condition, message):
    if not condition:
        raise ValueError(message)


def console(exe, folder):
    config = tomllib.loads((folder / "server.toml").read_text("utf8"))
    require(config["server"]["bind"] == "127.0.0.1" and config["world"]["name"] == "InfinityPress",
            "Requires a disposable InfinityPress loopback server")
    pin = json.loads((ROOT / "pack/miner-power.json").read_bytes())
    archive = folder / "horizon-mods" / pin["file"]
    require(sha256(archive.read_bytes()).hexdigest() == pin["sha256"], "Unexpected storage build")

    def send(command):
        return subprocess.check_output([exe, "--dir", folder, "cmd", command],
                                       timeout=30, encoding="utf8").strip()

    return send


def read(send, pos, key):
    result = send(f"data get block {pos} {key}")
    if "Found no elements" in result and key == "Items":
        return ""
    require("block data: " in result, result)
    return result.partition("block data: ")[2]


def inventory(send):
    output = read(send, MINER, "Items")
    disk = read(send, DRIVE, "Items")
    source = 0
    stored = None
    if output:
        require(output.count("id:") == output.count("count:") == output.count("Slot:") == 1
                and "components:" not in output and 'id: "minecraft:cobblestone"' in output
                and "Slot: 0b" in output, output)
        source = int(re.search(r"count: (\d+)", output)[1])
    if disk:
        require(disk.count("Slot:") == 1 and "Slot: 0b" in disk and
                'id: "refined_storage_horizon:disco_1k"' in disk, disk)
        counts = re.findall(r"\bn: (\d+)L", disk)
        require(len(counts) <= 1 and disk.count('id: "minecraft:cobblestone"') == len(counts)
                and disk.count("id:") == len(counts) + 1, disk)
        stored = int(counts[0]) if counts else 0
    return source, stored


def tick(send):
    return int(re.search(r"(\d+) tick", send("time query gametime"))[1])


def step(send, ticks):
    goal = tick(send) + ticks
    result = send(f"tick step {ticks}")
    require("Stepping" in result, result)
    end = time.monotonic() + ticks / 20 + 10
    while tick(send) < goal:
        require(time.monotonic() < end, "No tick progress. Check the connected guest.")
        time.sleep(0.1)
    require(tick(send) == goal, "Server must stay frozen between steps")


def check(send, label, before, after, ticks=20):
    start = inventory(send)
    require(start == before, f"{label} expected {before}, found {start}")
    step(send, ticks)
    result = inventory(send)
    require(result == after and sum(filter(None, result)) == sum(filter(None, before)),
            f"{label} expected {after}, found {result}")
    require(int(read(send, CONTROLLER, "energy")) > 0, "Controller power lost")
    print(label, start, "->", result, flush=True)


def run(send, stage):
    for pos, block in ((MINER, "infinity_nexus_miner:miner"),
                       (CONTROLLER, "refined_storage_horizon:controlador_red"),
                       (GRID, "refined_storage_horizon:panel_almacen_1"),
                       (DRIVE, "refined_storage_horizon:drive_almacen"),
                       (PORT, "refined_storage_horizon:importador[facing=south]")):
        require("Test passed" in send(f"execute if block {pos} {block}"), f"Expected {block} at {pos}")
    start = tick(send)
    time.sleep(0.4)
    require(start == tick(send) and int(read(send, CONTROLLER, "energy")) >= 100,
            "Connect a guest, power the network and freeze ticks")
    if stage == "resume":
        check(send, "restart", (15, 1024), (15, 1024))
        send(f"data modify block {DRIVE} {AMOUNT} set value 1009L")
        check(send, "room restored", (15, 1009), (0, 1024))
        return

    require(inventory(send) == (0, None), "Start with empty fixture inventories")
    load = f'data merge block {MINER} {{Items:[{{Slot:0b,id:"minecraft:cobblestone",count:37}}]}}'
    send(load)
    check(send, "missing disk", (37, None), (37, None), 40)
    send(f'data merge block {DRIVE} {{rs_acceso:2,Items:[{{Slot:0b,id:"refined_storage_horizon:disco_1k",count:1}}]}}')
    check(send, "extract only", (37, 0), (37, 0))
    send(f"data merge block {DRIVE} {{rs_acceso:0}}")
    check(send, "writable", (37, 0), (0, 37))
    send(f"data modify block {DRIVE} {AMOUNT} set value 1023L")
    send(load)
    check(send, "one space", (37, 1023), (36, 1024))
    check(send, "full", (36, 1024), (36, 1024), 80)
    send(f"data modify block {DRIVE} {AMOUNT} set value 1003L")
    check(send, "21 spaces", (36, 1003), (15, 1024))
    check(send, "waiting", (15, 1024), (15, 1024), 40)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("server_exe", type=Path)
    parser.add_argument("fixture_dir", type=Path)
    parser.add_argument("stage", choices=["start", "resume"])
    args = parser.parse_args()
    run(console(args.server_exe.resolve(), args.fixture_dir.resolve()), args.stage)
