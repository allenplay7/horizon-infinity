"""Compare pinned Horizon settings with factual values from the ATM10 8.8 distribution."""
import argparse
from collections import defaultdict
import configparser
import hashlib
import json
from pathlib import Path
import re
import tomllib
import zipfile


ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "database/atm-settings.json"
ATM_HASH = "3127cb3e9341358438dd8702f3a5487fe99a4194789484d3a43c35949e8483e9"
LAYERS = (
    ("base", "pack.lock.json", None),
    ("expanded", "expansion.lock.json", "mods"),
    ("frontier", "frontier.json", "packages"),
    ("outlands", "outlands.json", "packages"),
    ("field", "field-trial.json", None),
    ("native", "native.lock.json", None),
    ("next", "next-trials.json", "candidates"),
    ("harvest", "harvest.json", "packages"),
    ("automation", "automation.json", "packages"),
    ("workshop", "workshop.json", "packages"),
    ("foundry-jei", "foundry-jei.json", "packages"),
    ("content", "content.lock.json", None),
)
FILES = {
    "ae2_horizon": ("ae2-common.toml",),
    "bigreactors": ("extremereactors/common.toml",),
    "computercraft": ("computercraft-client.toml", "computercraft-server.toml"),
    "ench_desc": ("enchdesc.json",),
    "gearbox_veinminer": ("ftbultimine-server.snbt",),
    "integrateddynamics": ("integrateddynamics-common.toml",),
    "ironfurnaces_foundry": ("ironfurnaces-common.toml",),
    "jei_hzn": ("jei/jei-client.ini", "jei/blacklist.json"),
    "jei_horizon": ("jei/jei-client.ini", "jei/blacklist.json"),
    "mekanism": ("Mekanism/generators.toml", "Mekanism/world.toml",
                 "Mekanism/general.toml", "Mekanism/tiers.toml", "Mekanism/generator-storage.toml"),
    "mekanismtools": ("Mekanism/tools.toml", "Mekanism/tools-client.toml",
                      "Mekanism/tools-materials-startup.toml"),
    "mysticalagriculture": ("mysticalagriculture-common.toml",),
    "papillon_compass": ("naturescompass-common.toml", "explorerscompass-common.toml"),
    "powah": ("powah.json5",),
    "refined_storage_horizon": ("refinedstorage-common.toml",),
}
NOTES = {
    "compact_blocks": "Workshop uses a world data pack to replace 17 competing grids with stonecutter conversions. No equivalent Java config import.",
    "vaststar": "The optional pack recipe replaces nine unavailable inputs to Valor Core. This is original progression.",
    "regions_unexplored": "Optional Workshop data overlays address placement definitions and crafting conflicts. Natural biome parity remains unverified.",
    "infinity_local_world_registrations": "Generated locally from the five exact world ZIPs. Keep them enabled together.",
    "carryon": "No corresponding ATM project or config override was identified. This native pin registers no config hook.",
    "computercraft": "ATM supplies client and server settings. The Horizon pin registers no config hook. Its visible and stored computer terminal is 16 by 10 compared with ATM's 51 by 19.",
    "elevatorid": "The Workshop pin registers elevatorid-server.toml and exposes switches through its operator GUI. No corresponding ATM override was found. The Horizon default enforces matching colors.",
    "gateways": "No corresponding ATM config override was found. The Workshop pin registers no config hook. The available gateway definitions and waves are packaged content.",
    "mekanismtools": "The sampled iron and osmium paxel maximum durability values match the packaged recipe components. The Workshop pin registers no config hook for material values, gear spawn chances, or durability tooltips.",
    "mininggadgets": "ATM replaces the empty upgrade recipe via KubeJS and adds an Allthemodium nugget requirement. The Workshop recipe lacks that requirement. The port registers no config hook for this recipe.",
    "toms_storage": "No corresponding ATM project or config override was identified. The Workshop pin registers no config hook.",
    "ae2_horizon": "Channel mode matches. The sampled power, tick rate and growth settings have no verified Horizon config fields.",
    "bigreactors": "The port has no registered config hook in this pin. Reactor and turbine controls are upstream configuration only. The port's compiled Fluidizer draw matches 25 per recipe tick.",
    "rftoolsbase": "The port registers rftoolsbase-server.toml. The ATM client distribution has no matching RFTools config file, so keep the port default.",
    "rftoolsbuilder": "No corresponding ATM override or registered configuration hook was found.",
    "dimstorage": "The Harvest native registers dimstorage-server.toml. No corresponding override was found in the ATM distribution.",
    "ench_desc": "The pinned port reads only_on_books with the same enchanted-book filter as ATM. The Outlands client seed applies true to missing files. Java keybind controls are absent, and the enchanting-table tooltip hook is unavailable.",
    "enderstorage": "The Harvest native registers enderstorage.cfg. No corresponding override was found in the ATM distribution.",
    "gearbox_veinminer": "Independent alternative to FTB Ultimine. Block count has equivalent meaning. Exhaustion constants use different operations, so the ATM number cannot be copied.",
    "infinity_materials": "Original pack ore placements use one compiled data feature per material with fixed distributions. See Mekanism for the Java ore groups. These affect newly generated chunks.",
    "integrateddynamics": "Battery capacity matches the compiled port. ATM includes configurable network and machine controls with no verified native config equivalent.",
    "ironfurnaces_foundry": "Speed and energy fields are readable in the port. The same true lightupdates value suppresses active light on both implementations. Horizon emits an XP-cap option but the pinned source does not read it.",
    "jei_horizon": "The pinned WASM viewer reads the ingredient-list row and column limits as registered numeric settings. Stock clients seed missing keys. Geometry still constrains the visible grid.",
    "jei_hzn": "The native Foundry companion uses its own search and overlay settings. ATM item blacklist translation is unverified.",
    "jei_horizon": "ATM supplies client settings and an item blacklist. Porting a blacklist needs recipe-viewer support and Horizon item IDs for the entries. No such mapping was verified.",
    "mekanism": "The heat-generator fields are exposed by the native settings reader. Broader machine, tier and ore tuning has no verified config surface. Horizon ore placement is provided by Infinity Materials.",
    "mysticalagriculture": "Packaged source does not register a config hook. ATM crop and worldgen flags are recorded as comparison evidence.",
    "papillon_compass": "Independent alternative to two ATM compasses. The Java controls use different traversal algorithms and units. No portable search extent has been established.",
    "powah": "No registered config hook in this pin. Starter furnator generation and transfer differ. Its capacity and the sampled starter cell and cable values match compiled Horizon.",
    "refined_storage_horizon": "Horizon usar_energia is enabled by default. The pinned controller has a compiled 32000 FE capacity. No Horizon config fields were verified for ATM's capacity or per-device draws.",
}
SELECTED = {
    "computercraft-client.toml": ("monitor_renderer", "monitor_distance", "upload_nag_delay"),
    "computercraft-server.toml": (
        "computer_space_limit", "maximum_open_files", "execution.computer_threads",
        "peripheral.modem_range", "turtle.need_fuel", "term_sizes.computer.width", "term_sizes.computer.height",
    ),
    "Mekanism/tools.toml": ("mobGearSpawnRate.general", "mobGearSpawnRate.weapon"),
    "Mekanism/tools-client.toml": ("displayDurabilityTooltips",),
    "Mekanism/tools-materials-startup.toml": (
        "materials.iron.ironPaxelDurability", "materials.osmium.osmiumPaxelDurability",
    ),
    "ae2-common.toml": (
        "general.channels", "crafting.growthAccelerator", "powerRatios.forgeEnergy",
        "powerRatios.gridEnergyStoragePerNode", "tickRates.InscriberMin", "tickRates.InscriberMax",
    ),
    "enchdesc.json": ("enabled.value", "only_on_books.value"),
    "extremereactors/common.toml": (
        "common.general.powerProductionMultiplier", "common.general.fuelUsageMultiplier",
        "common.reactor.reactorPowerProductionMultiplier", "common.turbine.turbinePowerProductionMultiplier",
        "common.fluidizer.energyPerRecipeTick",
    ),
    "integrateddynamics-common.toml": (
        "machine.energy_battery.capacity", "machine.energy_battery.minEnergyRate",
        "machine.energy_battery.energyRateCapacityFraction",
    ),
    "jei/jei-client.ini": (
        "appearance.centerSearch", "bookmarks.addBookmarksToFrontEnabled",
        "ingredientList.drawBackground", "bookmarkList.drawBackground",
        "ingredientList.maxRows", "ingredientList.maxColumns",
        "search.modNameSearchMode", "search.tagSearchMode", "search.tooltipSearchMode",
        "search.resourceLocationSearchMode", "search.creativeTabSearchMode",
    ),
    "ironfurnaces-common.toml": ("furnaces", "misc.misc.lightupdates"),
    "Mekanism/generators.toml": (
        "heat_generator.heatGeneration", "heat_generator.heatGenerationLava",
        "heat_generator.heatGenerationNether", "heat_generator.heatGenerationFluidRate",
        "heat_generator.tankCapacity",
    ),
    "Mekanism/general.toml": ("energy_conversion.feConversionRate",),
    "Mekanism/generator-storage.toml": ("heatGenerator",),
    "Mekanism/tiers.toml": (
        *(f"energy_cubes.{tier}{field}" for tier in ("basic", "advanced", "elite", "ultimate")
          for field in ("Capacity", "Output")),
        "fluid_tanks.basicCapacity", "fluid_tanks.basicOutput",
    ),
    "Mekanism/world.toml": ("enableRegeneration", "userWorldGenVersion", "tin", "osmium", "fluorite", "uranium", "lead", "salt"),
    "mysticalagriculture-common.toml": (
        "General.inferiumDropChance", "General.infusionCrystalUses", "General.growthAcceleratorCooldown",
        "General.secondarySeedDrops", "General.seedCraftingRecipes", "World",
    ),
    "naturescompass-common.toml": ("General.allowTeleport", "General.radiusModifier", "General.maxSamples"),
    "explorerscompass-common.toml": ("General.allowTeleport", "General.maxRadius", "General.maxSamples"),
    "powah.json5": (
        "generators.furnators.capacities.starter", "generators.furnators.transfer_rates.starter",
        "generators.furnators.generation_rates.starter", "devices.energy_cells.capacities.starter",
        "devices.energy_cells.transfer_rates.starter", "devices.cables.transfer_rates.starter",
        "general.energy_per_fuel_tick", "general.energizing_range",
    ),
    "refinedstorage-common.toml": (
        "controller.energyCapacity", "diskDrive.energyUsage", "diskDrive.energyUsagePerDisk",
        "grid.energyUsage", "craftingGrid.energyUsage", "patternGrid.energyUsage",
    ),
}
COMPILED = {
    "computercraft": {"terminal_width": 16, "terminal_height": 10},
    "elevatorid": {
        "config_file": "elevatorid-server.toml", "use_xp": False, "xp_amount": 1,
        "same_color": True, "range": 384, "precision": True, "activation": 6,
        "reset_pitch_normal": False, "reset_pitch_directional": True,
    },
    "mekanismtools": {"iron_paxel_max_damage": 500, "osmium_paxel_max_damage": 2048},
    "bigreactors": {"fluidizer_energy_per_recipe_tick": 25},
    "integrateddynamics": {"battery_capacity": 1000000, "battery_rate_per_tick": 2000},
    "mekanism": {"tank_capacity_mb": 24000},
    "powah": {
        "starter_furnator_generation_per_tick": 20, "starter_furnator_capacity": 20000,
        "starter_furnator_transfer_per_tick": 80, "starter_cell_capacity": 1000000,
        "starter_cell_transfer_per_tick": 1000, "starter_cable_transfer_per_tick": 500,
    },
    "refined_storage_horizon": {"controller_capacity_fe": 32000},
}

MINING_UPGRADE_OVERRIDE = "overrides/kubejs/server_scripts/mods/Mining Gadgets/Recipes.js"


def local_json(relative):
    return json.loads((ROOT / relative).read_text(encoding="utf-8"))


def locked_packages():
    packages = defaultdict(dict)
    for label, filename, container in LAYERS:
        lock = local_json(f"pack/{filename}")
        for mod, record in (lock[container] if container else lock).items():
            packages[mod][label] = record["version"]
    catalog = local_json("database/content-catalog.json")["packages"]
    trial = local_json("tests/late-crafts.json")
    for key in trial["catalog_matches"]:
        if key in trial["pins"] and catalog[key]["sha256"] != trial["pins"][key]:
            raise ValueError(f"Unreviewed late-game data pin for {key}")
        packages[key]["late-crafts"] = catalog[key]["version"]
    registration = local_json("pack/world-registrations.json")
    packages[registration["mod_id"]]["local-companion"] = "0.1.0"
    for layer, addon in (
        ("capstone", "progression/endgame/build/infinity_workshop_capstone-0.1.0.hmod"),
        ("combined", "progression/build/infinity_expedition_harvest-0.1.0.hmod"),
        ("workshop", "integrations/materials/build/infinity_workshop-0.1.0.hmod"),
    ):
        with zipfile.ZipFile(ROOT / addon) as package:
            manifest = tomllib.loads(package.read("horizon-mod.toml").decode())
            packages[manifest["id"]][layer + "-addon"] = manifest["version"]
    for relative in (
        "integrations/materials/occultism-dust-smelting/horizon-mod.toml",
        "integrations/energy/horizon-mod.toml",
    ):
        manifest = tomllib.loads((ROOT / relative).read_text(encoding="utf-8"))
        packages[manifest["id"]]["integration"] = manifest["version"]
    return packages


def read_pin(path):
    with path.open("rb") as file:
        if hashlib.file_digest(file, "sha256").hexdigest() != ATM_HASH:
            raise ValueError("ZIP does not match the audited CurseForge file 10433859")
    return zipfile.ZipFile(path)


def extract(archive, relative):
    source = "overrides/config/" + relative
    raw = archive.read(source).decode("utf-8-sig")
    if relative.endswith(".snbt"):
        match = re.search(r"(?m)^\s*max_blocks:\s*(\d+)\b", raw)
        if not match:
            raise ValueError(f"Missing max_blocks in {source}")
        return {"costs_limits.max_blocks": int(match.group(1))}
    if relative.endswith(".toml"):
        document = tomllib.loads(raw)
    elif relative.endswith(".ini"):
        ini = configparser.ConfigParser(interpolation=None)
        ini.optionxform = str
        ini.read_string(raw)
        document = {section: {key: {"true": True, "false": False}.get(value, value)
                              for key, value in ini[section].items()} for section in ini.sections()}
        for key in ("maxRows", "maxColumns"):
            document["ingredientList"][key] = ini.getint("ingredientList", key)
    elif relative.endswith(".json5"):
        # This release's hash-pinned Powah file uses JSON plus comments and trailing commas.
        without_comments = re.sub(r"/\*[\s\S]*?\*/|//[^\n]*", "", raw)
        document = json.loads(re.sub(r",\s*([}\]])", r"\1", without_comments))
    elif relative in SELECTED:
        document = json.loads(raw)
    else:
        return {}
    values = {}
    for key in SELECTED[relative]:
        value = document
        for part in key.split("."):
            value = value[part]
        values[key] = value
    return values


def compare_source_defaults(rows):
    """Record defaults that already match without adding profile seeds."""
    def field(mod, filename, key):
        return rows[mod]["atm_values"][f"overrides/config/{filename}"][key]

    def match(mod, filename, key, horizon_key, actual, evidence, normalize=None):
        atm = field(mod, filename, key)
        expected = normalize(atm) if normalize else atm
        return {
            "atm_file": f"overrides/config/{filename}", "atm_key": key, "atm_value": atm,
            "comparable_atm_value": expected, "horizon_default": actual,
            "horizon_key": horizon_key, "matches": expected == actual, "source": evidence,
        }

    viewer = [
        ("appearance.centerSearch", "center_search", False),
        ("bookmarks.addBookmarksToFrontEnabled", "bookmarks_front", False),
        ("search.modNameSearchMode", "search_mod_name", "REQUIRE_PREFIX"),
        ("search.tagSearchMode", "search_tag", "REQUIRE_PREFIX"),
        ("search.tooltipSearchMode", "search_tooltip", "ENABLED"),
        ("search.resourceLocationSearchMode", "search_identifier", "DISABLED"),
        ("search.creativeTabSearchMode", "search_creative_tab", "DISABLED"),
    ]
    result = {"jei_hzn": [
        match("jei_hzn", "jei/jei-client.ini", key, native, default, "jei_hzn/src/model.rs")
        for key, native, default in viewer
    ]}
    for section in ("ingredientList", "bookmarkList"):
        result["jei_hzn"].append(match(
            "jei_hzn", "jei/jei-client.ini", f"{section}.drawBackground", "draw_list_background",
            False, "jei_hzn/src/ui.rs",
        ))

    mekanism = "mekanism"
    heat = "mekanism/src/mekanism-core/src/heat_generator.rs"
    tiers = "Mekanism/tiers.toml"
    # The Java config stores these values in joules. Horizon stores whole FE.
    rate = field(mekanism, "Mekanism/general.toml", "energy_conversion.feConversionRate")
    def forge_energy(joules):
        return joules / rate

    energy = [
        match(mekanism, "Mekanism/general.toml", "energy_conversion.feConversionRate",
              "joules_per_fe", 2.5, heat),
        match(mekanism, "Mekanism/generator-storage.toml", "heatGenerator",
              "heat_generator_capacity_fe", 64_000, heat, forge_energy),
        match(mekanism, "Mekanism/generators.toml", "heat_generator.tankCapacity",
              "lava_capacity_mb", 24_000, heat),
        match(mekanism, tiers, "fluid_tanks.basicCapacity", "basic_fluid_tank_capacity_mb",
              32_000, "mekanism/src/fluid_tank.rs"),
        match(mekanism, tiers, "fluid_tanks.basicOutput", "basic_fluid_tank_output_mb_per_tick",
              1_000, "mekanism/src/fluid_tank.rs"),
    ]
    for tier, capacity in (("basic", 1_600_000), ("advanced", 6_400_000),
                           ("elite", 25_600_000), ("ultimate", 102_400_000)):
        for label, native, amount in (("Capacity", "capacity_fe", capacity),
                                      ("Output", "output_fe_per_tick", capacity // 1000)):
            energy.append(match(
                mekanism, tiers, f"energy_cubes.{tier}{label}", f"{tier}_energy_cube_{native}",
                amount, "mekanism/src/cube/mod.rs", forge_energy,
            ))
    result[mekanism] = energy
    return result


def compare_data_packages():
    registry = local_json("database/content-catalog.json")["packages"]
    world_packs = local_json("pack/world-packs.json")
    entries = {}
    for mod, record in sorted(registry.items()):
        if record["status"] == "feasible":
            entries[mod] = {
                "version": record["version"], "already_in_profile": record["already_in_profile"],
                "atm_project_slugs": record["atm10"], "indirect_atm_project_slugs": record["indirect_atm10"],
                "status": "non-java-data-no-equivalent-config-import",
            }
    worlds = {
        mod: {
            "version": record["version"], "atm_project_slug": record["atm10_slug"],
            "game_match": record["target"], "source": record["source"],
            "status": "non-java-world-data-no-equivalent-config-import",
        }
        for mod, record in sorted(world_packs.items())
    }
    return entries, worlds


def structure_evidence(archive):
    """Return narrow evidence for the desert pyramid comparison."""
    original = {row["slug"]: row for row in local_json("database/atm10-original.json")["files"]}
    jars = json.loads(archive.read("overrides/config/crash_assistant/modlist.json"))
    keys = {
        "yungs-better-desert-temples-neoforge": "YungsBetterDesertTemples-1.21.1-NeoForge-4.1.5.jar",
        "towns-and-towers": "t_and_t-fabric-neoforge-1.13.11.jar",
        "explorify": "Explorify-v1.6.6.mod.jar",
    }
    terms = re.compile(r"betterdeserttemples|yungs_better_desert_temples|desert_pyramid|explorify|towns_and_towers|\bt_and_t\b", re.I)
    scoped = ("overrides/kubejs/data/", "overrides/kubejs/startup_scripts/",
              "overrides/kubejs/server_scripts/", "overrides/defaultconfigs/", "overrides/config/")
    skip = ("overrides/config/ftbquests/", "overrides/config/crash_assistant/")
    candidates = []
    for name in archive.namelist():
        if not name.startswith(scoped) or name.startswith(skip):
            continue
        if ("/loot" in name or not name.endswith((".json", ".json5", ".toml", ".snbt", ".cfg", ".js"))):
            continue
        if terms.search(name) or terms.search(archive.read(name).decode("utf-8", errors="replace")):
            candidates.append(name)
    base = "data/minecraft/tags/worldgen/biome/has_structure/desert_pyramid.json"
    return {
        "scope": "ATM10 client ZIP override scan plus separate inspection of the exact released Java archives",
        "targeted_override_candidates": sorted(candidates),
        "projects": {
            slug: {
                "curseforge_project_id": original[slug]["projectID"],
                "curseforge_file_id": original[slug]["fileID"],
                "java_jar": filename, "java_jar_sha1": jars[filename]["modrinthHash"],
                "java_version": jars[filename]["version"],
            }
            for slug, filename in keys.items()
        },
        "observations": {
            "yungs-better-desert-temples-neoforge": {
                "default_disable_vanilla_pyramids": True,
                "evidence": "ConfigGeneralNeoForge boolean default and DisableVanillaPyramidsMixin in the exact Java jar",
                "java_vanilla_biome_tag": None,
                "horizon_betterdeserttemples_0.2.4_replaces_with_empty_tag": base,
            },
            "towns-and-towers": {
                "java_and_horizon_repopulate_vanilla_tag": base,
                "plain_desert_biome": "minecraft:desert",
                "meaning": "The two Horizon data packs write replacement values to the same tag; effective values depend on loading order.",
            },
            "explorify": {
                "java_and_horizon_vanilla_biome_tag": None,
                "separate_structure_sets": ["explorify:badlands_pyramids", "explorify:desert_shrines"],
            },
        },
    }


def compare(archive):
    manifest = json.loads(archive.read("manifest.json"))
    source = {
        "atm_release": manifest["version"], "minecraft": manifest["minecraft"]["version"],
        "loaders": [loader["id"] for loader in manifest["minecraft"]["modLoaders"]],
        "projects": len(manifest["files"]), "sha256": ATM_HASH,
        "file": "https://www.curseforge.com/minecraft/modpacks/all-the-mods-10/files/10433859",
    }
    if source["atm_release"] != "8.8" or source["minecraft"] != "1.21.1":
        raise ValueError("Unexpected ATM10 manifest")
    projects = defaultdict(list)
    for row in local_json("database/compatibility.json"):
        for port in row["ports"]:
            projects[port].append(row["slug"])
    settings_index = defaultdict(list)
    for filename in ("settings.json", "expansion.json", "trial-settings.json"):
        index = local_json(f"configs/{filename}")
        for mod in index:
            settings_index[mod].append(f"configs/{filename}")
    atm_seed = local_json("configs/atm10.json")
    for mod in atm_seed["native"].keys() | atm_seed["outlands"].keys() | atm_seed["stock_client_mod_data"].keys():
        settings_index[mod].append("configs/atm10.json")
    packages = locked_packages()
    rows = {}
    for mod, versions in sorted(packages.items()):
        inputs = FILES.get(mod, ())
        originals = sorted(set(projects[mod]))
        status = "selected-values-compared" if inputs else "no-pack-override-observed"
        if inputs and not any(name in SELECTED or name.endswith(".snbt") for name in inputs):
            status = "override-present-without-verified-mapping"
        if not originals and not inputs:
            status = "no-mapped-atm-project"
        if mod.startswith("infinity_"):
            status = "original-pack-content"
        rows[mod] = {
            "versions": versions, "atm_project_slugs": originals,
            "status": status, "horizon_config_catalogs": settings_index[mod],
            "atm_values": {"overrides/config/" + name: extract(archive, name) for name in inputs},
        }
        if mod in NOTES:
            rows[mod]["note"] = NOTES[mod]
        if mod in COMPILED:
            rows[mod]["horizon_compiled_sample"] = COMPILED[mod]
        if mod == "mininggadgets":
            script = archive.read(MINING_UPGRADE_OVERRIDE).decode("utf-8-sig")
            if not all(marker in script for marker in ("mininggadgets:upgrade_empty", "#c:nuggets/allthemodium")):
                raise ValueError("Missing audited Mining Gadgets recipe override")
            rows[mod]["status"] = "scripted-recipe-override-observed"
            rows[mod]["atm_scripted_recipe"] = {
                "source": MINING_UPGRADE_OVERRIDE,
                "recipe": "mininggadgets:upgrade_empty",
                "required_atm_ingredient": "#c:nuggets/allthemodium",
            }
    def value(mod, source_file, field):
        return rows[mod]["atm_values"][f"overrides/config/{source_file}"][field]
    settings = [
        ("jei_horizon", "jei/jei-client.ini", "ingredientList.maxRows", "horizon-mods/.horizon-mod-data/jei_horizon/max_rows", "max_rows", "adopt-for-new-stock-client"),
        ("jei_horizon", "jei/jei-client.ini", "ingredientList.maxColumns", "horizon-mods/.horizon-mod-data/jei_horizon/max_columns", "max_columns", "adopt-for-new-stock-client"),
        ("ench_desc", "enchdesc.json", "only_on_books.value", "ench_desc.json", "only_on_books.value", "adopt-for-new-outlands-profiles"),
        ("ench_desc", "enchdesc.json", "enabled.value", "ench_desc.json", "enabled.value", "matches-port-default"),
        ("ae2_horizon", "ae2-common.toml", "general.channels", "ae2_horizon/channels.txt", "channels", "matches-port-default"),
        ("gearbox_veinminer", "ftbultimine-server.snbt", "costs_limits.max_blocks", "gearbox_veinminer-common.toml", "max_blocks", "adopt-for-new-profiles"),
        ("ironfurnaces_foundry", "ironfurnaces-common.toml", "misc.misc.lightupdates", "ironfurnaces_foundry.json", "misc.lightupdates", "adopt-for-new-profiles"),
        ("mekanism", "Mekanism/generators.toml", "heat_generator.heatGeneration", "mekanism/heat-generator.json", "heatGeneration", "adopt-for-new-profiles"),
        ("mekanism", "Mekanism/generators.toml", "heat_generator.heatGenerationLava", "mekanism/heat-generator.json", "heatGenerationLava", "matches-port-default"),
        ("mekanism", "Mekanism/generators.toml", "heat_generator.heatGenerationNether", "mekanism/heat-generator.json", "heatGenerationNether", "matches-port-default"),
        ("mekanism", "Mekanism/generators.toml", "heat_generator.heatGenerationFluidRate", "mekanism/heat-generator.json", "heatGenerationFluidRate", "matches-port-default"),
    ]
    actions = [
        {"mod": mod, "atm_file": f"overrides/config/{java}", "atm_key": key, "value": value(mod, java, key),
         "horizon_file": native, "horizon_key": field, "classification": classification}
        for mod, java, key, native, field, classification in settings
    ]
    data, worlds = compare_data_packages()
    for mod, defaults in compare_source_defaults(rows).items():
        rows[mod]["verified_source_defaults"] = defaults
    return {
        "source": source, "coverage": len(rows), "supported_mappings": actions, "packages": rows,
        "feasible_registry_data": data, "world_data_packs": worlds,
        "desert_pyramid_evidence": structure_evidence(archive),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("zip", type=Path, help="ATM10 8.8 CurseForge client ZIP, file 10433859")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write", action="store_true", help="Write the audited database")
    mode.add_argument("--check", action="store_true", help="Check the committed database against the ZIP")
    args = parser.parse_args()
    try:
        with read_pin(args.zip) as archive:
            result = compare(archive)
        document = json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
        if args.write:
            REPORT.write_text(document, encoding="utf-8", newline="\n")
        elif REPORT.read_text(encoding="utf-8") != document:
            parser.exit(1, "ATM settings report differs. Regenerate with --write.\n")
    except (OSError, ValueError, KeyError, zipfile.BadZipFile) as exc:
        parser.exit(1, f"ATM settings comparison failed: {exc}\n")
    print(
        f"ATM10 {result['source']['atm_release']}: {result['coverage']} locked Horizon packages, "
        f"{len(result['feasible_registry_data'])} feasible data entries, "
        f"{len(result['world_data_packs'])} world data packs"
    )


if __name__ == "__main__":
    main()
