"""Append the pinned Certus mining repair to a copy of a local feature overlay."""

import argparse
import hashlib
import io
import json
from pathlib import Path
import runpy
from zipfile import BadZipFile, ZIP_DEFLATED, ZipFile, ZipInfo


FEATURES = runpy.run_path(str(Path(__file__).with_name("build-feature-overlay.py")))
CERTUS = "data/infinity_nexus_miner/recipe/miner/ae2/certus_crystal.json"
CONDITION = "neoforge:conditions"


def certus_recipe(mods):
    """Read the exact Miner recipe and correct its required loader mod ID."""
    pins = FEATURES["HELPER_READ"]("pack/pack.lock.json")
    paths = {}
    for name in ("ae2_horizon", "infinity_nexus_miner"):
        pin = pins[name]
        path = mods / pin["url"].rsplit("/", 1)[-1]
        FEATURES["HELPER_CHECK"](path, name, pin)
        paths[name] = path
    with ZipFile(paths["infinity_nexus_miner"]) as miner:
        recipe = json.loads(miner.read(CERTUS))
    if (recipe.get(CONDITION) != [{"type": "neoforge:mod_loaded", "modid": "ae2"}]
            or recipe.get("ingredient") != "ae2:quartz_cluster"
            or recipe.get("output") != {"id": "ae2:certus_quartz_crystal"}
            or recipe.get("type") != "infinity_nexus_miner:mining"):
        raise ValueError("Review the Certus mining integration for the installed pin")
    recipe[CONDITION][0]["modid"] = "ae2_horizon"
    return recipe


def build(source, recipe):
    original = source.read_bytes()
    result = io.BytesIO()
    with ZipFile(io.BytesIO(original)) as existing:
        members = existing.infolist()
        names = [member.filename.casefold() for member in members]
        if "pack.mcmeta" not in names or len(names) != len(set(names)):
            raise ValueError("Expected a datapack with unique ZIP entry names")
        if CERTUS.casefold() in names:
            if CERTUS not in existing.namelist() or json.loads(existing.read(CERTUS)) != recipe:
                raise ValueError("Feature ZIP already contains an unreviewed Certus recipe")
            if existing.testzip() is not None:
                raise ValueError("Feature ZIP failed its integrity check")
            return original

        with ZipFile(result, "w") as output:
            output.comment = existing.comment
            for member in members:
                output.writestr(member, existing.read(member))
            content = json.dumps(recipe, indent=2, sort_keys=True).encode() + b"\n"
            output.writestr(ZipInfo(CERTUS), content, compress_type=ZIP_DEFLATED)
    return result.getvalue()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Original feature overlay ZIP")
    parser.add_argument("output", type=Path, help="A new scratch ZIP")
    parser.add_argument("--mods", type=Path, required=True, help="Directory with pinned AE2 and Nexus Miner HMODs")
    args = parser.parse_args()
    try:
        payload = build(args.source, certus_recipe(args.mods))
        with args.output.open("xb") as stream:
            stream.write(payload)
    except (OSError, ValueError, KeyError, BadZipFile) as error:
        parser.exit(1, f"Certus overlay failed: {error}\n")
    print(f"{args.output} SHA-256 {hashlib.sha256(payload).hexdigest()}")


if __name__ == "__main__":
    main()
