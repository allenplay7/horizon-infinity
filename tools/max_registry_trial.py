"""Reproduce the private 119.8.20–119.8.39 registration trials from reviewed Max archives.

This writes only a pack manifest and reviewed overrides. Local or unpublished
mod archives are never added to the pack. No network or launcher access.
"""
import argparse
from copy import copy, deepcopy
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
import runpy
import tomllib
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo


ROOT = Path(__file__).resolve().parents[1]
PLAN = runpy.run_path(str(ROOT / "tools/max_registry_plan.py"))
TAB = PLAN["TAB"]
MANIFEST = PLAN["MANIFEST"]
require = PLAN["require"]
TRIAL = json.loads((ROOT / "registry/max-submission.json").read_bytes())
INSCRIBER = json.loads((ROOT / "registry/max-inscriber-trial.json").read_bytes())
ZOOM = {
    "version": "0.1.0-experimental.119.8.24",
    "sha256": "f8bbb03928d9633c7f5d3e0b3945f3865cba54e6cb6b185c62cbf06e84c5b4a6",
    "parent_sha256": "05f5e61d8004e997fcab3a1c4b493001f885fb1671a139bbea168e06853a8970",
    "zoom": {
        "kind": "mod",
        "version": "3.1.0",
        "sha256": "25dc3941c5e3b4c4649ae823732d5b8fbb7958e99e7de8c9cb0035d53e1a5b2a",
    },
}
JADE = {
    "version": "0.1.0-experimental.119.8.25",
    "sha256": "16caefc930399e7dfed8628209a62290321327f9ebaf03d5f2afcb9e6d7b3caa",
    "parent_sha256": ZOOM["sha256"],
}
JADE_SCALE = "overrides/horizon-mods/.horizon-mod-data/jade_horizon/scale"
QUEST_ATLAS = json.loads((ROOT / "registry/max-quest-atlas-trial.json").read_bytes())
ATLAS_RESOURCES = json.loads((ROOT / "registry/max-atlas-resources-trial.json").read_bytes())
ATLAS_DROPS = json.loads((ROOT / "registry/max-atlas-drops-trial.json").read_bytes())
ATLAS_STORAGE = json.loads((ROOT / "registry/max-atlas-storage-trial.json").read_bytes())
ATLAS_TERMINAL = json.loads((ROOT / "registry/max-atlas-terminal-trial.json").read_bytes())
AE2 = "ae2_horizon"
WORLD_REGISTRATIONS = "infinity_local_world_registrations"
ATLAS_TRAIL_VERSION = "0.1.0-experimental.119.8.33"
ATLAS_TRAIL_PROVIDER_VERSION = "0.1.13"
ATLAS_TRAIL_LOCK = ROOT / "registry/max-atlas-trail-trial.json"
AE2_FUEL_VERSION = "0.1.0-experimental.119.8.34"
AE2_FUEL_MOD_VERSION = "0.8.7-preview.13.5"
AE2_FUEL_LOCK = ROOT / "registry/max-ae2-fuel-trial.json"
XNET_ITEMS_VERSION = "0.1.0-experimental.119.8.35"
XNET_ITEMS_LOCK = ROOT / "registry/max-xnet-items-trial.json"
OCCULTISM_ART_VERSION = "0.1.0-experimental.119.8.36"
OCCULTISM_ART_LOCK = ROOT / "registry/max-occultism-art-trial.json"
OCCULTISM = "occultism_horizon"
OCCULTISM_DUSTS = "infinity_occultism_dusts"
OCCULTISM_ART_SHA = "b7fc4c3aa5a712c37d73c646a5df260d602746e24676caf354d01a272782fd3d"
OCCULTISM_ART_SIZE = 2139596
ATLAS_RITUAL_VERSION = "0.1.0-experimental.119.8.37"
ATLAS_RITUAL_PROVIDER_VERSION = "0.1.14"
ATLAS_RITUAL_LOCK = ROOT / "registry/max-atlas-ritual-trial.json"
ATLAS_CRUSHER_VERSION = "0.1.0-experimental.119.8.38"
ATLAS_CRUSHER_PROVIDER_VERSION = "0.1.15"
ATLAS_CRUSHER_LOCK = ROOT / "registry/max-atlas-crusher-trial.json"
ATLAS_COOP_VERSION = "0.1.0-experimental.119.8.39"
ATLAS_COOP_PROVIDER_VERSION = "0.1.16"
ATLAS_COOP_LOCK = ROOT / "registry/max-atlas-coop-trial.json"
XNET_OVERRIDE = "overrides/resourcepacks/infinity-xnet.zip"
AE2_FUEL_BARRELS = (
    "16k_crafting_storage", "1k_crafting_storage", "256k_crafting_storage", "4k_crafting_storage",
    "64k_crafting_storage", "crafting_accelerator", "crafting_monitor", "crafting_unit", "interface", "pattern_provider",
)
AE2_FUEL_STICKS = (
    "certus_quartz_cutting_knife", "certus_quartz_wrench", "charged_staff", "entropy_manipulator",
    "nether_quartz_cutting_knife", "nether_quartz_wrench", "network_tool",
)
AE2_FUEL_MEMBERS = {
    f"data/ae2/horizon/block/{name}.json": "minecraft:barrel" for name in AE2_FUEL_BARRELS
} | {
    f"data/ae2/horizon/item/{name}.json": "minecraft:stick" for name in AE2_FUEL_STICKS
}


def pins(trial=TRIAL):
    require(trial["parent"] == "apiary" and trial["parent_sha256"] == TAB["metadata"]("apiary")["sha256"],
            "Unrecognized parent archive")
    base = TAB["pins"]("apiary")
    patch = trial["replace"]
    require(len(patch) == 21 and patch.keys() <= base.keys(), "Unexpected replacement set")
    for key, change in patch.items():
        require(change["kind"] == base[key]["kind"] and change["sha256"] != base[key]["sha256"]
                and PLAN["SHA"].fullmatch(change["sha256"]), f"Invalid change: {key}")
    result = base | patch
    require(all(row["version"] and "+" not in row["version"] for row in result.values()),
            "Unsupported registry build suffix")
    sources = trial["changed_native_sources"]
    require(len(sources) == 5 and sources.keys() == {k for k, p in patch.items() if p["kind"] == "native-mod"},
            "Missing or extra native source digests")
    original = TAB["native_sources"]("apiary")
    require(all(PLAN["SHA"].fullmatch(digest) and digest != original[k] for k, digest in sources.items()),
            "Changed native source must be reviewed independently")
    return result


def aligned_pins():
    result = pins()
    guests = TRIAL["aligned"]["wasm"]
    require(set(guests) == {"chunkmap", "durabilityviewer", "infinity_nexus_core",
                            "infinity_nexus_miner", "refined_storage_horizon"},
            "Unexpected WASM replacement set")
    for key, row in guests.items():
        require(result[key]["kind"] == "mod" and row["sha256"] != result[key]["sha256"]
                and PLAN["SHA"].fullmatch(row["sha256"]) and row["uses"] > 0
                and re.fullmatch("[0-9a-f]{128}", row["wasm_sha512"]), f"Invalid rebuild: {key}")
        result[key] = dict(result[key], sha256=row["sha256"])
    return result


def panel_pins(pair=None):
    """The new Miner needs the rebuilt Core even though its version did not change."""
    pair = TRIAL["panels"]["wasm"] if pair is None else pair
    result = aligned_pins()
    core, miner = "infinity_nexus_core", "infinity_nexus_miner"
    require(set(pair) == {core, miner}, "Install the matching Core and Miner together")
    require(pair[miner]["linked_core"] == pair[core]["wasm_sha512"], "Miner targets a different Core")
    for key, version in ((core, result[core]["version"]), (miner, "1.0.5")):
        row = pair[key]
        require(row["version"] == version and PLAN["SHA"].fullmatch(row["sha256"])
                and row["sha256"] != result[key]["sha256"]
                and re.fullmatch("[0-9a-f]{128}", row["wasm_sha512"])
                and row["wasm_sha512"] != TRIAL["aligned"]["wasm"][key]["wasm_sha512"]
                and row["uses"] > 0, f"Invalid panel rebuild: {key}")
        result[key] = dict(result[key], sha256=row["sha256"], version=version)
    return result


def inscriber_pins():
    result = panel_pins()
    key = "jei_hzn"
    parent = result[key]
    candidate = INSCRIBER["jei"]
    previous_source = TRIAL["changed_native_sources"][key]
    require(INSCRIBER["parent_sha256"] == TRIAL["panels"]["sha256"]
            and parent["kind"] == "native-mod" and parent["version"] == "0.10.15"
            and candidate["version"] == "0.10.16"
            and PLAN["SHA"].fullmatch(candidate["sha256"]) and candidate["sha256"] != parent["sha256"]
            and PLAN["SHA"].fullmatch(candidate["source_sha256"])
            and candidate["source_sha256"] != previous_source, "Invalid Inscriber trial lock")
    result[key] = dict(parent, version=candidate["version"], sha256=candidate["sha256"])
    return result


def inscriber_sources():
    return (TAB["native_sources"]("apiary") | TRIAL["changed_native_sources"]
            | {"jei_hzn": INSCRIBER["jei"]["source_sha256"]})


def zoom_pins():
    result = inscriber_pins()
    require(ZOOM["parent_sha256"] == INSCRIBER["sha256"] and result["zoom"] == {
        "kind": "mod",
        "version": "3.0.5",
        "sha256": "f56b90e6af96e0b79fda53ffe61d7b3da4b2ff702120abd45162c70184eb452e",
    }, "Invalid Zoom trial parent")
    return result | {"zoom": dict(ZOOM["zoom"])}


def check_engine(receipt, *, inscriber=False, zoom=False, occultism_art=False, atlas_ritual=False,
                 atlas_crusher=False, atlas_coop=False):
    require(sum((inscriber, zoom, occultism_art, atlas_ritual, atlas_crusher, atlas_coop)) <= 1,
            "Choose one generation")
    expected = zoom_pins() if zoom else inscriber_pins() if inscriber else pins()
    native = (inscriber_sources() if inscriber or zoom else
              TAB["native_sources"]("apiary") | TRIAL["changed_native_sources"])
    if atlas_coop:
        expected = atlas_coop_pins()
    elif atlas_crusher:
        expected = atlas_crusher_pins()
    elif atlas_ritual:
        expected = atlas_ritual_pins()
    elif occultism_art:
        expected = occultism_art_pins()
    if occultism_art or atlas_ritual or atlas_crusher or atlas_coop:
        native = occultism_art_lock()["native_sources"]
    require(receipt["horizon"] == TAB["metadata"]("apiary")["sdk"] and receipt["target"] == "client"
            and not receipt["external_source"] and not receipt["left_out"], "Incorrect or incomplete build")
    actual = {entry["id"]: (entry["version"], entry["sha256"]) for entry in receipt["mods"]}
    require(len(receipt["mods"]) == len(native) == 33 and actual == {
        key: (expected[key]["version"], digest) for key, digest in native.items()
    }, "Native receipt differs from trial sources")
    return len(actual)


def edit(text, expected, version=TRIAL["version"]):
    document = tomllib.loads(text)
    base = TAB["pins"]("apiary")
    kinds = {k: p["kind"] for k, p in base.items()}
    require(PLAN["lock"](document, kinds) == base, "Source manifest differs from Apiary")
    require(document["version"] == TAB["metadata"]("apiary")["version"], "Wrong parent version")
    prefix, *parts = re.split(r"(?=^\[\[mods\]\]$)", text, flags=re.M)
    require(len(parts) == len(base), "Unexpected mod section count")
    prefix = prefix.replace(f'version = "{document["version"]}"', f'version = "{version}"')
    for i, row in enumerate(document["mods"]):
        change = expected[row["id"]]
        for key in ("version", "sha256"):
            parts[i] = parts[i].replace(f'{key} = "{row[key]}"', f'{key} = "{change[key]}"')
            row[key] = change[key]
    document["version"] = version
    text = prefix + "".join(parts)
    require(tomllib.loads(text) == document and PLAN["lock"](document, kinds) == expected,
            "Generated manifest differs from trial locks")
    return text


def jade_pins():
    # The setting is part of the pack. All archive and native source locks stay on .24.
    return zoom_pins()


def quest_atlas_pins():
    result = jade_pins()
    previous = result[WORLD_REGISTRATIONS]
    candidate = QUEST_ATLAS["world_registrations"]
    require(QUEST_ATLAS["parent_sha256"] == JADE["sha256"]
            and previous["kind"] == candidate["kind"] == "mod"
            and previous["version"] == "0.1.8" and candidate["version"] == "0.1.9"
            and PLAN["SHA"].fullmatch(candidate["sha256"]) and candidate["sha256"] != previous["sha256"],
            "Invalid Quest Atlas trial lock")
    return result | {WORLD_REGISTRATIONS: dict(candidate)}


def atlas_resources_pins():
    result = quest_atlas_pins()
    previous = result[WORLD_REGISTRATIONS]
    candidate = ATLAS_RESOURCES["world_registrations"]
    require(ATLAS_RESOURCES["parent_sha256"] == QUEST_ATLAS["sha256"]
            and previous["kind"] == candidate["kind"] == "mod"
            and previous["version"] == "0.1.9" and candidate["version"] == "0.1.10"
            and PLAN["SHA"].fullmatch(candidate["sha256"]) and candidate["sha256"] != previous["sha256"],
            "Invalid Atlas resource lock")
    return result | {WORLD_REGISTRATIONS: dict(candidate)}


def atlas_drops_pins():
    result = atlas_resources_pins()
    previous = result[WORLD_REGISTRATIONS]
    candidate = ATLAS_DROPS["world_registrations"]
    require(ATLAS_DROPS["version"] == "0.1.0-experimental.119.8.30"
            and ATLAS_DROPS["parent_sha256"] == ATLAS_RESOURCES["sha256"]
            and PLAN["SHA"].fullmatch(ATLAS_DROPS["sha256"])
            and PLAN["SHA"].fullmatch(ATLAS_DROPS["base_members_sha256"])
            and ATLAS_DROPS["sha256"] != ATLAS_DROPS["parent_sha256"]
            and previous["kind"] == candidate["kind"] == "mod"
            and previous["version"] == "0.1.10" and candidate["version"] == "0.1.11"
            and PLAN["SHA"].fullmatch(candidate["sha256"]) and candidate["sha256"] != previous["sha256"],
            "Invalid Atlas drops lock")
    return result | {WORLD_REGISTRATIONS: dict(candidate)}


def atlas_storage_pins():
    result = atlas_drops_pins()
    previous = result[WORLD_REGISTRATIONS]
    candidate = ATLAS_STORAGE["world_registrations"]
    require(ATLAS_STORAGE["version"] == "0.1.0-experimental.119.8.31"
            and ATLAS_STORAGE["parent_sha256"] == ATLAS_DROPS["sha256"]
            and PLAN["SHA"].fullmatch(ATLAS_STORAGE["sha256"])
            and PLAN["SHA"].fullmatch(ATLAS_STORAGE["base_members_sha256"])
            and ATLAS_STORAGE["sha256"] != ATLAS_STORAGE["parent_sha256"]
            and previous["kind"] == candidate["kind"] == "mod"
            and previous["version"] == "0.1.11" and candidate["version"] == "0.1.12"
            and PLAN["SHA"].fullmatch(candidate["sha256"]) and candidate["sha256"] != previous["sha256"],
            "Invalid Atlas storage lock")
    return result | {WORLD_REGISTRATIONS: dict(candidate)}


def atlas_terminal_pins():
    result = atlas_storage_pins()
    previous = result[AE2]
    candidate = ATLAS_TERMINAL["ae2"]
    require(ATLAS_TERMINAL["version"] == "0.1.0-experimental.119.8.32"
            and ATLAS_TERMINAL["parent_sha256"] == ATLAS_STORAGE["sha256"]
            and PLAN["SHA"].fullmatch(ATLAS_TERMINAL["sha256"])
            and ATLAS_TERMINAL["sha256"] != ATLAS_TERMINAL["parent_sha256"]
            and previous["kind"] == candidate["kind"] == "mod"
            and previous["version"] == "0.8.7-preview.13.3"
            and candidate["version"] == "0.8.7-preview.13.4"
            and PLAN["SHA"].fullmatch(candidate["sha256"])
            and candidate["sha256"] != previous["sha256"],
            "Invalid Atlas terminal AE2 lock")
    rebuild = runpy.run_path(str(ROOT / "tools/max_ae2_rebuild.py"))
    consumers = ATLAS_TERMINAL["consumers"]
    require(consumers.keys() == rebuild["CONSUMERS"].keys(), "Invalid Atlas terminal consumer set")
    for project, (version, _) in rebuild["CONSUMERS"].items():
        previous = result[project]
        replacement = consumers[project]
        base_version = version.removesuffix("-ae2qa.1")
        require(previous["version"] in (version, base_version)
                and replacement["version"] == base_version + "-ae2qa.2"
                and previous["kind"] == replacement["kind"] == "mod"
                and PLAN["SHA"].fullmatch(replacement["sha256"])
                and replacement["sha256"] != previous["sha256"],
                f"Invalid Atlas terminal consumer lock: {project}")
    return result | {AE2: dict(candidate)} | {project: dict(pin) for project, pin in consumers.items()}


def atlas_trail_lock(trial=None):
    """Read the reviewed .33 lock only when the opt-in trial is used."""
    if trial is None:
        require(ATLAS_TRAIL_LOCK.is_file(), "Supply the reviewed Max .33 lock at registry/max-atlas-trail-trial.json")
        trial = json.loads(ATLAS_TRAIL_LOCK.read_bytes())
    require(isinstance(trial, dict)
            and trial.keys() == {"version", "sha256", "parent_sha256", "world_registrations", "base_members_sha256"},
            "Invalid Atlas Trail lock fields")
    provider = trial["world_registrations"]
    previous = atlas_terminal_pins()[WORLD_REGISTRATIONS]
    require(trial["version"] == ATLAS_TRAIL_VERSION
            and trial["parent_sha256"] == ATLAS_TERMINAL["sha256"]
            and isinstance(trial["sha256"], str) and PLAN["SHA"].fullmatch(trial["sha256"])
            and trial["sha256"] != trial["parent_sha256"]
            and isinstance(trial["base_members_sha256"], str) and PLAN["SHA"].fullmatch(trial["base_members_sha256"])
            and isinstance(provider, dict) and provider.keys() == previous.keys()
            and previous["kind"] == provider["kind"] == "mod"
            and previous["version"] == "0.1.12" and provider["version"] == ATLAS_TRAIL_PROVIDER_VERSION
            and isinstance(provider["sha256"], str) and PLAN["SHA"].fullmatch(provider["sha256"])
            and provider["sha256"] != previous["sha256"],
            "Invalid Atlas Trail lock")
    return trial


def atlas_trail_pins(trial=None):
    candidate = atlas_trail_lock(trial)["world_registrations"]
    return atlas_terminal_pins() | {WORLD_REGISTRATIONS: dict(candidate)}


def ae2_fuel_lock(trial=None):
    """Read the reviewed .34 lock and check it against the .33 pins."""
    if trial is None:
        require(AE2_FUEL_LOCK.is_file(), "Supply the reviewed Max .34 lock at registry/max-ae2-fuel-trial.json")
        trial = json.loads(AE2_FUEL_LOCK.read_bytes())
    require(isinstance(trial, dict) and trial.keys() == {"version", "sha256", "parent_sha256", "ae2", "consumers"},
            "Invalid AE2 fuel lock fields")
    parent = atlas_trail_lock()
    previous = atlas_trail_pins(parent)
    candidate = trial["ae2"]
    require(trial["version"] == AE2_FUEL_VERSION and trial["parent_sha256"] == parent["sha256"]
            and isinstance(trial["sha256"], str) and PLAN["SHA"].fullmatch(trial["sha256"])
            and trial["sha256"] != parent["sha256"]
            and previous[AE2]["version"] == "0.8.7-preview.13.4"
            and fuel_pin(candidate, previous[AE2], AE2_FUEL_MOD_VERSION), "Invalid AE2 fuel package lock")
    consumers = trial["consumers"]
    rebuild = runpy.run_path(str(ROOT / "tools/max_ae2_rebuild.py"))
    require(isinstance(consumers, dict) and consumers.keys() == rebuild["CONSUMERS"].keys(),
            "Invalid AE2 fuel consumer set")
    for project, replacement in consumers.items():
        pin = previous[project]
        version = pin["version"]
        require(version.endswith("-ae2qa.2")
                and fuel_pin(replacement, pin, version.removesuffix("-ae2qa.2") + "-ae2qa.3"),
                f"Invalid AE2 fuel consumer lock: {project}")
    return trial


def fuel_pin(pin, previous, version):
    return (isinstance(pin, dict) and pin.keys() == previous.keys()
            and previous["kind"] == pin["kind"] == "mod" and pin["version"] == version
            and isinstance(pin["sha256"], str) and PLAN["SHA"].fullmatch(pin["sha256"])
            and pin["sha256"] != previous["sha256"])


def ae2_fuel_pins(trial=None):
    lock = ae2_fuel_lock(trial)
    return atlas_trail_pins() | {AE2: dict(lock["ae2"])} | {key: dict(pin) for key, pin in lock["consumers"].items()}


def quest_atlas_pack(parent, *, resources=False, drops=False, storage=False, terminal=False, trail=False, fuel=False):
    """Change the pack version and reviewed mod pins, preserving all overrides."""
    require(sum((resources, drops, storage, terminal, trail, fuel)) <= 1, "Choose one generation")
    if fuel:
        source_lock, target_lock = atlas_trail_lock(), ae2_fuel_lock()
        source_pins, target_pins = atlas_trail_pins, lambda: ae2_fuel_pins(target_lock)
        source_name = "Atlas Trail"
    elif trail:
        source_lock, target_lock = ATLAS_TERMINAL, atlas_trail_lock()
        source_pins, target_pins = atlas_terminal_pins, atlas_trail_pins
        source_name = "Atlas terminal"
    elif terminal:
        source_lock, target_lock = ATLAS_STORAGE, ATLAS_TERMINAL
        source_pins, target_pins = atlas_storage_pins, atlas_terminal_pins
        source_name = "Atlas storage"
    elif storage:
        source_lock, target_lock = ATLAS_DROPS, ATLAS_STORAGE
        source_pins, target_pins = atlas_drops_pins, atlas_storage_pins
        source_name = "Atlas drops"
    elif drops:
        source_lock, target_lock = ATLAS_RESOURCES, ATLAS_DROPS
        source_pins, target_pins = atlas_resources_pins, atlas_drops_pins
        source_name = "Atlas resource"
    elif resources:
        source_lock, target_lock = QUEST_ATLAS, ATLAS_RESOURCES
        source_pins, target_pins = quest_atlas_pins, atlas_resources_pins
        source_name = "Atlas"
    else:
        source_lock, target_lock = JADE, QUEST_ATLAS
        source_pins, target_pins = jade_pins, quest_atlas_pins
        source_name = "Jade"
    require(sha256(parent).hexdigest() == target_lock["parent_sha256"],
            f"Supply the exact {source_name} pack")
    result = rewrite_atlas_pack(parent, source_lock["version"], target_lock["version"], source_pins(), target_pins())
    require(sha256(result).hexdigest() == target_lock["sha256"], "Quest Atlas pack differs from the reviewed archive")
    return result


def rewrite_atlas_pack(parent, source_version, target_version, previous, candidate):
    updates = {}
    for project, pin in previous.items():
        replacement = candidate[project]
        if pin != replacement:
            old = f'id = "{project}"\nversion = "{pin["version"]}"\nsha256 = "{pin["sha256"]}"'
            new = f'id = "{project}"\nversion = "{replacement["version"]}"\nsha256 = "{replacement["sha256"]}"'
            updates[old] = new
    output = BytesIO()
    with ZipFile(BytesIO(parent)) as source, ZipFile(output, "w") as target:
        target.comment = source.comment
        for member in source.infolist():
            data = source.read(member)
            if member.filename == MANIFEST:
                manifest = data.decode()
                require(manifest.count(source_version) == 1
                        and all(manifest.count(old) == 1 for old in updates),
                        "Unexpected Atlas parent pack manifest")
                for old, new in updates.items():
                    manifest = manifest.replace(old, new, 1)
                manifest = manifest.replace(source_version, target_version, 1)
                data = manifest.encode()
            target.writestr(copy(member), data)
    return output.getvalue()


def prepare_atlas_trail(parent_pack, parent_provider, provider, expected_provider_sha256):
    """Return a private .33 pack and a proposed lock from reviewed .32 inputs and a candidate .hmod."""
    require(sha256(parent_pack).hexdigest() == ATLAS_TERMINAL["sha256"], "Supply the exact Atlas terminal pack")
    previous = atlas_terminal_pins()
    old_pin = previous[WORLD_REGISTRATIONS]
    require(sha256(parent_provider).hexdigest() == old_pin["sha256"], "Supply the exact Atlas terminal provider")
    provider_sha256 = sha256(provider).hexdigest()
    require(provider_sha256 == expected_provider_sha256 and provider_sha256 != old_pin["sha256"],
            "Atlas Trail provider differs from its reviewed SHA-256")
    refs = runpy.run_path(str(ROOT / "tools/max_references.py"))
    importer = runpy.run_path(str(ROOT / "tools/max_import.py"))
    refs["verify_gem_provider"](parent_provider)
    build_members = {"Cargo.lock", "Cargo.toml", "horizon-mod.toml", "mod.wasm", "uses.json"}
    with ZipFile(BytesIO(parent_provider)) as old, ZipFile(BytesIO(provider)) as new:
        require(new.testzip() is None and len(new.namelist()) == len(set(new.namelist())),
                "Invalid Atlas Trail provider ZIP")
        manifest = tomllib.loads(new.read("horizon-mod.toml").decode())
        parent_manifest = tomllib.loads(old.read("horizon-mod.toml").decode())
        require(manifest == parent_manifest | {"version": ATLAS_TRAIL_PROVIDER_VERSION, "wasm": manifest["wasm"]},
                "Atlas Trail changed World Registrations manifest fields other than the version and WASM receipt")
        wasm = new.read("mod.wasm")
        require(wasm.startswith(b"\x00asm\x01\x00\x00\x00") and wasm != old.read("mod.wasm"),
                "Atlas Trail must contain a rebuilt WASM guest")
        importer["check_wasm_metadata"](
            WORLD_REGISTRATIONS, {"wasm": {"sdk": TAB["metadata"]("atlas-terminal")["sdk"]}}, manifest, new)
        old_source = {name for name in old.namelist() if name.startswith("src/") and name.endswith(".rs")}
        new_source = {name for name in new.namelist() if name.startswith("src/") and name.endswith(".rs")}
        require({"src/lib.rs", "src/quests.rs", "src/world.rs"} <= new_source,
                "Atlas Trail is missing required World Registrations sources")
        old_static = set(old.namelist()) - build_members - old_source
        new_static = set(new.namelist()) - build_members - new_source
        require(old_static == new_static and all(old.read(name) == new.read(name) for name in old_static),
                "Atlas Trail changed the World Registrations data payload")
        added = refs["gem_additions"](new, old_pin["version"])
        base_members = refs["member_checksum"](new, set(new.namelist()) - added - {"horizon-mod.toml"})
    pin = dict(kind="mod", version=ATLAS_TRAIL_PROVIDER_VERSION, sha256=provider_sha256)
    result = rewrite_atlas_pack(parent_pack, ATLAS_TERMINAL["version"], ATLAS_TRAIL_VERSION, previous,
                               previous | {WORLD_REGISTRATIONS: pin})
    lock = dict(version=ATLAS_TRAIL_VERSION, sha256=sha256(result).hexdigest(), parent_sha256=ATLAS_TERMINAL["sha256"],
                world_registrations=pin, base_members_sha256=base_members)
    return result, atlas_trail_lock(lock)


def check_ae2_fuel_data(before, after):
    """Confirm that the reviewed definitions only remove the template's cooking fuel."""
    require(set(before) == set(after) == AE2_FUEL_MEMBERS.keys(), "Expected the exact seventeen AE2 fuel definitions")
    for name, template in AE2_FUEL_MEMBERS.items():
        expected = deepcopy(before[name])
        require(expected.get("template") == template, f"Unexpected AE2 fuel template: {name}")
        components = expected.setdefault("components", {})
        require(isinstance(components, dict) and "!minecraft:cooking_fuel" not in components,
                f"Unexpected AE2 fuel components: {name}")
        components["!minecraft:cooking_fuel"] = {}
        require(after[name] == expected, f"AE2 fuel definition changed beyond the component removal: {name}")


def check_ae2_fuel_archive(parent, candidate):
    rebuild = runpy.run_path(str(ROOT / "tools/max_ae2_rebuild.py"))
    sdk = TAB["metadata"]("atlas-trail")["sdk"]
    old_version = "0.8.7-preview.13.4"
    with ZipFile(BytesIO(parent)) as old, ZipFile(BytesIO(candidate)) as new:
        previous = rebuild["member_digests"](old)
        current = rebuild["member_digests"](new)
        require(previous.keys() == current.keys() and new.testzip() is None, "AE2 fuel archive member set changed")
        changed = {name for name in previous if previous[name] != current[name]}
        data = set(AE2_FUEL_MEMBERS)
        require(data | {"Cargo.toml", "Cargo.lock", "horizon-mod.toml"} <= changed
                <= data | rebuild["REBUILD_FILES"], "Unexpected AE2 fuel archive changes")
        check_ae2_fuel_data({name: json.loads(old.read(name)) for name in data},
                            {name: json.loads(new.read(name)) for name in data})
        require(rebuild["check_manifest"](old, old_version, sdk)
                == rebuild["check_manifest"](new, AE2_FUEL_MOD_VERSION, sdk),
                "Unexpected AE2 fuel manifest change")
        require(rebuild["check_cargo"](old, old_version, sdk)
                == rebuild["check_cargo"](new, AE2_FUEL_MOD_VERSION, sdk),
                "Unexpected AE2 fuel Cargo.toml change")
        before_lock = tomllib.loads(old.read("Cargo.lock").decode())
        after_lock = tomllib.loads(new.read("Cargo.lock").decode())
        package, = [row for row in before_lock["package"] if row["name"] == "ae2-horizon-drive"]
        require(package["version"] == old_version, "Unexpected parent AE2 Cargo.lock version")
        package["version"] = AE2_FUEL_MOD_VERSION
        require(before_lock == after_lock, "Unexpected AE2 fuel Cargo.lock change")


def relock_fuel_consumer(project, original, previous, versions, parents):
    """Change only the exact reviewed dependency and version fields of a data-only package."""
    with ZipFile(BytesIO(original)) as old:
        names = old.namelist()
        manifest = old.read("horizon-mod.toml").decode()
        before = tomllib.loads(manifest)
        require(len(names) == len(set(names)) and old.testzip() is None
                and before["id"] == project and before["version"] == previous[project]["version"]
                and not {"wasm", "native"} & before.keys() and "mod.wasm" not in names,
                f"Invalid parent data-only AE2 fuel consumer: {project}")
        dependencies = before["dependencies"]
        require(set(dependencies) & versions.keys() == set(parents), f"Unexpected AE2 fuel dependencies: {project}")
        token = f'version = "{before["version"]}"'
        require(manifest.count(token) == 1, f"Ambiguous AE2 fuel consumer version: {project}")
        updated = manifest.replace(token, f'version = "{versions[project]}"', 1)
        for parent in parents:
            wanted = "=" + previous[parent]["version"]
            token = f'{parent} = "{wanted}"'
            require(dependencies[parent] == wanted and updated.count(token) == 1,
                    f"Unreviewed AE2 fuel dependency {project} on {parent}")
            new_version = "=" + versions[parent]
            updated = updated.replace(token, f'{parent} = "{new_version}"', 1)
            dependencies[parent] = new_version
        before["version"] = versions[project]
        require(tomllib.loads(updated) == before, f"Unexpected AE2 fuel consumer metadata: {project}")
        buffer = BytesIO()
        with ZipFile(buffer, "w") as candidate:
            candidate.comment = old.comment
            for member in old.infolist():
                data = updated.encode() if member.filename == "horizon-mod.toml" else old.read(member)
                candidate.writestr(copy(member), data)
    return buffer.getvalue()


def prepare_ae2_fuel(parent_pack_bytes, parent_archives, candidate_ae2_bytes, expected_ae2_sha256):
    """Return the proposed .34 .hpack, lock and eight changed archives without writing files."""
    parent = atlas_trail_lock()
    require(sha256(parent_pack_bytes).hexdigest() == parent["sha256"], "Supply the exact Atlas Trail pack")
    previous = atlas_trail_pins(parent)
    rebuild = runpy.run_path(str(ROOT / "tools/max_ae2_rebuild.py"))
    consumers = rebuild["CONSUMERS"]
    require(parent_archives.keys() == {AE2, *consumers}, "Supply the reviewed AE2 and seven consumer archives")
    for project, original in parent_archives.items():
        require(sha256(original).hexdigest() == previous[project]["sha256"],
                f"Wrong Atlas Trail archive for {project}")
    candidate_sha = sha256(candidate_ae2_bytes).hexdigest()
    require(candidate_sha == expected_ae2_sha256, "AE2 fuel archive differs from its reviewed SHA-256")
    check_ae2_fuel_archive(parent_archives[AE2], candidate_ae2_bytes)
    versions = {AE2: AE2_FUEL_MOD_VERSION}
    for project in consumers:
        version = previous[project]["version"]
        require(version.endswith("-ae2qa.2"), f"Unexpected Atlas Trail consumer suffix: {project}")
        versions[project] = version.removesuffix("-ae2qa.2") + "-ae2qa.3"
    archives = {AE2: candidate_ae2_bytes}
    for project, (_, parents) in consumers.items():
        archives[project] = relock_fuel_consumer(project, parent_archives[project], previous, versions, parents)
    pins = {project: dict(kind="mod", version=versions[project], sha256=sha256(archive).hexdigest())
            for project, archive in archives.items()}
    pack = rewrite_atlas_pack(parent_pack_bytes, parent["version"], AE2_FUEL_VERSION, previous, previous | pins)
    lock = dict(version=AE2_FUEL_VERSION, sha256=sha256(pack).hexdigest(), parent_sha256=parent["sha256"],
                ae2=pins[AE2], consumers={project: pins[project] for project in consumers})
    return pack, ae2_fuel_lock(lock), archives


def xnet_items_lock(trial=None):
    """Validate the .35 lock independently of the installed candidate."""
    if trial is None:
        require(XNET_ITEMS_LOCK.is_file(), "Supply the reviewed Max .35 lock at registry/max-xnet-items-trial.json")
        trial = json.loads(XNET_ITEMS_LOCK.read_bytes())
    digests = {"sha256", "parent_sha256", "parent_xnet_sha256", "xnet_sha256"}
    require(isinstance(trial, dict) and trial.keys() == {"version", *digests},
            "Invalid XNet items lock fields")
    require(trial["version"] == XNET_ITEMS_VERSION and trial["parent_sha256"] == ae2_fuel_lock()["sha256"]
            and all(isinstance(trial[key], str) and PLAN["SHA"].fullmatch(trial[key]) for key in digests)
            and trial["sha256"] != trial["parent_sha256"]
            and trial["xnet_sha256"] != trial["parent_xnet_sha256"],
            "Invalid XNet items lock")
    return trial


def xnet_items_pins():
    xnet_items_lock()
    return ae2_fuel_pins()


def prepare_xnet_items(parent_pack_bytes):
    """Return the private .35 pack and its proposed lock without writing either."""
    parent = ae2_fuel_lock()
    require(sha256(parent_pack_bytes).hexdigest() == parent["sha256"], "Supply the exact AE2 fuel pack")
    models = runpy.run_path(str(ROOT / "integrations/textures/build-xnet-models.py"))["prepare"]
    before, after = models(), models(items=True)
    require(before != after, "XNet item models did not change the resource ZIP")
    output = BytesIO()
    with ZipFile(BytesIO(parent_pack_bytes)) as source, ZipFile(output, "w") as target:
        names = source.namelist()
        require(len(names) == len(set(names)) and {MANIFEST, XNET_OVERRIDE} <= set(names),
                "Invalid XNet parent pack members")
        require(source.read(XNET_OVERRIDE) == before, "XNet parent overlay differs from the reviewed block models")
        original = source.read(MANIFEST).decode()
        token = f'version = "{parent["version"]}"'
        require(original.count(token) == 1, "Unexpected XNet parent pack version")
        revised = original.replace(token, f'version = "{XNET_ITEMS_VERSION}"', 1)
        require(tomllib.loads(revised) == tomllib.loads(original) | {"version": XNET_ITEMS_VERSION},
                "XNet items changed the pack requirements")
        changes = {MANIFEST: revised.encode(), XNET_OVERRIDE: after}
        target.comment = source.comment
        for member in source.infolist():
            payload = changes[member.filename] if member.filename in changes else source.read(member)
            target.writestr(copy(member), payload)
    result = output.getvalue()
    lock = dict(version=XNET_ITEMS_VERSION, sha256=sha256(result).hexdigest(), parent_sha256=parent["sha256"],
                parent_xnet_sha256=sha256(before).hexdigest(), xnet_sha256=sha256(after).hexdigest())
    return result, xnet_items_lock(lock)


def occultism_art_lock(trial=None):
    """Validate the reviewed .36 lock and its exact official Occultism source."""
    if trial is None:
        require(OCCULTISM_ART_LOCK.is_file(), "Supply registry/max-occultism-art-trial.json for Max .36")
        trial = json.loads(OCCULTISM_ART_LOCK.read_bytes())
    require(isinstance(trial, dict) and trial.keys() == {
        "version", "sha256", "parent_sha256", OCCULTISM, OCCULTISM_DUSTS, "native_sources",
    }, "Invalid Occultism art lock fields")
    occultism, dust = trial[OCCULTISM], trial[OCCULTISM_DUSTS]
    official = {
        "kind": "native-mod", "version": "0.14.1-alpha.1", "sha256": OCCULTISM_ART_SHA,
        "source_sha256": "473e467ea8eec54dd94e0fc61e8394169f7b0a52527513997f67ebbac7f5419d",
        "uses_sha256": "dd31174dd87c9206ac4765ccedaac94a368dd7e2fd51acf36bae2f1b793e2343",
    }
    require(occultism == official and isinstance(dust, dict) and dust.keys() == {
        "kind", "version", "sha256",
    } and dust["kind"] == "mod" and dust["version"] == "0.1.1",
            "Invalid Occultism art release pins")
    parent = xnet_items_lock()
    previous = xnet_items_pins()
    sources = inscriber_sources()
    require(trial["version"] == OCCULTISM_ART_VERSION and trial["parent_sha256"] == parent["sha256"]
            and isinstance(trial["sha256"], str) and PLAN["SHA"].fullmatch(trial["sha256"])
            and trial["sha256"] != parent["sha256"]
            and isinstance(dust["sha256"], str) and PLAN["SHA"].fullmatch(dust["sha256"])
            and dust["sha256"] != previous[OCCULTISM_DUSTS]["sha256"]
            and occultism["sha256"] != previous[OCCULTISM]["sha256"]
            and occultism["source_sha256"] != sources[OCCULTISM]
            and trial["native_sources"] == sources | {OCCULTISM: occultism["source_sha256"]},
            "Invalid Occultism art parent, source or digest")
    return trial


def occultism_art_pins():
    trial = occultism_art_lock()
    official = {key: trial[OCCULTISM][key] for key in ("kind", "version", "sha256")}
    return xnet_items_pins() | {OCCULTISM: official, OCCULTISM_DUSTS: trial[OCCULTISM_DUSTS]}


def occultism_art_pack(parent):
    trial = occultism_art_lock()
    require(sha256(parent).hexdigest() == trial["parent_sha256"], "Supply the exact XNet items pack")
    result = rewrite_atlas_pack(parent, XNET_ITEMS_VERSION, OCCULTISM_ART_VERSION,
                                xnet_items_pins(), occultism_art_pins())
    require(sha256(result).hexdigest() == trial["sha256"], "Occultism art pack differs from the reviewed archive")
    return result


def world_registrations_lock(trial, *, lock_path, label, version, provider_version,
                             previous_provider_version, parent, previous):
    if trial is None:
        require(lock_path.is_file(), f"Supply registry/{lock_path.name} for {label}")
        trial = json.loads(lock_path.read_bytes())
    require(isinstance(trial, dict) and trial.keys() == {
        "version", "sha256", "parent_sha256", "world_registrations", "base_members_sha256",
    }, f"Invalid {label} lock fields")
    provider = trial["world_registrations"]
    require(trial["version"] == version
            and trial["parent_sha256"] == parent["sha256"]
            and all(isinstance(trial[name], str) and PLAN["SHA"].fullmatch(trial[name])
                    for name in ("sha256", "base_members_sha256"))
            and trial["sha256"] != trial["parent_sha256"]
            and isinstance(provider, dict) and provider.keys() == previous.keys()
            and previous["kind"] == provider["kind"] == "mod"
            and previous["version"] == previous_provider_version
            and provider["version"] == provider_version
            and isinstance(provider["sha256"], str) and PLAN["SHA"].fullmatch(provider["sha256"])
            and provider["sha256"] != previous["sha256"], f"Invalid {label} lock")
    return trial


def atlas_ritual_lock(trial=None):
    """Read the opt-in .37 lock and validate it against the exact .36 parent."""
    return world_registrations_lock(
        trial, lock_path=ATLAS_RITUAL_LOCK, label="Atlas Ritual", version=ATLAS_RITUAL_VERSION,
        provider_version=ATLAS_RITUAL_PROVIDER_VERSION, previous_provider_version=ATLAS_TRAIL_PROVIDER_VERSION,
        parent=occultism_art_lock(), previous=occultism_art_pins()[WORLD_REGISTRATIONS],
    )


def atlas_crusher_lock(trial=None):
    """Read the opt-in .38 lock and validate it against the exact .37 parent."""
    parent = atlas_ritual_lock()
    return world_registrations_lock(
        trial, lock_path=ATLAS_CRUSHER_LOCK, label="Atlas Crusher", version=ATLAS_CRUSHER_VERSION,
        provider_version=ATLAS_CRUSHER_PROVIDER_VERSION, previous_provider_version=ATLAS_RITUAL_PROVIDER_VERSION,
        parent=parent, previous=parent["world_registrations"],
    )


def atlas_coop_lock(trial=None):
    """Read the opt-in .39 lock and validate it against the exact .38 parent."""
    parent = atlas_crusher_lock()
    return world_registrations_lock(
        trial, lock_path=ATLAS_COOP_LOCK, label="Atlas Co-op", version=ATLAS_COOP_VERSION,
        provider_version=ATLAS_COOP_PROVIDER_VERSION, previous_provider_version=ATLAS_CRUSHER_PROVIDER_VERSION,
        parent=parent, previous=parent["world_registrations"],
    )


def atlas_ritual_pins(trial=None):
    candidate = atlas_ritual_lock(trial)["world_registrations"]
    return occultism_art_pins() | {WORLD_REGISTRATIONS: dict(candidate)}


def atlas_crusher_pins(trial=None):
    candidate = atlas_crusher_lock(trial)["world_registrations"]
    return atlas_ritual_pins() | {WORLD_REGISTRATIONS: dict(candidate)}


def atlas_coop_pins(trial=None):
    candidate = atlas_coop_lock(trial)["world_registrations"]
    return atlas_crusher_pins() | {WORLD_REGISTRATIONS: dict(candidate)}


def prepare_world_registrations_trial(parent_pack, parent_provider, provider, expected_provider_sha256, *,
                                      parent, previous, label, parent_label, provider_label, version,
                                      provider_version, added_sources=(), edited_sources=()):
    require(sha256(parent_pack).hexdigest() == parent["sha256"], f"Supply the exact {parent_label} pack")
    old_pin = previous[WORLD_REGISTRATIONS]
    require(sha256(parent_provider).hexdigest() == old_pin["sha256"],
            f"Supply the exact {provider_label} provider")
    proposed = sha256(provider).hexdigest()
    require(proposed == expected_provider_sha256 and proposed != old_pin["sha256"],
            f"{label} provider differs from its reviewed SHA-256")
    refs = runpy.run_path(str(ROOT / "tools/max_references.py"))
    importer = runpy.run_path(str(ROOT / "tools/max_import.py"))
    refs["verify_gem_provider"](parent_provider)
    build_members = {"Cargo.lock", "Cargo.toml", "horizon-mod.toml", "mod.wasm", "uses.json"}
    mutable = build_members | set(edited_sources)
    with ZipFile(BytesIO(parent_provider)) as old, ZipFile(BytesIO(provider)) as new:
        names = set(new.namelist())
        require(new.testzip() is None and len(names) == len(new.namelist()), f"Invalid {label} provider ZIP")
        old_names = set(old.namelist())
        require(names == old_names.union(added_sources) and old_names.isdisjoint(added_sources)
                and mutable <= old_names
                and all(old.read(name) == new.read(name) for name in old_names - mutable),
                f"{label} changed the World Registrations data or unrelated source files")
        manifest = tomllib.loads(new.read("horizon-mod.toml").decode())
        parent_manifest = tomllib.loads(old.read("horizon-mod.toml").decode())
        require(manifest == parent_manifest | {"version": provider_version, "wasm": manifest["wasm"]},
                f"{label} changed World Registrations manifest fields other than the version and WASM receipt")
        for name in ("Cargo.toml", "Cargo.lock"):
            before = old.read(name).replace(b"\r\n", b"\n")
            current = new.read(name).replace(b"\r\n", b"\n")
            package = 'name = "infinity-expedition-atlas"\nversion = '
            before_version = f'{package}"{old_pin["version"]}"'.encode()
            after_version = f'{package}"{provider_version}"'.encode()
            require(before.count(before_version) == 1 and current == before.replace(before_version, after_version, 1),
                    f"{label} changed dependencies in {name}")
        require(all(new.read(name).strip() for name in added_sources)
                and all(new.read(name).strip() and new.read(name) != old.read(name) for name in edited_sources),
                f"{label} is missing its updated UI source")
        wasm = new.read("mod.wasm")
        require(wasm.startswith(b"\x00asm\x01\x00\x00\x00") and wasm != old.read("mod.wasm"),
                f"{label} must contain a rebuilt WASM guest")
        importer["check_wasm_metadata"](
            WORLD_REGISTRATIONS, {"wasm": {"sdk": TAB["metadata"]("occultism-art")["sdk"]}}, manifest, new)
        added = refs["gem_additions"](new, old_pin["version"])
        base = refs["member_checksum"](new, names - added - {"horizon-mod.toml"})
    pin = dict(kind="mod", version=provider_version, sha256=proposed)
    result = rewrite_atlas_pack(parent_pack, parent["version"], version, previous,
                                previous | {WORLD_REGISTRATIONS: pin})
    lock = dict(version=version, sha256=sha256(result).hexdigest(), parent_sha256=parent["sha256"],
                world_registrations=pin, base_members_sha256=base)
    return result, lock


def prepare_atlas_ritual(parent_pack, parent_provider, provider, expected_provider_sha256):
    """Return the private .37 pack and proposed lock from reviewed .36 inputs."""
    result, lock = prepare_world_registrations_trial(
        parent_pack, parent_provider, provider, expected_provider_sha256,
        parent=occultism_art_lock(), previous=occultism_art_pins(),
        label="Atlas Ritual", parent_label="Occultism art", provider_label="Atlas Trail", version=ATLAS_RITUAL_VERSION,
        provider_version=ATLAS_RITUAL_PROVIDER_VERSION, added_sources=("src/ritual.rs",), edited_sources=("src/lib.rs",),
    )
    return result, atlas_ritual_lock(lock)


def prepare_atlas_crusher(parent_pack, parent_provider, provider, expected_provider_sha256):
    """Return the private .38 pack and proposed lock from reviewed .37 inputs."""
    result, lock = prepare_world_registrations_trial(
        parent_pack, parent_provider, provider, expected_provider_sha256,
        parent=atlas_ritual_lock(), previous=atlas_ritual_pins(),
        label="Atlas Crusher", parent_label="Atlas Ritual", provider_label="Atlas Ritual", version=ATLAS_CRUSHER_VERSION,
        provider_version=ATLAS_CRUSHER_PROVIDER_VERSION, edited_sources=("src/lib.rs", "src/ritual.rs"),
    )
    return result, atlas_crusher_lock(lock)


def prepare_atlas_coop(parent_pack, parent_provider, provider, expected_provider_sha256):
    """Return the private .39 pack and proposed lock from reviewed .38 inputs."""
    result, lock = prepare_world_registrations_trial(
        parent_pack, parent_provider, provider, expected_provider_sha256,
        parent=atlas_crusher_lock(), previous=atlas_crusher_pins(),
        label="Atlas Co-op", parent_label="Atlas Crusher", provider_label="Atlas Crusher", version=ATLAS_COOP_VERSION,
        provider_version=ATLAS_COOP_PROVIDER_VERSION, edited_sources=("src/lib.rs", "src/ritual.rs"),
    )
    return result, atlas_coop_lock(lock)


def world_registrations_pack(parent, *, label, parent_label, trial, parent_version, previous):
    require(sha256(parent).hexdigest() == trial["parent_sha256"], f"Supply the exact {parent_label} pack")
    candidate = previous | {WORLD_REGISTRATIONS: trial["world_registrations"]}
    result = rewrite_atlas_pack(parent, parent_version, trial["version"], previous, candidate)
    require(sha256(result).hexdigest() == trial["sha256"], f"{label} pack differs from the reviewed archive")
    return result


def atlas_ritual_pack(parent):
    return world_registrations_pack(
        parent, label="Atlas Ritual", parent_label="Occultism art", trial=atlas_ritual_lock(),
        parent_version=OCCULTISM_ART_VERSION, previous=occultism_art_pins(),
    )


def atlas_crusher_pack(parent):
    return world_registrations_pack(
        parent, label="Atlas Crusher", parent_label="Atlas Ritual", trial=atlas_crusher_lock(),
        parent_version=ATLAS_RITUAL_VERSION, previous=atlas_ritual_pins(),
    )


def atlas_coop_pack(parent):
    return world_registrations_pack(
        parent, label="Atlas Co-op", parent_label="Atlas Crusher", trial=atlas_coop_lock(),
        parent_version=ATLAS_CRUSHER_VERSION, previous=atlas_crusher_pins(),
    )


def jade_default(parent):
    """Add the first-import Jade setting to a verified .24 pack."""
    require(sha256(parent).hexdigest() == JADE["parent_sha256"], "Supply the exact Zoom pack")
    output = BytesIO()
    with ZipFile(BytesIO(parent)) as source, ZipFile(output, "w") as target:
        target.comment = source.comment
        names = source.namelist()
        require(len(names) == len(set(names)) == 11 and MANIFEST in names and JADE_SCALE not in names,
                "Unexpected Zoom pack members")
        for member in source.infolist():
            data = source.read(member)
            if member.filename == MANIFEST:
                before = tomllib.loads(data.decode())
                old = f'version = "{ZOOM["version"]}"'.encode()
                require(data.count(old) == 1, "Missing or ambiguous Zoom pack version")
                data = data.replace(old, f'version = "{JADE["version"]}"'.encode())
                require(tomllib.loads(data.decode()) == before | {"version": JADE["version"]},
                        "Jade default changed the component locks")
            target.writestr(copy(member), data)
        entry = ZipInfo(JADE_SCALE, date_time=(2026, 12, 29, 0, 0, 0))
        entry.create_system = 0
        entry.compress_type = ZIP_DEFLATED
        entry.external_attr = 0o100644 << 16
        target.writestr(entry, b"0.5\n")
    result = output.getvalue()
    require(sha256(result).hexdigest() == JADE["sha256"], "Jade pack differs from the reviewed archive")
    return result


def build(archive, *, aligned=False, panels=False, inscriber=False, zoom=False, jade=False, quest_atlas=False,
          atlas_resources=False, atlas_drops=False, atlas_storage=False, atlas_terminal=False, atlas_trail=False,
          ae2_fuel=False, xnet_items=False, occultism_art=False, atlas_ritual=False, atlas_crusher=False,
          atlas_coop=False):
    require(sum((aligned, panels, inscriber, zoom, jade, quest_atlas, atlas_resources, atlas_drops,
                 atlas_storage, atlas_terminal, atlas_trail, ae2_fuel, xnet_items, occultism_art,
                 atlas_ritual, atlas_crusher, atlas_coop)) <= 1, "Choose one generation")
    if atlas_coop:
        return atlas_coop_pack(archive)
    if atlas_crusher:
        return atlas_crusher_pack(archive)
    if atlas_ritual:
        return atlas_ritual_pack(archive)
    if occultism_art:
        return occultism_art_pack(archive)
    if xnet_items:
        reviewed = xnet_items_lock()
        if sha256(archive).hexdigest() == TRIAL["parent_sha256"]:
            archive = build(archive, ae2_fuel=True)
        result, lock = prepare_xnet_items(archive)
        require(lock == reviewed, "XNet items pack differs from the reviewed archive")
        return result
    if ae2_fuel:
        if sha256(archive).hexdigest() == TRIAL["parent_sha256"]:
            archive = build(archive, atlas_trail=True)
        return quest_atlas_pack(archive, fuel=True)
    if atlas_trail:
        if sha256(archive).hexdigest() == TRIAL["parent_sha256"]:
            archive = build(archive, atlas_terminal=True)
        return quest_atlas_pack(archive, trail=True)
    if atlas_terminal:
        if sha256(archive).hexdigest() == TRIAL["parent_sha256"]:
            archive = build(archive, atlas_storage=True)
        return quest_atlas_pack(archive, terminal=True)
    if atlas_storage:
        if sha256(archive).hexdigest() == TRIAL["parent_sha256"]:
            archive = build(archive, atlas_drops=True)
        return quest_atlas_pack(archive, storage=True)
    if atlas_drops:
        if sha256(archive).hexdigest() == TRIAL["parent_sha256"]:
            archive = build(archive, atlas_resources=True)
        return quest_atlas_pack(archive, drops=True)
    if atlas_resources:
        return quest_atlas_pack(build(archive, quest_atlas=True), resources=True)
    if quest_atlas:
        return quest_atlas_pack(build(archive, jade=True))
    if jade:
        return jade_default(build(archive, zoom=True))
    if zoom:
        choice, expected = ZOOM, zoom_pins()
    elif inscriber:
        choice, expected = INSCRIBER, inscriber_pins()
    elif panels:
        choice, expected = TRIAL["panels"], panel_pins()
    elif aligned:
        choice, expected = TRIAL["aligned"], aligned_pins()
    else:
        choice, expected = TRIAL, pins()
    require(sha256(archive).hexdigest() == TRIAL["parent_sha256"], "Supply the exact Apiary pack")
    output = BytesIO()
    with ZipFile(BytesIO(archive)) as source, ZipFile(output, "w") as target:
        if inscriber or zoom:
            target.comment = source.comment
        for member in source.infolist():
            data = source.read(member)
            if member.filename == MANIFEST:
                data = edit(data.decode(), expected, choice["version"]).encode()
            target.writestr(copy(member), data)
    result = output.getvalue()
    require(sha256(result).hexdigest() == choice["sha256"], "Build differs from the reviewed archive")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    coop_available = ATLAS_COOP_LOCK.is_file()
    parent_help = ("Reviewed Apiary pack, .29 for --atlas-drops, .30 for --atlas-storage, .31 for --atlas-terminal, "
                   ".32 for --atlas-trail, .33 for --ae2-fuel, .34 for --xnet-items, .35 for --occultism-art, "
                   ".36 for --atlas-ritual, .37 for --atlas-crusher")
    if coop_available:
        parent_help += ", or .38 for --atlas-coop"
    parser.add_argument("parent", type=Path, help=parent_help)
    trial = parser.add_mutually_exclusive_group()
    trial.add_argument("--aligned", action="store_true", help="Use .21 with the five recompiled WASM guests")
    trial.add_argument("--panels", action="store_true", help="Use .22 with the paired Core and Miner builds")
    trial.add_argument("--inscriber", action="store_true", help="Use .23 with the Inscriber JEI preview")
    trial.add_argument("--zoom", action="store_true", help="Use .24 with Zoom 3.1.0")
    trial.add_argument("--jade", action="store_true", help="Use .25 with the compact Jade default")
    trial.add_argument("--quest-atlas", action="store_true", help="Use .26 with the in-game Quest Atlas")
    trial.add_argument("--atlas-resources", action="store_true", help="Use .29 with built-in drawer models")
    trial.add_argument("--atlas-drops", action="store_true", help="Use .30 with Mekanism block drops")
    trial.add_argument("--atlas-storage", action="store_true", help="Use .31 with AE2 block drops")
    trial.add_argument("--atlas-terminal", action="store_true", help="Use .32 with the AE2 terminal update")
    trial.add_argument("--atlas-trail", action="store_true", help="Use .33 with the upgraded in-game Atlas")
    trial.add_argument("--ae2-fuel", action="store_true", help="Use .34 with the AE2 fuel definitions repair")
    trial.add_argument("--xnet-items", action="store_true", help="Use .35 with XNet item models")
    if OCCULTISM_ART_LOCK.is_file():
        trial.add_argument("--occultism-art", action="store_true", help="Use the reviewed .35 pack to build .36 with updated Occultism art")
    if ATLAS_RITUAL_LOCK.is_file():
        trial.add_argument("--atlas-ritual", action="store_true", help="Use the reviewed .36 pack to build .37 with the in-game ritual diagram")
    trial.add_argument("--atlas-crusher", action="store_true",
                       help="Use the reviewed .37 pack to build .38 with the in-game Crusher guide")
    if coop_available:
        trial.add_argument("--atlas-coop", action="store_true",
                           help="Use the reviewed .38 pack to build .39 with the in-game Atlas Co-op guide")
    parser.add_argument("--output", type=Path, help="Optional new private .hpack file. Never overwrites.")
    parser.add_argument("--native-receipt", type=Path, help="Optional launcher native-mods.json after review")
    args = parser.parse_args()
    data = build(args.parent.read_bytes(), aligned=args.aligned, panels=args.panels,
                 inscriber=args.inscriber, zoom=args.zoom, jade=args.jade, quest_atlas=args.quest_atlas,
                 atlas_resources=args.atlas_resources, atlas_drops=args.atlas_drops,
                 atlas_storage=args.atlas_storage, atlas_terminal=args.atlas_terminal, atlas_trail=args.atlas_trail,
                 ae2_fuel=args.ae2_fuel, xnet_items=args.xnet_items,
                 occultism_art=getattr(args, "occultism_art", False),
                 atlas_ritual=getattr(args, "atlas_ritual", False),
                 atlas_crusher=args.atlas_crusher, atlas_coop=getattr(args, "atlas_coop", False))
    if args.native_receipt:
        receipt = json.loads(args.native_receipt.read_bytes())
        print("Native projects checked",
              check_engine(receipt, inscriber=args.inscriber,
                           zoom=(args.zoom or args.jade or args.quest_atlas or args.atlas_resources
                                 or args.atlas_drops or args.atlas_storage or args.atlas_terminal or args.atlas_trail
                                 or args.ae2_fuel or args.xnet_items),
                           occultism_art=getattr(args, "occultism_art", False),
                           atlas_ritual=getattr(args, "atlas_ritual", False),
                           atlas_crusher=args.atlas_crusher,
                           atlas_coop=getattr(args, "atlas_coop", False)))
    if args.output:
        with args.output.open("xb") as handle:
            handle.write(data)
    with ZipFile(BytesIO(data)) as output:
        version = tomllib.loads(output.read(MANIFEST).decode())["version"]
    print(version, sha256(data).hexdigest())
