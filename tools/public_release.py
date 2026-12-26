"""Resolve the one public registry edition and its separate opt-in trials."""

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load(path):
    return json.loads((ROOT / path).read_bytes())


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
