"""Generate a portable configuration index for the locked Workshop-era packages."""
import argparse
from collections import Counter
import json
from copy import deepcopy
from pathlib import Path
import runpy


ROOT = Path(__file__).resolve().parents[1]
ATM = runpy.run_path(str(ROOT / "tools/compare-atm-settings.py"))
DATABASE = ROOT / "database/workshop-config-index.json"
GUIDE = ROOT / "docs/workshop-config-index.md"
PRESERVE = "Keep existing settings, per-player preferences and save data. Validate changes on a copy."
DATA = "Keep the same enabled packs and load order. Test worldgen changes in new chunks."
FILE_CATALOGS = (("settings", "base"), ("expansion", "expanded"))

# Narrow settings-surface observations from the exact Workshop/Harvest sources
# and the Outlands audit. These are references, never installer inputs.
READERS = {
    ("dimstorage", "0.2.37"): ("TOML file", "dimstorage-server.toml", "server registration",
                              "src/support.rs and src/runtime.rs",
                              {"DimTablet.allow_list": [f"minecraft:{item}" for item in (
                                  "dirt", "gravel", "cobblestone", "granite", "diorite", "andesite",
                                  "sand", "sandstone", "netherrack", "end_stone")]},
                              "The tablet collection allow list is read from the registered TOML."),
    ("enderstorage", "0.2.26"): ("key/value text", "enderstorage.cfg", "common registration",
                                 "src/support.rs", {"anarchyMode": False, "personalItem": "minecraft:diamond",
                                                    "item_storage_size": 1},
                                 "Capacity is read at startup. Keep world storage before changing capacity."),
    ("rftoolsbase", "0.2.34"): ("TOML file", "rftoolsbase-server.toml", "server registration",
                               "src/lib.rs and src/runtime.rs",
                               {"infuser.maxInfuse": 256, "infuser.usePerTick": 600,
                                "infuser.infuserMaxRF": 60000, "infuser.infuserRFPerTick": 600},
                               "The native config-loading reader uses the four Infuser fields."),
    ("elevatorid", "0.2.19"): ("TOML file and operator GUI", "elevatorid-server.toml",
                               "server registration", "src/arrival.rs and src/support.rs",
                               {"use_xp": False, "xp_amount": 1, "same_color": True, "range": 384,
                                "precision": True, "activation": 6, "reset_pitch_normal": False,
                                "reset_pitch_directional": True},
                               "Keep the saved ride settings. The operator GUI offers a subset of ranges."),
    ("jei_hzn", "0.10.12+foundry.17"): ("client mod-data and in-game options", None, "client",
                                      "src/ui.rs and src/model.rs", {},
                                      "The client uses per-mod data file settings.txt. Keep settings and bookmarks."),
    ("item_scroller", "0.5.1"): ("text rules", "item_scroller/rules.txt", "client",
                                 "src/rules.rs", {}, "Preserve existing user sorting and refill rules."),
    ("nismos_better_double_doors", "1.0.1"): ("per-mod data and command", None, "host",
                                            "src/lib.rs", {},
                                            "The port uses pairing.txt in its own data directory. Keep player state."),
}
# Checked settings registrations. Empty samples record a confirmed interface
# whose field-by-field defaults have not been cataloged here.
HOST_SETTINGS = {
    ("appleskin_plus", "2.0.1"): ("src/lib.rs", {}, "Food tooltip and HUD controls."),
    ("blockmeter", "0.1.0"): (
        "src/lib.rs", {"delete_on_disable": True, "show_when_disabled": False, "reach": 50.0},
        "Measurement visibility and reach controls."),
    ("gearbox_waila", "0.1.2"): ("src/config.rs", {}, "Overlay toggles and ranges."),
    ("inventory_hud_next", "1.0.0"): ("src/lib.rs", {}, "HUD layer toggles, positions and formats."),
    ("jei_horizon", "0.5.0"): ("src/config.rs", {"max_rows": 16, "max_columns": 9}, "WASM viewer settings. Keep bookmarks and hidden-item data."),
    ("papillon_combat", "1.1.0"): ("src/lib.rs", {"body": True, "hand": True}, "Two verified animation defaults."),
    ("shulkerboxtooltip_hzn", "1.0.3"): ("src/glue.rs", {}, "Tooltip toggles, ranges and colors."),
    ("snaplook", "0.1.1"): ("src/lib.rs", {}, "Camera controls through Horizon settings."),
    ("totemcounter", "1.1.8"): ("src/lib.rs", {"counter_enabled": True, "separator": True},
                               "Display and counter controls."),
    ("zoom", "3.0.5"): ("src/lib.rs", {"smooth": True, "sensitivity": True}, "Zoom behavior controls."),
}
NO_READER = {
    "bigreactors": "0.2.38", "carryon": "0.3.2", "computercraft": "0.2.88", "gateways": "0.2.37",
    "integrateddynamics": "0.2.49", "mekanismtools": "0.2.9", "mininggadgets": "0.2.25",
    "mysticalagriculture": "0.2.46", "powah": "0.2.78", "rftoolsbuilder": "0.2.39", "toms_storage": "0.4.1",
}
# Checked packaged sources. Absence describes the package reader, not every
# in-game setting, Horizon preference or saved state.
SOURCE_AUDITS = {
    ("clickthrough", "0.3.1"): ("src/lib.rs", "Click-through behavior has no package settings reader."),
    ("clumps", "26.3.2"): ("src/lib.rs", "Orb behavior is fixed in this port."),
    ("craftingpad", "0.4.1"): ("src/lib.rs", "The carried crafting menu is an in-game interaction."),
    ("durabilityviewer", "1.13.1"): ("src/lib.rs", "The HUD port does not register a profile configuration reader."),
    ("expandeddelight", "0.6.2"): ("src/lib.rs and src/layers.rs", "Content and compatibility data define behavior."),
    ("farmersdelight", "0.5.6"): ("src/lib.rs and src/layers.rs", "Cooking and other controls are in-world menus."),
    ("infinity_nexus_core", "1.0.1"): ("src/lib.rs, src/energy.rs and src/handler.rs",
                                      "Library helpers accept parameters from their callers."),
    ("radiantgear", "0.4.2"): ("src/lib.rs", "Lighting uses Horizon Extras and the Trinkets attachment."),
    ("storagedelight", "0.2.7"): ("src/lib.rs", "Contents live in ordinary in-world containers."),
}
WORLD_ADAPTERS = {
    "illager-warship": ("tools/stage-warship.py", "illager-warship-local.zip"),
    "hellish-trials": ("tools/build-nether-trials-local.py", "nether-trials-local.zip"),
}
IN_WORLD = {
    ("functionalstorage", "0.2.31"): ("src/support.rs", "Drawer linking, locks and upgrades are stored per block."),
    ("librarian_filter", "0.1.0"): ("src/lib.rs and src/commands.rs", "Signs and commands select a villager trade."),
    ("xnet", "0.2.51"): ("src/lib.rs and src/network.rs", "Controller menus edit the network state, not profile settings."),
}
NON_READ_FIELDS = {"ironfurnaces_foundry": ["furnaces.recipeMaxXPLevel", "general.show_errors"]}


def load(path):
    return json.loads((ROOT / path).read_bytes())


def extra_reader(mod, version):
    row = READERS.get((mod, version))
    if row is None:
        host = HOST_SETTINGS.get((mod, version))
        if host is None:
            return None
        source, defaults, note = host
        return {"kind": "Horizon mod settings", "file": None, "scope": "client",
                "evidence": source, "reader_defaults": defaults, "migration": note}
    kind, path, scope, source, defaults, limit = row
    reader = {"kind": kind, "file": path, "scope": scope, "evidence": source,
              "reader_defaults": defaults, "migration": limit}
    if path is None:
        reader["mod_data_file"] = {"jei_hzn": "settings.txt",
                                   "nismos_better_double_doors": "pairing.txt"}[mod]
    return reader


def catalog_reader(catalog, record):
    path = record.get("file")
    scope = record.get("scope")
    if path:
        reader = f"{Path(path).suffix.lstrip('.').upper()} file"
    else:
        reader = "Horizon mod settings"
    return {
        "kind": reader, "file": path, "scope": scope,
        "catalog_defaults": record.get("defaults", {}),
        "evidence": record.get("evidence", f"configs/{catalog}.json"),
    }


def configuration_index():
    observed = load("database/atm-settings.json")
    packages = ATM["locked_packages"]()
    locks = {}
    for label, filename, container in ATM["LAYERS"]:
        lock = load("pack/" + filename)
        for mod, pin in (lock[container] if container else lock).items():
            locks[label, mod] = pin
    worlds = load("pack/world-packs.json")
    for key, pin in worlds.items():
        packages[f"datapack:{key}"] = {"world": pin["version"]}
    for key, pin in load("pack/supplements.json")["packs"].items():
        packages.setdefault(f"datapack:{key}", {})["supplement:" + pin["status"]] = pin["version"]

    extras = load("pack/client-extras.json")["packages"]
    for mod, pin in extras.items():
        packages[mod]["optional-client-extra"] = pin["version"]
    materials = runpy.run_path(str(ROOT / "integrations/materials/build-materials.py"))
    material_version = materials["ATM_VERSION"]
    packages[materials["ID"]]["optional-atm-ore-variant"] = material_version
    survey = load("tests/workshop-ore-survey.json")
    adapters = {}
    for slug, metadata in load("configs/mapping.json").items():
        if slug in WORLD_ADAPTERS:
            record = metadata["local_adapter"]
            generator, file = WORLD_ADAPTERS[slug]
            adapters[f"datapack:{slug}"] = {**record, "generator": generator, "file": file}
            packages[f"datapack:{slug}"] = {"local-atm-adapter": record["version"]}

    catalogs = {name: load(f"configs/{name}.json") for name, _ in FILE_CATALOGS}
    trial = load("configs/trial-settings.json")
    atm_seed = load("configs/atm10.json")
    hud = load("configs/outlands-hud.json")
    rows = {}
    for mod, versions in sorted(packages.items()):
        atm_row = observed["packages"].get(mod, {})
        record = {}
        for version in sorted(set(versions.values())):
            layers = sorted(layer for layer in versions if versions[layer] == version)
            reviewed = atm_row.get("versions", {})
            matches_review = version in reviewed.values()
            reader = []
            seeds = []
            migration = PRESERVE
            data_only = mod.startswith("datapack:") or any(
                layer in {"content", "integration", "late-crafts", "local-companion", "optional-atm-ore-variant"} or layer.endswith("-addon")
                or locks.get((layer, mod), {}).get("kind") in {"data", "content"}
                for layer in layers)
            fixed = NO_READER.get(mod) == version
            for name, baseline in FILE_CATALOGS:
                base_record = catalogs[name].get(mod)
                if base_record is None or versions.get(baseline) != version:
                    continue
                migration = base_record.get("migration", migration)
                scope = base_record.get("scope")
                if base_record.get("file") or scope == "Horizon mod settings":
                    reader.append(catalog_reader(name, base_record))
                if base_record.get("file"):
                    seeds.append({"profile": baseline, "file": base_record["file"],
                                  "overrides": base_record.get("recommended", {}),
                                  "policy": "seed-if-missing", "source": f"configs/{name}.json"})
            trial_record = trial.get(mod, {})
            if trial_record.get("version") == version:
                for surface in trial_record["settings"]:
                    reader.append({**surface, "evidence": trial_record["evidence"]})
                fixed |= not trial_record["settings"] and not data_only
                migration = trial_record["migration"]
            if extra := extra_reader(mod, version):
                reader.append(extra)
                migration = extra["migration"]
            if "optional-client-extra" in layers:
                settings = extras[mod]["settings"]
                files = settings.get("files", [])
                reader.append({
                    "kind": "JSON files and client options" if files else "Horizon mod settings",
                    "scope": "client", "file": None,
                    "config_files": files,
                    "menus": settings["menu"], "available": settings["available"],
                    "reader_defaults": settings.get("defaults", settings.get("sample_defaults", {})),
                    "defaults_are_sample": "sample_defaults" in settings,
                    "evidence": settings["source"],
                    "migration": settings.get("note", "Keep the client preferences when updating the optional extra."),
                })
            if world := IN_WORLD.get((mod, version)):
                reader.append({"kind": "in-world controls", "scope": "saved world", "file": None,
                               "evidence": world[0], "migration": world[1]})
            audit = SOURCE_AUDITS.get((mod, version))
            fixed |= audit is not None
            for profile in ("native", "outlands"):
                if mod in atm_seed[profile] and (profile == "native" and trial_record.get("version") == version
                                                 or profile == "outlands" and versions.get("base") == version):
                    seeds.append({"profile": profile, "file": reader[0]["file"], "policy": "seed-if-missing",
                                  "overrides": atm_seed[profile][mod], "source": "configs/atm10.json"})
            if mod in hud:
                files = {"chunkmap": "chunkmap-common.toml", "betterpingdisplay": "betterpingdisplay-client.toml",
                         "blockmeter": "horizon-mods.txt"}
                location = ({"file": files[mod]} if mod in files else
                            {"directory": f"horizon-mods/.horizon-mod-data/{mod}"})
                seeds.append({"profile": "outlands", **location, "policy": "seed-if-missing",
                              "overrides": hud[mod], "source": "configs/outlands-hud.json"})
            if mod in atm_seed["stock_client_mod_data"] and versions.get("base") == version:
                seeds.append({
                    "profile": "stock-client", "directory": f"horizon-mods/.horizon-mod-data/{mod}",
                    "policy": "seed-each-key-if-missing", "overrides": atm_seed["stock_client_mod_data"][mod],
                    "source": "configs/atm10.json",
                })
            status = "reader-recorded" if reader else "data-defined" if data_only else "fixed-reviewed" if fixed else "unknown"
            if status == "data-defined":
                migration = DATA
            record[version] = {
                "layers": layers, "status": status, "readers": reader, "seeds": seeds,
                "migration": migration,
            }
            if audit:
                record[version]["source_review"] = dict(zip(("evidence", "observation"), audit, strict=True))
            if mod in adapters:
                record[version]["local_generation"] = {
                    **adapters[mod], "payload": "converted structure templates and world data",
                    "scope": "disposable world; output remains local",
                }
            if mod == materials["ID"] and version == material_version:
                record[version]["local_generation"] = {
                    "generator": "tools/align-ores.py", "sha256": survey["materials_sha256"],
                    "scope": "optional fresh-world ore trial", "payload": "generated ore placement data",
                    "replaces_version": versions["content"],
                }
                record[version]["migration"] = "Pair this Materials variant with its Capstone dependency variant before first world start."
            if mod == "infinity_workshop_capstone":
                record[version]["local_variant"] = {
                    "generator": "tools/align-ores.py", "sha256": survey["capstone_sha256"],
                    "scope": "optional fresh-world ore trial",
                    "changed_manifest_dependency": {materials["ID"]: "=" + material_version},
                    "change": "Manifest dependency only. The Capstone item, recipe and advancements are identical.",
                }
            if matches_review:
                record[version]["atm_comparison"] = {
                    key: atm_row[key] for key in ("status", "note", "horizon_compiled_sample",
                                                  "verified_source_defaults") if key in atm_row
                }
            if mod in NON_READ_FIELDS and trial_record.get("version") == version:
                record[version]["emitted_without_verified_reader"] = NON_READ_FIELDS[mod]
        if mod in ("ae2_horizon", "jei_hzn"):
            # Only the complete Workshop profile uses the reviewed terminal fixes.
            terminal = load("pack/workshop-terminal.json")
            key = "ae2" if mod == "ae2_horizon" else "jei"
            pin = terminal[key]
            prior, = record
            variant = deepcopy(record[prior])
            variant["layers"] = ["workshop-terminal"]
            variant["local_variant"] = {
                "generator": "tools/workshop-terminal.py", "replaces_version": prior,
                "scope": "Full Workshop only", "pin": "pack/workshop-terminal.json",
                "change": ("Batch localized names and start the recipe index on first terminal use, outside level ticks." if key == "ae2"
                           else "Allow recipe transfer to wired and wireless crafting terminals and wired pattern terminals."),
            }
            variant["migration"] = "Keep existing settings and bookmarks. Repair the client and server together."
            record[pin["version"]] = variant
        if mod == "durabilityviewer":
            pin = load("pack/tool-wear.json")
            prior, = record
            variant = deepcopy(record[prior])
            variant["layers"] = ["tool-wear"]
            variant["local_variant"] = {
                "generator": "tools/tool-wear.py", "replaces_version": prior,
                "scope": "Full Outlands and Workshop clients", "pin": "pack/tool-wear.json",
                "change": "Use client equipment to warn at ten remaining uses or fewer.",
            }
            variant["migration"] = "The warning uses no profile settings. Inventory HUD Next stays independent."
            record[pin["version"]] = variant
        rows[mod] = record
    totals = Counter(record["status"] for versions in rows.values() for record in versions.values())
    return {"schema": 1, "packages": rows,
            "summary": {"package_ids": len(rows), "version_rows": sum(totals.values()), "statuses": dict(totals)}}


def render_guide(index):
    summary = index["summary"]
    status = summary["statuses"]
    lines = [
        "# Workshop configuration index", "",
        f"The index covers **{summary['package_ids']} package IDs** and **{summary['version_rows']} locked version rows** "
        "from the staged registry and native layers, client extras, local add-ons and world data. "
        "The index also includes reviewed supplement pins and generated variants. A row does not imply that every package loads together.", "",
        f"**{status.get('reader-recorded', 0)}** rows have a cataloged reader or settings interface, "
        f"**{status.get('data-defined', 0)}** are data-defined, **{status.get('fixed-reviewed', 0)}** have reviewed fixed behavior, "
        f"and **{status.get('unknown', 0)}** still lack a verified configuration inventory.", "",
        "[Per-package JSON index](../database/workshop-config-index.json) · [Existing settings guide](settings.md) · "
        "[ATM10 comparison](atm-settings.md)", "",
        "## Explicit pack seeds", "",
        "| Package | Profile | Setting | Value |", "| --- | --- | --- | --- |",
    ]
    for mod, versions in index["packages"].items():
        for row in versions.values():
            for seed in row["seeds"]:
                for key, value in seed["overrides"].items():
                    lines.append(f"| `{mod}` | {seed['profile']} | `{key}` | `{json.dumps(value)}` |")
    lines += ["", "These are first-run seeds. Existing profiles keep their files. The Gearbox max-blocks seed "
              "already equals the declared port default. Other files can be seeded using their catalog defaults.", "",
              "Use server settings on the host. A registered server setting can come from a world's `serverconfig/` "
              "before the profile's `config/`. Preserve client preferences, mod data and world state on upgrade. "
              "A null file can indicate a controls page, environment switch, in-game item or per-mod data location.", "",
              "## Files worth preserving in Workshop", "",
              "- ElevatorID and RFTools Base have dedicated registered server TOML files. Preserve the elevator ride "
              "switches and Machine Infuser settings when moving the host.",
              "- DimStorage's tablet collection list belongs to `dimstorage-server.toml`. EnderStorage's "
              "`enderstorage.cfg` includes a startup-only slot count. Keep both mods' save data with their settings.",
              "- Native JEI keeps `settings.txt` in its per-mod data; retain bookmarks there too. Item Scroller reads a "
              "client rules file, and Better Double Doors stores pairing in its mod data. Neither has an ATM setting to copy.", "",
              "## Included client extras and locally generated data", "",
              "- FPS Overlay and Smooth Swapping expose their controls in Options > Mods. Particle Rain has an editor "
              "and two profile config JSON files. The index records the locked source defaults or explicitly labeled samples. "
              "FPS Overlay starts at bottom left with the Outlands bottom-right minimap. Existing choices take priority.", "",
              "- The Illager Warship and Nether Trials adapters generate world ZIPs for both full installs from pinned Java archives. "
              "The structure templates and other world data are payload, with no profile config reader or public package.", "",
              "- The full Workshop install generates Materials `0.1.1-atm8.8`. Its matching Capstone keeps version "
              "`0.1.0` with a different archive hash. Only the Materials dependency changes in its manifest. "
              "Keep the original and trial versions separate.", "",
              "Compiled defaults and ATM comparisons are recorded separately from editable fields. An unknown row "
              "means the file or reader was not confirmed for that version. Treat such rows, including conflicting "
              "or excluded supplement pins, as an inventory for follow-up.", "",
              "Regenerate with `python tools/generate-workshop-config-index.py`. Check for stale output with "
              "`python tools/generate-workshop-config-index.py --check`.", ""]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    index = configuration_index()
    outputs = {
        DATABASE: json.dumps(index, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
        GUIDE: render_guide(index),
    }
    for path, content in outputs.items():
        encoded = content.encode("utf-8")
        if args.check:
            if not path.is_file() or path.read_bytes() != encoded:
                parser.exit(1, f"{path.name} is stale. Regenerate the Workshop configuration index.\n")
        else:
            path.write_bytes(encoded)
    print(json.dumps(index["summary"], sort_keys=True))


if __name__ == "__main__":
    main()
