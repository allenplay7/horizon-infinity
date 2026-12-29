"""Open a local Expedition atlas with snapshots of saved player milestones."""

import argparse
import html
import json
import os
from pathlib import Path
import re
import stat
import tempfile
import webbrowser

ATLAS = Path(__file__).resolve().parents[1] / "docs" / "atlas.html"
PACK_HOME = Path("game/horizon-packs/horizon_infinity_max/home")
SAVE_TOKEN = "<!-- LOCAL_SAVES -->"
MAX_SAVE_BYTES = 4 * 1024 * 1024
MAX_SNAPSHOTS = 200

# Milestone IDs in the reviewed Max 119.8.25 advancement modules.
MILESTONES = {
    "infinity_expedition": (
        "bulk_grid", "camp_kit", "conductors", "dark_archive", "enchanting_basics",
        "end_expedition", "engineering_stock", "field_trial", "local_power",
        "nether_samples", "pattern_workshop", "storage_kit", "workshop",
    ),
    "infinity_expedition_core": ("infinity_core", "resonance_relay"),
    "infinity_expedition_frontier": (
        "foundry_upgrade", "lootr_claim_1", "lootr_claim_10", "lootr_claim_25",
        "lootr_claim_50", "lootr_claim_100",
    ),
    "infinity_expedition_harvest": (
        "bulk_workshop", "field_relay", "frequency_route", "pack_the_bench",
        "road_rations", "supper_station",
    ),
    "infinity_expedition_mechanical": (
        "enrich_and_smelter", "first_alloy", "heat_power", "parallel_smelter",
        "split_water", "uranium_sample",
    ),
    "infinity_workshop_capstone": ("beacon_core", "deep_access", "signal_cabinet"),
}
ADVANCEMENTS = sorted(
    f"{namespace}:{goal}" for namespace, goals in MILESTONES.items() for goal in goals
)


def plain_path(path, expected):
    try:
        info = path.lstat()
    except OSError:
        return False
    return expected(info.st_mode) and not getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT


def children(path):
    if plain_path(path, stat.S_ISDIR):
        try:
            return sorted(path.iterdir(), key=lambda entry: (entry.name.casefold(), entry.name))
        except OSError:
            pass
    return []


def saved_milestones(path):
    if not plain_path(path, stat.S_ISREG):
        return None
    try:
        with path.open("rb") as source:
            raw = source.read(MAX_SAVE_BYTES + 1)
        if len(raw) > MAX_SAVE_BYTES:
            return None
        saved = json.loads(raw)
    except (OSError, ValueError, RecursionError):
        return None
    if not isinstance(saved, dict) or type(saved.get("DataVersion")) is not int or saved["DataVersion"] < 0:
        return None
    return [
        key for key in ADVANCEMENTS
        if isinstance(saved.get(key), dict) and saved[key].get("done") is True
    ]


def display_player(path):
    stem = path.stem
    if re.fullmatch(r"[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}", stem):
        return f"{stem[:8]}…{stem[-4:]}"
    return stem if len(stem) <= 16 else f"{stem[:12]}…{stem[-3:]}"


def snapshots(home):
    saves = home / "saves"
    count = 0
    if not plain_path(home, stat.S_ISDIR):
        return
    for world in children(saves):
        if not plain_path(world, stat.S_ISDIR) or not plain_path(world / "level.dat", stat.S_ISREG):
            continue
        players = world / "players"
        if not plain_path(players, stat.S_ISDIR):
            continue
        for file in children(players / "advancements"):
            if file.suffix.lower() != ".json":
                continue
            completed = saved_milestones(file)
            if completed is None:
                continue
            yield {"world": world.name, "player": display_player(file), "completed": completed}
            count += 1
            if count == MAX_SNAPSHOTS:
                return


def render(template, local_saves):
    source = template.read_text(encoding="utf-8")
    if source.count(SAVE_TOKEN) != 1 or source.count("<head>") != 1:
        raise ValueError("The atlas template is missing its local save or head marker.")
    payload = json.dumps(local_saves).replace("<", r"\u003c")
    data = f'<script type="application/json" id="local-saves">{payload}</script>'
    base = html.escape(template.parent.as_uri() + "/", quote=True)
    return source.replace("<head>", f'<head>\n<base href="{base}">', 1).replace(SAVE_TOKEN, data, 1)


def write_atlas(output, document):
    if output.is_file() and plain_path(output, stat.S_ISREG):
        try:
            if output.read_bytes() == document.encode("utf-8"):
                return
        except OSError:
            pass
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=output.parent, delete=False) as pending:
            temporary = Path(pending.name)
            pending.write(document.encode("utf-8"))
        temporary.replace(output)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def main(argv=None):
    local_app_data = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData/Local")
    profile = Path.home() / "HorizonInfinity/Max1826"
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--home", type=Path, default=profile / PACK_HOME,
                        help="Max instance home containing the saves directory")
    parser.add_argument("--output", type=Path, default=local_app_data / "HorizonInfinity/Max1826/atlas.html",
                        help="Destination for the generated local atlas HTML")
    parser.add_argument("--no-browser", action="store_true", help="Generate the atlas without launching a browser")
    args = parser.parse_args(argv)
    output = args.output.absolute()
    try:
        resolved = output.resolve()
        if output.suffix.lower() != ".html" or resolved == ATLAS or resolved.is_relative_to(args.home.resolve()):
            raise ValueError("Choose an HTML output file outside the game home and separate from the atlas template.")
        write_atlas(output, render(ATLAS, list(snapshots(args.home))))
    except (OSError, ValueError) as error:
        parser.exit(1, f"Could not create the local atlas. {error}\n")
    if not args.no_browser:
        webbrowser.open(output.as_uri())
    print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
