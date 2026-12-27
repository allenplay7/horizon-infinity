"""Exercise two existing disposable loopback guests without changing the world."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
import json
from pathlib import Path
import re
import subprocess
import time
import tomllib


ARMOR_PARTS = dict(enumerate(("head", "chest", "legs", "feet"), 560))
ITEM_ID = re.compile(r"[a-z0-9_.-]+:[a-z0-9_./-]+")
SNBT_TOKENS = re.compile(r"""
    (?P<string>"(?:[^"\\\x00-\x1f]|\\(?:["'\\/bfnrt]|x[0-9a-fA-F]{2}|u[0-9a-fA-F]{4}))*"
              | '(?:[^'\\\x00-\x1f]|\\(?:["'\\/bfnrt]|x[0-9a-fA-F]{2}|u[0-9a-fA-F]{4}))*')
    | \[(?P<array>[BIL]);(?P<values>[^\[\]"']*)\]
    | (?P<key>[a-zA-Z._][a-zA-Z0-9._+-]*) (?=\s*:)
    | (?P<number>[+-]?(?:\d+(?:\.\d*)?(?:[eE][+-]?\d+)?|Infinity|NaN)[bBsSlLfFdD]) (?=\s*[,}\]])
""", re.VERBOSE)


def unique_keys(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Duplicate control data key")
    return result


def check_snbt_token(match):
    if match["string"] is not None:
        # Translate the extra quote and hex escapes of the compact SNBT writer.
        def escape(part):
            token = part[0]
            if token.startswith(r"\x"):
                return r"\u00" + token[2:]
            return {r"\'": "'", '"': r'\"'}.get(token, token)

        inner = re.sub(r'\\(?:x[0-9a-fA-F]{2}|.)|"', escape, match["string"][1:-1])
        return '"' + inner + '"'
    if match["array"] is not None:
        suffix = {"B": "[bB]", "I": "", "L": "[lL]"}[match["array"]]
        integer = r"[+-]?\d+" + suffix
        if re.fullmatch(rf"\s*(?:{integer}(?:\s*,\s*{integer})*)?\s*", match["values"]) is None:
            raise ValueError("Malformed typed inventory component array")
        return "[]"
    return json.dumps(match[0])


def component_snapshot(text):
    if not isinstance(text, str):
        raise ValueError("Invalid inventory components")
    try:
        parsed = json.loads(text, object_pairs_hook=unique_keys)
    except json.JSONDecodeError:
        # The CLI also emits compact SNBT. Check its structure while retaining
        # the original text, including numeric types and array types.
        parsed = json.loads(SNBT_TOKENS.sub(check_snbt_token, text), object_pairs_hook=unique_keys)
        if not isinstance(parsed, dict):
            raise ValueError("Invalid inventory component compound")
        json.dumps(parsed, allow_nan=False)
        return "snbt", text
    if not isinstance(parsed, dict):
        raise ValueError("Invalid inventory component compound")
    return "json", json.dumps(parsed, sort_keys=True, allow_nan=False)


def stack_snapshot(row):
    item = row["item"]
    if item is None:
        if len(row) != 1:
            raise ValueError("Empty inventory slot has stack data")
        return None
    if not isinstance(item, str) or not ITEM_ID.fullmatch(item):
        raise ValueError("Invalid inventory item")
    if (set(row) - {"item", "count", "components", "damage", "max_damage", "durability_left"}
            or type(row.get("count")) is not int or row["count"] < 1):
        raise ValueError("Invalid inventory stack")
    damage = row.get("damage", 0)
    if type(damage) is not int or damage < 0:
        raise ValueError("Invalid inventory damage")
    durability = None
    if "max_damage" in row or "durability_left" in row:
        maximum, left = row.get("max_damage"), row.get("durability_left")
        if (type(maximum) is not int or maximum < 1 or type(left) is not int
                or left != max(maximum - damage, 0)):
            raise ValueError("Incomplete or inconsistent inventory durability")
        durability = maximum
    components = component_snapshot(row["components"]) if "components" in row else None
    return item, row["count"], components, damage, durability


def inventory_snapshot(inventory):
    slots = {}
    for name, expected in (("hotbar", range(9)), ("main", range(9, 36)),
                           ("armor", ARMOR_PARTS), ("offhand", (564,))):
        rows = [inventory[name]] if name == "offhand" else inventory[name]
        if not isinstance(rows, list) or len(rows) != len(expected):
            raise ValueError("Incomplete inventory slots")
        for row in rows:
            slot = row["slot"]
            if type(slot) is not int or slot not in expected or slot in slots:
                raise ValueError("Invalid or duplicate inventory slot")
            armor = name == "armor"
            if armor and row.get("part") != ARMOR_PARTS[slot]:
                raise ValueError("Invalid inventory armor slot")
            slots[slot] = stack_snapshot({key: val for key, val in row.items()
                                          if key != "slot" and not (armor and key == "part")})
    counts = Counter()
    for stack in slots.values():
        if stack is not None:
            counts[stack[0]] += stack[1]
    reported = inventory["counts"]
    if (not isinstance(reported, dict) or any(type(count) is not int for count in reported.values())
            or reported != dict(counts)):
        raise ValueError("Inventory counts do not match its slots")
    selected, held = inventory["selected"], inventory["held"]
    held_snapshot = stack_snapshot(held) if held is not None else None
    if (type(selected) is not int or not 1 <= selected <= 9 or (held is not None and held_snapshot is None)
            or held_snapshot != slots[selected - 1]):
        raise ValueError("Held stack does not match the selected slot")
    return tuple(sorted(slots.items()))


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
    result = json.loads(call(ctl, "--socket", guest.socket, "--timeout", 25, *args), object_pairs_hook=unique_keys)
    if not isinstance(result, dict) or "error" in result or result.get("ok") is False:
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


def recipe_index(text):
    """Require exactly one completed WASM JEI load since this guest reconnected."""
    events = re.findall(r"JEI crafting (host read starting|read:|ready:|unavailable)", text)
    expected = ["host read starting", "read:", "ready:"]
    if events != expected[:len(events)]:
        raise ValueError("Interrupted or repeated JEI index during reconnect")
    if len(events) < len(expected):
        return None
    read = re.search(r"JEI crafting read: (\d+) recipes, (\d+) bytes, host (\d+) ms, snapshot (\d+) ms", text)
    ready = re.search(r"JEI crafting ready: (\d+) recipes, (\d+) slices, longest (\d+) ms", text)
    if not read or not ready:
        raise ValueError("Incomplete JEI timing record")
    total, size, host, snapshot = map(int, read.groups())
    indexed, slices, longest = map(int, ready.groups())
    if total != 5588 or indexed != total or size == 0 or not (total <= slices * 256 and slices <= total):
        raise ValueError("Expected 5,588 indexed recipes in batches of at most 256")
    return {"recipes": total, "bytes": size, "host_ms": host, "snapshot_ms": snapshot,
            "slices": slices, "longest_ms": longest}


def verify_round(text, guest, jei):
    replied = verify_reply(text, guest)
    if not jei:
        return replied
    metrics = recipe_index(text)
    return metrics if replied else None


def check_inventories(together, expected=None):
    """Refuse to drop grid or cursor items and compare each guest separately."""
    snapshots = together("inventory")
    screens = together("status")
    if not isinstance(snapshots, list) or not isinstance(screens, list) or len(snapshots) != 2 or len(screens) != 2 or any(
        not isinstance(row, dict) or row.get("screen") != "playing" for row in screens
    ):
        raise ValueError("Close both guests' menus and check their inventories before reconnecting")
    for snapshot in snapshots:
        if not isinstance(snapshot, dict) or "carried" not in snapshot or snapshot["carried"] is not None:
            raise ValueError("Verify both cursors are empty before reconnecting")
    try:
        inventories = [inventory_snapshot(row) for row in snapshots]
    except (KeyError, TypeError, AttributeError, ValueError, RecursionError):
        raise ValueError("Cannot verify complete guest inventory slots") from None
    if expected is not None and inventories != expected:
        raise ValueError("Guest inventory slots changed during reconnect testing")
    return inventories


def run(game, server, guests, rounds, *, jei=False):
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

    records = []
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
        def results():
            return [verify_round(segment(g.log, offset), g, jei) for g, offset in zip(guests, offsets)]

        wait_for(lambda: all(results()), "both block replies and requested recipe indexes")
        check_server()
        check_inventories(together, baseline)
        finished = results()
        if not all(finished):
            raise ValueError("A client lost its result before the round ended")
        if jei:
            records.append(dict(zip((g.block for g in guests), finished, strict=True)))
        print(f"Round {number + 1} passed for both guests", flush=True)
    return records


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game", type=Path)
    parser.add_argument("server", type=Path)
    parser.add_argument("--chest", nargs=3, metavar=("NAME", "SOCKET", "LOG"), required=True)
    parser.add_argument("--barrel", nargs=3, metavar=("NAME", "SOCKET", "LOG"), required=True)
    parser.add_argument("--rounds", type=int, default=20)
    parser.add_argument("--jei-report", type=Path, metavar="NEW_JSON",
                        help="Also verify full Outlands WASM JEI on each rejoin and record timings")
    args = parser.parse_args()
    guests = [Guest(name, Path(socket), Path(log), block, item)
              for (name, socket, log), block, item in [(args.chest, "chest", "emerald"),
                                                         (args.barrel, "barrel", "diamond")]]
    try:
        if args.jei_report and (args.jei_report.exists() or args.jei_report.is_symlink()
                                or not args.jei_report.parent.is_dir()):
            raise ValueError("Use a new report path in an existing directory")
        results = run(args.game, args.server, guests, args.rounds, jei=bool(args.jei_report))
        if args.jei_report:
            with args.jei_report.open("x", encoding="utf-8") as stream:
                json.dump({"rounds": results}, stream, indent=2)
                stream.write("\n")
    except (ValueError, OSError, KeyError, subprocess.TimeoutExpired) as error:
        raise SystemExit(str(error)) from None
