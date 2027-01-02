"""Assemble the offline quest map from the exact Max advancements and field guide."""
import argparse
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "progression"
PAGE = ROOT / "docs" / "atlas.html"


def read(name):
    return json.loads((SRC / name).read_bytes())


def recipes_for(goals):
    recipes = read("atlas-recipes.json")
    known = set()
    identifier = re.compile(r"[a-z0-9_.-]+:[a-z0-9_.-]+(?:/[a-z0-9_.-]+)*")
    for key, entries in recipes.items():
        if key not in goals or not isinstance(entries, list) or not entries:
            raise ValueError(f"Unknown or empty recipe group {key}")
        for entry in entries:
            if (not isinstance(entry, dict)
                    or not isinstance(entry.get("provider", ""), str)
                    or ("provider" in entry and not re.fullmatch(r"[a-z0-9_.-]+", entry["provider"]))
                    or set(entry) - {"shapeless", "provider"} != {"title", "result", "yield", "grid", "note"}
                    or entry.get("shapeless", True) is not True):
                raise ValueError(f"Invalid recipe fields at {key}")
            grid, result = entry["grid"], entry["result"]
            if (not isinstance(grid, list) or len(grid) != 9 or not any(grid)
                    or not isinstance(result, str) or result in known
                    or not identifier.fullmatch(result)
                    or not all(cell is None or isinstance(cell, str) and identifier.fullmatch(cell) for cell in grid)
                    or type(entry["yield"]) is not int or entry["yield"] < 1
                    or not all(isinstance(entry[k], str) and entry[k].strip() for k in ("title", "note"))):
                raise ValueError(f"Invalid crafting grid at {key}")
            known.add(result)
    return recipes


def catalog():
    chapters = read("atlas-routes.json")
    guides = read("atlas-guides.json")
    installed = read("atlas-advancements.json")
    legacy = {g["id"]: g for c in read("chapters.json")["chapters"] for g in c["goals"]}
    by_id = {key.partition(":")[2]: key for key in installed}
    if len(by_id) != len(installed):
        raise ValueError("Duplicate advancement suffix")
    expected = set(by_id) - {"root", "quartermaster"}
    listed = set()
    for chapter in chapters:
        if len(chapter["nodes"]) != 6:
            raise ValueError("Each map needs six positions")
        for index, goal in enumerate(chapter["nodes"]):
            key = goal["id"]
            parents = goal["from"]
            if (key in listed or bool(parents) != bool(index)
                    or any(not 0 <= n < index for n in parents)
                    or len(set(parents)) != len(parents)):
                raise ValueError(f"Invalid route at {key}")
            listed.add(key)
            guide = guides[key]
            if len(guide["steps"]) != 3 or not all([guide["intro"], *guide["steps"], guide["tip"]]):
                raise ValueError(f"Missing instructions for {key}")
            goal.update(guide)
            old = legacy.get(key, {})
            if key in expected:
                advancement = by_id[key]
                data = installed[advancement]
                if data["xp"] != old.get("xp", data["xp"]):
                    raise ValueError(f"XP mismatch for {key}")
                goal.update(advancement=advancement, xp=data["xp"], items=data["items"],
                            name=data["title"], counts=data["item_counts"])
                if old.get("lootr_claims"):
                    goal["claims"] = old["lootr_claims"]
            elif not old or old.get("items") or old.get("lootr_claims"):
                raise ValueError(f"Missing advancement for {key}")
            else:
                goal.update(manual=old["text"], items=[], xp=0)
            if "legacy" in old:
                goal["legacy"] = old["legacy"]
            if "gate" in old:
                goal["gate"] = old["gate"]
            if old.get("steps"):
                goal["extra"] = {"title": old["guide"], "steps": old["steps"]}
    if (set(guides) != listed or listed != expected | set(legacy)
            or len(expected) != 36 or len(listed) != 48):
        raise ValueError("Guide and Max progression no longer agree")
    recipes = recipes_for(listed)
    by_result = {recipe["result"]: recipe for group in recipes.values() for recipe in group}
    for chapter in chapters:
        for goal in chapter["nodes"]:
            group = list(recipes.get(goal["id"], []))
            for item in goal["items"]:
                if item in by_result and by_result[item] not in group:
                    group.append(by_result[item])
            if group:
                goal["recipes"] = group
    return chapters


def render():
    doc = (SRC / "atlas.html").read_text(encoding="utf8")
    data = json.dumps(catalog(), ensure_ascii=False, separators=(",", ":")).replace("<", r"\u003c")
    for key, value in [("DATA", data), *[(name, (SRC / name).read_text(encoding="utf8"))
                                         for name in ("atlas.css", "atlas-icons.js", "atlas-machines.js", "atlas-farm-icons.js",
                                                      "atlas-arcane-icons.js", "atlas-xnet.js", "atlas-foliot.js", "atlas.js")]]:
        marker = "<!-- " + key + " -->"
        if doc.count(marker) != 1:
            raise ValueError(f"Invalid marker {key}")
        doc = doc.replace(marker, value)
    return doc.encode("utf8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    content = render()
    if args.check:
        if not PAGE.exists() or PAGE.read_bytes() != content:
            parser.exit(1, "Regenerate docs/atlas.html with python tools/build_atlas.py\n")
    else:
        PAGE.write_bytes(content)
