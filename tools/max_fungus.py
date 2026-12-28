"""Add two fungus placement fixes when staging Max 119 or an isolated test world.

The standalone CLI reads the current 13 Workshop datapacks and creates a new
test world. Use --check after saving and closing it to verify pack enablement.
Only the Max installer stages 14 ZIPs in its unstarted InfinityHarvest pair.
"""
import argparse
from hashlib import file_digest
from io import BytesIO
import json
import os
from pathlib import Path
import runpy
import shutil
from tempfile import TemporaryDirectory
from zipfile import BadZipFile, ZipFile, ZipInfo


ROOT = Path(__file__).resolve().parents[1]
CONTENT = runpy.run_path(str(ROOT / "tools/max_content.py"))
ENABLED = runpy.run_path(str(ROOT / "integrations/materials/horizon_chunks.py"))["world_packs"]
PLAIN = CONTENT["plain"]
NAME = "zzzz_infinity_fungus.zip"
SHA256 = "8807555414c2c82d83d9f41ba12d16d4ef1cbfd94c56e52615fad55ae798e836"
KEY = "repurposed_structures"
FEATURES = {f"data/{KEY}/worldgen/placed_feature/huge_{kind}_fungus.json"
            for kind in ("crimson", "warped")}


def build(source):
    data = PLAIN(source).read_bytes()
    if CONTENT["digest"](data) != CONTENT["locked_pins"]()[KEY]:
        raise ValueError("Expected the pinned Repurposed Structures archive")
    with ZipFile(BytesIO(data)) as archive:
        fixes = CONTENT["fungi"](archive)
    if set(fixes) != FEATURES:
        raise ValueError("Expected just the two fungus placements")
    fmt = CONTENT["FEATURES"]["FORMAT"]
    documents = {"pack.mcmeta": {"pack": {"min_format": fmt, "max_format": fmt,
                                          "description": "Infinity Max fungus placement fixes"}}}
    result = BytesIO()
    with ZipFile(result, "w") as out:
        for path, doc in sorted((documents | fixes).items()):
            entry = ZipInfo(path)
            entry.create_system = 0
            out.writestr(entry, json.dumps(doc, sort_keys=True, separators=(",", ":")).encode())
    payload = result.getvalue()
    if CONTENT["digest"](payload) != SHA256:
        raise ValueError("Unexpected Max fungus overlay digest")
    return payload


def world_pins():
    lock = json.loads((ROOT / "pack/workshop-outlands.json").read_bytes())
    silver = json.loads((ROOT / "pack/workshop-silver.json").read_bytes())
    pins = lock["world"]
    if (len(pins) != 13 or NAME in pins or pins.get(silver["file"]) != silver["original"]
            or any(lock[side][KEY] != CONTENT["locked_pins"]()[KEY] for side in ("client", "server"))):
        raise ValueError("Review the Workshop world and fungus source pins")
    return pins | {silver["file"]: silver["sha256"]}


def verify(packs, pins):
    if {p.name for p in PLAIN(packs).iterdir()} != pins.keys():
        raise ValueError("Unexpected world pack list")
    for name, expected in pins.items():
        path = PLAIN(packs / name)
        with path.open("rb") as stream:
            if file_digest(stream, "sha256").hexdigest() != expected:
                raise ValueError(f"Changed world pack: {name}")
        if name != NAME:
            with ZipFile(path) as archive:
                if FEATURES.intersection(CONTENT["FEATURES"]["HELPER_PATHS"](archive)):
                    raise ValueError(f"Competing fungus placement in {name}")


def verify_world(world, pins, *, allow_fresh=False):
    if world.resolve() != world.absolute():
        raise ValueError(f"Redirected Max world: {world}")
    verify(PLAIN(world) / "datapacks", pins)
    if allow_fresh and {path.name for path in world.iterdir()} == {"datapacks"}:
        return
    PLAIN(world / "level.dat")
    enabled = ENABLED(world)
    if not enabled or enabled[0] != "vanilla" or sorted(enabled[1:]) != sorted(
            "file/" + name for name in pins):
        raise ValueError(f"Expected all 14 world packs enabled exactly once after vanilla in {world}")


def stage_max(root, pair):
    """Extend an unpublished, checked Workshop pair before the launcher sees it."""
    receipt = PLAIN(root / pair["RECEIPT"])
    original = receipt.read_bytes()
    record = json.loads(original)
    pins = world_pins()
    if record["world"] != pins:
        raise ValueError("Expected the current 13 Workshop packs before Max staging")
    pair["validate_worlds"](root, pins)  # Both worlds must be unstarted.
    source = pair["read"]("pack/frontier.json")["packages"][KEY]["file"]
    payload = build(root / "client/horizon-mods" / source)
    updated = pins | {NAME: SHA256}
    for world in pair["worlds"](root):
        with (world / "datapacks" / NAME).open("xb") as stream:
            stream.write(payload)
        verify_world(world, updated, allow_fresh=True)
    # The installer discards the entire private stage on any failure. Replace
    # the receipt only after the two independent copies have passed verification.
    with TemporaryDirectory(dir=root) as temporary:
        pending = Path(temporary) / receipt.name
        pending.write_text(json.dumps(record | {"world": updated}, indent=2, sort_keys=True) + "\n",
                           encoding="utf8")
        if receipt.read_bytes() != original:
            raise ValueError("Workshop receipt changed during Max staging")
        pending.replace(receipt)


def check_max(root, client, pair):
    """Check Max's two 14-pack installations, retaining all Workshop package checks."""
    baseline = world_pins()
    pins = baseline | {NAME: SHA256}
    record = json.loads(PLAIN(root / pair["RECEIPT"]).read_bytes())
    if record["world"] != pins:
        raise ValueError("Expected a Max 119 receipt with all 14 world packs including the fungus fixes")
    found = pair["inventory"](root, root, client=client) | {"native": pair["native_check"](root)}
    # The common lock describes exactly the original 13 ZIPs. Check the complete
    # Max list and saved enablement independently on both sides.
    pair["verify_lock"](found | {"world": baseline})
    if record != found | {"world": pins}:
        raise ValueError("Installed Max files differ from stage receipt")
    for world in (root / "server" / pair["WORLD"], client / "saves" / pair["WORLD"]):
        verify_world(world, pins, allow_fresh=True)


def stage(source, packs, world, *, check=False):
    source, packs, world = (Path(p).absolute() for p in (source, packs, world))
    if any(p.resolve() != p for p in (source, packs, world)):
        raise ValueError("Use direct paths without links")
    if (world.name.casefold() == "infinityharvest" or world.is_relative_to(packs)
            or packs.is_relative_to(world) or
            (packs.name.casefold() == "datapacks" and world.is_relative_to(packs.parent))):
        raise ValueError("Choose a separate test world outside the original world")
    payload = build(source)
    pins = world_pins()
    verify(packs, pins)
    expected = pins | {NAME: SHA256}
    if check:
        verify_world(world, expected)
        return expected
    if os.path.lexists(world):
        raise ValueError("Refusing an existing world")
    with TemporaryDirectory(dir=world.parent, prefix=".max-fungus-") as temp:
        fresh = Path(temp) / "world"
        target = fresh / "datapacks"
        target.mkdir(parents=True)
        for name in pins:
            shutil.copyfile(packs / name, target / name)
        (target / NAME).write_bytes(payload)
        verify(target, expected)
        if os.path.lexists(world):
            raise ValueError("A world appeared during staging")
        fresh.rename(world)
    return expected


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Pinned repurposed_structures.hmod")
    parser.add_argument("packs", type=Path, help="Current Workshop datapacks folder")
    parser.add_argument("world", type=Path, help="New test world in an existing directory")
    parser.add_argument("--check", action="store_true", help="Check all ZIPs and saved level.dat")
    args = parser.parse_args(argv)
    try:
        pins = stage(args.source, args.packs, args.world, check=args.check)
    except (OSError, KeyError, ValueError, TypeError, BadZipFile) as error:
        parser.error(str(error))
    print("Verified 14 enabled world packs." if args.check else "Staged 14 packs in a fresh test world.")
    print(NAME, pins[NAME])


if __name__ == "__main__":
    main()
