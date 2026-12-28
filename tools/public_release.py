"""Resolve the one public registry edition and its separate opt-in trials."""

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load(path):
    return json.loads((ROOT / path).read_bytes())


# These candidates cover related functionality. Other matches are name-based
# port candidates unless the compatibility snapshot records tested behavior.
ALTERNATIVES = {
    "ftb-chunks-forge": {"chunkmap"},
    "ftb-ultimine-forge": {"gearbox_veinminer", "veinsweep"},
    "jade": {"gearbox_waila"},
    "journeymap": {"chunkmap", "world_map_waypoints"},
    "mouse-tweaks": {"mousewheelie"},
    "pipez": {"infinity_nexus_cables"},
    "waystones": {"wayfarer_stones", "wayfarer_stones_native"},
}

for slug, details in load("configs/additional-matches.json").items():
    ALTERNATIVES.setdefault(slug, set()).update(details.get('alternatives', []))


def select(edition=None):
    release = load("pack/public-release.json")
    key = edition or release["active"]
    if key not in release["editions"]:
        raise ValueError(f"Unknown registry edition: {key}")
    metadata = release["editions"][key]
    extra = {}
    for layer in metadata["lock_layers"]:
        extra.update(load(layer["path"])[layer["key"]])
    pins = load("pack/pack.lock.json") | extra
    sides = load("database/dependencies.json") | extra
    return metadata | {
        "pins": pins,
        "sides": sides,
        "preview": key != release["active"],
    }


def verified_windows(release):
    evidence_path = ROOT / release["evidence"]
    artifact_path = ROOT / release["artifact"]
    if not evidence_path.is_file() or not artifact_path.is_file():
        return False
    evidence = load(evidence_path)
    return hashlib.sha256(artifact_path.read_bytes()).hexdigest() == evidence.get("sha256")


def harvest_packages():
    harvest = load("pack/harvest.json")
    if not harvest["experimental_only"]:
        raise ValueError("Harvest needs a reviewed release before it can count as public")
    return harvest["packages"]


def optional_packages():
    return (
        load("pack/native.lock.json")
        | load("pack/next-trials.json")["candidates"]
        | load("pack/field-trial.json")
        | harvest_packages()
    )


def matches_evidence(rule, matches, registry, public_pins, trial_pins):
    mod_id = rule["tested"]
    pin = public_pins.get(mod_id) or trial_pins.get(mod_id, {})
    checksum = rule["tested_sha256"]
    if mod_id not in matches or pin.get("sha256") != checksum:
        return False
    if mod_id in public_pins or pin.get("kind") in {"wasm", "data", "content"}:
        return any(version["sha256"] == checksum for version in registry[mod_id]["versions"])
    return True


def world_candidates():
    return {"datapack:" + slug: {
        "name": pin["name"], "kind": "datapack", "source": pin["source"],
        "versions": [dict(pin, api="data format 129", release=pin["source"],
                          game="26.4.1" if pin["target"] == "exact" else "format only")]
    } for slug, pin in load("pack/world-packs.json").items()}


def tested_profiles():
    registry = load("tests/registry-listed.json")
    candidate = load("tests/registry-rc4.json")
    workshop = load("tests/workshop-full.json")
    outlands = load("tests/outlands-core.json")["archives"]
    return (
        ("Outlands RC4", candidate["packages"], candidate["server_packages"],
         "Horizon Launcher → Modpacks → Import as an instance", "registry/README.md#install-with-horizon-launcher",
         "tests/registry-rc4.json"),
        ("Outlands RC2", registry["client_packages"], registry["server_packages"],
         "Earlier registry release, prepare the engine first", "registry/README.md#install-rc2-on-windows",
         "tests/registry-listed.json"),
        ("Full Outlands", outlands["client"], outlands["server"],
         f"{outlands['world_zips']} world ZIPs", "docs/setup.md#install-on-windows",
         "tests/outlands-core.json"),
        ("Workshop with Outlands", workshop["client_packages"], workshop["server_packages"],
         f"{workshop['world_zips_each']} world ZIPs, trusted native build",
         "docs/workshop-full.md", "tests/workshop-full.json"),
    )


# The tracker records evidence for its exact older pins. Link later profile-specific tests
# without applying their results to the registry candidates or the experimental archive.
LATER_PROFILE_EVIDENCE = {
    "applied-energistics-2": (
        "Workshop checked two-pattern autocrafting and resuming a shared CPU job after restart.",
        "docs/workshop-terminal.md",
    ),
    "jei": (
        "Workshop checked recipe transfer to an AE2 crafting terminal.",
        "docs/workshop-terminal.md",
    ),
    "lootr": (
        "Patched Workshop checked personal milestones with two guests, including after restart.",
        "docs/workshop-full.md#personal-loot",
    ),
    "refined-storage": (
        "Full Outlands checked disk storage, full-disk Importer handling and restart with the pack patch.",
        "docs/outlands-power.md#importer-checks",
    ),
}
