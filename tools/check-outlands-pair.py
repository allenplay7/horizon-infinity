"""Check stopped full Outlands profiles for multiplayer package parity offline."""

import argparse
import hashlib
from pathlib import Path
import runpy
import stat
import tomllib
from typing import NamedTuple
from zipfile import BadZipFile, ZipFile


DEFAULT_WORLD = "InfinityOutlandsPlus"
MANIFEST = "horizon-mod.toml"


class ModArchive(NamedTuple):
    name: str
    version: str
    digest: str

    def describe(self):
        return f"{self.name} ({self.version}, SHA-256 {self.digest[:12]})"


def world_name(value):
    if not value or value in (".", "..") or any(c in value for c in '/\\:\0'):
        raise argparse.ArgumentTypeError("Supply a world folder name only")
    return value


def ordinary(path, expected):
    info = path.lstat()
    redirected = getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    if redirected or not expected(info.st_mode):
        raise ValueError(f"Unexpected file type or redirected path at {path}")


def package_paths(folder, suffix):
    paths = sorted(path for path in folder.iterdir() if path.suffix.lower() == suffix)
    for path in paths:
        ordinary(path, stat.S_ISREG)
    return paths


def package_locations(profile, world, server):
    ordinary(profile, stat.S_ISDIR)
    worlds = profile if server else profile / "saves"
    mods = profile / "horizon-mods"
    packs = worlds / world / "datapacks"
    for folder in (worlds, packs.parent, mods, packs):
        ordinary(folder, stat.S_ISDIR)
    ordinary(profile / "horizon-mods.txt", stat.S_ISREG)
    return package_paths(mods, ".hmod"), package_paths(packs, ".zip")


def installed_mods(paths, client_only):
    mods = {}
    for path in paths:
        try:
            with path.open("rb") as stream:
                with ZipFile(stream) as archive:
                    manifests = [info for info in archive.infolist() if info.filename == MANIFEST]
                    if len(manifests) != 1 or manifests[0].file_size > 65536:
                        raise ValueError(f"Expected one package manifest up to 64 KiB in {path.name}")
                    manifest = tomllib.loads(archive.read(manifests[0]).decode("utf-8"))
                mod_id, version = manifest.get("id"), manifest.get("version")
                if not all(isinstance(value, str) and value.strip() and value.isprintable()
                           for value in (mod_id, version)):
                    raise ValueError(f"Missing or invalid package ID or version in {path.name}")
                if mod_id in client_only:
                    continue
                if mod_id in mods:
                    raise ValueError(f"Duplicate mod ID {mod_id} in {mods[mod_id].name} and {path.name}")
                stream.seek(0)
                digest = hashlib.file_digest(stream, "sha256").hexdigest()
            mods[mod_id] = ModArchive(path.name, version, digest)
        except (BadZipFile, UnicodeError, tomllib.TOMLDecodeError) as error:
            raise ValueError(f"Cannot read package manifest in {path.name}") from error
    return mods


def installed_packs(paths):
    packs = {}
    for path in paths:
        with path.open("rb") as stream:
            packs[path.name] = hashlib.file_digest(stream, "sha256").hexdigest()
    return packs


def compare(host, client):
    host_mods, host_packs = host
    client_mods, client_packs = client
    errors = []
    for key in sorted(host_mods.keys() | client_mods.keys()):
        host_mod, client_mod = host_mods.get(key), client_mods.get(key)
        if host_mod is None:
            errors.append(f"Shared mod {key} missing on host. Client has {client_mod.describe()}")
        elif client_mod is None:
            errors.append(f"Shared mod {key} missing on client. Host has {host_mod.describe()}")
        elif (host_mod.version, host_mod.digest) != (client_mod.version, client_mod.digest):
            errors.append(f"Shared mod {key} differs. Host has {host_mod.describe()}. Client has {client_mod.describe()}")
    for key in sorted(host_packs.keys() | client_packs.keys()):
        host_digest, client_digest = host_packs.get(key), client_packs.get(key)
        if host_digest is None:
            errors.append(f"World pack {key} missing on host. Client SHA-256 {client_digest[:12]}")
        elif client_digest is None:
            errors.append(f"World pack {key} missing on client. Host SHA-256 {host_digest[:12]}")
        elif host_digest != client_digest:
            errors.append(f"World pack {key} differs. Host SHA-256 {host_digest[:12]}. Client SHA-256 {client_digest[:12]}")
    return errors


def client_only_ids(audit):
    ids = audit["expected"]().keys() - audit["expected"](True).keys()
    ids.update(audit["read"]("pack/client-extras.json")["packages"])
    return ids


def check_pair(server, clients, world, client_world, require_defaults=False, *, native_jei=False):
    tools = Path(__file__).parent
    audit = runpy.run_path(str(tools / "check-outlands.py"))
    folders = [client_world] if isinstance(client_world, str) else client_world
    if len(folders) == 1:
        folders = folders * len(clients)
    if len(folders) != len(clients):
        return ["Supply --client-world once for all clients or once per --client, in order"]
    profiles = [(server, world, True)] + [
        (path, folder, False) for path, folder in zip(clients, folders, strict=True)
    ]
    errors = []
    verified = []
    seen = set()
    for path, folder, is_server in profiles:
        label = f"{'Host' if is_server else 'Client'} {path}"
        try:
            mods, packs = package_locations(path, folder, is_server)
            identity = path.resolve()
            if identity in seen:
                raise ValueError("Supply a distinct profile for each host or client")
            seen.add(identity)
            errors.extend(f"{label}: {error}" for error in audit["check"](
                path, server=is_server, world=folder, require_defaults=require_defaults,
                native_jei=native_jei,
            ))
        except (OSError, ValueError, KeyError, BadZipFile) as error:
            errors.append(f"{label}: {error}")
        else:
            verified.append((label, path, mods, packs))
    if errors:
        return errors

    client_only = client_only_ids(audit)
    viewer = runpy.run_path(str(tools / "viewer-files.py")) if native_jei else None
    inventories = []
    for label, path, mods, packs in verified:
        try:
            parked = viewer["check"](path, native=True) if viewer else None
            inventories.append((label, (installed_mods(mods, client_only), installed_packs(packs)), parked))
        except (OSError, ValueError, RuntimeError) as error:
            errors.append(f"{label}: {error}")
    if errors:
        return errors

    _, host, host_parked = inventories[0]
    for label, client, parked in inventories[1:]:
        if parked != host_parked:
            errors.append(f"{label}: Parked WASM JEI differs. Host has {host_parked}. Client has {parked}.")
        errors.extend(f"{label}: {error}" for error in compare(host, client))
    return errors


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--server", type=Path, required=True, help="stopped host profile")
    parser.add_argument("--client", type=Path, action="append", required=True,
                        help="stopped client profile (repeat for additional clients)")
    parser.add_argument("--world", type=world_name, default=DEFAULT_WORLD, help="host world folder name")
    parser.add_argument("--client-world", type=world_name, action="append",
                        help="world folder for all clients, or repeat in --client order (defaults to --world)")
    parser.add_argument("--defaults", action="store_true", help="also require the current full Outlands content defaults")
    parser.add_argument("--native-jei", action="store_true",
                        help="check native-mode profile files and compare the parked WASM JEI archives; "
                             "native executables require a separate check")
    args = parser.parse_args(argv)
    errors = check_pair(args.server, args.client, args.world, args.client_world or args.world, args.defaults,
                        native_jei=args.native_jei)
    for error in errors:
        print(error)
    if errors:
        return 1
    print(f"Full Outlands host and {len(args.client)} client profile(s) match for shared mods and world packs.")
    if args.native_jei:
        print("Parked WASM JEI editions match. Native executables require a separate check.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
