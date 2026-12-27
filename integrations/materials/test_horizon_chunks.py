"""Synthetic current-format Horizon chunk and region fixtures."""
from pathlib import Path
import gzip
import struct
import tempfile
import unittest
import zlib

from horizon_chunks import chunks, decode, world_seed


def text(value):
    raw = value.encode()
    return struct.pack(">H", len(raw)) + raw


def compound(*fields):
    return b"".join(bytes([tag]) + text(key) + value for tag, key, value in fields) + b"\0"


def nbt_list(item, *entries):
    return struct.pack(">Bi", item, len(entries)) + b"".join(entries)


def palette(items, bits=None, values=None, item=8):
    fields = [(9, "palette", nbt_list(item, *items))]
    if bits:
        per = 64 // bits
        words = [
            sum(index << (offset * bits) for offset, index in enumerate(values[i:i + per]))
            for i in range(0, len(values), per)
        ]
        fields.append((12, "data", struct.pack(">i", len(words))
                       + b"".join(struct.pack(">Q", word) for word in words)))
    return compound(*fields)


def chunk(*sections, status="minecraft:full", version=5141):
    return b"\x0a\0\0" + compound(
        (3, "xPos", struct.pack(">i", -1)),
        (3, "zPos", struct.pack(">i", 33)),
        (3, "DataVersion", struct.pack(">i", version)),
        (8, "status", text(status)),
        (9, "sections", nbt_list(10, *sections)),
    )


def section(y, blocks, biomes):
    return compound((1, "Y", struct.pack(">b", y)), (10, "block_states", blocks), (10, "biomes", biomes))


def region_record(path, codec, payload, *, external=False):
    # Region (-1, 1), chunk (-1, 33), slot (31, 1).
    header = bytearray(8192)
    struct.pack_into(">I", header, 63 * 4, (2 << 8) + 1)
    stored = b"" if external else payload
    record = struct.pack(">IB", len(stored) + 1, codec | (128 if external else 0)) + stored
    path.write_bytes(header + record.ljust(4096, b"\0"))
    if external:
        path.with_name("c.-1.33.mcc").write_bytes(payload)


class HorizonChunkTests(unittest.TestCase):
    def test_non_crossing_block_words_and_per_block_biomes(self):
        blocks = [0] * 4096
        biomes = [0] * 4096
        for index in (0, 11, 12, 255, 256, 4095):
            blocks[index] = 16
        for index in (0, 1, 255, 256, 4095):
            biomes[index] = 1
        b = palette([text(f"test:ore_{i}") for i in range(17)], 5, blocks)
        q = palette([text("minecraft:plains"), text("test:biome")], 1, biomes)
        x, z, sections = decode(chunk(section(-4, b, q)))
        self.assertEqual((x, z), (-1, 33))
        self.assertEqual(sections[-4]["block_states"], tuple(f"test:ore_{i}" for i in blocks))
        self.assertEqual(sections[-4]["biomes"], tuple("test:biome" if i else "minecraft:plains" for i in biomes))

    def test_quart_biome_expansion_and_compound_block_state(self):
        for properties in [(8, "", text("minecraft:air")), (8, "id", text("minecraft:air"))]:
            b = palette([compound(properties)], item=10)
            q = palette([text("plains"), text("test:biome")], 1, [0] * 63 + [1])
            _, _, sections = decode(chunk(section(0, b, q)))
            self.assertEqual(sections[0]["block_states"], ("minecraft:air",) * 4096)
            hits = [i for i, name in enumerate(sections[0]["biomes"]) if name == "test:biome"]
            self.assertEqual(hits, [y * 256 + z * 16 + x for y in range(12, 16)
                                    for z in range(12, 16) for x in range(12, 16)])

    def test_partial_corrupt_and_invalid_index(self):
        self.assertIsNone(decode(chunk(status="minecraft:features")))
        with self.assertRaisesRegex(ValueError, "truncated"):
            decode(chunk()[:-1])
        b = palette([text("minecraft:air"), text("test:ore")], 4, [0] * 4095 + [2])
        q = palette([text("plains")])
        with self.assertRaisesRegex(ValueError, "index out of range"):
            decode(chunk(section(0, b, q)))

    def test_seed_region_codecs_and_external_record(self):
        with tempfile.TemporaryDirectory() as tmp:
            world = Path(tmp)
            settings = world / "data/minecraft/world_gen_settings.dat"
            settings.parent.mkdir(parents=True)
            settings.write_bytes(gzip.compress(b"\x0a\0\0" + compound(
                (10, "data", compound((4, "seed", struct.pack(">q", -987654321)))))))
            self.assertEqual(world_seed(world), -987654321)
            path = world / "dimensions/minecraft/the_nether/region/r.-1.1.mca"
            path.parent.mkdir(parents=True)
            raw = chunk()
            for codec, payload in ((1, gzip.compress(raw)), (2, zlib.compress(raw)), (3, raw)):
                for external in (False, True):
                    region_record(path, codec, payload, external=external)
                    with self.subTest(codec=codec, external=external):
                        self.assertEqual(list(chunks(world, "minecraft:the_nether")), [((-1, 33), raw)])
            path.write_bytes(path.read_bytes()[:-1])
            with self.assertRaisesRegex(ValueError, "allocation"):
                list(chunks(world, "the_nether"))
            with self.assertRaisesRegex(ValueError, "invalid dimension"):
                list(chunks(world, "minecraft:../the_nether"))


if __name__ == "__main__":
    unittest.main()
