"""Audit the pinned Outlands storage starter and a coal-fueled Miner offline."""

import argparse
from collections import Counter
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import tomllib
from zipfile import BadZipFile, ZipFile


ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "docs/outlands-power-cost.md"
RS = "refined_storage_horizon"
MINER = "infinity_nexus_miner"
TARGETS = {
    "Controller, Disk Drive, Grid and 1k disk": tuple(f"{RS}:{name}" for name in (
        "controlador_red", "drive_almacen", "panel_almacen_1", "disco_1k",
    )),
    "Miner and one coal": (f"{MINER}:miner", "minecraft:coal"),
}
RS_PATHS = (
    "controlador_red", "drive_almacen", "panel_almacen_1", "disco_1k",
    "carcasa_maquina", "carcasa_disco", "pieza_almacen_1k", "hierro_enriquecido",
    "silicio_smelting", "aglutinante_procesador", "nucleo_construccion", "nucleo_destruccion",
    "procesador_basico", "procesador_crudo_basico", "procesador_mejorado",
    "procesador_crudo_mejorado", "procesador_avanzado", "procesador_crudo_avanzado",
)


@dataclass
class Recipe:
    output: str
    count: int
    ingredients: Counter
    rows: tuple[str, ...] = ()
    key: dict | None = None
    smelt: bool = False
    label: str = ""


def recipe(data):
    identifier = data["result"]["id"]
    count = data["result"].get("count", 1)
    if type(count) is not int or count < 1:
        raise ValueError(f"Invalid result count for {identifier}")
    kind = data["type"]
    if kind == "minecraft:crafting_shaped":
        rows = tuple(data["pattern"])
        key = data["key"]
        ingredients = Counter(key[symbol] for row in rows for symbol in row if symbol != " ")
        return Recipe(identifier, count, ingredients, rows, key)
    if kind == "minecraft:crafting_shapeless":
        return Recipe(identifier, count, Counter(data["ingredients"]))
    if kind == "minecraft:smelting":
        return Recipe(identifier, count, Counter([data["ingredient"]]), smelt=True)
    raise ValueError(f"Unsupported recipe type for {identifier}: {kind}")


def read_pinned(cache, mod_id, pin, paths):
    filename = pin.get("file") or pin["url"].rsplit("/", 1)[-1]
    path = cache / filename
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != pin["sha256"]:
            raise ValueError(f"Archive differs from pin: {filename}")
        stream.seek(0)
        with ZipFile(stream) as archive:
            manifest = tomllib.loads(archive.read("horizon-mod.toml").decode("utf-8"))
            if (manifest["id"], manifest["version"]) != (mod_id, pin["version"]):
                raise ValueError(f"Manifest differs from pin: {filename}")
            entries = [recipe(json.loads(archive.read(f"data/{mod_id}/recipe/{name}.json"))) for name in paths]
            if mod_id == RS:
                lang = json.loads(archive.read(f"assets/{mod_id}/lang/en_us.json"))
                for entry in entries:
                    suffix = entry.output.replace(":", ".")
                    entry.label = lang.get("item." + suffix) or lang["block." + suffix]
            return entries


def load(cache):
    expansion = json.loads((ROOT / "pack/expansion.lock.json").read_bytes())["mods"]
    base = json.loads((ROOT / "pack/pack.lock.json").read_bytes())
    recipes = read_pinned(cache, RS, expansion[RS], RS_PATHS)
    recipes.extend(read_pinned(cache, MINER, base[MINER], ("misc/miner", "structures/wood_machine_casing")))
    indexed = {entry.output: entry for entry in recipes}
    if len(indexed) != len(recipes):
        raise ValueError("The selected paths contain competing recipes")
    return indexed, {RS: expansion[RS]["version"], MINER: base[MINER]["version"]}


def cost(recipes, targets):
    leaves, produced, spare = Counter(), Counter(), Counter()

    def consume(item, quantity, stack):
        if item.startswith(("minecraft:", "#minecraft:")):
            leaves[item] += quantity
            return
        if item in stack or item not in recipes:
            raise ValueError(f"Cycle or missing recipe at {item}")
        from_spare = min(quantity, spare[item])
        spare[item] -= from_spare
        quantity -= from_spare
        if quantity:
            entry = recipes[item]
            batches = (quantity + entry.count - 1) // entry.count
            for ingredient, count in entry.ingredients.items():
                consume(ingredient, count * batches, (*stack, item))
            made = batches * entry.count
            produced[item] += made
            spare[item] += made - quantity

    for target in targets:
        consume(target, 1, ())
    return leaves, produced, +spare


def amounts(counts, *, code=False):
    def name(item):
        if code:
            return f"`{item.split(':', 1)[1]}`"
        key = item.split(":", 1)[1]
        label = {"quartz": "Nether quartz", "redstone": "redstone dust", "slime_ball": "slimeball",
                 "aglutinante_procesador": "Processor Binding", "hierro_enriquecido": "Quartz Enriched Iron"
                 }.get(key, key.replace("_", " "))
        if counts[item] > 1 and key in {"diamond", "iron_ingot", "gold_ingot", "stone_block",
                                       "copper_block", "ender_pearl", "netherite_pickaxe"}:
            label += "s"
        return label

    return ", ".join(f"{quantity} {name(item)}" for item, quantity in sorted(counts.items())) or "None"


def render(recipes, versions):
    lines = [
        "# Outlands storage and Miner shopping list", "",
        "[Build the powered network](outlands-power.md) / [Install Outlands](setup.md)", "",
        f"Derived from the locked Refined Storage {versions[RS]} and Infinity Nexus Miner {versions[MINER]} recipes.",
        "Vanilla items count as finished ingredients. Include fuel for the furnace separately if using fuel-based smelting.",
        "The list covers ordinary undyed parts. Place the Grid and Disk Drive next to the Controller and insert the 1k disk.",
        "", "| Crafting goal | Vanilla ingredients | Left after crafting |", "| --- | --- | --- |",
    ]
    total = Counter()
    crafted = Counter()
    for label, targets in TARGETS.items():
        leaves, produced, spare = cost(recipes, targets)
        total.update(leaves)
        crafted.update(produced)
        lines.append(f"| {label} | {amounts(leaves)} | {amounts(spare)} |")
    lines.extend((f"| Both goals | {amounts(total)} | See leftovers above. |", "",
                  "## Crafting and smelting", "",
                  "`/` separates crafting rows. A dot marks an empty slot. The middle column counts finished items. Ingredients and layouts show one batch. IDs omit the namespace.",
                  "", "| Result | Make | Layout and ingredients |", "| --- | ---: | --- |"))
    for item, quantity in crafted.items():
        entry = recipes[item]
        if entry.rows:
            shape = "/".join(row.replace(" ", ".") for row in entry.rows)
            detail = f"`{shape}` · " + ", ".join(f"{key} `{value.split(':', 1)[1]}`" for key, value in entry.key.items())
        elif entry.smelt:
            detail = f"Smelt {amounts(entry.ingredients, code=True)}"
        else:
            detail = f"Shapeless · {amounts(entry.ingredients, code=True)}"
        item_id = item.split(":", 1)[1]
        label = entry.label or item_id.replace("_", " ").title()
        lines.append(f"| {label} (`{item_id}`) | {quantity} | {detail} |")
    lines.extend(("", "## What this establishes", "",
                  "The Miner fuel slot can consume coal before the structure check. One coal is rated at 8,000 energy in the Miner's own buffer. Structure blocks and components are needed for mining runs and are outside this shopping list.",
                  "This audit covers ingredients. The [power and storage test](outlands-power.md) used a 64k disk and supplied items. Gathering every ingredient in Survival remains unverified.", ""))
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, default=Path(os.getenv("INFINITY_CACHE", ROOT / ".cache")))
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--write", action="store_true", help="Regenerate the checked-in Markdown")
    mode.add_argument("--check", action="store_true", help="Check the Markdown against the pinned archives")
    args = parser.parse_args()
    try:
        output = render(*load(args.cache))
        if args.check and REPORT.read_text(encoding="utf-8") != output:
            raise ValueError(f"Stale recipe audit: {REPORT.name}")
        if args.write:
            REPORT.write_text(output, encoding="utf-8", newline="\n")
        elif not args.check:
            print(output, end="")
    except (OSError, ValueError, KeyError, TypeError, BadZipFile) as error:
        parser.exit(1, f"Recipe audit refused: {error}\n")


if __name__ == "__main__":
    main()
