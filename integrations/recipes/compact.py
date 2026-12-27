"""Optional Compact Blocks and Vast Star recipes for a stopped Workshop with Outlands."""
from dataclasses import replace
from pathlib import Path
import argparse
import io
import hashlib
import tomllib
import json
import os
import runpy
from zipfile import ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[2]
COMBINED = runpy.run_path(str(ROOT / "tools/stage-combined.py"))
FRONTIER = COMBINED["tool"]("build-frontier")
EXPAND = FRONTIER["EXPAND"]
READ = COMBINED["read"]
CATALOG = READ("database/content-catalog.json")["packages"]
MATERIALS = ("andesite basalt blackstone calcite cobbled_deepslate cobblestone diorite dirt "
             "end_stone granite gravel netherrack red_sand sand soul_sand stone tuff").split()
NAME = "zzz_infinity_endgame.zip"
MOD = "compact_blocks"


def inspect(path, key):
    pin = CATALOG[key] | {"kind": "data"}
    FRONTIER["check_registry"](key, pin, READ("database/horizon-ports.json")[key])
    return EXPAND["inspect"](path, key, pin)


def verify_step(archive, compress, unpack, source, target):
    forward = json.loads(archive.read(compress))
    reverse = json.loads(archive.read(unpack))
    if (forward["type"] != "minecraft:crafting_shaped" or forward["key"] != {"#": source}
            or forward["pattern"] != ["###"] * 3 or forward["result"] != {"id": target}
            or reverse["type"] != "minecraft:crafting_shapeless" or reverse["ingredients"] != [target]
            or reverse["result"] != {"id": source, "count": 9}):
        raise ValueError(f"Expected an exact 9:1 round trip for {target}")


def conversion(source, target):
    return {"type": "minecraft:stonecutting", "ingredient": source,
            "result": {"id": target, "count": 1}}


VALOR_PATH = "data/vaststar/recipe/valor_core.json"
VALOR = {
    "type": "minecraft:crafting_shaped", "category": "misc",
    "pattern": ["EDE", "HCH", "NTN"],
    "key": {
        "E": "minecraft:echo_shard", "D": "minecraft:dragon_breath",
        "H": "minecraft:heart_of_the_sea", "N": "minecraft:netherite_ingot",
        "T": "minecraft:totem_of_undying", "C": "infinity_workshop_capstone:frontier_beacon_core",
    }, "result": {"id": "vaststar:valor_core", "count": 1},
}


def star_package(path):
    star = inspect(path, "vaststar")
    with ZipFile(path) as archive:
        old = json.loads(archive.read(VALOR_PATH))
        if (old["result"] != VALOR["result"] or len(old["key"]) != 9
                or not all(item.startswith("vastadventures:") for item in old["key"].values())):
            raise ValueError("Unexpected upstream Valor Core")
    kept = [r for r in star.recipes if r[2] != VALOR_PATH]
    if len(kept) != 8 or any("vastadventures:" in signature for signature, _, _ in kept):
        raise ValueError("Unexpected missing adventure dependency")
    signature = EXPAND["AUDIT"]["recipe_signature"](VALOR)
    return replace(star, recipes=kept + [(signature[0], signature[1], VALOR_PATH)])


def prepare(compact, vast, *, with_valor=True):
    package = inspect(compact, MOD)
    inspect(vast, "vastcompressed")
    return assemble(compact, vast, package, with_valor=with_valor)


def assemble(compact, vast, package, *, with_valor):
    """Build the conversions after both input archives have passed inspection."""
    changes, replaced = {}, set()
    with ZipFile(compact) as first, ZipFile(vast) as second:
        for material in MATERIALS:
            left = right = "minecraft:" + material
            for tier, prefix in enumerate(("", "double_", "triple_"), 1):
                key = prefix + "compact_" + material
                compact_id = "compact_blocks:" + key
                vast_id = f"vastcompressed:{material}_{tier}"
                recipe = "data/compact_blocks/recipe/" + key
                original = recipe + ".json"
                verify_step(first, original, recipe + "_unpack.json", left, compact_id)
                base = "data/vastcompressed/recipe/"
                verify_step(second, f"{base}compress/{material}_{tier}.json",
                            f"{base}decompress/{material}_{tier}.json", right, vast_id)
                if tier == 1:
                    # Reuse the exact recipe ID to replace only the competing vanilla grid.
                    to_compact = original
                    replaced.add(original)
                else:
                    to_compact = f"data/infinity_compression/recipe/to_{key}.json"
                changes[to_compact] = conversion(vast_id, compact_id)
                changes[f"data/infinity_compression/recipe/from_{key}.json"] = conversion(compact_id, vast_id)
                left, right = compact_id, vast_id
    kept = [recipe for recipe in package.recipes if recipe[2] not in replaced]
    if len(changes) != 102 or len(kept) != 85 or len(package.recipes) != 102:
        raise ValueError("Unexpected compression family")
    # Stonecutting offers individual choices. Check all remaining ordinary crafting inputs.
    if with_valor:
        changes[VALOR_PATH] = VALOR
    data = io.BytesIO()
    metadata = {"pack": {"min_format": [129, 0], "max_format": [129, 0],
                         "description": "Infinity compression conversions"}}
    with ZipFile(data, "w") as archive:
        for name, record in sorted((changes | {"pack.mcmeta": metadata}).items()):
            entry = ZipInfo(name)
            entry.create_system = 0
            archive.writestr(entry, json.dumps(record, sort_keys=True).encode())
    return data.getvalue(), replace(package, recipes=kept)


def install(root, cache, apply=False):
    root = Path(os.path.abspath(root))
    config = tomllib.loads((root / "server/server.toml").read_text("utf-8-sig"))
    if config.get("engine", {}).get("path") in (None, "REQUIRES_VERIFIED_NATIVE_BUILD.exe"):
        raise ValueError("Bind the verified native engine before adding optional recipes")
    world = root / "server" / COMBINED["WORLD"] / "datapacks"
    ref = READ("tests/combined-trial.json")
    if config["world"]["name"] != COMBINED["WORLD"]:
        raise ValueError("Expected the prepared Workshop world")
    solo = root / "client/saves" / COMBINED["WORLD"]
    baseline = COMBINED["expected_world_hashes"](ref, workshop=True)
    for folder in (world.parent, solo):
        COMBINED["verify_world"](folder, baseline)
    addons = COMBINED["outlands_pins"]()
    addons[COMBINED["CAPSTONE"]] = {
        "version": "0.1.0", "sha256": COMBINED["CAPSTONE_HASH"], "side": "both"}
    COMBINED["verify_profiles"](root, ref, workshop=True, foundry_jei=True, outlands=addons)
    compact = FRONTIER["BASE"]["registry_file"](MOD, CATALOG[MOD], cache)
    star = FRONTIER["BASE"]["registry_file"]("vaststar", CATALOG["vaststar"], cache)
    star_mod = star_package(star)
    payload, incoming = prepare(compact, root / "server/horizon-mods" / CATALOG["vastcompressed"]["file"])
    expected = READ("tests/late-crafts.json")
    if hashlib.sha256(payload).hexdigest() != expected["world_overlay_sha256"]:
        raise ValueError("Recipe overlay differs from the tested version")
    changes = []
    for side in ("client", "server"):
        home = root / side
        existing = EXPAND["base_packages"](home)
        EXPAND["verify_side"](existing, [incoming, star_mod])
        path = home / "horizon-mods.txt"
        original, flags = COMBINED["tool"]("stage-harvest")["read_flags"](path)
        if MOD in flags or "vaststar" in flags or path.is_symlink():
            raise ValueError("Unexpected prior Compact Blocks setting")
        changes.append((home / "horizon-mods", path, original))
    if apply:
        created, edits = [], []
        try:
            for folder in (world.parent, solo):
                COMBINED["verify_world"](folder, baseline)
            target = world / NAME
            with target.open("xb") as output:
                created.append(target)
                output.write(payload)
            mirror = solo / "datapacks" / NAME
            mirror.hardlink_to(target)
            created.append(mirror)
            for destination, flags, original in changes:
                for archive in (compact, star):
                    link = destination / archive.name
                    link.hardlink_to(archive)
                    created.append(link)
                if flags.read_bytes() != original:
                    raise ValueError("Profile changed while staging")
                edits.append((flags, original))
                with flags.open("ab") as stream:
                    stream.write(b"\nmod.compact_blocks:true\nmod.vaststar:true\n")
        except (Exception, KeyboardInterrupt):
            for flags, original in edits:
                flags.write_bytes(original)
            for path in reversed(created):
                path.unlink()
            raise
    print("Prepared" if apply else "Verified", "102 conversions and the Valor Core replacement. Resolved 17 recipe conflicts.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", type=Path)
    parser.add_argument("--cache", type=Path, default=Path(os.getenv("INFINITY_CACHE", ROOT / ".cache")))
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    install(args.stage, args.cache, args.apply)
