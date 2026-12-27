"""Check the reviewed Workshop sprite sources and optional startup logs."""
import argparse
from collections import Counter
import gzip
import json
from pathlib import Path
import re
import zlib
from zipfile import BadZipFile, ZipFile


# Expected layer atlases, block sprites, other sprites.
EXPECTED = {
    "farmersdelight": ({"blocks", "items"}, 20, 16),
    "expandeddelight": ({"blocks", "items"}, 7, 9),
    "toms_storage": ({"blocks"}, 2, 0),
    "things": ({"blocks"}, 2, 0),
}
SPRITE = re.compile(r"(?:[a-z0-9_-]+/)+[a-z0-9_.-]+")
SKIP = re.compile(
    r"(?:\[[^\]]+\] \[Server thread/ERROR\]: )?"
    r"a pack's atlas file skipped: sources\[0\]: unknown sprite source type ([a-z0-9_]+):layers"
)
SERVER_START = re.compile(r"starting minecraft server version\b", re.I)
ATLAS_ERROR = re.compile(r"atlas (?:file|layer) skipped|unknown sprite source type", re.I)
CLIENT_ERROR = re.compile(
    r"missing block model (?:regions_unexplored:block/blue_crystalite|minecraft:builtin/generated|expandeddelight:block/cinnamon_sapling)\b|"
    r"\bmissing (?:atlas )?(?:sprite|texture)s?\b|\b(?:sprite|texture)\b.*"
    r"\b(?:not found|missing|does not exist)\b"
    r"|\b(?:failed|unable|could not|cannot) to (?:load|find|read|stitch) .*\b(?:atlas|sprite|texture)\b",
    re.I,
)


def read_json(path):
    return parse_json(path.read_bytes(), path)


def parse_json(data, path):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f"{path}: duplicate JSON key {key!r}")
            result[key] = value
        return result

    try:
        result = json.loads(data, object_pairs_hook=unique)
    except (UnicodeError, json.JSONDecodeError) as error:
        raise ValueError(f"Cannot read atlas JSON {path}: {error}") from error
    if not isinstance(result, dict):
        raise ValueError(f"Expected a JSON object in {path}")
    return result


CRYSTALITE = "assets/regions_unexplored/models/block/blue_crystalite.json"
CRYSTAL_MODEL = {"parent": "minecraft:block/ice_crystal"}
CINNAMON = "assets/expandeddelight/models/block/cinnamon_sapling.json"
CINNAMON_MODEL = {"parent": "minecraft:block/cross",
                  "textures": {"cross": "expandeddelight:block/cinnamon_sapling"}}


def inspect_client_pack(path):
    definitions = {
        f"assets/minecraft/atlases/{atlas}.json": {
            "sources": [{"type": f"{mod}:layers"} for mod, (atlases, _, _) in EXPECTED.items()
                        if atlas in atlases],
        }
        for atlas in ("blocks", "items")
    }
    with ZipFile(path) as pack:
        members = pack.infolist()
        names = {item.orig_filename for item in members}
        if CRYSTALITE in names:
            definitions[CRYSTALITE] = CRYSTAL_MODEL
            if CINNAMON in names:
                definitions[CINNAMON] = CINNAMON_MODEL
        if len(names) != len(members) or names != definitions.keys() | {"pack.mcmeta"}:
            raise ValueError(f"{path}: expected exactly pack.mcmeta, both atlases and the supported block models")
        parse_json(pack.read("pack.mcmeta"), f"{path}/pack.mcmeta")
        for name, expected in definitions.items():
            if parse_json(pack.read(name), f"{path}/{name}") != expected:
                raise ValueError(f"{path}/{name}: unexpected client atlas sources or order")
    return Counter({mod: len(atlases) for mod, (atlases, _, _) in EXPECTED.items()})


def inspect_sources(root, client_pack=None):
    relocated = client_pack is not None
    source_counts = inspect_client_pack(client_pack) if relocated else Counter()
    sprite_counts = {}
    for mod, (atlases, expected_blocks, expected_other) in EXPECTED.items():
        assets = root / mod / "assets"
        expected_paths = {f"minecraft/atlases/{atlas}.json" for atlas in atlases}
        found = set()
        for path in sorted(assets.glob("*/atlases/**/*.json")):
            relative = path.relative_to(assets).as_posix()
            if relocated and relative in expected_paths:
                raise ValueError(f"{path}: native atlas declaration remains on the client-pack route")
            entries = read_json(path).get("sources")
            if not isinstance(entries, list) or any(not isinstance(entry, dict) for entry in entries):
                raise ValueError(f"{path}: expected a list of atlas sources")
            layers = [entry for entry in entries if str(entry.get("type")).endswith(":layers")]
            if relative in expected_paths:
                if entries != [{"type": f"{mod}:layers"}]:
                    raise ValueError(f"{path}: expected one unmodified {mod}:layers source")
                found.add(relative)
                source_counts[mod] += 1
            elif layers:
                raise ValueError(f"{path}: unexpected layered atlas source")
        if not relocated and found != expected_paths:
            missing = ", ".join(sorted(expected_paths - found))
            raise ValueError(f"{mod}: missing layered atlas file(s) {missing}")
        resources = assets / mod
        masks = read_json(resources / "layers.json")
        blocks = sum(key.startswith("block/") for key in masks)
        other = len(masks) - blocks
        if (blocks, other) != (expected_blocks, expected_other):
            raise ValueError(f"{mod}: expected {expected_blocks} block and {expected_other} other masks, saw {blocks} and {other}")
        for sprite, recipe in masks.items():
            if not SPRITE.fullmatch(sprite) or sprite.split("/")[-1] in (".", "..") or not isinstance(recipe, dict):
                raise ValueError(f"{mod}: invalid layer name or recipe {sprite!r}")
            png = resources / "textures" / (sprite + ".png")
            payload = png.read_bytes()
            crc = recipe.get("crc")
            if (not payload.startswith(b"\x89PNG\r\n\x1a\n") or type(crc) is not int
                    or zlib.crc32(payload) != crc):
                raise ValueError(f"{png}: masked PNG CRC mismatch")
        sprite_counts[mod] = (blocks, other)
    return source_counts, sprite_counts


def inspect_log(path, *, dedicated=False, expected=None):
    expected = expected or {}
    opener = gzip.open if path.suffix.lower() == ".gz" else open
    findings = Counter()
    startups = 0
    seen = False
    errors = []
    with opener(path, "rt", encoding="utf-8-sig", errors="replace") as stream:
        for number, line in enumerate(stream, 1):
            line = line.strip()
            seen |= bool(line)
            if dedicated and SERVER_START.search(line):
                startups += 1
            if ATLAS_ERROR.search(line):
                match = SKIP.fullmatch(line) if dedicated and not startups else None
                if match and match[1] in expected:
                    findings[match[1]] += 1
                else:
                    errors.append(f"{path}:{number}  Unexpected atlas diagnostic: {line}")
            elif not dedicated and CLIENT_ERROR.search(line):
                errors.append(f"{path}:{number}  Unexpected client sprite diagnostic: {line}")
    if not seen:
        errors.append(f"{path}: empty log")
    if dedicated:
        if startups != 1:
            errors.append(f"{path}: expected one dedicated startup, saw {startups}")
        for mod, count in expected.items():
            if findings[mod] != count:
                errors.append(f"{path}: expected {count} early {mod}:layers skips, saw {findings[mod]}")
    return findings, errors


def verify_session(path):
    """A later working world overlay must not hide a rejected mod recipe on boot."""
    opener = gzip.open if path.suffix.lower() == ".gz" else open
    checks = [
        ("15 server WASM modules", re.compile(r"Horizon: wasm mods loaded \(15\):")),
        ("server 26.4.1", re.compile(r"Starting minecraft server version 26\.4\.1$")),
        ("active world recipes", re.compile(r"the network recipes are built \([1-9]\d* pack files, inert packs: false\)")),
        ("guest login", re.compile(r"\]: .{0,32}\[/.+\] logged in with entity id \d+ ")),
    ]
    reached, errors = 0, []
    with opener(path, "rt", encoding="utf-8-sig", errors="replace") as stream:
        for number, line in enumerate(stream, 1):
            if re.search(r"^\[[^]]+\] \[[^]]+/(?:ERROR|FATAL)\]", line):
                errors.append(f"{path}:{number}  Dedicated server error")
            if reached < len(checks) and checks[reached][1].search(line):
                reached += 1
    if reached < len(checks):
        errors.append(f"{path}: missing or out-of-order session event: {checks[reached][0]}")
    return errors


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("native_source", type=Path, help="Workshop native-source directory")
    parser.add_argument("--client-pack", type=Path, help="ZIP containing the relocated client atlas sources")
    parser.add_argument("--client-log", type=Path)
    parser.add_argument("--server-log", type=Path)
    parser.add_argument("--session", action="store_true", help="require a complete dedicated log through guest login with no error lines")
    args = parser.parse_args(argv)
    if args.session and not (args.client_pack and args.server_log):
        parser.error("--session requires --client-pack and --server-log")
    try:
        counts, sprites = inspect_sources(args.native_source, args.client_pack)
        errors = []
        for mod, (blocks, other) in sprites.items():
            print(f"{mod}: {counts[mod]} atlas layer(s), {blocks} block and {other} other masked PNG CRCs match")
        if args.client_log:
            _, client_errors = inspect_log(args.client_log)
            errors.extend(client_errors)
            if not client_errors:
                print("Client log: no atlas skips or missing sprite diagnostics")
        if args.server_log:
            expected = {} if args.client_pack else counts
            findings, server_errors = inspect_log(args.server_log, dedicated=True, expected=expected)
            if args.session:
                server_errors.extend(verify_session(args.server_log))
            errors.extend(server_errors)
            if not server_errors:
                if args.client_pack:
                    print("Dedicated log: no atlas skips in one startup")
                else:
                    print(f"Dedicated log: {sum(findings.values())} expected atlas skips in one startup")
    except (OSError, ValueError, EOFError, BadZipFile) as error:
        parser.exit(2, f"Atlas check could not complete: {error}\n")
    for error in errors:
        print(error)
    return int(bool(errors))


if __name__ == "__main__":
    raise SystemExit(main())
