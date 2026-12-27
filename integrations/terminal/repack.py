"""Repack AE2 with original compressed resources and the revised code."""
from io import BytesIO
import struct
from zipfile import ZipFile


def members(archive, content):
    pos = archive.start_dir
    result = {}
    for info in archive.infolist():
        if content[pos:pos + 4] != b"PK\x01\x02" or info.flag_bits & 8 or info.filename in result:
            raise ValueError("Unsupported ZIP entry")
        size = 46 + sum(struct.unpack_from("<HHH", content, pos + 28))
        start = info.header_offset
        end = start + 30 + sum(struct.unpack_from("<HH", content, start + 26)) + info.compress_size
        result[info.filename] = (content[pos:pos + size], content[start:end])
        pos += size
    return result


def reuse_members(base, built):
    # Pinned inputs use single-disk ZIP with no ZIP64 entries. Only rebase
    # each member's local-header offset in its central directory record.
    data, directory = bytearray(), bytearray()
    with ZipFile(BytesIO(base)) as old, ZipFile(BytesIO(built)) as new:
        original, compiled = members(old, base), members(new, built)
        if set(compiled) != set(original) | {"src/transfer_index.rs"}:
            raise ValueError("Unexpected AE2 package layout")
        for name in compiled:
            source = original if name in original and old.read(name) == new.read(name) else compiled
            header, entry = source[name]
            record = bytearray(header)
            struct.pack_into("<I", record, 42, len(data))
            directory.extend(record)
            data.extend(entry)
    count = len(compiled)
    end = struct.pack("<4s4H2IH", b"PK\x05\x06", 0, 0, count, count, len(directory), len(data), 0)
    result = bytes(data + directory + end)
    with ZipFile(BytesIO(result)) as final, ZipFile(BytesIO(built)) as expected:
        if any(final.read(name) != expected.read(name) for name in expected.namelist()):
            raise ValueError("Repacked AE2 content differs from build")
    return result
