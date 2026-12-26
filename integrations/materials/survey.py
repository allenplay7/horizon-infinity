"""Count saved chunks mentioning ore block names in zlib Anvil regions."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
import zlib

ORE = re.compile(rb"(mekanism:(?:deepslate_)?(?:fluorite|lead|osmium|tin|uranium)_ore)", re.S)


OUTLANDS = re.compile(rb"(?:vastores|vastdepths|silentgems):[a-z0-9_]+_ore")


def names(raw, pattern=ORE):
    found = set()
    for match in re.finditer(rb"\x09\x00\x07palette\x08", raw):
        pos = match.end()
        size = int.from_bytes(raw[pos:pos + 4], "big")
        pos += 4
        if size > 4096:
            raise ValueError("invalid palette size")
        for _ in range(size):
            length = int.from_bytes(raw[pos:pos + 2], "big")
            pos += 2
            name = raw[pos:pos + length]
            if len(name) != length:
                raise ValueError("truncated palette")
            if pattern.fullmatch(name):
                found.add(name.decode("ascii"))
            pos += length
    return found


def by_chunk(region, pattern=ORE):
    chunks = {}
    for path in sorted(region.glob("r.*.*.mca")):
        match = re.fullmatch(r"r\.(-?\d+)\.(-?\d+)\.mca", path.name)
        if not match:
            raise ValueError("invalid region filename")
        rx, rz = map(int, match.groups())
        with path.open("rb") as file:
            table = file.read(4096)
            if len(table) != 4096:
                raise ValueError("missing region header")
            for index in range(0, 4096, 4):
                offset = int.from_bytes(table[index:index + 3], "big")
                if not offset:
                    continue
                file.seek(offset * 4096)
                length = int.from_bytes(file.read(4), "big")
                if length < 2 or length + 4 > table[index + 3] * 4096 or file.read(1) != b"\x02":
                    raise ValueError("expected inline zlib chunks")
                decoder = zlib.decompressobj()
                raw = decoder.decompress(file.read(length - 1), 32 * 1024 * 1024)
                if not decoder.eof:
                    raise ValueError("oversized or incomplete chunk")
                slot = index // 4
                key = (rx * 32 + slot % 32, rz * 32 + slot // 32)
                if key in chunks:
                    raise ValueError("duplicate chunk coordinates")
                chunks[key] = names(raw, pattern)
    if not chunks:
        raise ValueError("no saved regions")
    return chunks


def summarize(chunks, positions):
    counts = Counter(name for point in positions for name in chunks[point])
    return {"saved_chunks": len(positions), "chunks_with_name": dict(sorted(counts.items()))}


def survey(region, baseline=None, pattern=ORE):
    current = by_chunk(region, pattern)
    if baseline is None:
        return summarize(current, current.keys())
    original = by_chunk(baseline, pattern)
    common = current.keys() & original.keys()
    if not common:
        raise ValueError("no matching chunk positions")
    return {
        "comparison": "Shared Overworld chunk coordinates only. Counts reflect recorded palette names.",
        "baseline": summarize(original, common),
        "candidate": summarize(current, common),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("region", type=Path)
    parser.add_argument("--baseline", type=Path, help="compare the same chunk positions in another region directory")
    parser.add_argument("--outlands", action="store_true",
                        help="Survey Vast Ores, Vast Depths and Silent's Gems instead of Mekanism")
    args = parser.parse_args()
    print(json.dumps(survey(args.region, args.baseline, OUTLANDS if args.outlands else ORE), indent=2))
