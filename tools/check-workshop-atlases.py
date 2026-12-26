"""Check the reviewed Workshop sprite sources and optional startup logs."""
import argparse
from collections import Counter
import gzip
import json
from pathlib import Path
import re
import zlib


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
    r"\bmissing (?:atlas )?(?:sprite|texture)s?\b|\b(?:sprite|texture)\b.*"
    r"\b(?:not found|missing|does not exist)\b"
    r"|\b(?:failed|unable|could not|cannot) to (?:load|find|read|stitch) .*\b(?:atlas|sprite|texture)\b",
    re.I,
)


def read_json(path):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f"{path}: duplicate JSON key {key!r}")
            result[key] = value
        return result

    try:
        result = json.loads(path.read_bytes(), object_pairs_hook=unique)
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise ValueError(f"Cannot read atlas JSON {path}: {error}") from error
    if not isinstance(result, dict):
        raise ValueError(f"Expected a JSON object in {path}")
    return result


def inspect_sources(root):
    source_counts = Counter()
    sprite_counts = {}
    for mod, (atlases, expected_blocks, expected_other) in EXPECTED.items():
        assets = root / mod / "assets"
        expected_paths = {f"minecraft/atlases/{atlas}.json" for atlas in atlases}
        found = set()
        for path in sorted(assets.glob("*/atlases/**/*.json")):
            relative = path.relative_to(assets).as_posix()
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
        if found != expected_paths:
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


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("native_source", type=Path, help="Workshop native-source directory")
    parser.add_argument("--client-log", type=Path)
    parser.add_argument("--server-log", type=Path)
    args = parser.parse_args(argv)
    try:
        counts, sprites = inspect_sources(args.native_source)
        errors = []
        for mod, (blocks, other) in sprites.items():
            print(f"{mod}: {counts[mod]} atlas layer(s), {blocks} block and {other} other masked PNG CRCs match")
        if args.client_log:
            _, client_errors = inspect_log(args.client_log)
            errors.extend(client_errors)
            if not client_errors:
                print("Client log: no atlas skips or missing sprite diagnostics")
        if args.server_log:
            findings, server_errors = inspect_log(args.server_log, dedicated=True, expected=counts)
            errors.extend(server_errors)
            if not server_errors:
                print(f"Dedicated log: {sum(findings.values())} expected atlas skips in one startup")
    except (OSError, ValueError, EOFError) as error:
        parser.exit(2, f"Atlas check could not complete: {error}\n")
    for error in errors:
        print(error)
    return int(bool(errors))


if __name__ == "__main__":
    raise SystemExit(main())
