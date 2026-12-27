"""Sample a loaded Workshop field or summarize a recorded growth trial."""
import argparse
import json
from pathlib import Path
import re
import subprocess

ROWS = {"inferium": (1, 3, 5, 7), "wheat": (0, 2, 6, 8)}
CROPS = {"inferium": "mysticalagriculture:inferium_crop", "wheat": "minecraft:wheat"}


def sample(tick, plots, ground):
    # Fixed coordinates in the isolated 9 x 9 field. No actions are sent to the player.
    if ground != {"minecraft:farmland": 80, "minecraft:water": 1}:
        raise ValueError("Field no longer has 80 farmland and one water block")
    cells = {(x, z): state for x, y, z, state in plots if y == 220}
    if len(plots) != 73 or len(cells) != 73 or cells.get((4, 4)) != "minecraft:sea_lantern":
        raise ValueError("Unexpected field layout")
    row = {"tick": tick}
    for name, rows in ROWS.items():
        ages = []
        for z in rows:
            for x in range(9):
                match = re.fullmatch(re.escape(CROPS[name]) + r"\[age=([0-7])\]", cells.get((x, z), ""))
                if not match:
                    raise ValueError(f"Expected {name} at {x} 220 {z}")
                ages.append(match[1])
        row[name] = "".join(ages)
    return row


def observe(ctl, socket):
    def read(*args):
        return json.loads(subprocess.check_output([str(ctl), "--socket", str(socket), *args]))

    speed = read("command", "gamerule minecraft:random_tick_speed")["chat"][0]
    if not re.search(r"random_tick_speed is currently set to 3$", speed):
        raise ValueError("Expected the default random tick speed of 3")
    time = read("command", "time query gametime")["chat"][0]
    tick = int(re.fullmatch(r"The game time is (\d+) tick\(s\)", time)[1])
    plots = read("blocks", "0", "220", "0", "8", "220", "8")["blocks"]
    ground = read("blocks", "0", "219", "0", "8", "219", "8")["counts"]
    return sample(tick, plots, ground)


def summarize(start, samples):
    """Give intervals for the first and half-ripe observations, in game ticks."""
    result = {}
    if not samples:
        raise ValueError("No growth samples")
    for crop in ROWS:
        previous, prior = start, "0" * 36
        milestones = {}
        for row in samples:
            tick, ages = row["tick"], row[crop]
            if type(tick) is not int or tick <= previous or not re.fullmatch("[0-7]{36}", ages):
                raise ValueError("Incorrect sample order, age or crop count")
            if any(a > b for a, b in zip(prior, ages)):
                raise ValueError(f"{crop} regressed at tick {tick}")
            for count in (1, 18, 36):
                if ages.count("7") >= count:
                    milestones.setdefault(str(count), [previous - start, tick - start])
            previous, prior = tick, ages
        result[crop] = {"ripe": prior.count("7"), "intervals": milestones}
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("record", type=Path, nargs="?", help="Recorded JSON trial")
    parser.add_argument("--ctl", type=Path, help="Path to horizon-ctl")
    parser.add_argument("--socket", type=Path, help="Running test client's control socket")
    args = parser.parse_args()
    if args.record and not (args.socket or args.ctl):
        data = json.loads(args.record.read_bytes())
        print(json.dumps(summarize(data["start"], data["samples"]), indent=2))
    elif args.ctl and args.socket and not args.record:
        print(json.dumps(observe(args.ctl, args.socket)))
    else:
        parser.error("Provide a record or use --ctl and --socket together")
