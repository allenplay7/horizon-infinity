"""Open a local Expedition atlas with snapshots of saved player milestones."""

import argparse
from hashlib import sha256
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
PLAYER_NAME = re.compile(r"[A-Za-z0-9_]{1,16}")
PLAYER_UUID = re.compile(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}", re.IGNORECASE | re.ASCII)

# Milestone IDs shared by the reviewed Max 119.8.26, 119.8.27 and 119.8.29 through 119.8.38 modules.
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
    if PLAYER_UUID.fullmatch(stem):
        return f"{stem[:8]}…{stem[-4:]}"
    return stem if len(stem) <= 16 else f"{stem[:12]}…{stem[-3:]}"


def saved_claims(advancements):
    if not PLAYER_UUID.fullmatch(advancements.stem):
        return None
    folder = advancements.parent.parent / "stats"
    if not plain_path(folder, stat.S_ISDIR):
        return None
    path = folder / advancements.name
    if not plain_path(path, stat.S_ISREG):
        return None
    try:
        before = path.lstat()
        flags = getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
        with open(path, "rb", opener=lambda name, mode: os.open(name, mode | flags)) as source:
            current = os.fstat(source.fileno())
            if (
                not stat.S_ISREG(current.st_mode)
                or current.st_nlink != 1
                or current.st_size > MAX_SAVE_BYTES
                or not os.path.samestat(before, current)
                or not plain_path(folder, stat.S_ISDIR)
                or not plain_path(path, stat.S_ISREG)
            ):
                return None
            raw = source.read(MAX_SAVE_BYTES + 1)
        if len(raw) > MAX_SAVE_BYTES:
            return None
        saved = json.loads(raw)
    except (OSError, ValueError, RecursionError):
        return None
    counters = saved.get("stats") if isinstance(saved, dict) else None
    custom = counters.get("minecraft:custom", {}) if isinstance(counters, dict) else None
    claims = custom.get("lootr:looted", 0) if isinstance(custom, dict) else None
    return claims if type(claims) is int and 0 <= claims <= 2_147_483_647 else None


def player_snapshot(world, label, advancements, completed):
    snapshot = {"world": world, "player": label, "completed": completed}
    claims = saved_claims(advancements)
    if claims is not None:
        snapshot["claims"] = claims
    return snapshot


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
            yield player_snapshot(world.name, display_player(file), file, completed)
            count += 1
            if count == MAX_SNAPSHOTS:
                return


def default_snapshots(user_home):
    """Prefer the newer profile only when it has a readable advancement snapshot."""
    for profile in ("Max1838", "Max1837", "Max1836", "Max1835", "Max1834", "Max1833", "Max1832", "Max1831", "Max1830", "Max1829", "Max1827", "Max1826"):
        home = user_home / "HorizonInfinity" / profile / PACK_HOME
        current = user_home
        for part in home.relative_to(user_home).parts:
            current /= part
            if not plain_path(current, stat.S_ISDIR):
                break
        else:
            saved = list(snapshots(home))
            if saved:
                return profile, home, saved
    return "Max1826", user_home / "HorizonInfinity" / "Max1826" / PACK_HOME, []


def check_default_cache(root, directory):
    """Keep automatic cache writes in their selected profile."""
    depth = len(directory.relative_to(root).parts)
    for path in (*reversed(directory.parents[:depth]), directory):
        try:
            path.lstat()
        except FileNotFoundError:
            return
        if not plain_path(path, stat.S_ISDIR):
            raise ValueError("The default atlas cache must use regular directories.")


def world_key(world):
    local_path = os.path.normcase(os.fspath(world.resolve()))
    return sha256(os.fsencode(local_path)).hexdigest()


def player_label(scope, identity):
    alias = sha256(f"{scope}/{identity}".encode("ascii")).hexdigest()[:16]
    return f"Player {alias}"


def read_roster(path):
    if not plain_path(path, stat.S_ISREG):
        raise ValueError("Choose a regular server whitelist JSON file for the roster.")
    with path.open("rb") as source:
        raw = source.read(MAX_SAVE_BYTES + 1)
    if len(raw) > MAX_SAVE_BYTES:
        raise ValueError("The roster file is too large.")
    try:
        entries = json.loads(raw)
    except (ValueError, RecursionError) as error:
        raise ValueError("The roster must be a server whitelist JSON array.") from error
    if not isinstance(entries, list):
        raise ValueError("The roster must be a server whitelist JSON array.")

    names_by_id = {}
    ids_by_name = {}
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        identity, name = entry.get("uuid"), entry.get("name")
        if not isinstance(identity, str) or not PLAYER_UUID.fullmatch(identity):
            continue
        if not isinstance(name, str) or not PLAYER_NAME.fullmatch(name):
            continue
        identity = identity.lower()
        names_by_id.setdefault(identity, set()).add(name)
        ids_by_name.setdefault(name.casefold(), set()).add(identity)

    names = {}
    for identity, labels in names_by_id.items():
        if len(labels) == 1:
            name = next(iter(labels))
            if len(ids_by_name[name.casefold()]) == 1:
                names[identity] = name
    return names


def dedicated_snapshots(world, player=None, roster=None):
    if not plain_path(world, stat.S_ISDIR) or not plain_path(world / "level.dat", stat.S_ISREG):
        raise ValueError("Choose a dedicated world directory containing level.dat.")
    players = world / "players"
    folder = players / "advancements"
    for path in (players, folder):
        if (path.exists() or path.is_symlink()) and not plain_path(path, stat.S_ISDIR):
            raise ValueError("The world's player advancement folder must be a regular directory.")
    scope = world_key(world)
    world_name = world.resolve().name
    seen = set()
    results = []
    for file in children(folder):
        if file.suffix.lower() != ".json" or not PLAYER_UUID.fullmatch(file.stem):
            continue
        identity = file.stem.lower()
        if player is not None and identity != player:
            continue
        completed = saved_milestones(file)
        if completed is None:
            continue
        label = player_label(scope, identity)
        if label in seen:
            raise ValueError("Two advancement files match a player profile. Select a world with distinct player files.")
        seen.add(label)
        snapshot = player_snapshot(world_name, label, file, completed)
        if roster is not None and identity in roster:
            snapshot.update(player=roster[identity], scope=label)
        results.append(snapshot)
        if len(results) == MAX_SNAPSHOTS:
            break
    if player is not None and not results:
        raise ValueError("The selected player has no readable advancement file in this world.")
    return results


def validate_output(output, input_root):
    resolved = output.resolve()
    if output.suffix.lower() != ".html" or resolved == ATLAS.resolve():
        raise ValueError("Choose an HTML output file separate from the atlas template.")
    if output.is_symlink() or (output.exists() and not plain_path(output, stat.S_ISREG)):
        raise ValueError("Choose a regular HTML output file.")
    if resolved.is_relative_to(input_root.resolve()):
        raise ValueError("Choose an HTML output file outside game data.")
    # Also protect a server directory containing the selected world, and any other
    # world or Horizon game root reached through the output path.
    if any(
        (parent / "level.dat").is_file()
        or (parent / "server.properties").is_file()
        or (parent / "horizon-packs").is_dir()
        for parent in (*output.parents, *resolved.parents)
    ):
        raise ValueError("Choose an HTML output file outside game data.")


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
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--home", type=Path, help="Max instance home containing the saves directory (default)")
    source.add_argument("--world", type=Path, help="A specific stopped Horizon dedicated world containing level.dat")
    parser.add_argument("--player", help="Read only this UUID's advancement file (requires --world)")
    parser.add_argument("--roster", type=Path, help="Use player names from this server whitelist (requires --world)")
    parser.add_argument("--output", type=Path, help="Destination for the generated local atlas HTML")
    parser.add_argument("--no-browser", action="store_true", help="Generate the atlas without launching a browser")
    args = parser.parse_args(argv)
    if args.player is not None and (args.world is None or not PLAYER_UUID.fullmatch(args.player)):
        parser.error("--player requires --world and a UUID with hyphens.")
    if args.roster is not None and args.world is None:
        parser.error("--roster requires --world.")
    player = args.player.lower() if args.player is not None else None
    profile = "Max1826"
    home = args.home
    try:
        saved = None
        automatic = args.home is None and args.world is None
        if automatic:
            profile, home, saved = default_snapshots(Path.home())
        input_root = args.world or home
        output = args.output
        if output is None:
            local_atlas = local_app_data / "HorizonInfinity" / profile
            if automatic:
                check_default_cache(local_app_data, local_atlas)
            if args.world:
                scope = world_key(args.world)
                suffix = f"-{player_label(scope, player).removeprefix('Player ')}" if player is not None else ""
                output = local_atlas / "worlds" / f"{scope[:16]}{suffix}.html"
            else:
                output = local_atlas / "atlas.html"
        output = output.absolute()
        validate_output(output, input_root)
        if args.roster is not None and args.roster.resolve() == output.resolve():
            raise ValueError("Choose an output file separate from the roster.")
        roster = read_roster(args.roster) if args.roster is not None else None
        if args.world:
            saved = dedicated_snapshots(args.world, player, roster)
        elif saved is None:
            saved = list(snapshots(home))
        write_atlas(output, render(ATLAS, saved))
    except (OSError, ValueError, RuntimeError) as error:
        parser.exit(1, f"Could not create the local atlas. {error}\n")
    if not args.no_browser:
        webbrowser.open(output.as_uri())
    print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
