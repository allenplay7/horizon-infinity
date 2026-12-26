"""Count saved chunks mentioning Mekanism ore block names in zlib Anvil regions."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
import zlib

ORE = re.compile(rb"(mekanism:(?:deepslate_)?(?:fluorite|lead|osmium|tin|uranium)_ore)", re.S)


def names(raw):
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
            if ORE.fullmatch(name):
                found.add(name.decode("ascii"))
            pos += length
    return found


def survey(region):
    counts = Counter()
    chunks = 0
    for path in sorted(region.glob("r.*.*.mca")):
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
                counts.update(names(raw))
                chunks += 1
    if not chunks:
        raise ValueError("no saved regions")
    return {"saved_chunks": chunks, "chunks_with_name": dict(sorted(counts.items()))}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("region", type=Path)
    print(json.dumps(survey(parser.parse_args().region), indent=2))
