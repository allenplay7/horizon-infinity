"""Trace all 15 full Outlands inventory milestones from a staged profile."""

import argparse
from collections import Counter
import json
from pathlib import Path
import runpy
import tomllib
from zipfile import BadZipFile, ZipFile

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools"
ROUTES = runpy.run_path(str(TOOLS / "check-routes.py"))
QUESTS = runpy.run_path(str(TOOLS / "quests.py"))
OUTLANDS = runpy.run_path(str(TOOLS / "check-outlands.py"))
WORLD_PACKS = runpy.run_path(str(ROOT / "integrations/worldgen/build-desert-overlay.py"))
RECIPE_NAMESPACES = {"minecraft", "ae2", "infinity_nexus_core", "infinity_core"}
OVERWORLD = {
    *("minecraft:" + item for item in (
        "oak_log", "cobblestone", "sand", "coal", "raw_iron", "raw_copper", "raw_gold",
        "redstone", "diamond", "lapis_lazuli", "sugar_cane", "leather", "flint",
    )),
    "@world/water",
}
PRESS_ITEMS = (
    "ae2:calculation_processor_press", "ae2:engineering_processor_press",
    "ae2:logic_processor_press", "ae2:silicon_press",
)
LOOT = {
    "minecraft:blocks/wheat": ("minecraft:wheat",),
    "minecraft:blocks/carrots": ("minecraft:carrot",),
    "minecraft:blocks/potatoes": ("minecraft:potato",),
    "minecraft:blocks/nether_quartz_ore": ("minecraft:quartz", "@world/nether", "minecraft:iron_pickaxe"),
    "minecraft:blocks/glowstone": ("minecraft:glowstone_dust", "@world/nether"),
    "minecraft:entities/blaze": ("minecraft:blaze_rod", "@world/fortress"),
    "minecraft:entities/enderman": ("minecraft:ender_pearl",),
    "minecraft:entities/wither_skeleton": ("minecraft:wither_skeleton_skull", "@world/fortress"),
    "minecraft:entities/shulker": ("minecraft:shulker_shell", "@world/end_city"),
    "minecraft:chests/ancient_city": ("minecraft:echo_shard", "@world/ancient_city"),
    "ae2:blocks/quartz_cluster": ("ae2:certus_quartz_crystal", "@world/meteorite"),
}
STRUCTURE_ROUTES = {
    "minecraft:fortress": ("minecraft:nether_complexes", "@world/fortress", "@world/nether"),
    "minecraft:stronghold": ("minecraft:strongholds", "@world/end", "minecraft:ender_eye", "@world/nether"),
    "minecraft:end_city": ("minecraft:end_cities", "@world/end_city", "@world/end"),
    "minecraft:ancient_city": ("minecraft:ancient_cities", "@world/ancient_city"),
    "ae2:meteorite": ("ae2:meteorite", "@world/meteorite", "ae2:meteorite_compass",
                       ("minecraft:iron_pickaxe", "minecraft:diamond_pickaxe")),
}
CORE_GRIDS = {
    "infinity_core:relay": [
        [None, "minecraft:copper_ingot", None],
        ["minecraft:redstone", "infinity_nexus_core:advanced_component", "minecraft:redstone"],
        [None, "minecraft:copper_ingot", None],
    ],
    "infinity_core:infinity_core": [
        ["minecraft:echo_shard", "ae2:engineering_processor", "minecraft:echo_shard"],
        ["infinity_core:relay", "minecraft:nether_star", "infinity_core:relay"],
        ["minecraft:echo_shard", "ae2:engineering_processor", "minecraft:echo_shard"],
    ],
}


def read_staged(vanilla, archives, datapacks):
    recipes, loot, worldgen, mods = {}, {}, {}, set()
    tags = {
        kind: {key: list(values) for key, values in rows.items()}
        for kind, rows in ROUTES["BUILTIN_TAGS"].items()
    }
    for path in (vanilla, *archives, *datapacks):
        with ZipFile(path) as archive:
            if path == vanilla:
                if json.loads(archive.read("version.json"))["id"] != "26.4.1":
                    raise ValueError("Expected a local Minecraft 26.4.1 Java archive.")
            elif path.suffix == ".hmod":
                mods.add(tomllib.loads(archive.read("horizon-mod.toml").decode())["id"])
            members = (WORLD_PACKS["effective_paths"](archive) if path.suffix == ".zip"
                       else {name: name for name in archive.namelist()})
            for name, member in members.items():
                if not name.startswith("data/") or not name.endswith(".json"):
                    continue
                _, namespace, group, key = name[:-5].split("/", 3)
                identifier = f"{namespace}:{key}"
                if group == "recipe" and namespace in RECIPE_NAMESPACES:
                    recipes[identifier] = json.loads(archive.read(member))
                elif group == "loot_table" and (identifier in LOOT or identifier == "ae2:blocks/mysterious_cube"):
                    loot[identifier] = json.loads(archive.read(member))
                elif group == "worldgen" and key.startswith(("structure/", "structure_set/")):
                    worldgen[identifier] = json.loads(archive.read(member))
                elif group == "tags" and key.startswith("item/"):
                    tag = f"{namespace}:{key.removeprefix('item/')}"
                    row = json.loads(archive.read(member))
                    if row.get("replace"):
                        tags["item"][tag] = []
                    values = tags["item"].setdefault(tag, [])
                    values.extend(ROUTES["identifier"](item if isinstance(item, str) else item["id"])
                                  for item in row["values"])
    return recipes, tags, loot, worldgen, mods


def loot_items(row):
    """Collect item entries under pools and alternatives, including rare drops."""
    items = set()
    if isinstance(row, dict):
        if row.get("type") == "minecraft:item" and isinstance(row.get("name"), str):
            items.add(row["name"])
        for value in row.values():
            items.update(loot_items(value))
    elif isinstance(row, list):
        for entry in row:
            items.update(loot_items(entry))
    return items


def natural_rules(loot, worldgen):
    def rule(source, output, *inputs):
        return ROUTES["Recipe"](source, output, tuple((item,) if isinstance(item, str) else item for item in inputs))

    rules = [
        rule("Mine obsidian", "minecraft:obsidian", "minecraft:diamond_pickaxe"),
        rule("Build and light a Nether portal", "@world/nether", "minecraft:obsidian", "minecraft:flint_and_steel"),
        rule("Find a Nether soul sand deposit", "minecraft:soul_sand", "@world/nether"),
        rule("Horizon game/items/potions.rs: bottle the dragon's breath cloud",
             "minecraft:dragon_breath", "@world/end", "minecraft:glass_bottle"),
        rule("Horizon mobs/drops.rs: summon and defeat the Wither", "minecraft:nether_star",
             "minecraft:soul_sand", "minecraft:wither_skeleton_skull"),
    ]
    for source, (item, *inputs) in LOOT.items():
        if item in loot_items(loot.get(source)):
            rules.append(rule(source, item, *inputs))
    for structure, (group, output, *inputs) in STRUCTURE_ROUTES.items():
        namespace, name = structure.split(":")
        group_namespace, group_name = group.split(":")
        placement = worldgen.get(f"{group_namespace}:structure_set/{group_name}", {})
        members = {ROUTES["identifier"](entry["structure"]) for entry in placement.get("structures", [])}
        if f"{namespace}:structure/{name}" in worldgen and structure in members:
            rules.append(rule(structure, output, *inputs))
    rules.append(rule("Mine the meteorite casing", "ae2:sky_stone_block", "@world/meteorite"))
    cube = "ae2:blocks/mysterious_cube"
    for item in PRESS_ITEMS:
        if item in loot_items(loot.get(cube)):
            rules.append(rule(cube, item, "@world/meteorite"))
    return rules


def machine_rules(recipes, tags):
    """Extend the Experimental 2 model with the calculation processor."""
    rules = ROUTES["machine_rules"](recipes, tags)
    recipe = ROUTES["Recipe"]
    inscriber = (("ae2:inscriber",), ("ae2:crank",))
    rules.extend((
        recipe("AE2 src/inscriber.rs", "ae2:printed_calculation_processor",
               (("ae2:certus_quartz_crystal",), ("ae2:calculation_processor_press",), *inscriber)),
        recipe("AE2 src/inscriber.rs", "ae2:calculation_processor",
               (("ae2:printed_calculation_processor",), ("ae2:printed_silicon",),
                ("minecraft:redstone",), *inscriber)),
    ))
    return [rule for rule in rules if rule.output.startswith("ae2:")]


def core_grid_errors(recipes):
    errors = []
    for identifier, expected in CORE_GRIDS.items():
        row = recipes.get(identifier, {})
        pattern, keys = row.get("pattern", []), row.get("key", {})
        grid = [[keys.get(symbol) if symbol != " " else None for symbol in line] for line in pattern]
        if (row.get("type") != "minecraft:crafting_shaped" or grid != expected
                or row.get("result", {}).get("id") != identifier or row["result"].get("count", 1) != 1):
            errors.append(f"{identifier}: staged recipe differs from the documented grid or yield.")
    return errors


def recipe_rule(key, row, mods):
    if row.get("type") == "minecraft:crafting_shaped":
        # Horizon rejects uneven rows before trimming empty borders.
        pattern = row["pattern"]
        widths = {len(line.encode("utf-16-le")) // 2 for line in pattern}
        if not 1 <= len(pattern) <= 3 or widths not in ({1}, {2}, {3}):
            return None
    return ROUTES["normal_recipe"](key, row, mods)


# Expand the chosen route from finished items to raw materials. Each dependency
# comes after all its consumers so partial batches are shared across all three goals.
KIT_STEPS = {
    "ae2:drive": "ae2:network/blocks/storage_drive",
    "ae2:item_storage_cell_1k": "ae2:network/cells/item_storage_cell_1k",
    "ae2:terminal": "ae2:network/parts/terminals",
    "ae2:formation_core": "ae2:materials/formationcore",
    "ae2:annihilation_core": "ae2:materials/annihilationcore",
    "ae2:semi_dark_monitor": "ae2:network/parts/panels_semi_dark_monitor",
    "ae2:cell_component_1k": "ae2:network/cells/item_storage_components_cell_1k_part",
    # None selects the machine operation in the pinned AE2 source.
    "ae2:logic_processor": None,
    "ae2:engineering_processor": None,
    "ae2:printed_logic_processor": None,
    "ae2:printed_engineering_processor": None,
    "ae2:printed_silicon": None,
    "ae2:silicon": "ae2:smelting/silicon_from_certus_quartz_dust",
    "ae2:fluix_glass_cable": "ae2:network/cables/glass_fluix",
    "ae2:quartz_fiber": "ae2:network/parts/quartz_fiber_part",
    "ae2:quartz_glass": "ae2:decorative/quartz_glass",
    "ae2:fluix_dust": "ae2:components/fluix_dust",
    "ae2:fluix_crystal": "ae2:transform/fluix_crystals",
    "ae2:charged_certus_quartz_crystal": None,
    "ae2:certus_quartz_dust": "ae2:components/certus_quartz_dust",
    "ae2:inscriber": "ae2:network/blocks/inscribers",
    "minecraft:piston": "minecraft:piston",
}
KIT_REUSE = {"ae2:quartz_glass": 3, "ae2:fluix_crystal": 1}
KIT_TAGS = {"#minecraft:planks": "minecraft:oak_planks", "#ae2:all_certus_quartz": "ae2:certus_quartz_crystal"}


def storage_kit(recipes, tags, mods, goals):
    """Cost one direct Storage kit after Workshop power, including a new Inscriber."""
    machines = {rule.output: rule for rule in machine_rules(recipes, tags)}
    resolve = ROUTES["tag_resolver"](tags["item"])
    needed = Counter(goals)
    needed["ae2:inscriber"] += 1
    needed.subtract(KIT_REUSE)
    batches, spare = {}, {}
    reusable = {"minecraft:crafting_table", "minecraft:stonecutter", "minecraft:furnace",
                "@world/water", "ae2:charger", "ae2:crank", "ae2:inscriber", *PRESS_ITEMS}
    ticks = 0
    for item, source in KIT_STEPS.items():
        amount = needed.pop(item, 0)
        if amount <= 0:
            raise ValueError(f"Storage kit route no longer requires {item}")
        row = {}
        if source is None:
            rule, count = machines[item], 1
        else:
            row = recipes[source]
            rule = recipe_rule(source, row, mods)
            count = row["result"].get("count", 1)
            if not rule or rule.output != item or type(count) is not int or count < 1:
                raise ValueError(f"Invalid Storage kit recipe or yield for {source}")
        runs = (amount + count - 1) // count
        batches[item] = runs
        if runs * count > amount:
            spare[item] = runs * count - amount
        inputs = rule.inputs
        if row.get("type") == "minecraft:smelting":
            # The reachability model adds one furnace and a coal marker per recipe.
            # Count work ticks instead, since a single coal can smelt eight silicon.
            if inputs[-2:] != (("minecraft:furnace",), ("minecraft:coal",)):
                raise ValueError("Unexpected furnace requirements")
            duration = row.get("cookingtime", 200)
            if type(duration) is not int or duration <= 0:
                raise ValueError("Invalid Storage kit smelting time")
            ticks += duration * runs
            inputs = inputs[:-2]
        for slot in inputs:
            if len(slot) != 1:
                raise ValueError(f"Review ingredient choices for {item}")
            choice = KIT_TAGS.get(slot[0], slot[0])
            if choice.startswith("#") or choice not in resolve(slot[0]):
                raise ValueError(f"Review material tag {slot[0]} for {item}")
            if choice not in reusable:
                needed[choice] += runs
    if needed.keys() & KIT_STEPS.keys():
        raise ValueError("Storage kit dependency order changed")
    return {"carry_over": KIT_REUSE, "materials": dict(sorted(needed.items())),
            "batches": dict(reversed(batches.items())), "spares": spare, "furnace_ticks": ticks}


def audit(recipes, tags, loot, worldgen, mods):
    rules = [recipe for key, row in recipes.items() if (recipe := recipe_rule(key, row, mods))]
    if "ae2_horizon" in mods:
        rules.extend(machine_rules(recipes, tags))
    rules.extend(natural_rules(loot, worldgen))
    reachable, candidates = ROUTES["resolve_recipes"](rules, tags["item"], OVERWORLD)
    goals = {
        goal["id"]: goal["items"]
        for goal in QUESTS["goals"](QUESTS["load_catalog"]())
        if goal.get("pack", "base") in {"base", "core"} and goal.get("items")
    }
    prerequisites = (
        "ae2:meteorite_compass", "ae2:charger", "ae2:crank", "ae2:inscriber", "ae2:calculation_processor",
        "ae2:fluix_glass_cable", "ae2:blank_pattern", "ae2:pattern_encoding_terminal",
        "infinity_nexus_core:advanced_component",
    )
    kit = None
    kit_errors = []
    try:
        kit = storage_kit(recipes, tags, mods, goals["storage_kit"])
    except (ValueError, KeyError, TypeError) as error:
        kit_errors.append(f"Cannot cost the Storage kit: {error}")
    else:
        expected = json.loads((ROOT / "progression/storage-kit.json").read_bytes())
        for key, value in kit.items():
            if expected.get(key) != value:
                kit_errors.append(f"Storage kit {key} changed. Review the crafting guide.")
    milestones = {goal: all(item in reachable for item in items) for goal, items in goals.items()}
    if not milestones["storage_kit"]:
        kit_errors.append("At least one Storage kit goal item is unreachable.")
    targets = dict.fromkeys(item for items in goals.values() for item in items) | dict.fromkeys(prerequisites)
    results = {target: ROUTES["describe"](target, reachable, candidates) for target in targets}
    witnesses = {}

    def trace(item):
        if item not in witnesses:
            witnesses[item] = reachable[item]
            if reachable[item]:
                for dependency in reachable[item]["uses"]:
                    trace(dependency)

    for item, status in results.items():
        if status["reachable"]:
            trace(item)
    needed = Counter(item for row in CORE_GRIDS["infinity_core:infinity_core"] for item in row if item)
    relay_quantity = needed.pop("infinity_core:relay")
    for row in CORE_GRIDS["infinity_core:relay"]:
        for item in row:
            if item:
                needed[item] += relay_quantity
    return {
        "milestones": milestones,
        "targets": results,
        "ingredient_witnesses": dict(sorted(witnesses.items())),
        "core_grid_errors": core_grid_errors(recipes),
        "storage_kit": kit,
        "storage_kit_errors": kit_errors,
        "final_crafts_ingredients": dict(sorted(needed.items())),
        "runtime_scope": (
            "Gathering enough resources, portal and structure generation, loot drops, crystal growth, "
            "machine interactions, and milestone triggers require Survival play. The audit models reachable "
            "ingredients from the local archives, selected natural drops, and source-defined AE2 operations."
        ),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("vanilla", type=Path, help="Local Minecraft 26.4.1 Java archive")
    parser.add_argument("profile", type=Path, help="Stopped or freshly staged full Outlands profile")
    parser.add_argument("--server", action="store_true", help="Use the dedicated server layout")
    parser.add_argument("--storage-kit", action="store_true", help="Show just the Storage kit quantities and checks")
    options = parser.parse_args()
    try:
        issues = OUTLANDS["check"](options.profile, server=options.server, require_defaults=True)
        if issues:
            parser.exit(2, "Expected a reviewed full Outlands stage.\n" + "\n".join(issues) + "\n")
        world = options.profile if options.server else options.profile / "saves"
        datapacks = world / "InfinityOutlandsPlus/datapacks"
        results = audit(*read_staged(options.vanilla, sorted((options.profile / "horizon-mods").glob("*.hmod")),
                                     sorted(datapacks.glob("*.zip"))))
    except (OSError, ValueError, KeyError, TypeError, BadZipFile) as error:
        parser.exit(2, f"Could not audit Outlands recipe sources. {error}\n")
    if options.storage_kit:
        print(json.dumps({key: results[key] for key in ("storage_kit", "storage_kit_errors")}, indent=2))
        return int(bool(results["storage_kit_errors"]))
    print(json.dumps(results, indent=2))
    return int(bool(results["core_grid_errors"] or results["storage_kit_errors"])
               or not all(result["reachable"] for result in results["targets"].values()))


if __name__ == "__main__":
    raise SystemExit(main())
