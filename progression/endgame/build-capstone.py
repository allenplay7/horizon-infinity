"""Build the opt-in Workshop capstone as a deterministic data-only package."""
import argparse
import json
from pathlib import Path
import runpy
import tempfile
from zipfile import ZipFile, ZipInfo


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
QUESTS = runpy.run_path(str(ROOT / "tools/quests.py"))
ID = "infinity_workshop_capstone"
ITEM = f"{ID}:frontier_beacon_core"
VERSION = "0.1.0"
FILENAME = f"{ID}-{VERSION}.hmod"
RECIPES = {
    "computercraft:computer_advanced": ("computercraft", "computer_advanced.json"),
    "toms_storage:ts.crafting_terminal": ("toms_storage", "crafting_terminal.json"),
    "elevatorid:elevator_white": ("elevatorid", "elevator_white.json"),
    "mekanismtools:refined_glowstone_pickaxe": ("mekanismtools", "refined_glowstone/tools/pickaxe.json"),
    "minecraft:netherite_ingot": ("minecraft", "netherite_ingot.json"),
}
KEY = dict(zip("CTSIN", RECIPES, strict=True))
PATTERN = (" C ", "TNS", " I ")
MILESTONES = (
    ("signal_cabinet", "infinity_expedition:root", "Signal Cabinet",
     "Build an Advanced Computer and a Crafting Terminal. Carry them together.", ("C", "T"), 6),
    ("deep_access", f"{ID}:signal_cabinet", "Deep Access",
     "Carry a White Elevator, a Refined Glowstone Pickaxe and a Netherite Ingot.", ("S", "I", "N"), 10),
    ("beacon_core", f"{ID}:deep_access", "Frontier Beacon Core",
     "Assemble the five parts into one Frontier Beacon Core.", (), 18),
)


def dependencies():
    workshop = json.loads((ROOT / "pack/workshop.json").read_bytes())["packages"]
    base = json.loads((ROOT / "pack/content.lock.json").read_bytes())
    pins = {mod: workshop[mod]["version"] for mod, _ in RECIPES.values() if mod != "minecraft"}
    pins.update({mod: base[mod]["version"] for mod in ("infinity_expedition", "infinity_materials")})
    overlay = runpy.run_path(str(ROOT / "integrations/materials/build-workshop.py"))
    pins["infinity_workshop"] = overlay["NAME"].removeprefix("infinity_workshop-").removesuffix(".hmod")
    return pins


def validate_routes(source, vanilla):
    """Check local provider recipes and the chain's direct non-vanilla prerequisites."""
    paths = {
        item: (vanilla if mod == "minecraft" else source / mod / "data" / mod / "recipe") / recipe
        for item, (mod, recipe) in RECIPES.items()
    }
    paths.update({
        "toms_storage:ts.storage_terminal": source / "toms_storage/data/toms_storage/recipe/storage_terminal.json",
        "mekanism:ingot_osmium": source / "mekanism/data/mekanism/recipe/processing/osmium/ingot/from_ore_smelting.json",
    })
    for item, path in paths.items():
        document = json.loads(path.read_bytes())
        if document["result"]["id"] != item:
            raise ValueError(f"{path} no longer supplies {item}")
    overlay = runpy.run_path(str(ROOT / "integrations/materials/build-workshop.py"))
    item = overlay["INGOT"]
    recipe = json.loads(overlay["entries"]()["data/infinity_workshop/recipe/refined_glowstone_ingot.json"])
    if recipe["result"]["id"] != item:
        raise ValueError("Workshop no longer supplies Refined Glowstone")
    return len(paths) + 1


def entries():
    manifest = [
        f'id = "{ID}"', 'name = "Workshop Capstone | Frontier Beacon Core"', f'version = "{VERSION}"',
        'api = "0.2"', 'side = "both"', 'authors = ["Horizon Infinity contributors"]',
        'capabilities = ["registries"]', "", "[dependencies]",
    ]
    manifest.extend(f'{mod} = "={version}"' for mod, version in sorted(dependencies().items()))
    documents = {
        f"data/{ID}/horizon/item/frontier_beacon_core.json": {"template": "minecraft:amethyst_shard"},
        f"assets/{ID}/items/frontier_beacon_core.json": {
            "model": {"type": "minecraft:model", "model": "minecraft:item/echo_shard"},
        },
        f"assets/{ID}/lang/en_us.json": {f"item.{ID}.frontier_beacon_core": "Frontier Beacon Core"},
        f"data/{ID}/recipe/frontier_beacon_core.json": {
            "type": "minecraft:crafting_shaped", "category": "misc",
            "pattern": PATTERN, "key": KEY, "result": {"id": ITEM, "count": 1},
        },
    }
    for key, parent, title, description, symbols, xp in MILESTONES:
        items = [KEY[symbol] for symbol in symbols] if symbols else [ITEM]
        documents[f"data/{ID}/advancement/{key}.json"] = {
            "parent": parent,
            "display": QUESTS["display"](items[0], title, description),
            "criteria": {"collected": {
                "trigger": "minecraft:inventory_changed",
                "conditions": {"items": [{"items": item} for item in items]},
            }},
            "rewards": {"experience": xp},
        }
    return {
        "horizon-mod.toml": ("\n".join(manifest) + "\n").encode(),
        **{path: (json.dumps(value, indent=2) + "\n").encode() for path, value in documents.items()},
    }


def build(output):
    with ZipFile(output, "w") as archive:
        for path, contents in sorted(entries().items()):
            entry = ZipInfo(path)
            entry.create_system = 0
            archive.writestr(entry, contents)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=HERE / "build" / FILENAME)
    parser.add_argument("--sources", type=Path, help="optional local Workshop trial source directory")
    parser.add_argument("--vanilla-recipes", type=Path, help="optional pinned Horizon vanilla recipe directory")
    args = parser.parse_args()
    if (args.sources is None) != (args.vanilla_recipes is None):
        parser.error("pass --sources and --vanilla-recipes together")
    if args.sources is not None:
        print(f"{validate_routes(args.sources, args.vanilla_recipes)} local recipe outputs verified")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=args.output.parent) as scratch:
        pending = Path(scratch) / FILENAME
        build(pending)
        pending.replace(args.output)
    print(args.output)


if __name__ == "__main__":
    main()
