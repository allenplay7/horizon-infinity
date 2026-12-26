"""Build and hardlink the reviewed world-registration companion to stopped profiles."""

import argparse
import hashlib
import json
from pathlib import Path
import runpy
import tomllib
from zipfile import BadZipFile, ZipFile

TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parent
GENERATOR = runpy.run_path(str(TOOLS / "world-registrations.py"))
HARVEST = runpy.run_path(str(TOOLS / "stage-harvest.py"))
MOD_ID = GENERATOR["MOD_ID"]
NAME = f"{MOD_ID}-0.1.0.hmod"


def file_digest(path):
    return GENERATOR["AUDIT"]["file_digest"](path)


def server_datapacks(server, *, fresh=False):
    settings_path = server / "server.toml"
    if settings_path.is_symlink():
        raise ValueError("Refusing symlink server.toml")
    settings = tomllib.loads(settings_path.read_text("utf-8-sig"))
    name = settings["world"]["name"]
    if not isinstance(name, str) or not name or name in {".", ".."} or any(
        char in name for char in ("/", "\\", ":", "\x00")
    ):
        raise ValueError("Expected a single local world folder in server.toml")
    world = HARVEST["ordinary_directory"](server / name)
    level = world / "level.dat"
    if fresh:
        if {p.name for p in world.iterdir()} != {"datapacks"}:
            raise ValueError("Expected only datapacks before world creation")
    elif level.is_symlink() or not level.is_file():
        raise ValueError("The declared server world must already exist locally")
    return HARVEST["ordinary_directory"](world / "datapacks")


def profile_edit(home, digest):
    mods = HARVEST["ordinary_directory"](home / "horizon-mods")
    flags = home / "horizon-mods.txt"
    if flags.is_symlink() or not flags.is_file():
        raise ValueError(f"Expected a local flags file in {home}")
    before, values = HARVEST["read_flags"](flags)
    if values.get(MOD_ID) is False:
        raise ValueError(f"Existing flag explicitly disables {MOD_ID} in {home}")

    dest = mods / NAME
    present = False
    for path in mods.iterdir():
        if path.suffix.casefold() != ".hmod":
            continue
        if path.is_symlink() or not path.is_file():
            raise ValueError(f"Refusing non-ordinary archive {path}")
        with ZipFile(path) as archive:
            member = archive.getinfo("horizon-mod.toml")
            if member.file_size > 64 * 1024:
                raise ValueError(f"Manifest exceeds preflight limit in {path}")
            manifest = tomllib.loads(archive.read(member).decode())
        if path.name.casefold() == NAME.casefold() or manifest["id"] == MOD_ID:
            if present or manifest["id"] != MOD_ID or file_digest(path) != digest:
                raise ValueError(f"Existing path or companion ID collides in {home}: {path.name}")
            present = True
    after = before
    if MOD_ID not in values:
        newline = b"\r\n" if b"\r\n" in before else b"\n"
        if before and not before.endswith(b"\n"):
            after += newline
        after += f"mod.{MOD_ID}:true".encode("ascii") + newline
    return None if present else dest, (flags, before, after)


def install(server, clients, archive, *, apply=False, fresh=False):
    server = HARVEST["ordinary_directory"](server)
    homes = [server, *(HARVEST["ordinary_directory"](home) for home in clients)]
    if len(homes) < 2 or len(set(homes)) != len(homes):
        raise ValueError("Supply one server and at least one separate client profile")
    datapacks = server_datapacks(server, fresh=True) if fresh else server_datapacks(server)
    lock = json.loads((ROOT / "pack/world-packs.json").read_bytes())
    payload, reviewed = GENERATOR["prepare_reviewed"](datapacks, lock)
    digest = reviewed["sha256"]
    if hashlib.sha256(payload).hexdigest() != digest:
        raise ValueError("Companion digest differs from reviewed bytes")

    proposed = archive or ROOT / ".cache" / f"{MOD_ID}-{digest[:12]}.hmod"
    if proposed.is_symlink():
        raise ValueError("Refusing a symlink companion cache entry")
    cache = proposed.resolve()
    if cache.suffix != ".hmod" or any(cache.is_relative_to(home) for home in homes):
        raise ValueError("Choose an archive outside the game profiles")
    edits = [profile_edit(home, digest) for home in homes]
    if cache.exists() and (not cache.is_file() or file_digest(cache) != digest):
        raise ValueError(f"Companion cache path contains different bytes: {cache}")

    if apply:
        cache.parent.mkdir(parents=True, exist_ok=True)
        if not cache.exists():
            with cache.open("xb") as file:
                file.write(payload)
        links, flags_written = [], []
        try:
            for dest, _ in edits:
                if dest is not None:
                    if file_digest(cache) != digest:
                        raise ValueError("Companion cache changed during installation")
                    dest.hardlink_to(cache)
                    links.append(dest)
                    if not dest.samefile(cache) or file_digest(dest) != digest:
                        raise ValueError(f"New link could not be verified: {dest}")
            for _, (flag, before, after) in edits:
                if before != after:
                    HARVEST["replace_flags"](flag, before, after)
                    flags_written.append((flag, before, after))
        except (OSError, ValueError) as cause:
            rollback = []
            for flag, before, after in reversed(flags_written):
                try:
                    HARVEST["replace_flags"](flag, after, before)
                except (OSError, ValueError) as error:
                    rollback.append(str(error))
            for dest in reversed(links):
                try:
                    if dest.is_symlink() or not dest.samefile(cache):
                        raise ValueError(f"New link changed before rollback: {dest}")
                    dest.unlink()
                except (OSError, ValueError) as error:
                    rollback.append(str(error))
            if rollback:
                raise ValueError(f"{cause}; rollback needs review: {'; '.join(rollback)}") from cause
            raise
    return {
        "mode": "applied" if apply else "preflight", "sha256": digest,
        "registration_counts": reviewed["registration_counts"], "archive": str(cache),
        "new_links": [str(dest) for dest, _ in edits if dest is not None],
        "flag_updates": [str(flag) for _, (flag, before, after) in edits if before != after],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--server", type=Path, required=True, help="Stopped dedicated server home")
    parser.add_argument("--client", type=Path, action="append", required=True, help="Stopped client home. Repeat as needed.")
    parser.add_argument("--archive", type=Path, help="Local companion archive path on the same volume as the profiles")
    parser.add_argument("--apply", action="store_true", help="Confirm the profiles are stopped and publish new links")
    options = parser.parse_args()
    try:
        report = install(options.server, options.client, options.archive, apply=options.apply)
    except (OSError, ValueError, KeyError, TypeError, BadZipFile) as exc:
        parser.exit(1, f"World registration install refused: {exc}\n")
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
