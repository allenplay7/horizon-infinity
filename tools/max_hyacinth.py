"""Reproduce the private Max Hyacinth Flowers trial from its exact cached inputs."""
import argparse
from contextlib import nullcontext
from copy import copy
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import runpy
import struct
import tomllib
from zipfile import BadZipFile, ZIP_DEFLATED, ZipFile

LOCKED_COMPRESSION = runpy.run_path(str(Path(__file__).with_name("locked_compression.py")))["locked_compression"]

PROVIDER = "regions_unexplored"
FEATURE = f"data/{PROVIDER}/worldgen/feature/hyacinth_flowers.json"
PLACED = FEATURE.replace("/feature/", "/placed_feature/")
BLOCK = f"data/{PROVIDER}/horizon/block/hyacinth_flowers.json"
MOD_MANIFEST = "horizon-mod.toml"
PACK_MANIFEST = "horizon-modpack.toml"
PACK = "horizon_infinity_max"
OLD_PROVIDER = "0.5.12+infinity.offset.1"
NEW_PROVIDER = "0.5.12+infinity.offset.hyacinth.1"
OLD_PROVIDER_SHA = "2c0f474c3dc4f2ffb518cd897a8560bb3d494148c8be4d6965883c954ed6cbce"
NEW_PROVIDER_SHA = "f18fadeb244c59872b7cfa79fe3a45b697c99e90cea7ef257ce04f2a6bec628f"
OLD_PACK = "0.1.0-experimental.119.8.1"
NEW_PACK = "0.1.0-experimental.119.8.2"
OLD_PACK_SHA = "6004120f60847d1aa25b94828cc38ef1a71ae369f5d1c77c97d9a8bb0c283910"
NEW_PACK_SHA = "f09c5b3e5af4d5d6420751bdfab6683e4423e5fd8a47a3857da254ff9fa68ed3"
KEY = f"{PROVIDER}:hyacinth_flowers"
SETTINGS = {
    "block": KEY,
    "can_be_placed_on": ["minecraft:stone", "minecraft:prismarine", "minecraft:prismarine_bricks"],
    "can_place_on_ceiling": True,
    "can_place_on_floor": True,
    "can_place_on_wall": True,
    "chance_of_spreading": 1.0,
    "search_range": 20,
}


def checked(data, expected, label):
    actual = sha256(data).hexdigest()
    if actual != expected:
        raise ValueError(f"{label} SHA-256 mismatch: {actual}")
    return data


def flatten(document):
    """Move the reviewed fields to the level read by the Horizon multiface codec."""
    expected = {"type": "minecraft:multiface_growth", "config": SETTINGS}
    if document != expected:
        raise ValueError("Unexpected original Hyacinth Flowers configuration")
    return {"type": document["type"], **document["config"]}


def replace_once(payload, old, new):
    if payload.count(old) != 1:
        raise ValueError("Expected exactly one matching version or provider pin")
    return payload.replace(old, new, 1)


def update_version(payload, old, new):
    return replace_once(payload, f'version = "{old}"'.encode(), f'version = "{new}"'.encode())


class OriginalDeflate:
    """Supply a verified member's original compressed bytes to ZIP's writer."""

    def __init__(self, payload):
        self.payload = payload

    def compress(self, _uncompressed):
        return b""

    def flush(self):
        return self.payload


def original_deflate(source, member):
    # Local ZIP header fields differ from the central directory's extra fields.
    source.fp.seek(member.header_offset)
    header = source.fp.read(30)
    if len(header) != 30 or header[:4] != b"PK\x03\x04" or member.flag_bits & 1:
        raise ValueError(f"Unexpected local ZIP header for {member.filename}")
    name_size, extra_size = struct.unpack_from("<HH", header, 26)
    source.fp.seek(name_size + extra_size, 1)
    payload = source.fp.read(member.compress_size)
    if len(payload) != member.compress_size:
        raise ValueError(f"Truncated compressed ZIP member {member.filename}")
    return payload


def rewrite(source, entries):
    """Keep ZIP order, metadata, comments and every unrelated member's bytes."""
    names = source.namelist()
    if len(names) != len(set(names)) or not entries.keys() <= set(names):
        raise ValueError("Unexpected missing or duplicate ZIP members")
    output = BytesIO()
    members = source.infolist()
    changed_deflate = any(m.compress_type == ZIP_DEFLATED and m.filename in entries for m in members)
    with (LOCKED_COMPRESSION() if changed_deflate else nullcontext()), ZipFile(output, "w") as archive:
        archive.comment = source.comment
        for member in members:
            info = copy(member)
            if member.filename in entries:
                archive.writestr(info, entries[member.filename])
            elif member.compress_type == ZIP_DEFLATED:
                # ZipFile still validates the original CRC on read and regenerates
                # the header, CRC and directory on write. Keep the exact deflate
                # stream rather than re-encoding it with a different zlib-ng release.
                data = source.read(member)
                compressed = original_deflate(source, member)
                info.file_size = len(data)
                with archive.open(info, "w") as writer:
                    writer._compressor = OriginalDeflate(compressed)
                    writer.write(data)
            else:
                archive.writestr(info, source.read(member))
    return output.getvalue()


def build_provider(original):
    checked(original, OLD_PROVIDER_SHA, "Original Regions provider")
    with ZipFile(BytesIO(original)) as source:
        text = source.read(MOD_MANIFEST)
        manifest = tomllib.loads(text.decode())
        placed = json.loads(source.read(PLACED))
        block = json.loads(source.read(BLOCK))
        if (manifest["id"], manifest["version"]) != (PROVIDER, OLD_PROVIDER):
            raise ValueError("Unexpected Regions provider manifest")
        if placed["feature"] != KEY or block["template"] != "minecraft:glow_lichen":
            raise ValueError("Changed Hyacinth Flowers placement or block template")
        adjusted = flatten(json.loads(source.read(FEATURE)))
        serialized = (json.dumps(adjusted, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode()
        result = rewrite(source, {
            MOD_MANIFEST: update_version(text, OLD_PROVIDER, NEW_PROVIDER),
            FEATURE: serialized,
        })
    return checked(result, NEW_PROVIDER_SHA, "Reproduced Regions provider")


def build_pack(original):
    checked(original, OLD_PACK_SHA, "Original Max pack")
    with ZipFile(BytesIO(original)) as source:
        text = source.read(PACK_MANIFEST)
        manifest = tomllib.loads(text.decode())
        if (manifest["id"], manifest["version"]) != (PACK, OLD_PACK):
            raise ValueError("Unexpected Max pack manifest")
        pins = manifest["mods"]
        if len(pins) != 119 or len({entry["id"] for entry in pins}) != 119:
            raise ValueError("Unexpected Max mod set")
        if [pin for pin in pins if pin["id"] == PROVIDER] != [
            {"id": PROVIDER, "version": OLD_PROVIDER, "sha256": OLD_PROVIDER_SHA}
        ]:
            raise ValueError("Unexpected original Regions pack pin")
        old_pin = f'version = "{OLD_PROVIDER}"\nsha256 = "{OLD_PROVIDER_SHA}"'.encode()
        new_pin = f'version = "{NEW_PROVIDER}"\nsha256 = "{NEW_PROVIDER_SHA}"'.encode()
        revised = replace_once(text, old_pin, new_pin)
        result = rewrite(source, {PACK_MANIFEST: update_version(revised, OLD_PACK, NEW_PACK)})
    return checked(result, NEW_PACK_SHA, "Reproduced Max pack")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--provider", type=Path, required=True, help="Reviewed 119.8.1 Regions .hmod")
    parser.add_argument("--pack", type=Path, help="Also reproduce the reviewed 119.8.1 .hpack")
    parser.add_argument("--output", type=Path, help="Optional new output directory. Default verifies in memory.")
    args = parser.parse_args(argv)
    try:
        results = {f"{PROVIDER}-{NEW_PROVIDER}.hmod": build_provider(args.provider.read_bytes())}
        if args.pack:
            results[f"{PACK}-{NEW_PACK}.hpack"] = build_pack(args.pack.read_bytes())
        if args.output:
            args.output.mkdir()
            for name, data in results.items():
                (args.output / name).write_bytes(data)
    except (OSError, KeyError, TypeError, ValueError, BadZipFile) as error:
        parser.exit(1, f"Hyacinth reproduction failed: {error}\n")
    print(json.dumps({name: sha256(data).hexdigest() for name, data in results.items()}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
