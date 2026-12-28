"""Build the Horizon Infinity advancement add-ons and browser expedition log."""

import argparse
import json
import re
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
PROGRESSION = ROOT / "progression"
MODS = {
    "base": ("infinity_expedition", "Infinity Expedition", {"ae2_horizon": "=0.8.7-preview.12.1"}),
    "mechanical": (
        "infinity_expedition_mechanical",
        "Infinity Expedition | Mekanism",
        {"infinity_expedition": "=0.1.0", "mekanism": "=0.4.0+hz.0342a42"},
    ),
    "core": (
        "infinity_expedition_core",
        "Infinity Expedition | Core",
        {"infinity_expedition": "=0.1.0", "infinity_core": "=0.1.0"},
    ),
    "frontier": (
        "infinity_expedition_frontier",
        "Infinity Expedition | Foundry and Lootr",
        {
            "infinity_expedition": "=0.1.0",
            "ironfurnaces_foundry": "=0.3.5-dev.17",
            "lootr": "=0.4.7+hz.0342a42",
        },
    ),
}
ROOT_ADVANCEMENT = MODS["base"][0] + ":root"
VERSION = "0.1.0"
FRONTIER_VERSION = "0.1.1"
LOOTR_THRESHOLDS = (1, 10, 25, 50, 100)
BROWSER_ONLY_PROFILES = {"occultism"}


def goals(chapters):
    return (goal for chapter in chapters for goal in chapter["goals"])


def advancement_id(goal):
    return MODS[goal.get("pack", "base")][0] + ":" + goal["id"]


def addon_version(profile, *, lootr_preview=False):
    if profile == "frontier" and lootr_preview:
        return "0.1.1+hz.0ee5716"
    return FRONTIER_VERSION if profile == "frontier" else VERSION


def load_catalog():
    chapters = json.loads((PROGRESSION / "chapters.json").read_bytes())["chapters"]
    ids = set()
    legacy = []
    for goal in goals(chapters):
        identifier = goal["id"]
        if identifier in ids or not re.fullmatch(r"[a-z0-9_]+", identifier):
            raise ValueError(f"Invalid or duplicate quest ID {identifier}")
        ids.add(identifier)
        if "steps" in goal or "guide" in goal:
            steps = goal.get("steps")
            if (not isinstance(goal.get("guide"), str) or not goal["guide"].strip()
                    or not isinstance(steps, list) or not steps
                    or not all(isinstance(step, str) and step.strip() for step in steps)):
                raise ValueError(f"Invalid guide on {identifier}")
        profile = goal.get("pack", "base")
        if profile not in MODS and profile not in BROWSER_ONLY_PROFILES:
            raise ValueError(f"Unknown profile on {identifier}")
        items = goal.get("items", [])
        if "lootr_claims" in goal:
            claims = goal["lootr_claims"]
            if (profile != "frontier" or type(claims) is not int or claims not in LOOTR_THRESHOLDS
                    or any(key in goal for key in ("items", "xp", "gate"))):
                raise ValueError(f"Invalid Lootr claim goal {identifier}")
        elif items:
            if profile in BROWSER_ONLY_PROFILES:
                raise ValueError(f"Browser-only profile cannot award an advancement on {identifier}")
            if goal.get("gate") or not 1 <= goal.get("xp", 0) <= 50:
                raise ValueError(f"Invalid reward or gate on {identifier}")
            if len(items) != len(set(items)) or not all(
                re.fullmatch(r"[a-z0-9_]+:[a-z0-9_]+", item) for item in items
            ):
                raise ValueError(f"Invalid item requirements on {identifier}")
        elif "xp" in goal:
            raise ValueError(f"Manual or gated quest {identifier} has an XP reward")
        if "legacy" in goal:
            legacy.append(goal["legacy"])
    if sorted(legacy) != list(range(7)):
        raise ValueError("Every legacy checkbox needs one stable mapping")
    return chapters


def display(icon, title, description, toast=True):
    return {
        "icon": {"id": icon, "count": 1},
        "title": {"text": title},
        "description": {"text": description},
        "show_toast": toast,
        "announce_to_chat": False,
    }


def build_advancements(chapters):
    root = {
        "display": {
            **display("minecraft:compass", "Infinity Expedition", "Collect a workshop kit and survey the frontier.", False),
            "background": "minecraft:gui/advancements/backgrounds/stone",
        },
        "criteria": {"joined": {"trigger": "minecraft:tick"}},
    }
    documents = {ROOT_ADVANCEMENT: root}
    for chapter in chapters:
        for goal in chapter["goals"]:
            if "lootr_claims" in goal:
                documents[advancement_id(goal)] = {
                    "parent": ROOT_ADVANCEMENT,
                    "display": display("minecraft:chest", goal["title"], goal["text"]),
                    "criteria": {
                        "personal_claims": {
                            "trigger": "minecraft:tick",
                            "conditions": {
                                "player": {
                                    "type": "minecraft:entity_properties",
                                    "entity": "this",
                                    "predicate": {"minecraft:type_specific/player": {
                                        "stats": [{
                                            "type": "minecraft:custom",
                                            "stat": "lootr:looted",
                                            "value": {"min": goal["lootr_claims"]},
                                        }],
                                    }},
                                },
                            },
                        },
                    },
                }
                continue
            if not goal.get("items"):
                continue
            items = goal["items"]
            readable = ", ".join(item.split(":")[1].replace("_", " ") for item in items)
            documents[advancement_id(goal)] = {
                "parent": ROOT_ADVANCEMENT,
                "display": display(items[0], goal["title"], f"{chapter['title']} · Have in inventory: {readable}."),
                "criteria": {
                    "collected_kit": {
                        "trigger": "minecraft:inventory_changed",
                        "conditions": {"items": [{"items": item} for item in items]},
                    }
                },
                "rewards": {"experience": goal["xp"]},
            }
    return documents


def manifest(profile, *, lootr_preview=False):
    mod_id, name, dependencies = MODS[profile]
    if profile == "frontier" and lootr_preview:
        dependencies = dict(dependencies, lootr="=0.4.8+hz.0ee5716")
    lines = [
        f'id = "{mod_id}"',
        f'name = "{name}"',
        f'version = "{addon_version(profile, lootr_preview=lootr_preview)}"',
        'description = "Original advancements for Horizon Infinity."',
        'authors = ["Horizon Infinity contributors"]',
        'api = "0.2"',
        'side = "both"',
        'capabilities = ["registries"]',
        "",
        "[dependencies]",
    ]
    lines.extend(f'{dep} = "{version}"' for dep, version in dependencies.items())
    return ("\n".join(lines) + "\n").encode()


def build_addons(chapters, destination, *, lootr_preview=False):
    destination.mkdir(parents=True, exist_ok=True)
    documents = build_advancements(chapters)
    archives = []
    for profile, (mod_id, _, _) in MODS.items():
        version = addon_version(profile, lootr_preview=lootr_preview)
        archive = destination / f"{mod_id}-{version}.hmod"
        entries = {"horizon-mod.toml": manifest(profile, lootr_preview=lootr_preview)}
        for identifier, document in documents.items():
            namespace, key = identifier.split(":")
            if namespace == mod_id:
                entries[f"data/{namespace}/advancement/{key}.json"] = (
                    json.dumps(document, indent=2, ensure_ascii=False) + "\n"
                ).encode()
        with ZipFile(archive, "w") as package:
            for path, content in sorted(entries.items()):
                info = ZipInfo(path)
                info.create_system = 0
                package.writestr(info, content, compress_type=ZIP_DEFLATED)
        archives.append(archive)
    return archives


def render_log(chapters):
    manifest_data = {"chapters": chapters}
    for goal in goals(chapters):
        if goal.get("items") or "lootr_claims" in goal:
            goal["advancement"] = advancement_id(goal)
    payload = json.dumps(manifest_data, ensure_ascii=False).replace("<", "\\u003c")
    return (PROGRESSION / "log.html").read_text("utf-8").replace("<!-- QUEST_DATA -->", payload)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=PROGRESSION / "build")
    parser.add_argument("--check", action="store_true", help="Verify the browser log is up to date")
    options = parser.parse_args()
    chapters = load_catalog()
    rendered = render_log(chapters)
    log = ROOT / "docs" / "quests.html"
    if options.check:
        if not log.is_file() or log.read_bytes() != rendered.encode():
            parser.exit(1, "Run python tools/quests.py to regenerate docs/quests.html.\n")
        return
    log.write_bytes(rendered.encode())
    for archive in build_addons(chapters, options.output):
        print(archive)


if __name__ == "__main__":
    main()
