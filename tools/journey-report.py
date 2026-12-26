"""Summarize a bounded Horizon controller JSONL trace without publishing its raw data."""
import argparse
import gzip
from collections import Counter
import json
import math
from pathlib import Path
import re


MAX_LINE = 256 * 1024
MAX_ROWS = 100_000
ID = re.compile(r"[a-z0-9_.-]{1,48}:[a-z0-9_.-]{1,96}\Z")
READ = {"status", "screen", "menu", "ui", "inventory", "state", "block", "blocks",
        "find-block", "looking-at", "wait", "wait-ready", "wait-for", "screenshot"}
PLAY = {"goto", "move", "look-at", "look-at-block", "select", "interact", "place", "break", "drop",
        "use", "use-item", "sneak", "open-inventory", "close", "pause", "resume", "quit",
        "respawn", "click-slot", "click-gui", "click-at", "mouse-move"}
MOVEMENT = {"goto", "move", "hold", "key"}
UI = {"playing", "inventory", "container", "station", "paused", "pause", "title", "options", "other"}
STATIONS = {"Stonecutter", "Furnace", "BlastFurnace", "Smoker", "Crafting"}
KEYS = set("w a s d e r q space ctrl left.shift right.shift escape grave grave.accent backquote "
           "up down left right enter tab backspace".split()) | set("123456789")
MARKERS = {"empty_spawn", "first_ore", "nether_arrival", "first_terminal", "storage_deposit",
           "storage_withdraw", "pre_reopen", "post_reopen"}
AIR = {"minecraft:air", "minecraft:cave_air", "minecraft:void_air"}


class TraceError(ValueError):
    pass


def item_id(value):
    return isinstance(value, str) and ID.fullmatch(value) and ".." not in value and "//" not in value


def counts(value):
    if not isinstance(value, dict) or len(value) > 512:
        return None
    if any(not item_id(k) or type(v) is not int or not 0 <= v <= 1_000_000 for k, v in value.items()):
        return None
    return {key: qty for key, qty in sorted(value.items()) if qty}


def number(value, bound=32_000_000):
    return type(value) in (int, float) and -bound <= value <= bound


def succeeded(response):
    return response.get("ok") is not False and not response.get("error")


def visible_slots(response):
    result = {}
    slots = response.get("slots")
    if not isinstance(slots, list):
        return result
    for slot in slots:
        if not isinstance(slot, dict) or type(slot.get("slot")) is not int:
            continue
        index = slot["slot"]
        if not 0 <= index <= 999:
            continue
        stack = slot.get("stack", slot)
        if not isinstance(stack, dict):
            continue
        item = stack.get("item", stack.get("id"))
        qty = stack.get("count")
        if item_id(item) and type(qty) is int and 0 < qty <= 1_000_000:
            result[index] = {"item": item, "count": qty}
    return result


def validate_action(args, response, line, screen):
    def reject():
        raise TraceError(f"line {line}: unrecognized or unsafe control action")

    if not isinstance(args, list) or not args or not all(isinstance(value, str) for value in args):
        reject()
    action, *operands = args
    if response.get("allow_cheats") is True or response.get("cheats") is True:
        raise TraceError(f"line {line}: cheats are enabled")
    if response.get("creative") is True or response.get("game_mode", response.get("gamemode")) in (
            "creative", "spectator", "adventure", 1, 2, 3):
        raise TraceError(f"line {line}: non-survival mode observed")
    if action in {"key", "hold", "release"}:
        if not operands or len(operands) > 3:
            reject()
        key = operands[0].removeprefix("key.keyboard.")
        if key not in KEYS or any(part not in {"down", "up", "press", "tap"}
                                  and not re.fullmatch(r"\d+(\.\d+)?", part)
                                  for part in operands[1:]):
            reject()
    elif action == "mouse":
        if (screen != "playing" or len(operands) != 2 or operands[0] != "right"
                or operands[1] not in {"down", "up", "click"}):
            reject()
    elif action == "open":
        if (len(operands) not in (1, 2) or not re.fullmatch(r"[A-Za-z0-9_ -]{1,80}", operands[0])
                or (len(operands) == 2 and not re.fullmatch(r"-?\d{1,19}", operands[1]))):
            reject()
    elif action == "milestone":
        if len(operands) != 1 or operands[0] not in MARKERS:
            reject()
    elif action == "click":
        if not operands or not re.fullmatch(r"slot-\d{1,3}", operands[0]):
            reject()
        if any(part not in {"shift", "right"} for part in operands[1:]):
            reject()
    elif action in {"click-gui", "click-at", "click-slot"}:
        if screen not in {"inventory", "container", "station"}:
            reject()
        numeric = 1 if action == "click-slot" else 2
        if len(operands) < numeric or any(not re.fullmatch(r"-?\d{1,5}(\.\d+)?", x)
                                          for x in operands[:numeric]):
            reject()
        if any(part not in {"shift", "right"} for part in operands[numeric:]):
            reject()
    elif action not in READ and action not in PLAY:
        reject()
    if action == "goto" and "--direct" in operands:
        reject()
    return action


def read_trace(path):
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rb") as stream:
        line = 0
        while raw := stream.readline(MAX_LINE + 1):
            line += 1
            if line > MAX_ROWS or len(raw) > MAX_LINE:
                raise TraceError(f"line {line}: trace size limit exceeded")
            raw = raw.removeprefix(b"\xef\xbb\xbf") if line == 1 else raw
            if not raw.strip():
                continue
            try:
                payload = json.loads(raw)
            except (ValueError, RecursionError):
                if not raw.endswith(b"\n"):
                    yield line, None
                    return
                raise TraceError(f"line {line}: invalid JSON record") from None
            if not isinstance(payload, list) or len(payload) != 2 or not isinstance(payload[1], dict):
                raise TraceError(f"line {line}: expected [arguments, response]")
            yield line, payload


def report(path):
    operations, failed, mined, loot = Counter(), Counter(), Counter(), Counter()
    audits, markers, actions, reopens = [], [], [], []
    inventory = before = None
    screen = station = None
    result = {}
    last_position = last_inventory_line = last_menu = None
    positions = 0
    initial_empty = None
    creative_false = confirmed_survival = movements = pending_walk = 0
    distance = 0.0
    partial = False
    ended = None
    reopening = None
    screen_size = None
    hopper_opening = False
    for line, payload in read_trace(path):
        if payload is None:
            partial = True
            break
        args, response = payload
        # A hopper interaction can report the old screen for one frame. Permit
        # only the immediate quick transfer from one of its five container slots.
        transfer = (hopper_opening and isinstance(args, list) and len(args) == 3
                    and args[0] == "click-slot" and args[1] in ("300", "301", "302", "303", "304")
                    and args[2] == "shift")
        action = validate_action(args, response, line, "container" if transfer else screen)
        block_info = response.get("block")
        hopper_opening = (action == "interact" and response.get("ok") is True and succeeded(response)
                          and response.get("screen") == "playing" and isinstance(block_info, dict)
                          and block_info.get("block") == "minecraft:hopper"
                          and block_info.get("loaded") is True and len(args) == 4
                          and isinstance(block_info.get("pos"), list)
                          and list(map(str, block_info["pos"])) == args[1:])
        operations[action] += 1
        if not succeeded(response):
            failed[action] += 1
            continue
        if isinstance(response.get("screen"), str) and response["screen"] in UI - {"other"}:
            screen = response["screen"]
        if action in {"state", "status"} and response.get("game_mode", response.get("gamemode")) == "survival":
            confirmed_survival += 1
        if action == "status":
            player = response.get("player")
            current = response.get("position", player.get("position") if isinstance(player, dict) else None)
            if response.get("creative") is False:
                creative_false += 1
            if isinstance(current, list) and len(current) == 3 and all(number(x) for x in current):
                if ended is not None and reopening is None:
                    reopening = {"quit_line": ended[0], "open_line": None, "status_after_line": line}
                    reopens.append(reopening)
                    inventory, last_inventory_line = None, None
                positions += 1
                if last_position is not None and pending_walk:
                    delta = math.dist(current, last_position)
                    if delta >= 0.25:
                        distance += delta
                        movements += 1
                last_position, pending_walk = current, 0
                if reopening is not None:
                    reopening["status_after_line"] = line
        if action in MOVEMENT:
            pending_walk += 1
        if action == "break" and response.get("ok") is True:
            block = response.get("block_before")
            after = response.get("block")
            after = after.get("block") if isinstance(after, dict) else after
            if item_id(block) and block not in AIR and isinstance(after, str) and after in AIR:
                mined[block] += 1
                loot.update(counts(response.get("picked_up")) or {})
        if action in {"screen", "menu"}:
            if "slots" in response:
                visible = visible_slots(response)
                result = {slot: visible[slot] for slot in (200, 650) if slot in visible}
                last_menu = {"line": line, "screen": screen, "slots": visible}
            if isinstance(response.get("station"), str) and response["station"] in STATIONS:
                station = response["station"]
            if type(response.get("craft_size")) is int and response["craft_size"] in (2, 3):
                screen_size = response["craft_size"]
        if action in {"open-inventory", "interact", "close", "resume", "pause", "quit", "open"}:
            before, actions, result, station, screen_size = None, [], {}, None, None
            last_menu = None
        if action == "quit":
            ended = (line, inventory)
            last_position, pending_walk = None, 0
        if action == "open":
            last_position, pending_walk = None, 0
            if ended is not None:
                reopening = {"quit_line": ended[0], "open_line": line, "status_after_line": None}
                reopens.append(reopening)
            inventory, last_inventory_line = None, None
        if action in {"click-slot", "click"}:
            if before is None:
                before = inventory
            slot = args[1].removeprefix("slot-")
            if slot == "200" or (slot == "650" and station is not None):
                index = int(slot)
                actions.append((line, index, result.get(index), station if index == 650 else screen_size))
                result.pop(index, None)
        if action == "inventory":
            current = counts(response.get("counts"))
            if current is None:
                before, actions, inventory, last_inventory_line = None, [], None, None
                continue
            if initial_empty is None:
                initial_empty = not current
            if reopening is not None and reopening["status_after_line"] is not None:
                reopening["inventory_after_line"] = line
                reopening["matches_last_pre_quit_inventory"] = ended[1] == current if ended[1] is not None else None
                reopening, ended = None, None
            if before is not None and actions:
                added = {item: n - before.get(item, 0) for item, n in current.items() if n > before.get(item, 0)}
                removed = {item: n - current.get(item, 0) for item, n in before.items() if n > current.get(item, 0)}
                if added:
                    indices = {take[1] for take in actions}
                    observed = {take[2]["item"] for take in actions if take[2] is not None}
                    exact = bool(observed) and set(added) <= observed
                    audits.append({
                        "inventory_line": line, "take_lines": [take[0] for take in actions],
                        "kind": "crafting" if indices == {200} else "station" if indices == {650} else "mixed",
                        "added": added, "removed": removed, "result_slot_ids_confirm_added_items": exact,
                        "menus_observed": sorted({str(take[3]) for take in actions if take[3] is not None}),
                        "pre_take_results": [take[2] for take in actions if take[2] is not None],
                    })
                before, actions = None, []
            inventory, last_inventory_line = current, line
        elif action == "milestone":
            markers.append({"milestone": args[1], "line": line, "latest_inventory": inventory,
                            "inventory_line": last_inventory_line, "latest_menu_observation": last_menu})
        elif action in {"break", "place", "drop", "move", "goto", "use", "use-item", "wait-for",
                        "click-at", "click-gui"}:
            before, actions = None, []
    return {
        "schema": 1, "scope": "Observed controls and snapshots from the supplied trace only.",
        "safety": "No disallowed control actions or non-survival mode observations in parsed rows.",
        "ignored_incomplete_final_line": partial,
        "actions": dict(operations), "failed_actions": dict(failed),
        "first_inventory_snapshot_empty": initial_empty,
        "mode_observations": {"creative_false": creative_false, "explicit_survival": confirmed_survival},
        "movement": {"position_samples": positions, "intervals_with_movement": movements,
                     "sampled_displacement_blocks": round(distance, 2)},
        "mining": {"broken_to_air": dict(mined), "pickups_reported_by_break": dict(loot)},
        "inventory_output_windows": audits, "milestones": markers,
        "quit_reopen_observations": reopens, "last_inventory": inventory,
        "limitations": [
            "The report cannot detect actions omitted from or outside the supplied controller trace.",
            "Creative false alone is insufficient to distinguish all game modes.",
            "Displacement uses consecutive observed positions and is not distance traveled.",
            "Inventory gains around result clicks are observations, not recipe verification.",
            "Reopen compares observed inventories and does not establish world identity or container persistence.",
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trace", type=Path)
    parser.add_argument("--output", type=Path, help="write the portable report to a new file")
    args = parser.parse_args()
    try:
        document = json.dumps(report(args.trace), indent=2, sort_keys=True) + "\n"
        if args.output:
            with args.output.open("x", encoding="utf-8", newline="\n") as stream:
                stream.write(document)
        else:
            print(document, end="")
    except (OSError, TraceError) as exc:
        reason = str(exc) if isinstance(exc, TraceError) else "could not read trace or create new report"
        parser.exit(1, reason + "\n")


if __name__ == "__main__":
    main()
