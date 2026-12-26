"""Build the registry-only Horizon Infinity Frontier experimental pack."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
import argparse
import json
import os
from pathlib import Path
import runpy
import subprocess
import tempfile
import tomllib
from zipfile import ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
BASE = runpy.run_path(str(ROOT / "tools/build-pack.py"))
EXPAND = runpy.run_path(str(ROOT / "tools/expand.py"))
GAME = "26.4.1"
BUILD = "0342a42bd8279d6d5ba4b06ef6f3271b797f5667"
VERSION = "0.1.0-experimental.3"
CORE_ADDITIONS = {"additional_lights", "betterfortresses", "mostructures", "right_click_crops"}
REPLACEMENT = "papillon_combat"
PREVIOUS_GAMES = {"26.3", "26.4"}
REGISTRY_FIELDS = ("api", "game", "sha256", "size", "url", "version")


def check_registry(mod_id, pin, project):
    if pin["api"] != "0.2" or pin["game"] not in PREVIOUS_GAMES | {GAME}:
        raise ValueError(f"{mod_id} has an unsupported game or mod API")
    if project["kind"] != "mod" or not any(
        not candidate.get("revoked")
        and all(pin[field] == candidate.get(field) for field in REGISTRY_FIELDS)
        for candidate in project["versions"]
    ):
        raise ValueError(f"{mod_id} does not match a reviewed registry release")


def load_sdk(cache, filename, pin):
    path = cache / f"sdk-{BUILD}-{filename}"

    def valid(data):
        return len(data) == pin["size"] and BASE["digest"](data) == pin["sha256"]

    if path.is_file() and not path.is_symlink():
        body = path.read_bytes()
        if valid(body):
            return json.loads(body)
    url = f"https://github.com/horizon-rust/horizon/releases/download/sdk-{BUILD}/{filename}"
    with tempfile.TemporaryDirectory(dir=cache) as directory:
        download = Path(directory) / filename
        subprocess.run([
            "curl", "-fsSL", "--proto", "=https", "--proto-redir", "=https",
            "--max-filesize", str(pin["size"]), url, "-o", str(download)
        ], check=True)
        body = download.read_bytes()
        if not valid(body):
            raise ValueError(f"Target SDK {filename} checksum or size differs")
        download.replace(path)
    return json.loads(body)


def surface_hashes(value):
    if isinstance(value, list):
        for member in value:
            yield from surface_hashes(member)
    if isinstance(value, dict):
        if "id" in value and "hash" in value:
            yield value["id"], value["hash"]
        for member in value.values():
            yield from surface_hashes(member)


def check_sdk(mod_id, uses, source_sdk, compatible_sdks, target_hashes):
    if source_sdk not in compatible_sdks or uses.get("made_for") != source_sdk:
        raise ValueError(f"{mod_id} is not pinned to a compatible SDK")
    entries = uses.get("entries")
    if uses.get("schema") != 1 or not isinstance(entries, list) or not entries:
        raise ValueError(f"{mod_id} lacks current SDK usage metadata")
    for entry in entries:
        if target_hashes.get(entry["id"]) != entry["hash"]:
            raise ValueError(f'{mod_id} changed SDK surface entry {entry["id"]}')


def check_archive(mod_id, pin, path):
    if path.stat().st_size != pin["size"]:
        raise ValueError(f"{mod_id} archive size differs")
    with ZipFile(path) as archive:
        manifest = tomllib.loads(archive.read("horizon-mod.toml").decode())
        wasm = manifest.get("wasm")
        reviewed = {
            "side": manifest.get("side"),
            "kind": "wasm" if wasm is not None else "data",
            "wasm_sha512": (wasm or {}).get("sha512"),
        } | pin
    if pin["game"] != GAME and manifest.get("internals"):
        raise ValueError(f"{mod_id} relies on game internals from {pin['game']}")
    if reviewed["kind"] == "wasm" and pin["game"] != GAME and "sdk" not in pin:
        raise ValueError(f"{mod_id} is missing a reviewed cross-game WASM SDK pin")
    return EXPAND["inspect"](path, mod_id, reviewed)


OUTLANDS_VERSION = "0.1.0-experimental.4"


def render_manifest(pins, *, outlands=False):
    version = OUTLANDS_VERSION if outlands else VERSION
    label = "Outlands" if outlands else "Frontier"
    pack_id = "horizon_infinity_" + label.lower()
    header = (ROOT / "pack/horizon-modpack.toml").read_text("utf8").split("[[mods]]", 1)[0]
    header = (
        header.replace("horizon_infinity_experimental", pack_id)
        .replace("Infinity | Experimental", "Infinity | " + label)
        .replace("0.1.0-experimental.1", version)
    ).rstrip() + "\n"
    manifest = header + "".join(
        f'\n[[mods]]\nid = "{key}"\nversion = "{pin["version"]}"\nsha256 = "{pin["sha256"]}"\n'
        for key, pin in sorted(pins.items())
    )
    fields = tomllib.loads(manifest)
    if (fields["id"], fields["version"], fields["game"]) != (
        pack_id, version, GAME
    ) or fields["mods"] != [
        {"id": key, "version": pin["version"], "sha256": pin["sha256"]}
        for key, pin in sorted(pins.items())
    ]:
        raise ValueError("Frontier manifest differs from reviewed pins")
    return manifest.encode()


def check_content_scope(frontier, baseline, catalog):
    incoming = frontier["packages"]
    content_matches = {
        mod_id for mod_id, entry in catalog.items()
        if entry["status"] == "feasible" and entry["kind"] == "content"
        and (entry.get("atm10") or entry.get("indirect_atm10"))
    } - baseline.keys()
    exclusions = frontier["standalone_exclusions"]
    if not exclusions.keys() <= content_matches or not all(exclusions.values()):
        raise ValueError("Standalone exclusions need catalog matches and explicit reasons")
    if "cratedelight" not in exclusions:
        raise ValueError("Crate Delight belongs in optional Harvest until its companion recipes work")
    expected = content_matches - exclusions.keys()
    if incoming.keys() != expected | CORE_ADDITIONS | {REPLACEMENT}:
        raise ValueError("Frontier lock differs from the reviewed standalone ATM10 content set")
    for mod_id, companions in frontier["standalone_companions"].items():
        if mod_id not in expected or any(dep not in incoming and dep not in baseline for dep in companions):
            raise ValueError(f"{mod_id} lacks a reviewed standalone companion")
    for mod_id in expected:
        pin, audited = incoming[mod_id], catalog[mod_id]
        if pin["kind"] != "data" or any(pin[field] != audited[field] for field in REGISTRY_FIELDS):
            raise ValueError(f"{mod_id} does not match its audited data archive")
        if audited.get("external_jars"):
            raise ValueError(f"{mod_id} requires a separate Java archive")
        for dependency, rule in audited.get("dependencies", {}).items():
            optional = isinstance(rule, dict) and rule.get("optional", False)
            if not optional and dependency not in incoming and dependency not in baseline:
                raise ValueError(f"{mod_id} requires non-standalone package {dependency}")


def verify(packages, incoming):
    # The stonecutter exposes distinct outputs as choices for the same input.
    # Keep ordinary crafting and machine input collisions under strict validation.
    checked = [
        replace(p, recipes=[entry for entry in p.recipes if not entry[0].startswith('["stonecutting",')])
        for p in packages
    ]
    BASE["resolve"]({p.id: p.manifest for p in checked})
    existing = [p for p in checked if p.id not in incoming]
    changed = [p for p in checked if p.id in incoming]
    return EXPAND["verify_side"](existing, changed)


def add_outlands(frontier_pins, extra):
    if extra["game"] != GAME or extra["horizon"] != BUILD:
        raise ValueError("Outlands target differs from Frontier")
    additions = extra["packages"]
    if not additions or additions.keys() & frontier_pins.keys():
        raise ValueError("Outlands must extend Frontier without replacing packages")
    for mod_id, pin in additions.items():
        if pin["kind"] not in {"wasm", "data"} or pin["side"] not in {"both", "client", "server"}:
            raise ValueError(f"{mod_id} has an unsupported package kind or side")
    return frontier_pins | additions


def build(output=None, cache=None, *, outlands=False):
    version = OUTLANDS_VERSION if outlands else VERSION
    read = BASE["read"]
    cache = cache or Path(os.getenv("INFINITY_CACHE", ROOT / ".cache"))
    output = output or ROOT / f"dist/horizon-infinity-{version}.hpack"
    frontier = read("pack/frontier.json")
    original = read("pack/pack.lock.json")
    expansion = read("pack/expansion.lock.json")["mods"]
    registry = read("database/horizon-ports.json")
    incoming = frontier["packages"]
    baseline = original | expansion
    if (
        frontier["game"] != GAME or frontier["horizon"] != BUILD
        or set(original) & set(expansion) or len(baseline) != 20
        or set(incoming) & set(baseline) != {REPLACEMENT}
    ):
        raise ValueError("Frontier must preserve all E2 pins except the Papillon Combat upgrade")
    check_content_scope(frontier, baseline, read("database/content-catalog.json")["packages"])
    pins = baseline | incoming
    if outlands:
        extra = read("pack/outlands.json")
        pins = add_outlands(pins, extra)
        incoming = incoming | extra["packages"]
    for mod_id, pin in pins.items():
        check_registry(mod_id, pin, registry[mod_id])
        if "file" in pin and pin["file"] != EXPAND["download_name"](pin["url"]):
            raise ValueError(f"{mod_id} archive filename differs")

    def inspect(item):
        mod_id, pin = item
        return check_archive(mod_id, pin, BASE["registry_file"](mod_id, pin, cache))

    with ThreadPoolExecutor(3) as pool:
        packages = list(pool.map(inspect, pins.items()))
    calls = load_sdk(cache, "calls.json", frontier["sdk_files"]["calls.json"])
    surface = load_sdk(cache, "surface.json", frontier["sdk_files"]["surface.json"])
    target_hashes = dict(surface_hashes(surface))
    compatible_sdks = {BUILD}
    if calls["loads"]["unused_calls"]:
        compatible_sdks.update(calls["loads"]["sdks"])
    for package in packages:
        source_sdk = pins[package.id].get("sdk")
        if source_sdk:
            if pins[package.id].get("wasm_denied_imports_unused") and not calls["loads"]["unused_calls"]:
                raise ValueError(f"{package.id} requires the target SDK to ignore unused host calls")
            with ZipFile(package.path) as archive:
                uses = json.loads(archive.read("uses.json"))
            check_sdk(package.id, uses, source_sdk, compatible_sdks, target_hashes)

    overlaps = verify(packages, incoming)
    sides = {
        side: [p for p in packages if p.manifest["side"] in {side, "both"}]
        for side in ("client", "server")
    }
    for side_packages in sides.values():
        verify(side_packages, incoming)
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as directory:
        temporary = Path(directory) / output.name
        with ZipFile(temporary, "w") as archive:
            entry = ZipInfo("horizon-modpack.toml")
            entry.create_system = 0
            archive.writestr(entry, render_manifest(pins, outlands=outlands))
        digest = BASE["digest"](temporary.read_bytes())
        checksum = temporary.with_suffix(".hpack.sha256")
        checksum.write_bytes(f"{digest}  {output.name}\n".encode())
        temporary.replace(output)
        checksum.replace(output.with_suffix(".hpack.sha256"))
    print(f"{len(overlaps)} additive tag overlaps")
    print(f"{output.name}  {digest}")
    print(f"{len(pins)} registry pins, {len(sides['client'])} client, {len(sides['server'])} server")
    return pins


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--outlands", action="store_true", help="Build Experimental 4")
    build(outlands=parser.parse_args().outlands)
