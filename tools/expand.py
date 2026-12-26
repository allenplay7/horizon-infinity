"""Stage the locked optional WASM and data expansion for Horizon Infinity."""

import argparse
from collections import defaultdict
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import runpy
import shutil
import subprocess
import tempfile
import tomllib
from urllib.parse import unquote, urlsplit
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
AUDIT = runpy.run_path(str(ROOT / "tools" / "audit-native.py"))
LOCK = ROOT / "pack" / "expansion.lock.json"
NATIVE_FILES = {".dll", ".so", ".dylib", ".exe", ".jar"}


@dataclass
class Package:
    path: Path
    manifest: dict
    resources: dict
    recipes: list

    @property
    def id(self):
        return self.manifest["id"]


def download_name(url):
    path = urlsplit(url)
    location = unquote(path.path)
    if (
        path.scheme != "https"
        or path.netloc != "github.com"
        or path.query
        or path.fragment
        or not re.fullmatch(
            r"/horizon-rust/horizon-mods/releases/download/[A-Za-z0-9_.+-]+/[A-Za-z0-9_.+-]+[.]hmod",
            location,
        )
        or any(part in (".", "..") for part in location.split("/"))
    ):
        raise ValueError(f"Unexpected expansion archive URL {url}")
    return PurePosixPath(location).name


def inspect(path, mod_id=None, pin=None):
    if pin is not None:
        digest = AUDIT["file_digest"](path)
        if path.stat().st_size != pin["size"] or digest != pin["sha256"]:
            raise ValueError(f"Archive checksum or size differs for {mod_id}")
    with ZipFile(path) as archive:
        names = sorted(AUDIT["archive_members"](archive))
        manifest = tomllib.loads(archive.read("horizon-mod.toml").decode())
        if pin is not None:
            check_expansion(archive, names, manifest, mod_id, pin)
        resources = {}
        recipes = []
        for name in names:
            parts = PurePosixPath(name).parts
            if len(parts) < 4 or parts[0] not in ("assets", "data"):
                continue
            additive_tag = False
            if name.endswith(".json") and parts[0] == "data" and parts[2] in ("recipe", "tags"):
                document = json.loads(archive.read(name))
                if parts[2] == "tags":
                    additive_tag = isinstance(document.get("values"), list) and not document.get("replace", False)
                else:
                    signature = AUDIT["recipe_signature"](document)
                    if signature:
                        recipes.append((signature[0], signature[1], name))
            resources[name.casefold()] = additive_tag
    return Package(path, manifest, resources, recipes)


def check_expansion(archive, names, manifest, mod_id, pin):
    if (manifest["id"], manifest["version"], manifest.get("api"), manifest.get("side")) != (
        mod_id, pin["version"], pin["api"], pin["side"]
    ):
        raise ValueError(f"Manifest does not match expansion lock for {mod_id}")
    if manifest["side"] not in ("client", "server", "both"):
        raise ValueError(f"Unknown package side for {mod_id}")
    if "native" in manifest or "jar" in manifest or any(
        PurePosixPath(name).suffix.lower() in NATIVE_FILES or re.search(r"[.]so[.]\d", name.lower())
        for name in names
    ):
        raise ValueError(f"Native or Java payload in expansion package {mod_id}")
    wasm = manifest.get("wasm")
    wasm_members = {name for name in names if name.lower().endswith(".wasm")}
    if pin["kind"] == "data":
        if wasm is not None or wasm_members or any(name == "Cargo.toml" or name.startswith("src/") for name in names):
            raise ValueError(f"Expected data-only archive for {mod_id}")
    elif pin["kind"] == "wasm" and wasm is not None and wasm_members == {"mod.wasm"}:
        binary = archive.read("mod.wasm")
        if (
            not binary.startswith(b"\x00asm\x01\x00\x00\x00")
            or hashlib.sha512(binary).hexdigest() != pin["wasm_sha512"]
            or wasm.get("sha512") != pin["wasm_sha512"]
        ):
            raise ValueError(f"Embedded WASM header or hash differs for {mod_id}")
    else:
        raise ValueError(f"Unexpected runtime for {mod_id}")
    bad_entry = archive.testzip()
    if bad_entry:
        raise ValueError(f"Corrupted archive member {bad_entry} in {mod_id}")


def base_packages(profile):
    directory = profile / "horizon-mods" if (profile / "horizon-mods").is_dir() else profile
    artifacts = sorted(directory.glob("*.hmod"))
    if not artifacts:
        raise ValueError(f"No base packages found in {directory}")
    return [inspect(path) for path in artifacts]


def verify_side(base, extras):
    packages = base + extras
    by_id = {package.id: package for package in packages}
    if len(by_id) != len(packages):
        raise ValueError("Duplicate mod ID in expansion staging")
    if len({package.path.name.casefold() for package in packages}) != len(packages):
        raise ValueError("Duplicate archive filename in expansion staging")
    incoming = {package.id for package in extras}
    resources = defaultdict(list)
    recipes = defaultdict(list)
    for package in packages:
        dependencies = AUDIT["rule_table"](package.manifest, "dependencies")
        if package.id in incoming:
            for mod_id, requirement in dependencies.items():
                required = by_id.get(mod_id)
                version = requirement["version"] if isinstance(requirement, dict) else requirement
                optional = isinstance(requirement, dict) and requirement.get("optional")
                if required is None and optional:
                    continue
                if required is None or not AUDIT["version_matches"](
                    version, required.manifest["version"]
                ):
                    raise ValueError(f"{package.id} requires {mod_id} {version}")
            for mod_id, sha in package.manifest.get("wasm", {}).get("linked", {}).items():
                required = by_id.get(mod_id)
                if required is None or required.manifest.get("wasm", {}).get("sha512") != sha:
                    raise ValueError(f"{package.id} requires linked WASM {mod_id}")
        for field in ("incompatible", "conflicts"):
            for mod_id, requirement in AUDIT["rule_table"](package.manifest, field).items():
                other = by_id.get(mod_id)
                version = requirement["version"] if isinstance(requirement, dict) else requirement
                if other and (package.id in incoming or mod_id in incoming) and AUDIT["version_matches"](
                    version, other.manifest["version"]
                ):
                    raise ValueError(f"Conflicting mods {package.id} and {mod_id}")
        for name, additive_tag in package.resources.items():
            resources[name].append((package.id, additive_tag))
        for signature, result, name in package.recipes:
            recipes[signature].append((package.id, result, name))

    additive_overlaps = {}
    for name, owners in resources.items():
        if len(owners) > 1 and any(mod_id in incoming for mod_id, _ in owners):
            if not all(additive for _, additive in owners):
                raise ValueError(f"Resource collision {name}: {', '.join(mod_id for mod_id, _ in owners)}")
            additive_overlaps[name] = sorted(mod_id for mod_id, _ in owners)
    for entries in recipes.values():
        if len({result for _, result, _ in entries}) > 1 and any(mod_id in incoming for mod_id, _, _ in entries):
            raise ValueError(f"Conflicting recipe outputs: {', '.join(name for _, _, name in entries)}")
    return additive_overlaps


def stage(destination, client, server, *, archives=None, extras_only=False, share=False):
    if destination.exists() or destination.is_symlink():
        raise FileExistsError(f"Choose a new staging directory: {destination}")
    lock = json.loads(LOCK.read_bytes())
    for profile in (client, server):
        stage_report = profile / "stage.json"
        if stage_report.is_file() and json.loads(stage_report.read_bytes()).get("nightly") != lock["nightly"]:
            raise ValueError(f"{profile} is staged for a different Horizon build")
    client_base, server_base = base_packages(client), base_packages(server)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as scratch:
        partial = Path(scratch) / "stage"
        expansions = []
        for mod_id, pin in sorted(lock["mods"].items()):
            name = download_name(pin["url"])
            if name != pin["file"] or pin["game"] != lock["game"]:
                raise ValueError(f"Expansion lock has inconsistent metadata for {mod_id}")
            archive = (archives or Path(scratch)) / name
            if archives is None:
                subprocess.run(
                    ["curl", "--proto", "=https", "--proto-redir", "=https", "-fsSL", "--retry", "2", pin["url"], "-o", str(archive)],
                    check=True,
                )
            expansions.append(inspect(archive, mod_id, pin))
        # Server-side archives also support single-player and LAN hosts when
        # present in the client profile. Client-only packages stay client-side.
        server_expansions = [package for package in expansions if package.manifest["side"] != "client"]
        report = {"nightly": lock["nightly"], "extras_only": extras_only, "sides": {}}
        for side, base, extras in (("client", client_base, expansions), ("server", server_base, server_expansions)):
            tag_overlaps = verify_side(base, extras)
            mod_folder = partial / side / "horizon-mods"
            mod_folder.mkdir(parents=True)
            for package in (extras if extras_only else base + extras):
                dest = mod_folder / package.path.name
                # Never link to installed packages or an external cache. Only the
                # two new, disposable stages can share a read-only artifact.
                sibling = partial / "client" / "horizon-mods" / package.path.name
                if (share and side == "server" and sibling.is_file()
                        and AUDIT["file_digest"](sibling) == AUDIT["file_digest"](package.path)):
                    dest.hardlink_to(sibling)
                else:
                    shutil.copyfile(package.path, dest)
            report["sides"][side] = {
                "base": sorted(package.id for package in base),
                "expansion": {package.id: package.path.name for package in extras},
                "mergeable_tag_overlaps": tag_overlaps,
            }
        (partial / "expansion.json").write_bytes((json.dumps(report, indent=2, sort_keys=True) + "\n").encode())
        partial.rename(destination)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--client", type=Path, required=True, help="Base client profile or its horizon-mods directory")
    parser.add_argument("--server", type=Path, required=True, help="Base server profile or its horizon-mods directory")
    parser.add_argument("--archives", type=Path, help="Use a directory of already downloaded archives")
    parser.add_argument("--extras-only", action="store_true", help="Check against both base profiles and copy only expansion archives")
    parser.add_argument("--share", action="store_true", help="Hard-link identical packages within this new disposable stage. Replace files instead of editing in place.")
    args = parser.parse_args()
    result = stage(args.destination, args.client, args.server, archives=args.archives, extras_only=args.extras_only, share=args.share)
    for side, summary in result["sides"].items():
        print(f"{side}: {len(summary['expansion'])} expansion packages at {args.destination / side / 'horizon-mods'}")
