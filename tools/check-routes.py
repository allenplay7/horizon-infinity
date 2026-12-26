"""Read-only survival recipe baseline for the locked Experimental 2 archives.

Run `python tools/check-routes.py LOCAL_26.4.1_JAR` from the repository.
Use `--archives VERIFIED_HMOD_DIRECTORY` to select a shared archive cache.
The inputs below represent materials gathered in survival, with enough copies
for recipes. The meteorite and late Nether milestones are explicit assumptions.
The solver tracks the existence of an ingredient path and conventional stations.
World generation, quantity, durability, placement, network power/timing and UI
behavior still require gameplay tests. This command reads archives without
launching Horizon.

Conventional tags include a small audited subset of the built-in defaults
from Horizon 0342a42 crates/horizon-core/src/convention_tags.rs. The AE2 charge
and inscription rules model the selected source-defined operations because
they do not ship as ordinary recipe JSON. For other machines, the baseline
covers only the selected recipes below.
"""

import argparse
from collections import defaultdict
from dataclasses import dataclass
from functools import cache
import hashlib
import json
import os
from pathlib import Path
import re
import tomllib
from urllib.parse import urlsplit
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
RESOURCE = re.compile(r"data/([^/]+)/(recipe|tags/(?:block|item))/(.+)[.]json")
CLOCKED_STATIONS = {
    "minecraft:smelting": "minecraft:furnace",
    "minecraft:blasting": "minecraft:blast_furnace",
}
MACHINES = {
    "minecraft:stonecutting": "minecraft:stonecutter",
    "minecraft:smithing_transform": "minecraft:smithing_table",
    "ae2:transform": "@world/water",
}
# Selected defaults from the target Horizon revision's convention_tags.rs.
# Pack tag JSON layers are loaded after these defaults.
BUILTIN_TAGS = {
    "item": {
        "c:ingots/iron": ("minecraft:iron_ingot",),
        "c:ingots/copper": ("minecraft:copper_ingot",),
        "c:ingots/gold": ("minecraft:gold_ingot",),
        "c:rods/wooden": ("minecraft:stick",),
        "c:gems/diamond": ("minecraft:diamond",),
        "c:dusts/redstone": ("minecraft:redstone",),
        "c:glass_blocks": ("#c:glass_blocks/colorless", "#c:glass_blocks/cheap", "#c:glass_blocks/tinted"),
        "c:glass_blocks/colorless": ("minecraft:glass",),
        "c:glass_blocks/tinted": ("minecraft:tinted_glass",),
    },
    "block": {
        "c:ores/iron": ("minecraft:iron_ore", "minecraft:deepslate_iron_ore"),
        "c:ores/copper": ("minecraft:copper_ore", "minecraft:deepslate_copper_ore"),
    },
}
BASIC_INPUTS = {
    "Gather wood, cobblestone, deepslate and sand": (
        "minecraft:oak_log", "minecraft:cobblestone", "minecraft:cobbled_deepslate", "minecraft:sand",
    ),
    "Mine raw metals, redstone, coal, diamonds and amethyst": (
        "minecraft:raw_iron", "minecraft:raw_copper", "minecraft:raw_gold", "minecraft:redstone",
        "minecraft:coal", "minecraft:diamond", "minecraft:amethyst_shard",
    ),
    "Collect spider string, slimeballs and sheep wool": (
        "minecraft:string", "minecraft:slime_ball", "minecraft:white_wool",
    ),
    "Collect quartz, glowstone dust and netherrack in the Nether and find water in the Overworld": (
        "minecraft:quartz", "minecraft:glowstone_dust", "minecraft:netherrack", "@world/water",
    ),
}
METEORITE = {
    "Find and mine an AE2 meteorite, wait for Certus clusters, and break its Mysterious Cube without Silk Touch": (
        "ae2:sky_stone_block", "ae2:certus_quartz_crystal", "ae2:logic_processor_press",
        "ae2:engineering_processor_press", "ae2:silicon_press",
    ),
}
NETHER_MINER = {
    "Mine ancient debris and obtain an ender pearl": (
        "minecraft:ancient_debris", "minecraft:ender_pearl",
    ),
    "Build each tier's casing over natural ore. Keep redstone off, supply fuel and components, leave output space, and avoid Silk Touch for raw drops": (
        "@world/miner-structure", "@terrain/minecraft:iron_ore", "@terrain/minecraft:copper_ore",
    ),
}
BASTION_TEMPLATE = {
    "Loot a netherite upgrade smithing template from a bastion": ("minecraft:netherite_upgrade_smithing_template",),
}
RS_ENERGY_OPTION = {
    "Turn off Usar energía in Refined Storage's Horizon mod settings": ("@config/refined-energy-off",),
}
AE_TARGETS = tuple("ae2:" + key for key in (
    "crank", "charger", "inscriber", "vibration_chamber", "controller", "drive",
    "terminal", "fluix_glass_cable", "item_storage_cell_1k", "import_bus", "export_bus",
))
RS_TARGETS = tuple("refined_storage_horizon:" + key for key in (
    "controlador_red", "drive_almacen", "panel_almacen_1", "disco_1k", "cable_red",
))
MINER_TARGETS = (
    "infinity_nexus_miner:miner", "infinity_nexus_miner:wood_structure",
    "infinity_nexus_core:redstone_component", "infinity_nexus_core:reinforced_component",
    "infinity_nexus_miner:stone_structure", "infinity_nexus_miner:copper_structure",
    "@nexus/raw_copper", "@nexus/raw_iron",
)
VANILLA_TARGETS = tuple("minecraft:" + key for key in (
    "furnace", "hopper", "chest", "iron_ingot", "copper_ingot", "gold_ingot",
))


@dataclass(frozen=True)
class Recipe:
    source: str
    output: str
    inputs: tuple


def identifier(value):
    if value.startswith("@"):
        return value
    prefix = "#" if value.startswith("#") else ""
    name = value.removeprefix("#")
    return prefix + (name if ":" in name else "minecraft:" + name)


def ingredient(value):
    """An alternative list is OR. Separate recipe positions are AND."""
    if isinstance(value, str):
        return (identifier(value),)
    if isinstance(value, list):
        return tuple(choice for entry in value for choice in ingredient(entry))
    if isinstance(value, dict) and set(value) in ({"item"}, {"tag"}):
        return (identifier(value["item"] if "item" in value else "#" + value["tag"]),)
    return ()


def result_id(result):
    value = result if isinstance(result, str) else (result or {}).get("id", (result or {}).get("item"))
    return identifier(value) if value else ""


def requirements(recipe, mods):
    """Recognize unconditional recipes and simple mod-loaded gates; skip unknown conditions."""
    if any(recipe.get(key) for key in ("conditions", "fabric:load_conditions", "forge:conditions")):
        return False
    return all(
        clause.get("type") == "neoforge:mod_loaded" and clause.get("modid") in mods
        for clause in recipe.get("neoforge:conditions", [])
    )


def normal_recipe(source, row, mods):
    if not requirements(row, mods):
        return None
    kind = row.get("type")
    stations = []
    if kind == "minecraft:crafting_shaped":
        pattern = row["pattern"]
        keys = row["key"]
        positions = [keys[ch] for line in pattern for ch in line if ch != " "]
        if len(pattern) > 2 or max(map(len, pattern), default=0) > 2:
            stations = ["minecraft:crafting_table"]
    elif kind in ("minecraft:crafting_shapeless", "ae2:transform"):
        positions = row["ingredients"]
        if kind == "ae2:transform":
            stations = [MACHINES[kind]]
        elif len(positions) > 4:
            stations = ["minecraft:crafting_table"]
    elif kind in CLOCKED_STATIONS:
        positions = [row["ingredient"]]
        stations = [CLOCKED_STATIONS[kind], "minecraft:coal"]
    elif kind == "minecraft:stonecutting":
        positions = [row["ingredient"]]
        stations = [MACHINES[kind]]
    elif kind == "minecraft:smithing_transform":
        positions = [row[key] for key in ("template", "base", "addition")]
        stations = [MACHINES[kind]]
    else:
        return None
    output = result_id(row.get("result"))
    slots = tuple(ingredient(position) for position in positions)
    if not output or not slots or not all(slots):
        return None
    return Recipe(source, output, slots + tuple((station,) for station in stations))


def read_sources(vanilla, archives):
    data = {}
    tags = {kind: {key: list(values) for key, values in group.items()} for kind, group in BUILTIN_TAGS.items()}
    mods = set()
    for path in (vanilla, *archives):
        with ZipFile(path) as package:
            if path == vanilla:
                version = json.loads(package.read("version.json"))
                if version.get("id") != "26.4.1":
                    raise ValueError(f"{package.filename} is not the Minecraft 26.4.1 data archive")
            else:
                manifest = tomllib.loads(package.read("horizon-mod.toml").decode())
                mods.add(manifest["id"])
            for member in sorted(package.namelist()):
                match = RESOURCE.fullmatch(member)
                if not match:
                    continue
                namespace, group, key = match.groups()
                name = f"{namespace}:{key}"
                row = json.loads(package.read(member))
                if group == "recipe":
                    if name in data:
                        raise ValueError(f"Duplicate recipe resource {name} in {package.name}")
                    data[name] = row
                else:
                    registry = tags[group.split("/")[1]]
                    if row.get("replace"):
                        registry[name] = []
                    values = registry.setdefault(name, [])
                    values.extend(identifier(item if isinstance(item, str) else item["id"]) for item in row["values"])
    return data, tags, mods


def tag_resolver(tags):
    @cache
    def resolve(term, trail=frozenset()):
        if not term.startswith("#"):
            return (term,)
        if term in trail:
            return ()
        return tuple(dict.fromkeys(
            entry for item in tags.get(term[1:], ()) for entry in resolve(item, trail | {term})
        ))
    return resolve


def machine_rules(data, tags):
    def rule(source, output, *inputs):
        return Recipe(source, output, tuple(ingredient(entry) for entry in inputs))

    inscriber = ("ae2:inscriber", "ae2:crank")
    result = [
        rule("AE2 src/crystal_processing.rs", "ae2:charged_certus_quartz_crystal",
             "ae2:certus_quartz_crystal", "ae2:charger", "ae2:crank"),
        rule("AE2 src/crystal_processing.rs", "ae2:meteorite_compass",
             "minecraft:compass", "ae2:charger", "ae2:crank"),
        rule("Refined Storage src/energia.rs", "@refined/supply-requirement", *RS_TARGETS,
             ["@external/fe-feed", "@config/refined-energy-off"]),
    ]
    for piece, raw, press in (
        ("logic", "minecraft:gold_ingot", "logic_processor_press"),
        ("engineering", "minecraft:diamond", "engineering_processor_press"),
        ("silicon", "ae2:silicon", "silicon_press"),
    ):
        printed = f"ae2:printed_{piece}" + ("" if piece == "silicon" else "_processor")
        result.append(rule("AE2 src/inscriber.rs", printed, raw, f"ae2:{press}", *inscriber))
        if piece != "silicon":
            result.append(rule("AE2 src/inscriber.rs", f"ae2:{piece}_processor",
                               printed, "ae2:printed_silicon", "minecraft:redstone", *inscriber))
    blocks = tag_resolver(tags["block"])
    components = tag_resolver(tags["item"])
    miner = ("infinity_nexus_miner:miner", "minecraft:coal", "@world/miner-structure")
    tiers = {
        1: ("infinity_nexus_core:redstone_component", "infinity_nexus_miner:wood_structure"),
        2: ("infinity_nexus_core:basic_component", "infinity_nexus_miner:stone_structure"),
        3: ("infinity_nexus_core:reinforced_component", "infinity_nexus_miner:copper_structure"),
    }
    for tier, crystal in ((1, "amber_crystal"), (2, "marine_crystal")):
        result.append(rule("Nexus src/miner.rs roll_crystals (chance)",
                           "infinity_nexus_miner:" + crystal, *miner, *tiers[tier]))
    for ore, tier in (("copper", 1), ("iron", 3)):
        name = f"infinity_nexus_miner:miner/minecraft/{ore}_ore"
        row = data.get(name)
        if row is None or row.get("type") != "infinity_nexus_miner:mining":
            continue
        output = result_id(row["output"])
        component, casing = tiers[tier]
        if output != f"minecraft:raw_{ore}" or component not in components(row["level"]):
            continue
        terrain = ["@terrain/" + ore_id for ore_id in blocks(identifier(row["ingredient"]))]
        result.append(rule(name, f"@nexus/raw_{ore}", *miner, component, casing, terrain))
    return result


def resolve_recipes(recipes, tags, inputs):
    by_output = defaultdict(list)
    resolve = tag_resolver(tags)
    reachable = dict.fromkeys(inputs)
    prepared = []
    for recipe in recipes:
        options = tuple(tuple(sorted({item for choice in group for item in resolve(choice)})) for group in recipe.inputs)
        prepared.append((recipe, options))
        by_output[recipe.output].append((recipe, options))
    while True:
        additions = {}
        for recipe, slots in prepared:
            if recipe.output in reachable or recipe.output in additions:
                continue
            choices = [next((item for item in slot if item in reachable), None) for slot in slots]
            if all(choices):
                additions[recipe.output] = {"via": recipe.source, "uses": sorted(set(choices))}
        if not additions:
            return reachable, by_output
        reachable.update(additions)


def describe(target, reachable, candidates):
    if target in reachable:
        return {"reachable": True, "witness": reachable[target]}

    def explain(goal, trail):
        if goal in trail:
            return {"item": goal, "reason": "dependency cycle"}
        sources = candidates[goal]
        if not sources:
            return {"item": goal, "reason": "no supported unlocked recipe or starting source"}
        scored = sorted(
            sources,
            key=lambda candidate: (
                bool(re.search(r"(?:tinte|recolor|paint|unpack|_from_.*_block)", candidate[0].source)),
                sum(not any(option in reachable for option in group) for group in candidate[1]),
                candidate[0].source,
            ),
        )
        recipe, slots = scored[0]
        missing = []
        for original, possibilities in zip(recipe.inputs, slots, strict=True):
            if any(choice in reachable for choice in possibilities):
                continue
            choices = sorted(set(possibilities))
            if not choices:
                explanation = {"ingredient": " or ".join(original), "reason": "tag or alternative resolves to no items"}
            elif len(choices) == 1 and len(trail) < 7:
                explanation = explain(choices[0], trail | {goal})
            else:
                explanation = {"any_of": choices}
            if explanation not in missing:
                missing.append(explanation)
        return {"item": goal, "via": recipe.source, "missing": missing}

    return {"reachable": False, "example_blocker": explain(target, set())}


def locked_archives(cache_dir):
    base = json.loads((ROOT / "pack/pack.lock.json").read_bytes())
    extra = json.loads((ROOT / "pack/expansion.lock.json").read_bytes())["mods"]
    archives = []
    for mod_id, pin in (base | extra).items():
        path = cache_dir / Path(urlsplit(pin["url"]).path).name
        with path.open("rb") as source:
            digest = hashlib.file_digest(source, "sha256").hexdigest()
        if digest != pin["sha256"]:
            raise ValueError(f"Hash mismatch for {mod_id}: {path}")
        archives.append(path)
    return archives


def audit(vanilla, archives):
    data, tags, mods = read_sources(vanilla, archives)
    recipes = [recipe for key, row in data.items() if (recipe := normal_recipe(key, row, mods)) is not None]
    recipes.extend(machine_rules(data, tags))

    def route(targets, assumptions):
        inputs = {item for entries in assumptions.values() for item in entries}
        reachable, candidates = resolve_recipes(recipes, tags["item"], inputs)
        targets = {target: describe(target, reachable, candidates) for target in targets}
        witness = {}
        used_inputs = set()

        def trace(item):
            if reachable[item] is None:
                used_inputs.add(item)
                return
            if item in witness:
                return
            witness[item] = reachable[item]
            for requirement in reachable[item]["uses"]:
                trace(requirement)

        for item, result in targets.items():
            if result["reachable"]:
                trace(item)
        return {
            "assumptions": assumptions, "used_inputs": sorted(used_inputs),
            "targets": targets, "witness": witness,
        }

    base = BASIC_INPUTS
    return {
        "scope": __doc__,
        "routes": {
            "vanilla_ore_processing": route(VANILLA_TARGETS, base),
            "ae2_meteorite_finder": route(("ae2:meteorite_compass",), base),
            "ae2_basic_storage": route(AE_TARGETS, base | METEORITE),
            "refined_storage_default": route((*RS_TARGETS, "@refined/supply-requirement"), base),
            "refined_storage_energy_disabled": route(("@refined/supply-requirement",), base | RS_ENERGY_OPTION),
            "nexus_miner_without_bastion_loot": route(MINER_TARGETS[:4], base | NETHER_MINER),
            "nexus_miner_after_nether_trip": route(MINER_TARGETS, base | NETHER_MINER | BASTION_TEMPLATE),
        },
        "runtime_limits": {
            "vanilla": "Verify hopper placement and fuel/output routing separately.",
            "ae2": "Attach the Crank to a valid face of the Charger or Inscriber. The Charger can make a Meteorite Compass from a vanilla compass before finding the first meteorite. A coal-fed Vibration Chamber supplies AE2 grid power. Confirm machine use, channels and storage I/O in survival.",
            "refined_storage": "With default usar_energia=true, the survival Controller takes external horizon:energy. The archive test here establishes part recipes only. AE2 generators use internal AE power, and Infinity Nexus Miner's exposed fuel buffer needs a separate transfer mechanism. No FE transfer is verified for Experimental 2. The port also offers a documented energy-off option; the Creative Controller is outside the survival route.",
            "nexus": "Regular Miner construction needs a Netherite Pickaxe. Copper requires the tier-1 component and wooden casing. Iron needs the tier-3 component and copper casing. The tier-1 Amber Crystal roll gates stone casings, and the tier-2 Marine Crystal roll gates copper casings. Terrain scanning, fuel use, casing assembly and chance rolls remain runtime tests.",
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("vanilla", type=Path, help="Locally installed Minecraft 26.4.1 Java archive")
    parser.add_argument("--archives", type=Path, default=Path(os.getenv("INFINITY_CACHE", ROOT / ".cache")))
    options = parser.parse_args()
    print(json.dumps(audit(options.vanilla, locked_archives(options.archives)), indent=2))


if __name__ == "__main__":
    main()
