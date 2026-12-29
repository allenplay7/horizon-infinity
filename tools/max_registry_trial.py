"""Reproduce the private 119.8.20–119.8.23 registration trials from the locked Apiary pack.

This writes only a pack manifest and the original overrides. Local or unpublished
mod archives are never added to the pack. No network or launcher access.
"""
import argparse
from copy import copy
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
import runpy
import tomllib
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
PLAN = runpy.run_path(str(ROOT / "tools/max_registry_plan.py"))
TAB = PLAN["TAB"]
MANIFEST = PLAN["MANIFEST"]
require = PLAN["require"]
TRIAL = json.loads((ROOT / "registry/max-submission.json").read_bytes())
INSCRIBER = json.loads((ROOT / "registry/max-inscriber-trial.json").read_bytes())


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


def check_engine(receipt, *, inscriber=False):
    expected = inscriber_pins() if inscriber else pins()
    native = (inscriber_sources() if inscriber else
              TAB["native_sources"]("apiary") | TRIAL["changed_native_sources"])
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


def build(archive, *, aligned=False, panels=False, inscriber=False):
    require(sum((aligned, panels, inscriber)) <= 1, "Choose one generation")
    if inscriber:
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
        if inscriber:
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
    parser.add_argument("apiary", type=Path)
    trial = parser.add_mutually_exclusive_group()
    trial.add_argument("--aligned", action="store_true", help="Use .21 with the five recompiled WASM guests")
    trial.add_argument("--panels", action="store_true", help="Use .22 with the paired Core and Miner builds")
    trial.add_argument("--inscriber", action="store_true", help="Use .23 with the Inscriber JEI preview")
    parser.add_argument("--output", type=Path, help="Optional new private .hpack file. Never overwrites.")
    parser.add_argument("--native-receipt", type=Path, help="Optional launcher native-mods.json after review")
    args = parser.parse_args()
    data = build(args.apiary.read_bytes(), aligned=args.aligned, panels=args.panels, inscriber=args.inscriber)
    if args.native_receipt:
        receipt = json.loads(args.native_receipt.read_bytes())
        print("Native projects checked", check_engine(receipt, inscriber=args.inscriber))
    if args.output:
        with args.output.open("xb") as handle:
            handle.write(data)
    version = INSCRIBER if args.inscriber else TRIAL["panels"] if args.panels else TRIAL["aligned"] if args.aligned else TRIAL
    print(version["version"], sha256(data).hexdigest())
