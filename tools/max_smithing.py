"""Verify a recorded Max JEI smithing transfer while the same menu stays open."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re

ITEMS = ("minecraft:netherite_upgrade_smithing_template", "minecraft:diamond_sword",
         "minecraft:netherite_ingot")
RESULT = "minecraft:netherite_sword"
PLAYER_SLOTS = set(range(36))
INPUT_SLOTS = (600, 601, 602)
RESULT_SLOT = 650
STATION_SLOTS = (*INPUT_SLOTS, RESULT_SLOT)
CASES = {"missing-second": 1, "missing-third": 2, "complete": None}
HEADER = re.compile(r"inputs=3 kinds=40 station_slots=4 candidates=36 first_candidates=\[.*\]")
CLICK = re.compile(r"input (\d+): click=true item=(\S+) required=1 "
                   r"source=1->0 station=0->1 landed=true")


def require(condition, problem):
    if not condition:
        raise ValueError(problem)


def menu(snapshot):
    if isinstance(snapshot.get("screen"), dict):
        snapshot = snapshot["screen"]
    require(snapshot.get("screen") == "station" and snapshot.get("station") == "Smithing",
            "Expected an open controller Smithing menu")
    require("carried" in snapshot and snapshot["carried"] is None,
            "Expected a recorded empty carried stack")
    slots = {}
    for row in snapshot["slots"]:
        slot = row["slot"]
        require(type(slot) is int and slot not in slots, "Invalid or duplicate controller slot")
        item = row["item"]
        count = row.get("count", 0)
        require((item is None and type(count) is int and count == 0)
                or (isinstance(item, str) and re.fullmatch(r"[a-z0-9_.-]+:[a-z0-9_./-]+", item)
                    and type(count) is int and count > 0), f"Invalid stack in controller slot {slot}")
        slots[slot] = {key: value for key, value in row.items() if key != "slot"} if item is not None else None
    require(slots.keys() == PLAYER_SLOTS | set(STATION_SLOTS),
            "Expected all 36 player slots and the four smithing slots")
    return slots, snapshot.get("container")


def scalar(stack):
    return (stack["item"], stack["count"]) if stack else (None, 0)


def check(before, after, trace, case):
    prior, container = menu(before)
    current, after_container = menu(after)
    require(container == after_container, "The controller menu container changed")
    require(all(prior[slot] is None for slot in STATION_SLOTS), "Smithing station was not empty before transfer")
    inventory = Counter()
    sources = {}
    for slot in sorted(PLAYER_SLOTS):
        stack = prior[slot]
        if stack is not None:
            item, count = scalar(stack)
            inventory[item] += count
            sources[item] = slot
    missing = CASES[case]
    require([inventory[item] for item in ITEMS] == [int(index != missing) for index in range(3)],
            "Incorrect or duplicate test ingredients before the click")
    require(inventory[RESULT] == 0, "Start with no netherite sword")
    lines = trace.strip().splitlines()
    require(lines and HEADER.fullmatch(lines[0]), "Trace is not a three-ingredient smithing transfer")
    if missing is not None:
        require(not any("click=" in line for line in lines[1:]), "JEI clicked a slot before rejecting the recipe")
        expected = f"input {missing}: no distinct inventory stack met the required count"
        require(lines[1:] == [expected], "Wrong missing input index or unexpected transfer trace")
        require(prior == current, "Inventory or station slots changed before rejection")
    else:
        clicks = [CLICK.fullmatch(line) for line in lines[1:]]
        require(len(clicks) == 3 and all(clicks), "Expected exactly three successful transfer clicks")
        require([click.groups() for click in clicks] == [(str(index), item) for index, item in enumerate(ITEMS)],
                "Wrong ingredient index, order or item in transfer trace")
        for index, item in enumerate(ITEMS):
            source = sources[item]
            require(current[source] is None and current[INPUT_SLOTS[index]] == prior[source],
                    f"Ingredient or stack data differs after transfer: {item}")
        fixed_slots = PLAYER_SLOTS - {sources[item] for item in ITEMS}
        require(all(current[slot] == prior[slot] for slot in fixed_slots), "Unrelated player inventory changed")
        require(scalar(current[RESULT_SLOT]) == (RESULT, 1), "Expected one netherite sword in the result slot")
    return {"case": case, "expected_missing_index": missing, "verified": True,
            "station": {slot: current[slot] for slot in STATION_SLOTS}}


def verify(before_path, after_path, trace_path, case):
    before_time = before_path.stat().st_mtime_ns
    trace_time = trace_path.stat().st_mtime_ns
    after_time = after_path.stat().st_mtime_ns
    require(before_time < trace_time <= after_time, "Trace is stale or outside the pre/post snapshot window")
    before = json.loads(before_path.read_bytes())
    after = json.loads(after_path.read_bytes())
    trace = trace_path.read_text(encoding="utf-8-sig")
    return check(before, after, trace, case)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", choices=CASES, required=True)
    parser.add_argument("--before", type=Path, required=True, help="Pre-click controller screen JSON")
    parser.add_argument("--after", type=Path, required=True, help="Post-click controller screen JSON")
    parser.add_argument("--trace", type=Path, required=True, help="Live JEI transfer-station.txt")
    args = parser.parse_args(argv)
    try:
        result = verify(args.before, args.after, args.trace, args.case)
    except (KeyError, OSError, TypeError, ValueError) as error:
        parser.exit(1, f"Smithing evidence failed: {error}\n")
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
