"""Exercise two existing disposable loopback guests without changing the world."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
import json
from pathlib import Path
import re
import subprocess
import time
import tomllib


@dataclass(frozen=True)
class Guest:
    name: str
    socket: Path
    log: Path
    block: str
    item: str


def wait_for(predicate, label, timeout=20):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return
        time.sleep(0.08)
    raise ValueError(f"Timed out waiting for {label}")


def call(exe, *args):
    result = subprocess.run([str(exe), *map(str, args)], capture_output=True, timeout=35)
    if result.returncode:
        raise ValueError(f"{exe.name} refused the test operation")
    return result.stdout.decode("utf-8", errors="replace").strip()


def control(ctl, guest, *args):
    result = json.loads(call(ctl, "--socket", guest.socket, "--timeout", 25, *args))
    if "error" in result or result.get("ok") is False:
        raise ValueError(f"Control operation failed for {guest.block}")
    return result


def segment(path, offset):
    with path.open("rb") as f:
        if f.seek(0, 2) < offset:
            raise ValueError("Log rotated during test")
        f.seek(offset)
        return f.read().decode("utf-8", errors="replace")


def verify_reply(text, guest):
    if re.search(r"stopped its group|wasm trap:|a mod's payload handler failed|payload gearbox_waila:\S+ failed", text):
        raise ValueError(f"Mod failure during {guest.block} check")
    for line in text.splitlines():
        if f"waila: first reply for minecraft:{guest.block}:" in line:
            if f"minecraft:{guest.block}: 1 stacks " not in line or f'minecraft:{guest.item}"' not in line.replace('\\"', '"'):
                raise ValueError(f"Unexpected contents reported for {guest.block}")
            return True
    return False


def check_inventories(together, expected=None):
    """Refuse to drop grid or cursor items and compare each guest separately."""
    snapshots = together("inventory")
    screens = together("status")
    if len(snapshots) != 2 or len(screens) != 2 or any(
        row.get("screen") != "playing" for row in screens
    ):
        raise ValueError("Close both guests' menus and check their inventories before reconnecting")
    for snapshot in snapshots:
        if "carried" not in snapshot or snapshot["carried"] is not None:
            raise ValueError("Verify both cursors are empty before reconnecting")
        if not isinstance(snapshot.get("counts"), dict):
            raise ValueError("Cannot verify guest item counts")
    counts = [row["counts"] for row in snapshots]
    if expected is not None and counts != expected:
        raise ValueError("Guest item counts changed during reconnect testing")
    return counts


def run(game, server, guests, rounds):
    if len(guests) != 2 or not 1 <= rounds <= 100:
        raise ValueError("Supply two guests and 1 to 100 rounds")
    config = tomllib.loads((server / "server.toml").read_text("utf-8"))
    network = config["server"]
    if network["bind"] != "127.0.0.1":
        raise ValueError("Use a disposable loopback server")
    address = f'127.0.0.1:{network["port"]}'
    ctl = game / "horizon-ctl.exe"
    server_log = server / "logs/latest.log"

    def online():
        line = call(game / "horizon-server.exe", "--dir", server, "cmd", "list")
        match = re.fullmatch(r"There are (\d+) of a max of \d+ players online:(.*)", line)
        if not match:
            raise ValueError("Cannot verify the local server player list")
        return {p.strip() for p in match[2].split(",") if p.strip()}

    def together(*args):
        with ThreadPoolExecutor(2) as pool:
            return list(pool.map(lambda guest: control(ctl, guest, *args), guests))

    def screens(state):
        return all(row.get("screen") == state for row in together("status"))

    if len({g.socket.resolve() for g in guests}) != 2 or len({g.log.resolve() for g in guests}) != 2:
        raise ValueError("Use separate client sockets and logs")
    names = {g.name for g in guests}
    if len(names) != 2 or online() != names or not screens("playing"):
        raise ValueError("Only the two named test guests should be playing")
    server_offset = server_log.stat().st_size
    for g in guests:
        if not verify_reply(segment(g.log, 0), g):
            raise ValueError(f"Missing initial {g.block} response")

    def check_server():
        if re.search(r"stopped its group|wasm trap:|payload gearbox_waila:\S+ failed",
                     segment(server_log, server_offset)):
            raise ValueError("Server fault during reconnect test")

    baseline = check_inventories(together)
    for number in range(rounds):
        time.sleep((number % 6) * 0.043)
        check_inventories(together, baseline)
        together("disconnect")
        wait_for(lambda: screens("title"), "both clients to leave")
        wait_for(lambda: not online(), "an empty server")
        check_server()
        offsets = [g.log.stat().st_size for g in guests]
        with ThreadPoolExecutor(2) as pool:
            list(pool.map(lambda g: control(ctl, g, "connect", address, g.name), guests))
        wait_for(lambda: screens("playing") and online() == names, "both guests to return")
        for guest, offset in zip(guests, offsets):
            wait_for(lambda: verify_reply(segment(guest.log, offset), guest), guest.block)
        check_server()
        check_inventories(together, baseline)
        print(f"Round {number + 1} passed for both guests", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game", type=Path)
    parser.add_argument("server", type=Path)
    parser.add_argument("--chest", nargs=3, metavar=("NAME", "SOCKET", "LOG"), required=True)
    parser.add_argument("--barrel", nargs=3, metavar=("NAME", "SOCKET", "LOG"), required=True)
    parser.add_argument("--rounds", type=int, default=20)
    args = parser.parse_args()
    guests = [Guest(name, Path(socket), Path(log), block, item)
              for (name, socket, log), block, item in [(args.chest, "chest", "emerald"),
                                                         (args.barrel, "barrel", "diamond")]]
    try:
        run(args.game, args.server, guests, args.rounds)
    except (ValueError, OSError, KeyError, subprocess.TimeoutExpired) as error:
        raise SystemExit(str(error)) from None
