"""Make a local-only registry companion from exact, already-enabled world pack ZIPs."""

import argparse
from collections import Counter, defaultdict
from contextlib import ExitStack
import hashlib
import io
import json
from pathlib import Path
import re
import runpy
from zipfile import BadZipFile, ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
AUDIT = runpy.run_path(str(ROOT / "tools/audit-native.py"))
WORLD = "InfinityHarvest"
GAME = "26.4.1"
BUILD = "0342a42"
FORMAT = (129, 0)
MOD_ID = "infinity_local_world_registrations"
MAX_LOG = 16 * 1024 * 1024
MAX_DEFINITION = 128 * 1024

PROVIDERS = {
    "explorify": ("explorify", "structure"),
    "nullscape": ("nullscape", "biome"),
    "structory": ("structory", "structure"),
    "structory_towers": ("structory-towers", "structure"),
    "towns_and_towers": ("towns-and-towers", "structure"),
}
RESOURCE = re.compile(r"([a-z0-9_.-]+):([a-z0-9_./-]+)", re.ASCII)
START = re.compile(r"Starting minecraft server version (\S+)")
PREPARING = re.compile(r'Preparing level "([^"]+)"')
TAGS = re.compile(r"Couldn't load tag (\S+) as it is missing following references: (.+)")


def resource_parts(identifier):
    match = RESOURCE.fullmatch(identifier)
    if match is None or any(part in ("", ".", "..") for part in match[2].split("/")):
        raise ValueError(f"Invalid registry identifier: {identifier!r}")
    return match.groups()


def evidence(log):
    starts = list(START.finditer(log))
    if not starts or starts[-1][1] != GAME:
        raise ValueError(f"The last startup must report Minecraft {GAME}")
    latest = log[starts[-1].start():]
    worlds = PREPARING.findall(latest)
    if not worlds or worlds[-1] != WORLD:
        raise ValueError(f"The last startup must prepare {WORLD}")
    enabled_lines = [line for line in latest.splitlines() if "data pack(s) enabled:" in line]
    if not enabled_lines:
        raise ValueError("Run datapack list enabled on the scoped test world before capturing the log")
    enabled = set(re.findall(r"\[file/([a-z0-9_-]+\.zip) \(world\)\]", enabled_lines[-1]))
    missing = {f"{slug}.zip" for slug, _ in PROVIDERS.values()} - enabled
    if missing:
        raise ValueError(f"Locked world packs missing from enabled list: {', '.join(sorted(missing))}")
    groups = defaultdict(set)
    unmanaged = set()
    checked = set()
    for tag, members in TAGS.findall(latest):
        resource_parts(tag)
        key = (tag, members)
        if key in checked:
            continue
        checked.add(key)
        for identifier in re.split(r",\s*", members.strip()):
            if identifier.startswith("#"):
                resource_parts(identifier[1:])
                continue
            namespace, path = resource_parts(identifier)
            if namespace in PROVIDERS:
                groups[namespace].add(path)
            else:
                unmanaged.add(identifier)
    return groups, sorted(unmanaged), len(checked)


def format_pair(raw, max_minor=0):
    if type(raw) is int and raw >= 0:
        return raw, max_minor
    if isinstance(raw, list) and len(raw) in (1, 2) and all(type(v) is int and v >= 0 for v in raw):
        return raw[0], raw[1] if len(raw) == 2 else max_minor
    raise ValueError(f"Invalid pack format {raw!r}")


def applied_overlays(metadata):
    overlays = []
    for entry in metadata.get("overlays", {}).get("entries", []):
        folder = entry["directory"]
        if not re.fullmatch(r"[A-Za-z0-9_.-]+", folder) or folder in (".", ".."):
            raise ValueError(f"Invalid overlay folder {folder!r}")
        if "min_format" in entry or "max_format" in entry:
            start = format_pair(entry["min_format"])
            stop = format_pair(entry["max_format"], 2**31 - 1)
        else:
            pair = entry["formats"]
            if type(pair) is int:
                pair = [pair, pair]
            if not isinstance(pair, list) or len(pair) != 2 or any(type(v) is not int for v in pair):
                raise ValueError(f"Unsupported overlay format range in {folder}")
            start, stop = (pair[0], 0), (pair[1], 2**31 - 1)
        if start > stop:
            raise ValueError(f"Inverted overlay format range in {folder}")
        if start <= FORMAT <= stop:
            overlays.append(folder)
    return overlays


def definition(archive, members, overlays, namespace, kind, key):
    relative = f"data/{namespace}/worldgen/{kind}/{key}.json"
    candidates = [relative, *(f"{folder}/{relative}" for folder in overlays)]
    found = [name for name in candidates if name in members]
    if not found:
        raise ValueError(f"Missing locked definition for {namespace}:{key}")
    chosen = found[-1]
    if archive.getinfo(chosen).file_size > MAX_DEFINITION:
        raise ValueError(f"Oversized worldgen definition {chosen}")
    payload = archive.read(chosen)
    row = json.loads(payload)
    if not isinstance(row, dict):
        raise ValueError(f"Invalid worldgen definition {chosen}")
    if kind == "structure":
        if row.get("type") != "minecraft:jigsaw" or not isinstance(row.get("start_pool"), str):
            raise ValueError(f"Unsupported structure codec in {chosen}")
        resource_parts(row["start_pool"])
        if "biomes" not in row:
            raise ValueError(f"Missing biome selector in {chosen}")
    elif not (
        isinstance(row.get("features"), list)
        and type(row.get("temperature")) in (int, float)
        and type(row.get("downfall")) in (int, float)
        and type(row.get("has_precipitation")) is bool
    ):
        raise ValueError(f"Incomplete biome definition {chosen}")
    return relative, chosen, payload


def zip_member(archive, name, payload):
    info = ZipInfo(name)
    info.create_system = 0
    info.compress_type = ZIP_DEFLATED
    archive.writestr(info, payload)


def prepare(datapacks, log, lock):
    groups, unmanaged, errors = evidence(log)
    if not groups:
        raise ValueError("This startup logged no missing registrations from the locked world packs")
    data, report = assemble(datapacks, groups, lock)
    return data, report | {"mode": "log", "input_tag_errors": errors, "other_missing_ids": unmanaged}


def reviewed_metadata():
    return json.loads((ROOT / "pack/world-registrations.json").read_bytes())


def prepare_reviewed(datapacks, lock, metadata=None):
    reviewed = reviewed_metadata() if metadata is None else metadata
    if (
        reviewed["game"] != GAME or reviewed["horizon"] != BUILD
        or reviewed["mod_id"] != MOD_ID or reviewed["local_only"] is not True
    ):
        raise ValueError("Reviewed companion scope differs from this build")
    groups = defaultdict(set)
    for row in reviewed["definitions"]:
        namespace, key = resource_parts(row["id"])
        if namespace not in PROVIDERS or key in groups[namespace]:
            raise ValueError(f"Unexpected or duplicate reviewed registration {row['id']}")
        groups[namespace].add(key)
    if not groups:
        raise ValueError("Reviewed manifest contains no registry definitions")
    data, report = assemble(datapacks, groups, lock)
    for field in ("definitions", "sources", "registration_counts", "sha256"):
        if report[field] != reviewed[field]:
            raise ValueError(f"Rebuilt local companion differs from reviewed {field}")
    return data, report | {"mode": "reviewed"}


def assemble(datapacks, groups, lock):
    sources, definitions, payloads = {}, [], {}
    with ExitStack() as stack:
        for namespace, (slug, kind) in sorted(PROVIDERS.items()):
            path = datapacks / f"{slug}.zip"
            pin = lock[slug]
            if path.is_symlink() or not path.is_file() or path.stat().st_size != pin["size"]:
                raise ValueError(f"Expected an ordinary locked ZIP with the reviewed size: {path.name}")
            data = path.read_bytes()
            if (
                hashlib.sha256(data).hexdigest() != pin["sha256"]
                or hashlib.sha512(data).hexdigest() != pin["sha512"]
            ):
                raise ValueError(f"Locked ZIP checksum differs: {path.name}")
            archive = stack.enter_context(ZipFile(io.BytesIO(data)))
            members = set(AUDIT["archive_members"](archive))
            metadata = json.loads(archive.read("pack.mcmeta"))
            pack = metadata["pack"]
            if any(pack.get(key) != value for key, value in pin["format"].items()):
                raise ValueError(f"Locked ZIP format metadata differs: {path.name}")
            overlays = applied_overlays(metadata)
            sources[slug] = {"sha256": pin["sha256"], "version": pin["version"], "overlays": overlays}
            for key in sorted(groups.get(namespace, ())):
                name, original, payload = definition(archive, members, overlays, namespace, kind, key)
                payloads[name] = payload
                definitions.append({
                    "id": f"{namespace}:{key}", "registry": kind,
                    "zip": path.name, "member": original, "sha256": hashlib.sha256(payload).hexdigest(),
                })
    manifest = (
        f'id = "{MOD_ID}"\n'
        'name = "Infinity Local World Registrations"\n'
        'description = "Local test companion. Keep the exact audited world datapacks enabled."\n'
        'version = "0.1.0"\napi = "0.2"\nside = "both"\n'
        'capabilities = ["registries"]\n'
        f'namespaces = {json.dumps(sorted(groups))}\n'
    )
    buffer = io.BytesIO()
    compression = runpy.run_path(str(ROOT / "tools/locked_compression.py"))
    with compression["locked_compression"](), ZipFile(buffer, "w") as archive:
        zip_member(archive, "horizon-mod.toml", manifest.encode("utf8"))
        for name, payload in sorted(payloads.items()):
            zip_member(archive, name, payload)
    data = buffer.getvalue()
    return data, {
        "game": GAME, "horizon": BUILD, "world": WORLD, "mod_id": MOD_ID,
        "side": "both", "local_only": True,
        "sources": sources, "definitions": definitions,
        "registration_counts": dict(Counter(row["registry"] for row in definitions)),
        "sha256": hashlib.sha256(data).hexdigest(),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--datapacks", type=Path, required=True, help="Directory containing the five exact local ZIPs")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--log", type=Path, help="Baseline InfinityHarvest log with enabled packs")
    mode.add_argument("--reviewed", action="store_true", help="Use the reviewed 98 definitions without a baseline log")
    parser.add_argument("--output", type=Path, help="Write the companion to a new .hmod outside all game profiles")
    args = parser.parse_args()
    try:
        packs = args.datapacks.resolve(strict=True)
        lock = json.loads((ROOT / "pack/world-packs.json").read_bytes())
        if args.reviewed:
            data, report = prepare_reviewed(packs, lock)
        else:
            if packs.name != "datapacks" or packs.parent.name != WORLD:
                raise ValueError(f"Log mode requires the existing {WORLD}/datapacks directory")
            if args.log.stat().st_size > MAX_LOG:
                raise ValueError("Baseline log exceeds the size limit; supply its latest startup excerpt")
            data, report = prepare(packs, args.log.read_text("utf-8-sig"), lock)
        if args.output:
            target = args.output.resolve()
            world_directory = packs.name == "datapacks" and (packs.parent / "level.dat").is_file()
            if target.suffix != ".hmod" or (world_directory and target.is_relative_to(packs.parent.parent)):
                raise ValueError("Choose a new .hmod path outside the dedicated server profile")
            with target.open("xb") as file:
                file.write(data)
            report["output"] = str(target)
        print(json.dumps(report, indent=2, sort_keys=True))
    except (OSError, ValueError, KeyError, TypeError, BadZipFile) as exc:
        parser.exit(1, f"World registration companion refused: {exc}\n")


if __name__ == "__main__":
    main()
