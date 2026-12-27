"""Read-only NBT and Anvil inspection for Horizon 26.4.1 world-generation checks."""

from functools import lru_cache
from pathlib import Path
import re
import struct
import zlib

_MAX = 32 * 1024 * 1024
_SECTOR = 4096
_NUMBER = {1: ">b", 2: ">h", 3: ">i", 4: ">q", 5: ">f", 6: ">d"}
_REGION = re.compile(r"r\.(-?\d+)\.(-?\d+)\.mca")
_DIMENSION = re.compile(r"[a-z0-9_.-]+")


class _NBT:
    def __init__(self, raw):
        if len(raw) > _MAX:
            raise ValueError("NBT exceeds read limit")
        self.raw = memoryview(raw)
        self.at = 0

    def take(self, size):
        end = self.at + size
        if size < 0 or end > len(self.raw):
            raise ValueError("truncated or invalid NBT")
        data = self.raw[self.at:end]
        self.at = end
        return data

    def number(self, fmt):
        return struct.unpack(fmt, self.take(struct.calcsize(fmt)))[0]

    def text(self):
        data = bytes(self.take(self.number(">H")))
        try:
            return data.decode("utf-8")
        except UnicodeDecodeError:
            # Java NBT encodes NUL in two bytes and supplementary characters
            # as two UTF-8-encoded UTF-16 surrogates.
            text = data.replace(b"\xc0\x80", b"\x00").decode("utf-8", "surrogatepass")
            return text.encode("utf-16-be", "surrogatepass").decode("utf-16-be", "surrogatepass")

    def count(self, width):
        size = self.number(">i")
        if not 0 <= size <= (len(self.raw) - self.at) // width:
            raise ValueError("invalid NBT array or list length")
        return size

    def value(self, tag, depth=0):
        if depth > 128:
            raise ValueError("NBT nesting exceeds read limit")
        if tag in _NUMBER:
            return self.number(_NUMBER[tag])
        if tag == 7:
            return bytes(self.take(self.count(1)))
        if tag == 8:
            return self.text()
        if tag == 9:
            item = self.number(">B")
            count = self.count(struct.calcsize(_NUMBER[item]) if item in _NUMBER else 1)
            if item > 12 or (item == 0 and count):
                raise ValueError("invalid NBT list item tag")
            return [self.value(item, depth + 1) for _ in range(count)]
        if tag == 10:
            entries = {}
            while child := self.number(">B"):
                name = self.text()
                if name in entries:
                    raise ValueError("duplicate NBT field")
                entries[name] = self.value(child, depth + 1)
            return entries
        if tag in (11, 12):
            width, fmt = (4, ">i") if tag == 11 else (8, ">Q")
            return tuple(word for (word,) in struct.iter_unpack(fmt, self.take(self.count(width) * width)))
        raise ValueError(f"unsupported NBT tag {tag}")

    def root(self):
        if self.number(">B") != 10:
            raise ValueError("expected an NBT compound root")
        self.text()
        value = self.value(10)
        if self.at != len(self.raw):
            raise ValueError("trailing bytes after NBT root")
        return value


def _inflate(blob, codec):
    if codec == 3 and len(blob) <= _MAX:
        return blob
    if codec not in (1, 2):
        raise ValueError(f"unsupported or oversized Anvil compression {codec}")
    stream = zlib.decompressobj(31 if codec == 1 else 15)
    try:
        raw = stream.decompress(blob, _MAX + 1)
    except zlib.error as exc:
        raise ValueError("invalid compressed NBT") from exc
    if not stream.eof or stream.unused_data or len(raw) > _MAX:
        raise ValueError("incomplete, oversized or trailing compressed NBT")
    return raw


def _read_bounded(path):
    with path.open("rb") as handle:
        blob = handle.read(_MAX + 1)
    if len(blob) > _MAX:
        raise ValueError(f"{path.name}: compressed data exceeds read limit")
    return blob


def world_packs(world: Path) -> list[str]:
    root = _NBT(_inflate(_read_bounded(world / "level.dat"), 1)).root()
    enabled = root["Data"]["DataPacks"]["Enabled"]
    if not isinstance(enabled, list) or not all(isinstance(s, str) for s in enabled):
        raise ValueError("invalid enabled packs")
    return enabled


def world_seed(world: Path) -> int:
    """Read the seed from the separate current-format world settings NBT."""
    settings = world / "data/minecraft/world_gen_settings.dat"
    root = _NBT(_inflate(_read_bounded(settings), 1)).root()
    data = root.get("data")
    seed = data.get("seed") if isinstance(data, dict) else None
    if type(seed) is not int or not -(1 << 63) <= seed < 1 << 63:
        raise ValueError("missing or invalid seed in world_gen_settings.dat")
    return seed


def _read_region(path, rx, rz, *, only=None):
    with path.open("rb") as handle:
        header = handle.read(2 * _SECTOR)
        if len(header) != 2 * _SECTOR:
            raise ValueError("truncated region header")
        size = handle.seek(0, 2)
        used = {0, 1}
        for slot in range(1024):
            address = int.from_bytes(header[4 * slot:4 * slot + 4], "big")
            if not address:
                continue
            offset, sectors = divmod(address, 256)
            allocation = set(range(offset, offset + sectors))
            if not sectors or offset < 2 or allocation & used or (offset + sectors) * _SECTOR > size:
                raise ValueError(f"invalid or overlapping allocation at slot {slot}")
            used.update(allocation)
            point = rx * 32 + slot % 32, rz * 32 + slot // 32
            if only is not None and point != only:
                continue
            handle.seek(offset * _SECTOR)
            length, codec = struct.unpack(">IB", handle.read(5))
            if not 1 <= length <= sectors * _SECTOR - 4:
                raise ValueError(f"invalid payload length at chunk {point}")
            if codec & 128:
                if length != 1:
                    raise ValueError(f"invalid external stream stub at chunk {point}")
                blob = _read_bounded(path.with_name(f"c.{point[0]}.{point[1]}.mcc"))
            else:
                blob = handle.read(length - 1)
                if len(blob) != length - 1:
                    raise ValueError(f"truncated chunk {point}")
            yield point, _inflate(blob, codec & 127)


def _region_folder(world, dimension):
    namespace, sep, name = dimension.partition(":")
    if not sep:
        namespace, name = "minecraft", namespace
    components = [namespace, *name.split("/")]
    if any(not _DIMENSION.fullmatch(part) or part in (".", "..") for part in components):
        raise ValueError("invalid dimension resource ID")
    return world.joinpath("dimensions", *components, "region")


def chunk_at(world: Path, dimension: str, point: tuple[int, int]) -> bytes:
    """Validate allocations in just the relevant region and inflate one chunk."""
    rx, rz = (coordinate // 32 for coordinate in point)
    path = _region_folder(world, dimension) / f"r.{rx}.{rz}.mca"
    try:
        records = list(_read_region(path, rx, rz, only=point))
    except struct.error as exc:
        raise ValueError("truncated chunk") from exc
    if not records:
        raise ValueError("missing chunk")
    return records[0][1]


def chunks(world: Path, dimension: str):
    """Yield ((chunk_x, chunk_z), decompressed NBT bytes) for saved Anvil slots.

    Dimension is a resource ID such as minecraft:the_nether. Bare names
    use the minecraft namespace. Supports gzip, zlib and raw Anvil streams,
    including external .mcc files. Codec 4 (lz4-java) raises ValueError.
    """
    region = _region_folder(world, dimension)
    seen = set()
    for path in sorted(region.glob("r.*.*.mca")):
        match = _REGION.fullmatch(path.name)
        if not match:
            raise ValueError(f"invalid region name: {path.name}")
        point = tuple(map(int, match.groups()))
        if point in seen:
            raise ValueError("duplicate region coordinates")
        seen.add(point)
        try:
            yield from _read_region(path, *point)
        except (OSError, ValueError, struct.error) as exc:
            raise ValueError(f"{path.name}: {exc}") from exc


@lru_cache(maxsize=1024)
def _uniform(name, entries):
    return (name,) * entries


def _palette(container, *, biome, per_block=True):
    if not isinstance(container, dict) or not isinstance(container.get("palette"), list):
        raise ValueError("missing section palette")
    names = []
    for value in container["palette"]:
        if not biome and isinstance(value, dict):
            value = value.get("id", value.get("", value.get("Name")))
        if not isinstance(value, str) or not value:
            raise ValueError("invalid palette ID")
        names.append(value if ":" in value else "minecraft:" + value)
    if not 1 <= len(names) <= 4096:
        raise ValueError("invalid palette length")
    if len(names) == 1:
        return _uniform(names[0], 4096)
    bits = max(1 if biome else 4, (len(names) - 1).bit_length())
    in_word = 64 // bits
    words = container.get("data")
    if not isinstance(words, tuple):
        raise ValueError("missing packed palette data")
    if per_block and len(words) == (4096 + in_word - 1) // in_word:
        entries = 4096
    elif biome and len(names) <= 64 and len(words) == (64 + in_word - 1) // in_word:
        entries = 64
    else:
        raise ValueError("incorrect packed palette word count")
    mask = (1 << bits) - 1
    try:
        values = tuple(names[(words[i // in_word] >> (i % in_word * bits)) & mask]
                       for i in range(entries))
    except IndexError as exc:
        raise ValueError("packed palette index out of range") from exc
    if entries == 64:
        return tuple(values[(i >> 6 & 48) | (i >> 4 & 12) | (i >> 2 & 3)] for i in range(4096))
    return values


def block_entities(raw: bytes):
    """Return saved block entities with their absolute coordinates as keys."""
    records = _NBT(raw).root().get("block_entities")
    if not isinstance(records, list):
        raise ValueError("no block entity list")
    found = {}
    for entity in records:
        pos = tuple(entity.get(k) for k in "xyz")
        if any(type(n) is not int for n in pos) or pos in found:
            raise ValueError("invalid or duplicate block entity position")
        found[pos] = entity
    return found


def decode(raw: bytes) -> tuple[int, int, dict[int, dict[str, tuple[str, ...]]]] | None:
    """Decode a full chunk. Both tuples have 4096 resource IDs in Y/Z/X order.

    Index i maps to (x*16 + i%16, section_y*16 + i//256,
    z*16 + i//16%16). Block properties are not part of the resource IDs.
    Historical quart-biome sections expand each cell to its 4x4x4 blocks.
    """
    root = _NBT(raw).root()
    status = root.get("status", root.get("Status"))
    if status not in ("minecraft:full", "full"):
        if not isinstance(status, str):
            raise ValueError("chunk status missing or invalid")
        return None
    x, z, sections = root.get("xPos"), root.get("zPos"), root.get("sections")
    if type(x) is not int or type(z) is not int or not isinstance(sections, list):
        raise ValueError("invalid full chunk header")
    version = root.get("DataVersion", 5116)
    if type(version) is not int:
        raise ValueError("invalid chunk DataVersion")
    result = {}
    for section in sections:
        y = section.get("Y") if isinstance(section, dict) else None
        if type(y) is not int or y in result:
            raise ValueError("missing or duplicate section Y")
        blocks = section.get("block_states")
        biome = section.get("biomes", section.get("noise_biomes"))
        # Anvil may include light-only sections above or below the terrain.
        if blocks is None and biome is None:
            continue
        result[y] = {
            "block_states": _palette(blocks, biome=False) if blocks is not None
            else _uniform("minecraft:air", 4096),
            "biomes": _palette(biome, biome=True, per_block=version >= 5116 and "biomes" in section),
        }
    return x, z, result
