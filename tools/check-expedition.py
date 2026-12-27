"""Audit one saved Horizon Infinity Expedition player's milestones offline."""

import argparse
import json
import runpy
from pathlib import Path

QUEST_TOOL = Path(__file__).with_name("quests.py")


class AuditError(ValueError):
    """A validation error whose public message contains no save data."""


class PrivateParser(argparse.ArgumentParser):
    def error(self, message):
        super().error("Supply one advancement file and the optional audit flags.")


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise AuditError("A save file contains duplicate JSON keys.")
        result[key] = value
    return result


def read_save(path, kind):
    try:
        data = json.loads(path.read_bytes(), object_pairs_hook=unique_object)
    except AuditError:
        raise
    except (OSError, ValueError, RecursionError, OverflowError):
        raise AuditError(f"Cannot read a valid {kind} JSON file.") from None
    if (not isinstance(data, dict) or type(data.get("DataVersion")) is not int
            or data["DataVersion"] < 0):
        raise AuditError(f"Invalid {kind} save structure.")
    return data


def completed_advancements(path, definitions):
    data = read_save(path, "advancement")
    completed = set()
    for identifier, record in data.items():
        if identifier == "DataVersion":
            continue
        if (":" not in identifier or not isinstance(record, dict)
                or type(record.get("done")) is not bool
                or not isinstance(record.get("criteria"), dict)
                or not all(isinstance(stamp, str) for stamp in record["criteria"].values())
                or (record["done"] and not record["criteria"])):
            raise AuditError("Invalid advancement record.")
        if record["done"]:
            known = definitions.get(identifier)
            if known is not None and record["criteria"].keys() != known["criteria"].keys():
                raise AuditError("A completed Expedition advancement has unexpected criteria.")
            completed.add(identifier)
    return completed


def lootr_claims(advancements):
    folder = advancements.parent
    if folder.name != "advancements" or folder.parent.name != "players":
        raise AuditError("Lootr audit requires a file inside players/advancements.")
    try:
        players = folder.parent.resolve(strict=True)
        stats = players / "stats" / advancements.name
        resolved_advancements = advancements.resolve(strict=True)
        resolved_stats = stats.resolve(strict=True)
    except (OSError, RuntimeError, ValueError):
        raise AuditError("Cannot locate the matching player statistics file.") from None
    if resolved_advancements != players / "advancements" / advancements.name or resolved_stats != stats:
        raise AuditError("Lootr audit requires matching local player files without redirects.")
    data = read_save(stats, "statistics")
    counters = data.get("stats")
    if not isinstance(counters, dict) or not all(
        isinstance(group, dict) and all(type(count) is int for count in group.values())
        for group in counters.values()
    ):
        raise AuditError("Invalid statistic counters.")
    claims = counters.get("minecraft:custom", {}).get("lootr:looted", 0)
    if not 0 <= claims <= 2_147_483_647:
        raise AuditError("Invalid Lootr claim count.")
    return claims


def saved_cell_energy(advancements, position):
    """Read a standard AE2 Energy Cell in the same save's Overworld, in milli-AE."""
    folder = advancements.parent
    if folder.name != "advancements" or folder.parent.name != "players":
        raise AuditError("Cell audit requires a file inside players/advancements.")
    world = folder.parent.parent
    x, y, z = position
    point = x // 16, z // 16
    try:
        reader = runpy.run_path(str(QUEST_TOOL.parents[1] / "integrations/materials/horizon_chunks.py"))
        raw = reader["chunk_at"](world, "overworld", point)
        column = reader["decode"](raw)
        if column is None or column[:2] != point:
            raise ValueError("Invalid chunk")
        block = column[2][y // 16]["block_states"][(y % 16) * 256 + (z % 16) * 16 + x % 16]
        entity = reader["block_entities"](raw).get(tuple(position), {})
    except (OSError, ValueError, RecursionError, OverflowError, KeyError, IndexError, TypeError, AttributeError):
        raise AuditError("Cannot read the saved Overworld chunk at the requested position.") from None
    if block != "ae2:energy_cell" or entity.get("id") != block:
        raise AuditError("Expected a standard AE2 Energy Cell at the requested position.")
    amount = entity.get("energy")
    if type(amount) is not int or not 0 <= amount <= 200_000_000:
        raise AuditError("Missing or invalid Energy Cell charge.")
    return amount


def audit(path, *, base_complete=False, lootr=False, core_complete=False, outlands_complete=False,
          checklist=False, energy_cell=None):
    if path.suffix.lower() != ".json":
        raise AuditError("Expected a player advancement JSON file.")
    quests = runpy.run_path(str(QUEST_TOOL))
    catalog = quests["load_catalog"]()
    completed = completed_advancements(path, quests["build_advancements"](catalog))
    goals = list(quests["goals"](catalog))
    identify = quests["advancement_id"]
    base = [goal for goal in goals if goal.get("pack", "base") == "base" and goal.get("items")]
    missing_base = [goal["id"] for goal in base if identify(goal) not in completed]
    lines = [f"Base milestones complete: {len(base) - len(missing_base)}/{len(base)}."]
    valid = True
    if (base_complete or outlands_complete) and missing_base:
        lines.append("Missing base milestones: " + ", ".join(missing_base) + ".")
        valid = False
    if core_complete or outlands_complete or checklist:
        core = [goal for goal in goals if goal.get("pack") == "core" and goal.get("items")]
        missing_core = [goal["id"] for goal in core if identify(goal) not in completed]
        lines.append(f"Core milestones complete: {len(core) - len(missing_core)}/{len(core)}.")
        if missing_core and (core_complete or outlands_complete):
            lines.append("Missing Core milestones: " + ", ".join(missing_core) + ".")
            valid = False
        if outlands_complete or checklist:
            total = len(base) + len(core)
            count = total - len(missing_base) - len(missing_core)
            lines.append(f"Outlands milestones complete: {count}/{total}.")
        if checklist:
            lines.append("Keep each open goal's items together in your inventory.")
            for goal in base + core:
                done = identify(goal) in completed
                label = "Done" if done else "Open"
                items = "" if done else " - " + ", ".join(goal["items"])
                lines.append(f"[{label}] {goal['title']} ({goal['xp']} XP){items}")
    if lootr:
        claims = lootr_claims(path)
        lines.append(f"Saved Lootr claims: {claims}.")
        for goal in (goal for goal in goals if "lootr_claims" in goal):
            threshold = goal["lootr_claims"]
            expected = claims >= threshold
            actual = identify(goal) in completed
            lines.append(f"Lootr {threshold}: {'complete' if actual else 'incomplete'}"
                         f"{'' if expected == actual else ' (mismatch)'}.")
            valid = valid and expected == actual
    if energy_cell is not None:
        amount = saved_cell_energy(path, energy_cell)
        lines.append(f"Overworld Energy Cell: {amount // 1000:,}.{amount % 1000:03d} / 200,000 AE.")
        valid = valid and amount > 0
    return valid, lines


def main(argv=None):
    parser = PrivateParser(description=__doc__)
    parser.add_argument("advancement_file", type=Path)
    parser.add_argument("--base-complete", action="store_true", help="Require all 13 base milestones")
    parser.add_argument("--core-complete", action="store_true", help="Require both Infinity Core milestones")
    parser.add_argument("--outlands-complete", action="store_true", help="Require all 15 base and Core milestones")
    parser.add_argument("--checklist", action="store_true",
                        help="Show all 15 Outlands goals and item IDs for unfinished goals")
    parser.add_argument("--lootr", action="store_true", help="Compare Lootr milestones with the same player's saved claims")
    parser.add_argument("--energy-cell", nargs=3, type=int, metavar=("X", "Y", "Z"),
                        help="Require a charged standard AE2 Energy Cell at these Overworld coordinates")
    options = parser.parse_args(argv)
    try:
        valid, lines = audit(options.advancement_file, base_complete=options.base_complete, lootr=options.lootr,
                             core_complete=options.core_complete, outlands_complete=options.outlands_complete,
                             checklist=options.checklist, energy_cell=options.energy_cell)
    except AuditError as error:
        parser.exit(2, f"Error: {error}\n")
    print("\n".join(lines))
    return 0 if valid else 1


if __name__ == "__main__":
    raise SystemExit(main())
