"""Reproduce the private 119.8.20 or 119.8.21 registration trial from the locked Apiary pack.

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


def check_engine(receipt):
    expected = pins()
    native = TAB["native_sources"]("apiary") | TRIAL["changed_native_sources"]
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


def build(archive, *, aligned=False):
    choice = TRIAL["aligned"] if aligned else TRIAL
    expected = aligned_pins() if aligned else pins()
    require(sha256(archive).hexdigest() == TRIAL["parent_sha256"], "Supply the exact Apiary pack")
    output = BytesIO()
    with ZipFile(BytesIO(archive)) as source, ZipFile(output, "w") as target:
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
    parser.add_argument("--aligned", action="store_true", help="Use .21 with the five recompiled WASM guests")
    parser.add_argument("--output", type=Path, help="Optional new private .hpack file. Never overwrites.")
    parser.add_argument("--native-receipt", type=Path, help="Optional launcher native-mods.json after review")
    args = parser.parse_args()
    data = build(args.apiary.read_bytes(), aligned=args.aligned)
    if args.native_receipt:
        print("Native projects checked", check_engine(json.loads(args.native_receipt.read_bytes())))
    if args.output:
        with args.output.open("xb") as handle:
            handle.write(data)
    print((TRIAL["aligned"] if args.aligned else TRIAL)["version"], sha256(data).hexdigest())
