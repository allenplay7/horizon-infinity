"""Re-encode seven locked ElevatorID textures as non-interlaced PNGs for ChunkMap."""

import argparse
import hashlib
import io
import json
from pathlib import Path
import struct
import zlib
from zipfile import BadZipFile, ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[2]
PREFIX = "assets/elevatorid/textures/block/"
NAMES = ("black", "brown", "cyan", "gray", "green", "light_blue", "lime")
PNG = b"\x89PNG\r\n\x1a\n"
# Passes as (first column, first row, horizontal stride, vertical stride).
ADAM7 = ((0, 0, 8, 8), (4, 0, 8, 8), (0, 4, 4, 8), (2, 0, 4, 4),
         (0, 2, 2, 4), (1, 0, 2, 2), (0, 1, 1, 2))
SIDE = 16
CHANNELS = 3


def chunk(kind, payload):
    return struct.pack(">I", len(payload)) + kind + payload + struct.pack(">I", zlib.crc32(kind + payload))


def chunks(payload):
    if not payload.startswith(PNG):
        raise ValueError("Not a PNG")
    offset = len(PNG)
    output = []
    while offset < len(payload):
        if offset + 12 > len(payload):
            raise ValueError("Truncated PNG chunk")
        length = int.from_bytes(payload[offset:offset + 4], "big")
        end = offset + length + 12
        if end > len(payload):
            raise ValueError("Truncated PNG payload")
        kind = payload[offset + 4:offset + 8]
        content = payload[offset + 8:end - 4]
        if chunk(kind, content) != payload[offset:end]:
            raise ValueError(f"PNG chunk checksum differs: {kind!r}")
        output.append((kind, content))
        offset = end
        if kind == b"IEND":
            break
    if offset != len(payload) or not output or output[0][0] != b"IHDR" or output[-1] != (b"IEND", b""):
        raise ValueError("Unexpected PNG chunk layout")
    return output


def paeth(left, up, upper_left):
    predicted = left + up - upper_left
    left_distance = abs(predicted - left)
    up_distance = abs(predicted - up)
    corner_distance = abs(predicted - upper_left)
    if left_distance <= up_distance and left_distance <= corner_distance:
        return left
    return up if up_distance <= corner_distance else upper_left


def unfilter(kind, encoded, previous):
    if not 0 <= kind <= 4:
        raise ValueError("Unknown PNG filter type")
    restored = bytearray()
    for index, value in enumerate(encoded):
        left = restored[index - CHANNELS] if index >= CHANNELS else 0
        up = previous[index]
        upper_left = previous[index - CHANNELS] if index >= CHANNELS else 0
        if kind == 4:
            predictor = paeth(left, up, upper_left)
        else:
            predictor = (0, left, up, (left + up) // 2)[kind]
        restored.append((value + predictor) & 255)
    return restored


def read_pixels(entries, *, interlace):
    header = struct.pack(">IIBBBBB", SIDE, SIDE, 8, 2, 0, 0, interlace)
    if entries[0] != (b"IHDR", header):
        raise ValueError("Expected a locked 16×16 RGB8 ElevatorID texture")
    passes = ADAM7 if interlace else ((0, 0, 1, 1),)
    shape = [(range(x, SIDE, dx), range(y, SIDE, dy)) for x, y, dx, dy in passes]
    expected = sum((len(cols) * CHANNELS + 1) * len(rows) for cols, rows in shape)
    compressed = b"".join(data for kind, data in entries if kind == b"IDAT")
    decoder = zlib.decompressobj()
    scanlines = decoder.decompress(compressed, expected + 1)
    if len(scanlines) != expected or not decoder.eof or decoder.unused_data:
        raise ValueError("Unexpected decompressed PNG size")
    rows_out = [bytearray(SIDE * CHANNELS) for _ in range(SIDE)]
    offset = 0
    for cols, rows in shape:
        length = len(cols) * CHANNELS
        previous = bytes(length)
        for y in rows:
            current = unfilter(scanlines[offset], scanlines[offset + 1:offset + 1 + length], previous)
            for index, x in enumerate(cols):
                start = index * CHANNELS
                rows_out[y][x * CHANNELS:(x + 1) * CHANNELS] = current[start:start + CHANNELS]
            offset += length + 1
            previous = current
    return rows_out


def deinterlace(payload):
    entries = chunks(payload)
    ids = [i for i, (kind, _) in enumerate(entries) if kind == b"IDAT"]
    if not ids or ids != list(range(ids[0], ids[-1] + 1)):
        raise ValueError("Unexpected PNG image-data ordering")
    pixels = read_pixels(entries, interlace=1)
    header = entries[0][1][:-1] + b"\0"
    stream = zlib.compress(b"".join(b"\0" + row for row in pixels), level=9)
    reencoded = [(b"IHDR", header), *entries[1:ids[0]], (b"IDAT", stream), *entries[ids[-1] + 1:]]
    if read_pixels(reencoded, interlace=0) != pixels:
        raise ValueError("PNG round trip changed pixel samples")
    return PNG + b"".join(chunk(kind, data) for kind, data in reencoded)


def prepare(path):
    pin = json.loads((ROOT / "pack/workshop.json").read_bytes())["packages"]["elevatorid"]
    if path.is_symlink() or not path.is_file() or path.stat().st_size != pin["size"]:
        raise ValueError("Expected the pinned ElevatorID 0.2.19 archive")
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != pin["sha256"]:
        raise ValueError("ElevatorID archive checksum differs from the Workshop pin")
    files = {
        "pack.mcmeta": json.dumps({"pack": {
            "description": "Local ElevatorID PNG encoding for ChunkMap",
            "min_format": [104, 0], "max_format": [104, 0],
        }}, ensure_ascii=False).encode("utf8")
    }
    with ZipFile(io.BytesIO(raw)) as archive:
        for color in NAMES:
            name = f"{PREFIX}elevator_{color}.png"
            files[name] = deinterlace(archive.read(name))
        for notice in pin["notices"]:
            files[notice] = archive.read(notice)
    output = io.BytesIO()
    with ZipFile(output, "w") as archive:
        for name, payload in sorted(files.items()):
            entry = ZipInfo(name)
            entry.create_system = 0
            archive.writestr(entry, payload, compress_type=ZIP_DEFLATED)
    return output.getvalue()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("elevatorid", type=Path, help="Verified ElevatorID 0.2.19 HMOD from the Workshop lock")
    parser.add_argument("--output", type=Path, required=True, help="New local resource-pack ZIP outside the profiles")
    args = parser.parse_args()
    try:
        if args.output.suffix.lower() != ".zip":
            raise ValueError("Choose a new .zip output path")
        encoded = prepare(args.elevatorid)
        with args.output.open("xb") as file:
            file.write(encoded)
    except (OSError, ValueError, KeyError, BadZipFile, zlib.error) as exc:
        parser.exit(1, f"ElevatorID texture pack refused: {exc}\n")
    print(f"Prepared {len(NAMES)} unchanged pixel grids in {args.output}")


if __name__ == "__main__":
    main()
