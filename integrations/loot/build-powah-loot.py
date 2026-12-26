"""Build a local, version-locked compatibility overlay for six Powah ore drops."""
import argparse
import hashlib
import io
import json
from pathlib import Path
from zipfile import BadZipFile, ZIP_DEFLATED, ZipFile, ZipInfo


ROOT = Path(__file__).resolve().parents[2]
META = {"pack":{"min_format":[129,0],"max_format":[129,0],"description":"Infinity Powah ore loot"}}
SILK = "minecraft:tool/can_silk_touch"
COUNTS = {
    prefix + "uraninite_ore" + suffix: count
    for prefix in ("", "deepslate_")
    for suffix, count in (("", 2), ("_poor", 1), ("_dense", 4))
}
DIRECTORY = "data/powah/loot_table/blocks"
FILENAME = "infinity_powah_loot-0.1.0.zip"


def repair(table, ore, count):
    """Require the known two-branch behavior and alter only the condition syntax."""
    pools = table["pools"]
    entries = pools[0]["entries"]
    children = entries[0]["children"]
    silk, raw = children
    if (
        table["type"] != "minecraft:block" or len(pools) != 1 or pools[0]["rolls"] != 1
        or len(entries) != 1 or entries[0]["type"] != "minecraft:alternatives"
        or silk != {"type": "minecraft:item", "condition": {"type": SILK}, "name": f"powah:{ore}"}
        or raw != {
            "type": "minecraft:item", "name": "powah:uraninite_raw",
            "modifier": [
                {"type": "minecraft:set_count", "count": count, "add": False},
                {"type": "minecraft:apply_bonus", "enchantment": "minecraft:fortune", "formula": "minecraft:ore_drops"},
                {"type": "minecraft:explosion_decay"},
            ],
        }
        or table["random_sequence"] != f"powah:blocks/{ore}"
    ):
        raise ValueError(f"unexpected loot shape for {ore}")
    silk["condition"] = SILK
    return table


def build(source):
    pin = json.loads((ROOT / "pack/harvest.json").read_bytes())["packages"]["powah"]
    with source.open("rb") as file:
        raw = file.read(pin["size"] + 1)
    if (pin["version"] != "0.2.78" or len(raw) != pin["size"]
            or hashlib.sha256(raw).hexdigest() != pin["sha256"]):
        raise ValueError("input must be the exact Harvest powah 0.2.78 archive")
    files = {"pack.mcmeta": json.dumps(META).encode()}
    with ZipFile(io.BytesIO(raw)) as archive:
        for ore, count in COUNTS.items():
            name = f"{DIRECTORY}/{ore}.json"
            table = repair(json.loads(archive.read(name)), ore, count)
            files[name] = (json.dumps(table, indent=2) + "\n").encode("utf-8")
        for notice in pin["notices"]:
            files[notice] = archive.read(notice)
    output = io.BytesIO()
    with ZipFile(output, "w") as archive:
        for name, data in sorted(files.items()):
            entry = ZipInfo(name)
            entry.external_attr = 0o100644 << 16
            archive.writestr(entry, data, compress_type=ZIP_DEFLATED)
    return output.getvalue()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("powah_archive", type=Path, help="local locked Powah archive")
    parser.add_argument("--output", required=True, type=Path, help=f"new local file named {FILENAME}")
    args = parser.parse_args()
    if args.output.name != FILENAME:
        parser.error(f"output filename must be {FILENAME}")
    try:
        output = build(args.powah_archive)
        with args.output.open("xb") as file:
            file.write(output)
    except (OSError, ValueError, BadZipFile, KeyError, TypeError, IndexError) as exc:
        parser.exit(1, f"Powah loot repair failed: {exc}\n")
    print(f"Built local compatibility overlay: {args.output}")


if __name__ == "__main__":
    main()
