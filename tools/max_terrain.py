"""Check the stock Max terrain candidate's installed pins and bound worldgen.

This offline check does not sample chunks or modify game files.
"""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
import runpy
import tomllib
from zipfile import BadZipFile, ZipFile

SILENT = "silentgems"
REGIONS = "regions_unexplored"
SLOT = 6  # underground_ores
BIOMES = {
    "overworld": ("minecraft:is_overworld", "minecraft:plains", 11),
    "the_nether": ("minecraft:is_nether", "minecraft:nether_wastes", 8),
    "the_end": ("minecraft:is_end", "minecraft:the_end", 9),
}
NOISES = {"regions_unexplored:shield", "regions_unexplored:weighted"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def decode(value):
    return json.loads(value) if isinstance(value, str) else value


def load(path):
    return json.loads(path.read_bytes())


def installed(home, pins):
    inputs = {}
    for key in (SILENT, REGIONS):
        archive = home / "horizon-mods" / f"{key}.hmod"
        with archive.open("rb") as stream:
            digest = sha256()
            while chunk := stream.read(1024 * 1024):
                digest.update(chunk)
        require(digest.hexdigest() == pins[key]["sha256"], f"{key}: installed SHA-256 mismatch")
        with ZipFile(archive) as package:
            manifest = tomllib.loads(package.read("horizon-mod.toml").decode())
            require((manifest["id"], manifest["version"]) == (key, pins[key]["version"]),
                    f"{key}: installed manifest mismatch")
            folders = ("worldgen/feature", "worldgen/placed_feature", "neoforge/biome_modifier")
            if key == REGIONS:
                folders = ("worldgen/noise",)
            inputs[key] = {}
            for folder in folders:
                prefix = f"data/{key}/{folder}/"
                inputs[key][folder] = {
                    f"{key}:{name.removeprefix(prefix).removesuffix('.json')}": json.loads(package.read(name))
                    for name in package.namelist() if name.startswith(prefix) and name.endswith(".json")
                }
    return inputs


def tag_members(key, tags, seen=frozenset()):
    require(key not in seen, f"Recursive biome tag {key}")
    members = set()
    for entry in decode(tags[key])["values"]:
        name = entry["id"] if isinstance(entry, dict) else entry
        if name.startswith("#"):
            nested = name[1:]
            if nested in tags or isinstance(entry, str) or entry.get("required", True):
                members.update(tag_members(nested, tags, seen | {key}))
        else:
            members.add(name)
    return members


def underground(biome):
    steps = decode(biome)["features"]
    return steps[SLOT] if len(steps) > SLOT else []


def check_pack_noises(originals, cache, replacements):
    """Match the two legacy inputs to the exact a397cae world-pack definitions."""
    require(set(originals) == set(replacements) == NOISES, "Missing Regions noise")
    require(not NOISES.intersection(cache), "Unexpected base noise cache")
    expected_amplitudes = {"regions_unexplored:shield": 0.9381732587751008,
                           "regions_unexplored:weighted": 0.955388882960065}
    for name, original in originals.items():
        expected = {"base_amplitude": expected_amplitudes[name], "base_octave": original["firstOctave"]}
        count = len(original["amplitudes"])
        if count > 1:
            expected["octave_count"] = count
        require(replacements[name] == expected, f"Regions noise conversion mismatch for {name}")


def check_bound(inputs, worldgen, saved, *, embedded=None, pack_noises=None):
    source = inputs[SILENT]
    configs = source["worldgen/feature"]
    placements = source["worldgen/placed_feature"]
    modifiers = source["neoforge/biome_modifier"]
    noises = inputs[REGIONS]["worldgen/noise"]
    observed = {}
    require(len(configs) == len(placements) == 28 and configs.keys() == placements.keys(),
            "Expected 28 paired Silent Gems ore definitions")
    require(set(noises) == NOISES, "Expected both Regions Unexplored noises")
    sources = {"features": configs, "placed_features": placements}
    if pack_noises is None:
        sources["noises"] = noises
    else:
        check_pack_noises(noises, worldgen["noises"], pack_noises)
    for bundle, source_data in sources.items():
        active = embedded if bundle == "features" and embedded is not None else worldgen[bundle]
        for key, data in source_data.items():
            require(decode(active.get(key)) == data, f"{bundle}: missing or different {key}")
    require(all(data["type"] == "minecraft:ore" for data in configs.values()), "Non-ore configured feature")
    require(all(data["feature"] == key for key, data in placements.items()), "Mismatched placed feature reference")
    cached_modifiers = {SILENT + ":" + filename.rsplit("/", 1)[1].removesuffix(".json"): decode(data)
                        for owner, filename, data in saved["modifiers"] if owner == SILENT}
    require(cached_modifiers == modifiers, "Silent Gems biome modifiers were not retained")
    remaining = set(configs)
    for dimension, (tag, reference, size) in BIOMES.items():
        modifier = modifiers[f"{SILENT}:{dimension}_features"]
        require((modifier["type"], modifier["biomes"], modifier["step"]) ==
                ("neoforge:add_features", "#" + tag, "underground_ores"),
                f"{dimension}: unexpected biome modifier")
        expected = set(modifier["features"])
        require(len(expected) == len(modifier["features"]) == size and expected <= remaining
                and all(key.startswith(f"{SILENT}:{dimension}/") for key in expected),
                f"{dimension}: unexpected modifier features")
        remaining -= expected
        matched = tag_members(tag, worldgen["biome_tags"]) & worldgen["biomes"].keys()
        require(reference in matched, f"{reference}: missing from selector")
        for key in sorted(matched):
            slots = Counter(underground(worldgen["biomes"][key]))
            require(all(slots[ore] == 1 for ore in expected), f"{key}: incorrect underground ore entries")
        before = Counter(underground(saved["unmodified"][reference]))
        after = Counter(underground(worldgen["biomes"][reference]))
        require(not before - after, f"{reference}: original underground features were removed")
        observed[dimension] = {"ore_features": size, "matched_biomes": len(matched),
                               "reference_biome": reference, "original_reference_features": before.total()}
    require(not remaining, "Some configured ores do not have a matching biome modifier")
    return observed


def targeted_diagnostics(log):
    return list(dict.fromkeys(line for line in log.splitlines() if (
        ("mod silentgems:" in line and "/worldgen/configured_feature/" in line
         and ("not read:" in line or "skipped:" in line))
        or re.search(r"unknown feature reference:? silentgems:", line)
        or ("mod regions_unexplored:" in line and "noises and density functions are left out:" in line)
    )))


def verify_gem_pack(home, cache, log, pins):
    """Check the required feature pack separately from the base mod-content cache."""
    refs = runpy.run_path(str(Path(__file__).with_name("max_references.py")))
    key = refs["PROVIDER"]
    path = home / "horizon-mods" / f"{key}.hmod"
    provider = pins[key]["sha256"]
    require(sha256(path.read_bytes()).hexdigest() == provider and provider in refs["GEM_PROVIDERS"]
            and pins[key]["version"] == refs["GEM_PROVIDERS"][provider],
            "Changed World Registrations package")
    if provider in refs["STRUCTURE_PROVIDERS"]:
        require(pins[refs["STRUCTURES"]]["sha256"] == refs["SIGNED_STRUCTURES"],
                "Unexpected Repurposed Structures pin")
        refs["structure_placements"](home)
    with ZipFile(path) as archive:
        manifest = tomllib.loads(archive.read("horizon-mod.toml").decode())
        features = refs["verify_gems"](home, archive, manifest)
    # The base loader still skips 28 legacy configured_feature files. The pack
    # finder supplies their equivalents during world creation, after caching.
    require(not re.search(r"unknown feature reference:? silentgems:|wasm mod \S+ refused:", log),
            "Silent Gems feature resolution or WASM loading failed")
    inputs = installed(home, pins)
    configs = {f"{SILENT}:{p.removesuffix('.json')}": json.loads(data) for p, data in features.items()}
    require(not inputs[SILENT]["worldgen/feature"], "Unexpected duplicate feature source")
    original_prefix = f"data/{SILENT}/worldgen/configured_feature/"
    with ZipFile(home / "horizon-mods" / f"{SILENT}.hmod") as original:
        inputs[SILENT]["worldgen/feature"] = {
            f"{SILENT}:{name[len(original_prefix):-5]}": json.loads(original.read(name))
            for name in original.namelist() if name.startswith(original_prefix) and name.endswith(".json")
        }
    names = ("placed_features", "noises", "biomes", "biome_tags")
    tables = {name: load(cache / "worldgen" / f"{name}.json") for name in names}
    # Validate the reference graph against the two sources. Natural generation
    # requires a separate check of the saved level, including its enabled packs.
    pack_noises = None
    if provider in refs["GARDEN_PROVIDERS"]:
        require(pins[REGIONS]["sha256"] == refs["SIGNED_REGIONS"], "Unexpected Regions pin")
        # The base loader skips both firstOctave definitions as a unit. Keep
        # that observation separate from the required pack's corrected inputs.
        with ZipFile(path) as archive:
            records = refs["garden_additions"](archive)
        prefix = f"data/{REGIONS}/worldgen/noise/"
        pack_noises = {f"{REGIONS}:{k[len(prefix):-5]}": v for k, v in records.items() if k.startswith(prefix)}
    return check_bound(inputs, tables, load(cache / "biome-modifiers.json"),
                       embedded=configs, pack_noises=pack_noises)


def verify(home, cache, log, pins):
    require(log.strip(), "Expected a nonempty startup log")
    keys = re.findall(r"content from \d+ mod\(s\) in .*[/\\]mod-content[/\\]([a-f0-9]{16})$", log, re.M)
    require(set(keys) == {cache.name}, "Startup log does not identify the supplied content cache")
    warnings = targeted_diagnostics(log)
    require(not warnings, f"Targeted terrain warnings found ({len(warnings)}): {warnings[0] if warnings else ''}")
    inputs = installed(home, pins)
    names = ("features", "placed_features", "noises", "biomes", "biome_tags")
    worldgen = {name: load(cache / "worldgen" / f"{name}.json") for name in names}
    observations = check_bound(inputs, worldgen, load(cache / "biome-modifiers.json"))
    return {"ok": True, "cache": cache.name, "silent_gems": observations,
            "regions_noises": sorted(NOISES),
            "installed_pins": {key: pins[key] for key in (SILENT, REGIONS)}}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--home", type=Path, required=True, help="Installed Max home")
    parser.add_argument("--cache", type=Path, required=True, help="Resolved mod-content hash directory")
    parser.add_argument("--log", type=Path, required=True, help="Startup diagnostic log")
    args = parser.parse_args(argv)
    pins = runpy.run_path(str(Path(__file__).with_name("max_tab.py")))["pins"]("terrain")
    try:
        report = verify(args.home, args.cache, args.log.read_text(encoding="utf-8", errors="replace"), pins)
    except (OSError, KeyError, TypeError, ValueError, BadZipFile) as error:
        parser.exit(1, f"Terrain check failed: {error}\n")
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
