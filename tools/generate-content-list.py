"""Render a compact inventory from the reviewed package metadata."""
import json
from pathlib import Path
from public_release import select

public = select()["pins"]

ROOT = Path(__file__).resolve().parents[1]
catalog = json.loads((ROOT / "database/content-catalog.json").read_bytes())
worlds = json.loads((ROOT / "pack/world-packs.json").read_bytes())
late = json.loads((ROOT / "tests/late-crafts.json").read_bytes())
sections = {"ATM10 matches": [], "Other content": [], "Included with integration": [], "Outside the trial": []}
for key, row in catalog["packages"].items():
    group = "ATM10 matches" if row["atm10"] or row["indirect_atm10"] else "Other content"
    note = {"both":"Both sides", "client":"Client", "server":"Server"}[row["side"]]
    if row["status"] == "blocked":
        group = "Included with integration" if key in late["catalog_matches"] else "Outside the trial"
        note = {
            "mifa":"Needs Industrial Foregoing, which targets an older native build.",
            "compact_blocks":"[Outlands stonecutter exchanges](compression.md) resolve 17 competing recipes.",
            "vaststar":"Full Workshop includes a Valor Core recipe that replaces nine missing Vast Adventures inputs. [Late-game recipes](late-crafts.md#vast-star)",
            "arsenal":"Gameplay requires Arsenal Core. No compatible core found.",
            "deepbore_quarry":"The newer all-in-one native package targets an older 26.3 build.",
            "wayfarer_stones":"The combined native release targets 26.3 and older mixins.",
            "vastpacks":"The Vast Backpacks successor targets an older SDK.",
            "voltz":"Voltz Core was found only in the archived Native V1 format.",
            "regions_unexplored":"Full Workshop includes the desert overlay below. The port lacks natural biome placement.",
            "towns_and_towers_horizon":"The wrapper needs a Java archive. Use the standalone world pack instead."
        }.get(key, row["blockers"][0].replace("|", "/"))
    if key in public and public[key]["sha256"] == row["sha256"]:
        note = "**Included**. " + note
    url = "https://github.com/horizon-rust/horizon-mods/blob/main/mods/" + key + ".toml"
    sections[group].append(f"| [{row['name']}]({url}) | {row['version']} | {row['game']} | {note} |")

lines = [
    "# Data packs and content", "",
    "**Experimental group test.** [Public download contents](ports/included.md) · [Settings compared to ATM10](atm-settings.md) · [Test instructions](#test-together)", "",
    "The scan found 51 data-only projects across 217 checked releases. The tables show the first compatibility check. Actual placement, recipes and progression need testing in the game. An older game label means the publisher did not target this exact version.", "",
    "Rows marked **Included** match the public registry edition by hash. [Outlands results and exclusions](outlands.md) · [See the included world packs](setup.md#add-world-packs)", "",
    "An earlier Workshop trial loaded **44 of 51** data-only projects. The seven excluded entries are listed below. Towns and Towers uses its original world ZIP. [Trial details](late-crafts.md)", "",
    "Full Outlands and full Workshop include Illager Warship, Nether Trials and Small Structures. [Included structures](structures.md) \u00b7 [Illager Warship](warship.md) \u00b7 [Nether Trials](nether-trials.md)", "",
    "## World packs", "",
    "The full Outlands and Workshop installers put these five ATM10 data packs in each new world’s datapacks folder. The files stay with their publishers. The installer verifies both SHA-256 and SHA-512.", "",
    "| Pack | Version | Check against 26.4.1 |", "| --- | --- | --- |"
]
for pin in worlds.values():
    label = "Publisher lists 26.4.1" if pin["target"] == "exact" else "Format 129 only"
    lines.append(f"| [{pin['name']}]({pin['source']}) | {pin['version']} | {label} |")
lines.extend(["", "Nullscape changes the End. Three Stardust packs share a map icon metadata file, so some icons may be missing. The original ATM10 8.8 Sawmill archive contains no data files.", ""])
for title, rows in sections.items():
    lines.extend([f"## {title} ({len(rows)})", "", "| Project | Version | Game | Notes |", "| --- | --- | --- | --- |", *rows, ""])
lines.extend(["## Test together", "",
    "Start with one stopped, disposable [Harvest trial](harvest.md). Keep regular saves separate and use a drive with hard links. The first command checks the full group. Read the rejected list before applying. Only use the second command for a new world.", "",
    "```powershell",
    r"python tools/stage-content.py --stage .\trial --world .\trial\server\InfinityHarvest",
    r"python tools/stage-content.py --stage .\trial --world .\trial\server\InfinityHarvest --apply",
    "```", "",
    "Set the server world name to InfinityHarvest. Check that the [desert integration](../integrations/worldgen/README.md) loads last. It reconciles seven biome tags shared by Towns and Towers and Regions Unexplored, while keeping the YUNG’s replacement for vanilla pyramids. The installer also separates two conflicting Regions recipes. [Crafting results](harvest-results.md#after-the-automation-update) Without the world option, the installer omits the five world packs, the overlay and Regions Unexplored.", "",
    "Use the same package list for reconnects. Replacing data packs or removing blocks from an existing world can damage a save. [Package scan](../database/content-catalog.json) · [World pins](../pack/world-packs.json)", ""])
(ROOT / "docs/content.md").write_bytes("\n".join(lines).encode())
