"""Build or apply a deterministic ZIP delta which borrows compressed member bytes."""
import argparse
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import struct
from zipfile import ZipFile


MAGIC = b"HZIPD1\0\0"
HEADER = struct.Struct("<8s32s32sQ")
CHUNK = struct.Struct("<QQ")
LOCAL = struct.Struct("<4s22xHH")
LITERAL = 2**64 - 1


def member_ranges(archive, data):
    ranges = {}
    for member in archive.infolist():
        if member.filename in ranges:
            raise ValueError(f"Duplicate ZIP member: {member.filename}")
        signature, name_size, extra_size = LOCAL.unpack_from(data, member.header_offset)
        start = member.header_offset + LOCAL.size + name_size + extra_size
        end = start + member.compress_size
        if signature != b"PK\x03\x04" or end > len(data):
            raise ValueError(f"Invalid local ZIP header: {member.filename}")
        ranges[member.filename] = (start, end)
    return ranges


def is_asset(name):
    return name.startswith("assets/") or name == "icon.png"


def make_delta(source, target):
    with ZipFile(BytesIO(source)) as stock, ZipFile(BytesIO(target)) as patched:
        before = member_ranges(stock, source)
        after = member_ranges(patched, target)
        assets = {name for name in before if is_asset(name)}
        if assets != {name for name in after if is_asset(name)}:
            raise ValueError("Stock and patched archives have different asset names")
        borrowed = {}
        for name, (start, end) in after.items():
            if name not in before:
                continue
            old_start, old_end = before[name]
            if source[old_start:old_end] == target[start:end]:
                borrowed[name] = (start, end, old_start)
            if name in assets and (name not in borrowed or stock.read(name) != patched.read(name)):
                raise ValueError(f"Asset does not reuse its original compressed bytes: {name}")

    delta = BytesIO()
    delta.write(HEADER.pack(MAGIC, sha256(source).digest(), sha256(target).digest(), len(target)))
    cursor = 0
    reused = 0
    for start, end, old_start in sorted(borrowed.values()):
        if start < cursor:
            raise ValueError("Overlapping target ZIP ranges")
        if end == start:
            continue
        if cursor < start:
            delta.write(CHUNK.pack(LITERAL, start - cursor))
            delta.write(target[cursor:start])
        delta.write(CHUNK.pack(old_start, end - start))
        reused += end - start
        cursor = end
    if cursor < len(target):
        delta.write(CHUNK.pack(LITERAL, len(target) - cursor))
        delta.write(target[cursor:])
    payload = delta.getvalue()
    if apply_delta(source, payload) != target:
        raise ValueError("Delta did not reconstruct the exact target")
    return payload, {
        "source_bytes": len(source),
        "source_sha256": sha256(source).hexdigest(),
        "target_bytes": len(target),
        "target_sha256": sha256(target).hexdigest(),
        "delta_bytes": len(payload),
        "delta_sha256": sha256(payload).hexdigest(),
        "reused_members": len(borrowed),
        "reused_bytes": reused,
        "reused_assets": len(assets),
        "reused_asset_bytes": sum(borrowed[name][1] - borrowed[name][0] for name in assets),
    }


def apply_delta(source, delta):
    if len(delta) < HEADER.size:
        raise ValueError("Truncated delta header")
    magic, source_sha, target_sha, size = HEADER.unpack_from(delta)
    if magic != MAGIC or sha256(source).digest() != source_sha:
        raise ValueError("Wrong delta format or stock archive")
    cursor = HEADER.size
    result = bytearray()
    while len(result) < size:
        if cursor + CHUNK.size > len(delta):
            raise ValueError("Truncated delta chunk")
        offset, count = CHUNK.unpack_from(delta, cursor)
        cursor += CHUNK.size
        if not 0 < count <= size - len(result):
            raise ValueError("Invalid delta chunk length")
        if offset == LITERAL:
            if cursor + count > len(delta):
                raise ValueError("Truncated delta literal")
            result.extend(delta[cursor:cursor + count])
            cursor += count
        else:
            if offset + count > len(source):
                raise ValueError("Delta reference outside stock archive")
            result.extend(source[offset:offset + count])
    if cursor != len(delta) or sha256(result).digest() != target_sha:
        raise ValueError("Delta output checksum mismatch or trailing bytes")
    return bytes(result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("make", "apply"))
    parser.add_argument("source", type=Path, help="Stock ZIP archive")
    parser.add_argument("input", type=Path, help="Patched archive for make, delta for apply")
    parser.add_argument("output", type=Path, help="New delta for make, reconstructed ZIP for apply")
    args = parser.parse_args()
    source, data = args.source.read_bytes(), args.input.read_bytes()
    if args.mode == "make":
        result, stats = make_delta(source, data)
        for field, value in stats.items():
            print(f"{field} {value}")
    else:
        result = apply_delta(source, data)
        print(f"target_sha256 {sha256(result).hexdigest()}")
    with args.output.open("xb") as stream:
        stream.write(result)


if __name__ == "__main__":
    main()
