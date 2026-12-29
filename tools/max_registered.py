"""Check a stopped, launcher-built Max profile without granting or changing trust.

Supply the JSON output of "horizon-launcher instance list --json" from the
same profile. Validate the exact selected installed build, not a nearby
external-source build, an enabled-mod count, or a historical import warning.
"""
import argparse
from copy import deepcopy
from hashlib import sha256
from io import BytesIO
import json
from os.path import lexists
from pathlib import Path
import re
import runpy
import tomllib
from zipfile import BadZipFile, ZipFile

HERE = Path(__file__).resolve().parent
TAB = runpy.run_path(str(HERE / "max_tab.py"))
NATIVE = runpy.run_path(str(HERE / "max_native.py"))
PACK = TAB["PACK_ID"]
LOCK = TAB["LOCK"]


def read(path):
    return json.loads(NATIVE["regular"](path).read_bytes())


def selected(instances, home, sdk):
    rows = [i for i in instances if i["id"] == "pack:" + PACK]
    if len(rows) != 1 or rows[0]["kind"] != "pack" or not home.samefile(rows[0]["home"]):
        raise ValueError("Expected one registered Max instance with the requested home")
    tag = rows[0].get("version")
    if (not isinstance(tag, str) or rows[0].get("pinned") != tag
            or not re.fullmatch("native-" + sdk[:7] + "-[0-9a-f]{12}", tag)):
        raise ValueError("Max is not using the reviewed native engine")
    return tag


def check_receipt(receipt, row, pins):
    if (receipt.get("external_source") is not False or receipt["target"] != "client"
            or receipt["base"] != row["base"] or receipt["horizon"] != row["sdk"]
            or receipt["horizon_mixins"] != row["mixins"] or receipt["profile"] != "optimized"
            or receipt["route"] != "prebuilt"):
        raise ValueError("Wrong native build origin, target or engine")
    actual = {m["id"]: (m["version"], m["sha256"]) for m in receipt["mods"]}
    if (receipt["left_out"] or len(actual) != len(receipt["mods"]) or actual != pins):
        omitted = sorted(pins.keys() - actual.keys())
        raise ValueError(f"Incomplete or changed native build. Missing {omitted}")


def check_profile(home, expected, record, row):
    """After activation, held_off records what happened at import, not live state."""
    if (record["id"] != PACK or record["version"] != row["version"]
            or record["sha256"] != row["sha256"]
            or sorted(record["mods"]) != sorted(k + " " + v["version"] for k, v in expected.items())):
        raise ValueError("Unexpected pack version or project set")
    flags = NATIVE["regular"](home / "horizon-mods.txt").read_text(encoding="utf-8-sig").splitlines()
    if sorted(flags) != sorted(f"mod.{key}:true" for key in expected):
        raise ValueError("The exact Max mod set must be enabled once each")
    for kind, folder in (("mod", "horizon-mods"), ("native-mod", "horizon-native-mods")):
        archives = NATIVE["NATIVE"]["directory"](home / folder)
        files = {p.name for p in archives.iterdir() if p.suffix.lower() == ".hmod"}
        projects = {key for key, pin in expected.items() if pin["kind"] == kind}
        if files != {key + ".hmod" for key in projects}:
            raise ValueError(f"Unexpected {folder} archives")
        for key in sorted(projects):
            path = NATIVE["regular"](archives / (key + ".hmod"))
            if sha256(path.read_bytes()).hexdigest() != expected[key]["sha256"]:
                raise ValueError(f"Changed package {key}")


def check_build(folder, receipt, pins, home):
    NATIVE["verify_libraries"](folder, receipt, pins)
    for item in receipt["libraries"]:
        key = item["mod"]
        version = pins[key][0] if item["kind"] == "mod" else "0"
        if item["identity"] != f"{receipt['horizon']} {key} {version} {receipt['rust']}":
            raise ValueError(f"Wrong library identity for {key}")
        if NATIVE["NATIVE"]["sha"](folder / item["file"]) != item["sha256"]:
            raise ValueError(f"Changed compiled library for {item['mod']}")
    sources = NATIVE["NATIVE"]["directory"](folder / "horizon-native-mods")
    if {p.name for p in sources.iterdir()} != pins.keys():
        raise ValueError("Unexpected installed native source trees")
    for key, (_, digest) in pins.items():
        tree = NATIVE["NATIVE"]["directory"](sources / key)
        if NATIVE["CHECK"]["source_hash"](tree) != digest:
            raise ValueError(f"Changed source for {key}")
        with ZipFile(home / "horizon-native-mods" / (key + ".hmod")) as z:
            uses = z.read("uses.json") if "uses.json" in z.namelist() else None
        table = tree / "uses.json"
        installed = NATIVE["regular"](table).read_bytes() if table.exists() else None
        if installed != uses:
            raise ValueError(f"Changed SDK report for {key}")


def declared_sides(home, expected):
    sides = {}
    for name, pin in expected.items():
        folder = "horizon-native-mods" if pin["kind"] == "native-mod" else "horizon-mods"
        with ZipFile(home / folder / (name + ".hmod")) as archive:
            sides[name] = tomllib.loads(archive.read("horizon-mod.toml").decode())["side"]
    return sides


def check_session(home, log, receipt, expected, target="registered", *, server_log=None):
    jade = runpy.run_path(str(HERE / "max_jade.py"))
    cache = jade["session_cache"](home, log)
    viewer = jade["session"](home, log)
    TAB["runtime_files"](home, cache, receipt, target)
    if target in TAB["GEM_TARGETS"] and "wasm mods loaded (31):" not in log:
        raise ValueError(f"Missing {target} client WASM startup count")
    sides = declared_sides(home, expected)
    if read(cache / "horizon-enabled-mods.json") != sides:
        raise ValueError("The game did not load the declared mod sides")
    if target in TAB["NIGHTLY_TARGETS"]:
        viewer["terrain"] = check_terrain(home, cache, log, expected)
    if target in TAB["PLACEMENT_TARGETS"]:
        viewer["placements_verified"] = check_placement_session(home, cache, log, target=target)
    if target in TAB["HYACINTH_TARGETS"]:
        viewer["hyacinth_verified"] = check_hyacinth(home, cache, log, target=target)
    if target in TAB["REFERENCE_TARGETS"]:
        viewer["registrations"] = TAB["references"](home, expected, cache=cache, log=log, server_log=server_log)
    if target in TAB["ATLAS_TARGETS"]:
        viewer["texture_layers"] = check_layer_sources(home, log, target)
    return dict(viewer, server_set=sum(v != "client" for v in sides.values()),
                client_only=sum(v == "client" for v in sides.values()))


def check_layer_sources(home, log, target):
    """Verify each moved atlas declaration appears exactly once in the reviewed sources."""
    layers = {"farmersdelight": {"blocks", "items"}, "expandeddelight": {"blocks", "items"},
              "toms_storage": {"blocks"}, "things": {"blocks"}}
    suppliers = set(layers) if target in TAB["NIGHTLY_TARGETS"] else set(layers) - {"things"}
    prefix = "assets/minecraft/atlases/"
    for name in sorted(suppliers):
        with ZipFile(home / "horizon-native-mods" / (name + ".hmod")) as archive:
            files = [f for f in archive.namelist() if f.startswith(prefix) and not f.endswith("/")]
            if sorted(files) != sorted(prefix + part + ".json" for part in layers[name]):
                raise ValueError(f"Unexpected atlas declarations for {name}")
            for path in files:
                if json.loads(archive.read(path)) != {"sources": [{"type": name + ":layers"}]}:
                    raise ValueError(f"Unrecognized layer source in {name}")
    with ZipFile(home / "resourcepacks/infinity-layers.zip") as overlay:
        files = [f for f in overlay.namelist() if f.startswith(prefix)]
        if target in TAB["NIGHTLY_TARGETS"]:
            if files:
                raise ValueError("Duplicate atlas in the resource pack")
        elif (files != [prefix + "blocks.json"] or
              json.loads(overlay.read(files[0])) != {"sources": [{"type": "things:layers"}]}):
            raise ValueError("Missing the fallback Things atlas")
        for path in ("expandeddelight/models/block/cinnamon_sapling",
                     "regions_unexplored/models/block/blue_crystalite"):
            if overlay.namelist().count("assets/" + path + ".json") != 1:
                raise ValueError(f"Missing model override for {path}")
    if any("unknown sprite source type " + name + ":layers" in log for name in layers):
        raise ValueError("The game client skipped a required sprite source")
    return dict(providers=sorted(suppliers), fallback=target not in TAB["NIGHTLY_TARGETS"], declarations=6)


def check_terrain(home, cache, log, expected):
    """Check the active 28 ore definitions, their placements and the two noise repairs."""
    terrain = runpy.run_path(str(HERE / "max_terrain.py"))
    if expected["silentgems"]["sha256"] == LOCK["world-gems"]["replace"]["silentgems"]["sha256"]:
        return {"source": "embedded pack and cached placements",
                "definitions": terrain["verify_gem_pack"](home, cache, log, expected)}
    return terrain["verify"](home, cache, log, expected)["silent_gems"]


def check_placement_session(home, cache, log, *, target="placement"):
    docs = TAB["installed_placements"](home, target)
    placed = read(cache / "worldgen/placed_features.json")
    for key, doc in docs.items():
        active = placed.get(key)
        if isinstance(active, str):
            active = json.loads(active)
        if target in TAB["KITCHEN_TARGETS"] and key.startswith("repurposed_structures:"):
            # The base cache predates the pack finder. Test both the original
            # cached payload and its reviewed replacement, never conflate them.
            doc = deepcopy(doc)
            predicate = doc["placement"][0]["predicate"]
            predicate["state"] = {"Name": predicate["state"]}
        if target in TAB["REGIONS_TARGETS"] and key.startswith("regions_unexplored:"):
            doc = deepcopy(doc)
            doc["placement"][-2] = {"type": "minecraft:random_offset", "xz_spread": 0, "y_spread": 1}
        if active != doc or f"placed feature {key} cannot be placed:" in log:
            raise ValueError(f"Targeted placement is missing or rejected: {key}")
    return len(docs)


def check_hyacinth(home, cache, log, *, target=None):
    """Require both active definitions and fail if either one was rejected."""
    trial = runpy.run_path(str(HERE / "max_hyacinth.py"))
    key = trial["KEY"]
    provider = home / "horizon-mods" / (trial["PROVIDER"] + ".hmod")
    with ZipFile(provider) as archive:
        configured = json.loads(archive.read(trial["FEATURE"]))
        placed = json.loads(archive.read(trial["PLACED"]))
    effective = configured
    if target in TAB["REGIONS_TARGETS"]:
        refs = runpy.run_path(str(HERE / "max_references.py"))
        effective = refs["garden_records"](home)[trial["FEATURE"]]
    if effective != {"type": "minecraft:multiface_growth", **trial["SETTINGS"]} or placed["feature"] != key:
        raise ValueError("Unexpected Hyacinth configuration or placement")
    for table, expected in (("features", configured), ("placed_features", placed)):
        active = read(cache / "worldgen" / f"{table}.json").get(key)
        if isinstance(active, str):
            active = json.loads(active)
        if active != expected or f"feature {key} cannot be placed:" in log:
            raise ValueError(f"Hyacinth missing or rejected in {table}")
    return True


def server_cache(log, *, wasm=15):
    keys = re.findall(r"content from \d+ mod\(s\) in .*[/\\]mod-content[/\\]([a-f0-9]{16})$", log, re.M)
    ready = "[Server thread/INFO]: Done ("
    saved = "[Server thread/INFO]: Saving worlds"
    if (len(keys) != 1 or log.count(ready) != 1 or log.find(saved) < log.index(ready)
            or f"wasm mods loaded ({wasm}):" not in log or "[Server thread/ERROR]" in log
            or re.search(r"(?im)^(?:Horizon: )?wasm mod \S+ refused:", log)
            or re.search(r"(?i)trapped|epoch deadline|stopped (?:its )?group|timed out", log)):
        raise ValueError("Expected one clean dedicated startup and save")
    return keys[0]


def enabled_gem_pack(log, *, require_ore_loot=False):
    """The base worldgen cache predates required packs. Check the final server command reply."""
    refs = runpy.run_path(str(HERE / "max_references.py"))
    pack = "mod/" + refs["PROVIDER"] + ":" + refs["GEM_ROOT"].rstrip("/")
    session = log.partition("[Server thread/INFO]: Done (")[2].partition("[Server thread/INFO]: Saving worlds")[0]
    reports = re.findall(
        r"(?m)^(?:\[\d\d:\d\d:\d\d\] )?\[Server thread/INFO\]: System chat: "
        r"There (?:is|are) \d+ data pack\(s\) enabled: ([^\r\n]*)", session)
    if not reports or f"[{pack} (built-in)]" not in reports[-1].split(", "):
        raise ValueError("Run datapack list enabled before stopping the server to verify the Silent Gems pack")
    if require_ore_loot:
        loot = refs["ORCHARD_POWAH_PACK_ID"]
        if f"[{loot} (built-in)]" not in reports[-1].split(", "):
            raise ValueError("Missing required Powah loot pack")
    return pack


def check_server(home, expected, server, log, *, target="registered", server_jars=None):
    """Check cached server IDs and actual archives, without trusting paths in the log."""
    wasm = 16 if target in TAB["GEM_TARGETS"] else 15
    key = server_cache(log, wasm=wasm)
    if target in TAB["GEM_TARGETS"]:
        enabled_gem_pack(log, require_ore_loot=target in TAB["ORE_LOOT_TARGETS"])
    ids = {k: v for k, v in declared_sides(home, expected).items() if v != "client"}
    if (len(ids) != 104 or read(server / ".horizon-cache/mod-content" / key /
                                "horizon-enabled-mods.json") != ids):
        raise ValueError("Unexpected dedicated server mod set")
    flags = NATIVE["regular"](server / "horizon-mods.txt").read_text(encoding="utf-8-sig").splitlines()
    if sorted(flags) != sorted(f"mod.{k}:true" for k in ids):
        raise ValueError("Server enablement differs from the shared mod set")
    archives = {k + ".hmod": expected[k]["sha256"] for k in ids if expected[k]["kind"] == "mod"}
    folder = NATIVE["NATIVE"]["directory"](server / "horizon-mods")
    actual = {p.name: sha256(NATIVE["regular"](p).read_bytes()).hexdigest()
              for p in folder.iterdir() if p.suffix.lower() == ".hmod"}
    if actual != archives:
        raise ValueError("Server packages differ from the reviewed client")
    result = dict(mods=len(ids), archives=len(archives), wasm=wasm, saved=True)
    # The content files above match by digest. Use the client for checks
    # needing both the original native archive and these shared data files.
    providers = home if target in TAB["REGIONS_TARGETS"] else server
    if target in TAB["NIGHTLY_TARGETS"]:
        result["terrain"] = check_terrain(server, server / ".horizon-cache/mod-content" / key, log, expected)
    if target in TAB["PLACEMENT_TARGETS"]:
        result["placements_verified"] = check_placement_session(
            providers, server / ".horizon-cache/mod-content" / key, log, target=target)
    if target in TAB["HYACINTH_TARGETS"]:
        result["hyacinth_verified"] = check_hyacinth(
            providers, server / ".horizon-cache/mod-content" / key, log, target=target)
    if target in TAB["REFERENCE_TARGETS"]:
        result["registrations"] = TAB["references"](
            server, expected, store=server_jars, cache=server / ".horizon-cache/mod-content" / key,
            log=log, native_home=home)
    if target in TAB["FLOWERS_TARGETS"]:
        flowers = runpy.run_path(str(HERE / "max_tall_flowers.py"))
        provider = NATIVE["regular"](folder / "regions_unexplored.hmod")
        result["tall_flowers"] = flowers["check_bound"](
            provider.read_bytes(), server / ".horizon-cache/mod-content" / key, log,
            garden_home=providers if target in TAB["REGIONS_TARGETS"] else None)
    return result


def selected_resources(data):
    """Read a single vanilla resourcePacks line. Do not infer activation from ZIPs."""
    rows = [line.removeprefix("resourcePacks:") for line in data.decode("utf-8-sig").splitlines()
            if line.startswith("resourcePacks:")]
    if not rows:
        return []
    if len(rows) != 1:
        raise ValueError("Multiple resourcePacks entries")
    names = json.loads(rows[0])
    if not isinstance(names, list) or not all(isinstance(name, str) for name in names):
        raise ValueError("Invalid resourcePacks entries")
    return names


def check_selection(home, data):
    """Compare only the Max packs, leaving custom packs and preferences alone."""
    with ZipFile(BytesIO(data)) as pack:
        if "overrides/options.txt" not in pack.namelist():
            return None
        expected = selected_resources(pack.read("overrides/options.txt"))
    if not expected:
        return None
    options = home / "options.txt"
    try:
        active = selected_resources(NATIVE["regular"](options).read_bytes()) if options.exists() else []
    except (ValueError, RecursionError):
        return {"matches": False, "error": "Cannot verify resourcePacks in options.txt"}
    selected = [name for name in active if name in expected]
    return {"matches": selected == expected, "expected": expected, "selected": selected,
            "inactive": [name for name in expected if name not in selected]}


def registered_archive(home, row):
    """Read the active Max archive. Horizon keeps older versions on in-place upgrades."""
    version = row["version"]
    if not isinstance(version, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9.+_-]*", version):
        raise ValueError("Invalid Max archive version")
    filename = f"{PACK}-{version}.hpack"
    path = home.parent / filename
    # Two local trials used short Windows names. Never use these to mask
    # a damaged file, a link or a different pack version.
    if not lexists(path):
        for target, name in (("process", "max-process.hpack"), ("plain-jei", "max-viewer.hpack")):
            trial = TAB["LOCK"][target]
            if row["version"] == trial["version"] and row["sha256"] == trial["sha256"]:
                path = home.parent / name
                break
    data = NATIVE["regular"](path).read_bytes()
    if sha256(data).hexdigest() != row["sha256"]:
        raise ValueError("Installed pack archive differs from the reviewed Max version")
    return data


def check_overrides(home, row, *, require_resources=False):
    """Report first-install defaults separately from a successful mod build."""
    data = registered_archive(home, row)
    differences = TAB["override_differences"](home, data)
    resources = [path for paths in differences.values() for path in paths
                 if path.startswith("resourcepacks/") and path.endswith(".zip")]
    if resources and require_resources:
        raise ValueError("Missing or changed Max resource packs: " + ", ".join(sorted(resources))
                         + ". Check a fresh instance before using this profile as a baseline.")
    result = dict(differences, resource_packs_match=not resources)
    selection = check_selection(home, data)
    if selection is not None:
        result["resource_selection"] = selection
        if not selection["matches"] and require_resources:
            detail = selection.get("error") or ", ".join(selection["inactive"]) or "unexpected order or duplicates"
            raise ValueError("Check Max resource pack selection in options.txt: " + detail)
    return result


def verify(home, versions, instances, log=None, server=None, *, target="registered", server_jars=None,
           require_resources=False):
    home = NATIVE["NATIVE"]["directory"](home.absolute())
    versions = NATIVE["NATIVE"]["directory"](versions.absolute())
    if target not in TAB["STOCK_TARGETS"]:
        raise ValueError("Expected a stock-importable candidate with reviewed native sources")
    row = TAB["metadata"](target)
    tag = selected(instances, home, row["sdk"])
    expected = TAB["pins"](target)
    hashes = TAB["native_sources"](target)
    pins = {k: (p["version"], hashes[k]) for k, p in expected.items() if p["kind"] == "native-mod"}
    folder = NATIVE["NATIVE"]["directory"](versions / tag)
    receipt = read(folder / "native-mods.json")
    check_receipt(receipt, row, pins)
    for name in (".installed", "horizon-client.exe", "horizon-server.exe"):
        NATIVE["regular"](folder / name)
    check_profile(home, expected, read(home.parent / "pack.json"), row)
    if target in TAB["PLACEMENT_TARGETS"] and log is None:
        TAB["installed_placements"](home, target)
    check_build(folder, receipt, pins, home)
    if NATIVE["WORKSHOP"]["native_options"](hashes) != (True, True):
        raise ValueError("Expected seed drops and safe quarry output")
    result = dict(version=row["version"], engine=tag, base=row["base"], enabled=len(expected),
                  compiled=len(pins), libraries=len(receipt["libraries"]), excluded=[])
    if target in TAB["ART_TARGETS"] or require_resources:
        result["defaults"] = check_overrides(home, row, require_resources=require_resources)
    if target in TAB["ART_TARGETS"]:
        result["embedded_assets_verified"] = TAB["verify_art"](TAB["art_archives"](home))
    if target in TAB["REFERENCE_TARGETS"] and log is None:
        result["registrations"] = TAB["references"](home, expected)
    server_log = None
    if server is not None:
        folder, output = server
        server_log = output.read_text(encoding="utf-8-sig")
        result["dedicated"] = check_server(home, expected, folder, server_log,
                                           target=target, server_jars=server_jars)
    if log is not None:
        result["runtime"] = check_session(home, log.read_text(encoding="utf-8-sig"), receipt, expected, target,
                                          server_log=server_log)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("home", type=Path)
    parser.add_argument("versions", type=Path)
    parser.add_argument("instances", type=Path, help="Launcher instance list JSON")
    parser.add_argument("--log", type=Path, help="Also check the client log, cached mod IDs and side declarations")
    parser.add_argument("--require-resources", action="store_true",
                        help="Require unchanged Max ZIPs and their selection in the packaged order")
    parser.add_argument("--server-jars", type=Path, help="Dedicated HORIZON_HOME/jars for the reference trial")
    parser.add_argument("--server", nargs=2, type=Path, metavar=("FOLDER", "LOG"),
                        help="Check the separate dedicated server folder and console log")
    parser.add_argument("--target", choices=TAB["STOCK_TARGETS"], default="registered",
                        help="Explicit private Max version to check")
    args = parser.parse_args()
    try:
        result = verify(args.home, args.versions, read(args.instances), args.log, args.server,
                        target=args.target, server_jars=args.server_jars, require_resources=args.require_resources)
        print(json.dumps(result, indent=2))
    except (ValueError, KeyError, OSError, BadZipFile, TypeError) as exc:
        parser.error(str(exc))
