"""Generate the GitHub-friendly ATM10 port lists from the checked-in snapshots."""

import argparse
from collections import Counter
from itertools import groupby
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

from public_release import (
    LATER_PROFILE_EVIDENCE, harvest_packages, select, tested_profiles, world_candidates,
)

ROOT = Path(__file__).resolve().parents[1]
DESTINATION = ROOT / "docs" / "ports"
GAME = "26.4.1"

# These candidates cover related functionality. Other matches are name-based
# port candidates unless the compatibility snapshot records tested behavior.
ALTERNATIVES = {
    "ftb-chunks-forge": {"chunkmap"},
    "ftb-ultimine-forge": {"gearbox_veinminer", "veinsweep"},
    "jade": {"gearbox_waila"},
    "journeymap": {"chunkmap", "world_map_waypoints"},
    "mouse-tweaks": {"mousewheelie"},
    "pipez": {"infinity_nexus_cables"},
    "waystones": {"wayfarer_stones", "wayfarer_stones_native"},
}

for slug, details in json.loads((ROOT/'configs/additional-matches.json').read_bytes()).items():
    ALTERNATIVES.setdefault(slug,set()).update(details.get('alternatives',[]))
FIXED_CATEGORIES = {
    "Partial": "partial",
    "Missing": "missing",
    "Incompatible": "withdrawn",
    "Unnecessary": "unnecessary",
}


def load(path):
    return json.loads((ROOT / path).read_bytes())


def categorized(row):
    status = row["status"]
    if status in FIXED_CATEGORIES:
        return FIXED_CATEGORIES[status]
    if status != "Experimental" or not row["ports"]:
        raise ValueError(f"Unhandled compatibility status on {row['name']}: {status}")
    alternatives = ALTERNATIVES.get(row["slug"], set())
    if set(row["ports"]) <= alternatives:
        return "alternative"
    return "candidate"


def text(value):
    return re.sub(r"([\\\[\]|*_<>])", r"\\\1", value)


def link(label, url):
    return f"[{text(label)}](<{url}>)"


def mod_link(row):
    return link(row["name"], row["url"])


def candidate_link(mod_id, registry, base, native, *, alternative=False):
    if mod_id.startswith("datapack:"):
        pack = registry[mod_id]
        v = pack["versions"][0]
        return link(pack["name"] + " " + v["version"], pack["source"]) + f" (world data pack, {v['game']})"
    annotations = []
    if mod_id in base:
        version = base[mod_id]
        annotations.append("experimental archive pin")
    elif mod_id in native:
        version = native[mod_id]
        annotations.append("native trial" if version.get("kind")=="native" else "native preview")
    else:
        versions = registry[mod_id]["versions"]
        version = next((item for item in versions if item.get("game") == GAME), versions[0])
    annotations.insert(0, version.get("game") or (GAME if mod_id in native else "game version unspecified"))
    if alternative:
        annotations.append("alternative")
    asset = urlsplit(version["url"])
    release = version.get("release", version["url"])
    if "release" not in version and asset.netloc == "github.com" and "/releases/download/" in asset.path:
        project, asset_path = asset.path.split("/releases/download/", 1)
        release = f"https://github.com{project}/releases/tag/{asset_path.split('/')[0]}"
    name = f"{mod_id} {version['version']}"
    return f"{link(name, release)} ({', '.join(annotations)})"


def candidate_cell(row, registry, base, native):
    alternatives = ALTERNATIVES.get(row["slug"], set())
    ids = sorted(row["ports"], key=lambda mod_id: (mod_id not in base and mod_id not in native, mod_id))
    candidates = [candidate_link(mod_id, registry, base, native, alternative=mod_id in alternatives)
                  for mod_id in ids]
    if adapter := row.get("local_adapter"):
        guide = "../../" + adapter["guide"]
        candidates.append(f"{link(adapter['name'], guide)} ({adapter['version']}, {adapter['game']}, local only)")
    return "<br>".join(candidates)


def first_letter(row):
    first = row["name"].strip()[0].upper()
    return first if first in "ABCDEFGHIJKLMNOPQRSTUVWXYZ" else "Other"


def alphabetical(rows, heading, format_rows):
    groups = [(letter, list(group)) for letter, group in groupby(
        sorted(rows, key=lambda row: (first_letter(row), row["name"].casefold(), row["projectID"])),
        key=first_letter,
    )]
    lines = [f"## {heading}", ""]
    if not groups:
        return lines + ["No projects in this category.", ""]
    lines.extend([" · ".join(f"[{letter}](#{letter.lower()})" for letter, _ in groups), ""])
    for letter, group in groups:
        lines.extend([f"### {letter}", "", *format_rows(group), ""])
    return lines


def make_lists(groups, original, registry, release, native):
    base = release["pins"]
    counts = Counter({category: len(rows) for category, rows in groups.items()})
    total = sum(counts.values())
    known = counts["partial"] + counts["candidate"] + counts["alternative"]
    source = link(f"ATM10 {original['version']} manifest", original["source"])
    preview = [row for row in groups["candidate"] if set(row["ports"]) & native.keys()]
    other_candidates = [row for row in groups["candidate"] if not set(row["ports"]) & native.keys()]

    def port_table(rows, notes=False):
        columns = "| ATM10 project | Horizon candidates |"
        separators = "| --- | --- |"
        if notes:
            columns += " Evidence |"
            separators += " --- |"
        yield columns
        yield separators
        for row in rows:
            candidates = candidate_cell(row, registry, base, native)
            result = f"| {mod_link(row)} | {candidates} |"
            if notes:
                evidence = text(row["note"])
                if row["slug"] in LATER_PROFILE_EVIDENCE:
                    later, guide = LATER_PROFILE_EVIDENCE[row["slug"]]
                    evidence = f"Earlier build check. {evidence}<br>{text(later)} {link('Later test', '../../' + guide)}"
                result += f" {evidence} |"
            yield result

    available = [
        "# Mods with Horizon ports or candidates",
        "",
        f"**{known} of {total} ATM10 projects** have a known port, a registry candidate, a functional alternative or a local data adapter.",
        f"Inventory from the {source}. See [mods to port](missing.md) for the remaining projects.",
        "",
        f"- **{counts['partial']} partially tested**. Evidence covers the scenarios listed below.",
        f"- **{counts['candidate']} candidate matches**. These need gameplay tests.",
        f"- **{counts['alternative']} alternative-only matches**. These projects still lack a tracked direct port.",
        "",
        f"Candidate links show the declared game target. Archive pins refer to {release['name']}. "
        "The evidence column identifies the profile used in each test."
        + ("" if release["preview"] else
           " [Current install profiles](included.md#tested-install-profiles) use their own pins."),
        "",
        "## Partially tested",
        "",
        *port_table(groups["partial"], notes=True),
        "",
        *(["## Untested native previews", "", *port_table(preview), ""] if preview else []),
        "## Functional alternatives only",
        "",
        *port_table(groups["alternative"], notes=True),
        "",
        *alphabetical(other_candidates, "Other registry candidates", port_table),
    ]

    mapped = {mod_id for rows in groups.values() for row in rows for mod_id in row["ports"]}
    additional = sorted((set(base) | set(native)) - mapped)
    if additional:
        available += [
            f"## Other packages in the Infinity profiles ({len(additional)})",
            "",
            "These package pins have no ATM10 project match in the current snapshot.",
            "",
            *(f"- {candidate_link(mod_id, registry, base, native)}" for mod_id in additional),
            "",
        ]

    open_mods = [row for row in groups["missing"] if "/mc-mods/" in row["url"]]
    open_assets = [row for row in groups["missing"] if "/mc-mods/" not in row["url"]]
    missing = [
        "# Mods to port",
        "",
        f"**{counts['missing']} of {total} ATM10 projects** have no Horizon match in the current snapshot.",
        f"Inventory from the {source}. See [available ports and candidates](available.md) for existing matches and alternatives.",
        "",
        f"The open list excludes **{counts['withdrawn']} withdrawn** and **{counts['unnecessary']} unnecessary** projects, listed below.",
        "",
        *alphabetical(open_mods, f"Mods with no match ({len(open_mods)})", lambda rows: (f"- {mod_link(row)}" for row in rows)),
        f"## Visual assets with no match ({len(open_assets)})",
        "",
        "The source manifest also includes shaders and resource packs. These need asset compatibility checks.",
        "",
        *(f"- {mod_link(row)}" for row in open_assets),
        "",
        "## Withdrawn from the registry",
        "",
        *(f"- {mod_link(row)} · {text(row['note'])}" for row in groups["withdrawn"]),
        "",
        "## Port unnecessary",
        "",
        *(f"- {mod_link(row)} · {text(row['note'])}" for row in groups["unnecessary"]),
        "",
    ]
    return {"available.md": "\n".join(available), "missing.md": "\n".join(missing)}, counts


def pack_contents(registry, release, native):
    base, sides = release["pins"], release["sides"]
    lines = ["# What’s installed", "",
             "[Data packages](../content.md) · [All ATM10 matches](available.md) · [Missing ports](missing.md)", ""]
    if not release["preview"]:
        lines.extend(["## Tested install profiles", "",
                      "| Profile | Client archives | Server archives | Setup | Test record |",
                      "| --- | --- | --- | --- | --- |"])
        for name, client, server, setup, guide, receipt in tested_profiles():
            lines.append(f"| {link(name, '../../' + guide)} | {client} | {server} | {setup} | "
                         f"{link('Recorded checks', '../../' + receipt)} |")
        lines.extend(["", "Keep saves on their original profiles. "
                      "[RC2 package list](../../registry/README.md#included-mods) · "
                      "[Workshop package list](../workshop-coverage.md)", ""])
    lines.extend([f"## {release['name']} archive", "",
                  f"This experimental archive pins {len(base)} registry packages for Minecraft {release['game']}. "
                  "A dedicated server uses the shared and server rows. AutoPickup is optional for guests.", "",
                  "| Package | Version | Where it runs |", "| --- | --- | --- |"])
    for key, pin in sorted(base.items(), key=lambda pair: registry[pair[0]]["name"].lower()):
        name = registry[key]["name"]
        side = {"both":"Shared", "client":"Client", "server":"Server"}[sides[key]["side"]]
        lines.append(f"| {link(name, 'https://github.com/horizon-rust/horizon-mods/blob/main/mods/'+key+'.toml')} | {pin['version']} | {side} |")
    if "Outlands" in release["name"]:
        lines.extend(["", "## Included by the Outlands installer", "",
                      "The default installer sets up ten world ZIPs, a local registration companion, Compact Blocks and 15 Infinity Expedition goals on both sides. Clients also get three extras. [Default setup](../setup.md) · [World packs](../outlands-checks.md#default-world-packs) · [Compact Blocks](../compression.md) · [Expedition goals](../outlands.md#expedition-quests) · [Client extras](../client-extras.md)", "",
                      "It also applies fixes for JEI recipe loading, Refined Storage and Miner power, WAILA multiplayer replies, Chunk Map loading, Miner inventories and client durability icons. [JEI](../outlands-viewer.md) · [Refined Storage](../outlands-power.md) · [WAILA](../outlands-multiplayer.md#block-details-after-a-disconnect) · [Chunk Map](../map-recovery.md) · [Miner inventories](../outlands-drops.md) · [Durability Viewer](../outlands-hud.md)", "",
                      "| Client extra | Version |", "| --- | --- |"])
        extras = json.loads((ROOT / "pack/client-extras.json").read_bytes())["packages"]
        for key, pin in extras.items():
            title = {"fps_overlay": "FPS Overlay", "particlerain": "Particle Rain", "smooth_swapping": "Smooth Swapping"}[key]
            lines.append(f"| {link(title, 'https://github.com/horizon-rust/horizon-mods/blob/main/mods/'+key+'.toml')} | {pin['version']} |")
    for trial, title in [(False,"Native preview"), (True,"Additional native trials")]:
        lines.extend(["",f"## {title}", ""])
        lines.append("[Build and test these seven together](../trial-build.md) · [Multiplayer results](../trial-results.md)"
                     if trial else "[Optional Windows setup](../native-setup.md) · [Machine and loot tests](../results.md)")
        lines.extend(["", "| Port | Version |", "| --- | --- |"])
        for key,pin in sorted(native.items()):
            if (pin.get("kind")=="native") == trial:
                lines.append(f"| {link(key, pin['release'])} | {pin['version']} |")
    lines.extend(["", "## Optional field trial", "", "[Gameplay results](../trial-results.md#field-trial) · [Checksums](../../pack/field-trial.json)", ""])
    for key,pin in load("pack/field-trial.json").items():
        usage = " · also in this archive" if key in base else ""
        lines.append(f"- {link(key,pin['source'])} {pin['version']} (targets {pin['game']}){usage}")
    lines.extend([
        "", "## Optional Harvest trial", "",
        "[Setup and trial status](../harvest.md) · [Versions and checksums](../../pack/harvest.json)", "",
        "Harvest is a separate experimental profile. Its packages are excluded from the registry edition count.",
        "", "| Package | Version | Payload | Where it runs |", "| --- | --- | --- | --- |",
    ])
    for key, pin in sorted(harvest_packages().items()):
        title = registry.get(key, {}).get("name") or key
        kind = {"native": "Native", "data": "Data", "wasm": "WASM", "content": "Pack content"}[pin["kind"]]
        side = {"both": "Shared", "client": "Client", "server": "Server"}[pin["side"]]
        lines.append(f"| {link(title, pin['source'])} | {pin['version']} | {kind} | {side} |")
    lines.extend(["", "## Combined multiplayer options", "",
                  "[Installation and tests](../combined.md) · [Data packs](../content.md)", "",
                  "Automation extends Harvest. Workshop adds seven more native ports. Choose only one recipe viewer.",
                  "", "| Group | Package | Version |", "| --- | --- | --- |"])
    for layer, label in (("automation", "Automation"), ("workshop", "Workshop"),
                         ("foundry-jei", "Native viewer")):
        for key, pin in sorted(load(f"pack/{layer}.json")["packages"].items()):
            name = registry.get(key, {}).get("name") or key
            if key == "jei_hzn":
                name = "Hippeds JEI with Foundry Item Guide"
            lines.append(f"| {label} | {link(name, pin.get('release') or pin['source'])} | {pin['version']} |")
    lines.extend(["", "The combined trial includes Harvest Quartermaster. Workshop also adds Infinity Workshop "
                  "for refined glowstone crafting. The full Workshop installer adds Compact Blocks, Vast Star and "
                  "the ATM10 ore bands. [Full Workshop setup](../workshop-full.md) · [Late-game recipes](../late-crafts.md)", "", "## Original content", "",
                  "The optional native preview also loads six data packages. [Quest guide](../../progression/README.md) · [Exact hashes](../../pack/content.lock.json)", ""])
    lines.extend(f"- {pin['file']}" for pin in load("pack/content.lock.json").values())
    return chr(10).join(lines) + chr(10)


def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--check", action="store_true", help="Fail if either checked-in list is stale")
    args.add_argument("--edition", help="Select a registry edition for preview")
    args.add_argument("--output-dir", type=Path, default=DESTINATION)
    options = args.parse_args()
    release = select(options.edition)
    if release["preview"] and options.output_dir.resolve() == DESTINATION.resolve():
        args.error("An inactive edition requires a separate --output-dir")

    compatibility = load("database/compatibility.json")
    original = load("database/atm10-original.json")
    registry = load("database/horizon-ports.json") | world_candidates()
    base = release["pins"]
    native = load("pack/native.lock.json")
    native.update({k:v for k,v in load("pack/next-trials.json")["candidates"].items() if v["kind"]=="native"})

    original_projects = {file["projectID"]: file for file in original["files"]}
    mapped_projects = {row["projectID"] for row in compatibility}
    if not len(compatibility) == len(original_projects) == len(original["files"]) == len(mapped_projects):
        raise ValueError("Project IDs must be unique in each input snapshot")
    if mapped_projects != original_projects.keys():
        raise ValueError("Compatibility and ATM10 snapshots cover different project IDs")
    groups = {category: [] for category in (*FIXED_CATEGORIES.values(), "candidate", "alternative")}
    for row in sorted(compatibility, key=lambda row: row["name"].casefold()):
        unknown = set(row["ports"]) - registry.keys() - base.keys() - native.keys()
        if unknown:
            raise ValueError(f"Unknown port IDs on {row['name']}: {', '.join(sorted(unknown))}")
        groups[categorized(row)].append({**row, "url": original_projects[row["projectID"]]["url"]})

    rendered, counts = make_lists(groups, original, registry, release, native)
    rendered["included.md"] = pack_contents(registry, release, native)
    if not options.check:
        options.output_dir.mkdir(parents=True, exist_ok=True)
    for filename, body in rendered.items():
        path = options.output_dir / filename
        content = body.encode()
        if options.check:
            if not path.is_file() or path.read_bytes() != content:
                args.exit(1, f"{path} is stale. Run python tools/generate-lists.py.\n")
        else:
            path.write_bytes(content)
    print(sum(counts.values()), "projects:", ", ".join(f"{n} {category}" for category, n in counts.items()))


if __name__ == "__main__":
    main()
