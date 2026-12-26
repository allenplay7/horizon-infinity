"""Build a private 26.4.1 Nether Trials datapack from the exact ATM10 8.8 JAR."""

import argparse
from collections import Counter
import hashlib
import io
import json
import os
from pathlib import Path
import tempfile
from zipfile import BadZipFile, ZIP_DEFLATED, ZipFile, ZipInfo


SOURCE = {
    "project": 1414295,
    "file": 7445277,
    "size": 581988,
    "sha256": "7f28724652eedd275970455e37629758f7279bd3918a4f1d852676dcf392db63",
    "url": "https://www.curseforge.com/minecraft/mc-mods/hellish-trials/files/7445277",
    "license": "All Rights Reserved",
}
PREFIX = "data/hellish_trials/"
COUNTS = {"structure": 47, "worldgen": 9, "loot_table": 9, "tags": 1}
PROCESSOR = PREFIX + "worldgen/processor_list/nether_trial_main.json"
FILENAME = "nether-trials-local.zip"


def encode(data):
    return json.dumps(data, indent=2, ensure_ascii=False).encode("utf-8") + b"\n"


def adapt_processor(data):
    for processor in data["processors"]:
        for rule in processor["rules"]:
            state = rule["output_state"]
            rule["output_state"] = {"id": state["Name"]}


def adapt_loot_node(node):
    """Convert the condition and modifier lists in the pinned loot schema."""
    if node.get("type") == "item":
        node["type"] = "minecraft:item"

    conditions = node.pop("conditions", [])
    if conditions:
        for condition in conditions:
            condition["type"] = condition.pop("condition")
        if len(conditions) != 1:
            raise ValueError("Unexpected condition group in pinned loot")
        node["condition"] = conditions[0]

    modifiers = node.pop("functions", [])
    if modifiers:
        for modifier in modifiers:
            kind = modifier.pop("function")
            if kind == "set_name":
                # Store the same compound as the template datafixer emits for
                # the vault key, including explicit false formatting flags.
                name, = modifier.pop("name")
                modifier["type"] = "minecraft:set_components"
                modifier["components"] = {"minecraft:custom_name": name}
            else:
                modifier["type"] = kind

            count = modifier.get("count")
            if isinstance(count, dict) and set(count) == {"min", "max"}:
                count["type"] = "minecraft:uniform"
            components = modifier.get("components", {})
            if "minecraft:fire_resistant" in components:
                del components["minecraft:fire_resistant"]
                components["minecraft:damage_resistant"] = {"types": "#minecraft:is_fire"}
        node["modifier"] = modifiers


def adapt_loot_table(data):
    adapt_loot_node(data)
    for pool in data["pools"]:
        adapt_loot_node(pool)
        for entry in pool["entries"]:
            adapt_loot_node(entry)


def convert(original):
    if len(original) != SOURCE["size"] or hashlib.sha256(original).hexdigest() != SOURCE["sha256"]:
        raise ValueError(f"Expected CurseForge file {SOURCE['file']} with its pinned hash")
    with ZipFile(io.BytesIO(original)) as jar:
        files = {}
        counts = Counter()
        for name in jar.namelist():
            if not name.startswith(PREFIX) or name.endswith("/"):
                continue
            relative = name.removeprefix(PREFIX)
            group = relative.split("/")[0]
            suffix = ".nbt" if group == "structure" else ".json"
            if group not in COUNTS or not name.endswith(suffix) or name in files:
                raise ValueError(f"Unexpected Nether Trials resource {name}")
            counts[group] += 1
            files[name] = jar.read(name)
        if counts != COUNTS:
            raise ValueError(f"Unexpected Nether Trials resource inventory {counts}")

    rules = json.loads(files[PROCESSOR])
    adapt_processor(rules)
    files[PROCESSOR] = encode(rules)
    for name in files:
        if name.startswith(PREFIX + "loot_table/"):
            data = json.loads(files[name])
            adapt_loot_table(data)
            files[name] = encode(data)

    files["pack.mcmeta"] = encode({
        "pack": {
            "description": "Nether Trials by Aureljz and Kaapre, private Horizon trial",
            "min_format": [129, 0],
            "max_format": [129, 0],
        },
    })
    result = io.BytesIO()
    with ZipFile(result, "w") as datapack:
        for name in sorted(files):
            datapack.writestr(ZipInfo(name), files[name], compress_type=ZIP_DEFLATED)
    return result.getvalue()


def write(output, payload):
    if output.name != FILENAME or not output.parent.is_dir():
        raise ValueError(f"Choose an existing output directory and the filename {FILENAME}")
    if output.exists() and output.is_file() and not output.is_symlink() and output.read_bytes() == payload:
        return "Already built"
    with tempfile.TemporaryDirectory(prefix=".nether-trials-", dir=output.parent) as temporary:
        pending = Path(temporary) / FILENAME
        pending.write_bytes(payload)
        os.link(pending, output)
    return "Built"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("jar", type=Path, help="Original local CurseForge release")
    parser.add_argument("output", type=Path, help=f"Destination file named {FILENAME}")
    args = parser.parse_args()
    try:
        with args.jar.open("rb") as original:
            payload = convert(original.read(SOURCE["size"] + 1))
        message = write(args.output, payload)
    except (OSError, ValueError, BadZipFile) as error:
        parser.exit(1, f"{error}\n")
    print(f"{message} {args.output}")
    print(f"SHA-256 {hashlib.sha256(payload).hexdigest()}")


if __name__ == "__main__":
    main()
