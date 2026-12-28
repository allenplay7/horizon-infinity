"""Build the original optional data-only Harvest expedition chapter."""
import argparse
import json
from pathlib import Path
import re
import runpy
import tempfile
from zipfile import ZIP_STORED, ZipFile, ZipInfo


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SHARED = runpy.run_path(str(ROOT / "tools/quests.py"))
MOD_ID = "infinity_expedition_harvest"
VERSION = "0.1.0"
FILENAME = f"{MOD_ID}-{VERSION}.hmod"


def load_catalog():
    return json.loads((HERE / "harvest.json").read_text(encoding="utf-8-sig"))


def dependency_pins(catalog):
    harvest = json.loads((ROOT / "pack/harvest.json").read_bytes())["packages"]
    base = json.loads((ROOT / "pack/content.lock.json").read_bytes())["infinity_expedition"]
    packages = set()
    for row in catalog["milestones"]:
        for item in row["items"]:
            if not re.fullmatch(r"[a-z0-9_]+:[a-z0-9_]+", item):
                raise ValueError(f"invalid item id: {item}")
            mod_id = item.split(":", 1)[0]
            if mod_id not in harvest:
                raise ValueError(f"item provider is outside Harvest: {mod_id}")
            packages.add(mod_id)
    return {"infinity_expedition": base["version"], **{mod: harvest[mod]["version"] for mod in sorted(packages)}}


def advancements(catalog):
    tab = SHARED["ROOT_ADVANCEMENT"]
    documents = {
        "quartermaster": {
            "parent": tab,
            "display": SHARED["display"]("minecraft:bundle", catalog["title"], catalog["description"], False),
            "criteria": {"ready": {"trigger": "minecraft:tick"}},
        }
    }
    for row in catalog["milestones"]:
        key = row["id"]
        parent = row.get("parent", "quartermaster")
        items = row["items"]
        if (not re.fullmatch(r"[a-z0-9_]+", key) or key in documents or parent not in documents
                or not items or len(set(items)) != len(items) or not 1 <= row["xp"] <= 10):
            raise ValueError(f"invalid milestone: {key}")
        documents[key] = {
            "parent": f"{MOD_ID}:{parent}",
            "display": SHARED["display"](items[0], row["title"], row["description"]),
            "criteria": {"kit": {
                "trigger": "minecraft:inventory_changed",
                "conditions": {"items": [{"items": item} for item in items]},
            }},
            "rewards": {"experience": row["xp"]},
        }
    return documents


def build(output, *, nightly=False):
    catalog = load_catalog()
    pins = dependency_pins(catalog)
    version = VERSION
    if nightly:
        if pins["craftingpad"] != "0.4.1":
            raise ValueError("Unexpected baseline Crafting Pad dependency")
        pins["craftingpad"] = "0.4.2"
        version = "0.1.0+craftingpad.1"
    manifest = [
        f'id = "{MOD_ID}"', f'name = "Infinity Expedition | {catalog["title"]}"',
        f'version = "{version}"', 'api = "0.2"', 'side = "both"',
        'authors = ["Horizon Infinity contributors"]', 'capabilities = ["registries"]',
        "", "[dependencies]",
    ]
    manifest.extend(f'{key} = "={version}"' for key, version in pins.items())
    entries = {"horizon-mod.toml": ("\n".join(manifest) + "\n").encode()}
    for key, value in advancements(catalog).items():
        path = f"data/{MOD_ID}/advancement/{key}.json"
        entries[path] = (json.dumps(value, indent=2, ensure_ascii=False) + "\n").encode()
    with ZipFile(output, "w") as archive:
        for path, content in sorted(entries.items()):
            entry = ZipInfo(path)
            entry.create_system = 0
            archive.writestr(entry, content, compress_type=ZIP_STORED)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=HERE / "build" / FILENAME)
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=args.output.parent) as tmp:
        pending = Path(tmp) / FILENAME
        build(pending)
        pending.replace(args.output)
    print(args.output)


if __name__ == "__main__":
    main()
