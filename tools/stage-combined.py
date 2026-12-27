"""Prepare a complete disposable Harvest pair. No trust, build, launcher or EULA changes."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import runpy
import subprocess
import tempfile
import tomllib
from zipfile import BadZipFile, ZipFile

TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parent
WORLD = "InfinityHarvest"
FEATURE_ZIP = "zzz_infinity_features.zip"
# Reviewed append-only Certus fix on the feature ZIP from combined-trial.json.
WORKSHOP_FEATURE_SHA256 = "3d4d527c47cefb67bb52a36a6c2305de9f5ff3da478de8d35f2b0db7c2f7bb8f"
QUEST = "infinity_expedition_harvest"
FRONTIER = "infinity_expedition_frontier"
MATERIAL = "infinity_workshop"
MATERIAL_HASH = "d1b0b1c72453eb474284368335dde572a45e4710097eab6abbf2b52c5e70e37e"
QUEST_HASH = "e717cd78c2a6f42e6930bf9f1f7b9a89bded2cc8ac14fc459ccaf4027ec2be1f"
CAPSTONE = "infinity_workshop_capstone"
CAPSTONE_PATH = Path("progression/endgame/build/infinity_workshop_capstone-0.1.0.hmod")
CAPSTONE_HASH = "0e583a5d865936c7d4f6b97a003cc9f21d3e3265ee134d0800fe6ea07ecb4216"


def tool(name):
    return runpy.run_path(str(TOOLS / (name + ".py")))


def read(name):
    return json.loads((ROOT / name).read_bytes())


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def outlands_pins():
    lock = read("pack/outlands.json")
    base = read("pack/frontier.json")
    if lock["api"] != "0.2" or any(lock[key] != base[key] for key in ("horizon", "game", "sdk_files")):
        raise ValueError("Outlands target differs from the pinned Horizon SDK")
    pins = {key: pin for key, pin in lock["packages"].items() if pin["kind"] == "wasm"}
    sides = [pin["side"] for pin in pins.values()]
    if sorted(sides) != ["both"] * 3 + ["client"] * 4 + ["server"]:
        raise ValueError("Expected eight Outlands WASM pins and their reviewed sides")
    return pins


def outlands_for_side(pins, side):
    # A desktop profile also runs an integrated server.
    return {key: pin for key, pin in pins.items() if side == "client" or pin["side"] != "client"}


def archives(folder, cache, local, *, workshop=False, foundry_jei=False, outlands=False):
    """One verified download per missing input. Hand temporary hard links to all stages."""
    release_name = tool("trial-sources")["released_filename"]
    cache.mkdir(exist_ok=True, parents=True)
    folder.mkdir()
    pins = read("pack/native.lock.json") | {
        k: v for k, v in read("pack/next-trials.json")["candidates"].items() if v["kind"] == "native"}
    for layer in ("harvest", "automation"):
        pins.update(read(f"pack/{layer}.json")["packages"])

    if workshop:
        pins.update(read("pack/workshop.json")["packages"])

    if foundry_jei:
        pins.update(read("pack/foundry-jei.json")["packages"])
    if outlands:
        additions = outlands_pins()
        if pins.keys() & additions.keys():
            raise ValueError("Outlands pin repeats a prior package ID")
        pins.update(additions)
        names = [release_name(pin["url"]).casefold() for pin in pins.values()]
        if len(names) != len(set(names)):
            raise ValueError("Outlands inputs have duplicate archive filenames")

    def obtain(item):
        key, pin = item
        name = release_name(pin["url"])
        dest = folder / name
        path = cache / (pin["sha256"] + ".hmod")
        if (cache.parent / name).is_file() and digest(cache.parent / name) == pin["sha256"]:
            path = cache.parent / name
        if local and (local / name).exists():
            path = local / name
        if not path.exists():
            with tempfile.TemporaryDirectory(dir=cache) as temp:
                incoming = Path(temp) / name
                subprocess.run(["curl", "--proto", "=https", "--proto-redir", "=https", "-fsSL",
                                "--max-filesize", str(pin.get("size", 512 * 1024 ** 2)),
                                "--retry", "3", "--max-time", "120", pin["url"], "-o", str(incoming)], check=True)
                if digest(incoming) != pin["sha256"]:
                    raise ValueError(f"Download differs from pin: {key}")
                path.hardlink_to(incoming)
        if path.is_symlink() or not path.is_file() or digest(path) != pin["sha256"]:
            raise ValueError(f"Check local archive for {key}")
        dest.hardlink_to(path)

    with ThreadPoolExecutor(4) as workers:
        list(workers.map(obtain, pins.items()))


def verify_profiles(root, reference, *, workshop=False, foundry_jei=False, outlands=None):
    expected = reference["profiles"]
    # The combined trial is historical. Frontier is maintained in the active content lock.
    frontier = read("pack/content.lock.json")[FRONTIER]
    frontier_identity = {field: frontier[field] for field in ("version", "sha256")}
    profiles = {}
    harvest = tool("stage-harvest")
    for side, label in (("server", "server"), ("client", "guest")):
        home = root / side
        _, flags = harvest["read_flags"](home / "horizon-mods.txt")
        actual = {}
        for path in sorted((home / "horizon-mods").glob("*.hmod")):
            with ZipFile(path) as package:
                manifest = tomllib.loads(package.read("horizon-mod.toml").decode())
            key = manifest["id"]
            if key in actual or not flags.get(key):
                raise ValueError(f"Duplicate or disabled {side} package: {key}")
            actual[key] = {"version": manifest["version"], "sha256": digest(path)}
        wanted = dict(expected[label]["mods"])
        if FRONTIER not in wanted:
            raise ValueError(f"Missing {side} Frontier entry in combined trial reference")
        del wanted["vaststar"]
        wanted[QUEST] = {"version": "0.1.0", "sha256": QUEST_HASH}
        if workshop:
            wanted[MATERIAL] = {"version": "0.1.0", "sha256": MATERIAL_HASH}
        if foundry_jei:
            del wanted["jei_horizon"]
            if "jei_horizon" in flags:
                raise ValueError("Unexpected WASM viewer flag")
        if outlands:
            for key, pin in outlands_for_side(outlands, side).items():
                wanted[key] = {field: pin[field] for field in ("version", "sha256")}
        wanted[FRONTIER] = frontier_identity
        if wanted != actual:
            diff = sorted(k for k in wanted.keys() | actual.keys() if wanted.get(k) != actual.get(k))
            raise ValueError(f"Unexpected {side} package set: {diff}")
        profiles[side] = actual
    return profiles


def add_outlands(homes, source, inputs, cache):
    frontier = tool("build-frontier")
    expand = frontier["EXPAND"]
    lock = read("pack/outlands.json")
    registry = read("database/horizon-ports.json")
    calls = frontier["load_sdk"](cache, "calls.json", lock["sdk_files"]["calls.json"])
    surface = frontier["load_sdk"](cache, "surface.json", lock["sdk_files"]["surface.json"])
    allowed = {lock["horizon"], *(calls["loads"]["sdks"] if calls["loads"]["unused_calls"] else [])}
    hashes = dict(frontier["surface_hashes"](surface))
    pins = outlands_pins()
    incoming = {}
    for key, pin in pins.items():
        frontier["check_registry"](key, pin, registry[key])
        if expand["download_name"](pin["url"]) != pin["file"]:
            raise ValueError(f"Outlands archive filename differs for {key}")
        path = inputs / pin["file"]
        package = frontier["check_archive"](key, pin, path)
        with ZipFile(path) as archive:
            usage = archive.read("uses.json")
        if hashlib.sha256(usage).hexdigest() != pin["uses_sha256"]:
            raise ValueError(f"Outlands SDK metadata differs for {key}")
        if pin.get("wasm_denied_imports_unused") and not calls["loads"]["unused_calls"]:
            raise ValueError(f"Outlands SDK cannot ignore unused imports for {key}")
        frontier["check_sdk"](key, json.loads(usage), pin["sdk"], allowed, hashes)
        incoming[key] = package

    capstone = ROOT / CAPSTONE_PATH
    pins[CAPSTONE] = {
        "version": "0.1.0", "sha256": CAPSTONE_HASH, "size": capstone.stat().st_size,
        "file": capstone.name, "side": "both", "api": "0.2", "kind": "data",
    }
    incoming[CAPSTONE] = expand["inspect"](capstone, CAPSTONE, pins[CAPSTONE])
    # Native prerequisites have already been checked against the locked source receipts.
    native = [
        expand["Package"](path.parent, tomllib.loads(path.read_text("utf8")), {}, [])
        for path in sorted(source.glob("*/horizon-mod.toml"))
    ]
    plans = []
    for side, home in homes:
        existing = expand["base_packages"](home)
        _, flags = tool("stage-harvest")["read_flags"](home / "horizon-mods.txt")
        selected = [incoming[key] for key in outlands_for_side(pins, side)]
        if any(package.id in flags for package in selected):
            raise ValueError(f"Outlands flag is already present for {side}")
        if side == "client":
            # Check integrated placement and the client lane separately.
            expand["verify_side"](existing + native, selected)
        applicable = {side, "both"}
        expand["verify_side"](
            [p for p in existing + native if p.manifest["side"] in applicable],
            [p for p in selected if p.manifest["side"] in applicable],
        )
        plans.append((home, selected))
    for home, selected in plans:
        for package in selected:
            (home / "horizon-mods" / package.path.name).hardlink_to(package.path)
        with (home / "horizon-mods.txt").open("ab") as stream:
            stream.write("".join(f"\nmod.{package.id}:true\n" for package in selected).encode())
    return pins


def remove_trial_viewer(home):
    """Remove only the locked WASM link from an unpublished stage."""
    pin = read("pack/pack.lock.json")["jei_horizon"]
    path = home / "horizon-mods" / pin["url"].split("/")[-1]
    flags = home / "horizon-mods.txt"
    before = flags.read_bytes()
    lines = before.splitlines(keepends=True)
    matches = [line for line in lines if line.strip().startswith(b"mod.jei_horizon:")]
    if (path.is_symlink() or flags.is_symlink() or digest(path) != pin["sha256"]
            or len(matches) != 1 or matches[0].strip() != b"mod.jei_horizon:true"):
        raise ValueError("Expected one locked WASM viewer and its enabled flag")
    path.unlink()
    flags.write_bytes(b"".join(line for line in lines if line != matches[0]))


def expected_world_hashes(reference, *, workshop=False):
    hashes = dict(reference["world"])
    if workshop:
        if FEATURE_ZIP not in hashes:
            raise ValueError("Missing original feature ZIP pin")
        hashes[FEATURE_ZIP] = WORKSHOP_FEATURE_SHA256
    return hashes


def verify_world(world, expected):
    packs = world / "datapacks"
    if (world.is_symlink() or world.resolve() != world.absolute() or not world.is_dir()
            or packs.is_symlink() or packs.resolve() != packs.absolute() or not packs.is_dir()
            or {entry.name for entry in world.iterdir()} != {"datapacks"}):
        raise ValueError(f"Expected an uninitialized combined world at {world}")
    files = list(packs.iterdir())
    if any(path.is_symlink() or not path.is_file() for path in files):
        raise ValueError(f"Expected ordinary world-pack files at {packs}")
    hashes = {path.name: digest(path) for path in files}
    if hashes != expected:
        raise ValueError(f"World packs differ from verified inputs at {packs}")
    return hashes


def stage_workshop_certus(server_packs, client_world, server_mods, client_mods):
    """Repair the unpublished host overlay and stage a matching solo world."""
    if client_world.exists() or client_world.is_symlink():
        raise ValueError("Expected an unused Workshop client world folder")
    if any(entry.name != "datapacks" for entry in server_packs.parent.iterdir()):
        raise ValueError("Expected an unused Workshop server world folder")
    repair = runpy.run_path(str(ROOT / "integrations/features/patch-certus-overlay.py"))
    recipe = repair["certus_recipe"](server_mods)
    if repair["certus_recipe"](client_mods) != recipe:
        raise ValueError("Workshop client and server Certus recipes differ")

    source = server_packs / FEATURE_ZIP
    if source.is_symlink():
        raise ValueError("Refusing a redirected Workshop feature overlay")
    payload = repair["build"](source, recipe)
    if hashlib.sha256(payload).hexdigest() != WORKSHOP_FEATURE_SHA256:
        raise ValueError("Generated Workshop feature ZIP differs from the reviewed Certus pin")
    # Replace only the private stage's link. Never modify the shared cache inode.
    with tempfile.TemporaryDirectory(dir=server_packs) as temporary:
        repaired = Path(temporary) / source.name
        repaired.write_bytes(payload)
        repaired.replace(source)

    client_packs = client_world / "datapacks"
    client_world.parent.mkdir(parents=True, exist_ok=True)
    client_world.mkdir()
    client_packs.mkdir()
    for archive in sorted(server_packs.glob("*.zip")):
        (client_packs / archive.name).hardlink_to(archive)


def prepare(root, sdk, cache, inputs, *, workshop=False, foundry_jei=False, outlands=False):
    trial = tool("stage-trial")
    trial["stage"](root, inputs, share=True, outlands=outlands)
    source, client, server = (root / part for part in ("native-source", "client", "server"))
    homes = [("server", server), ("client", client)]
    harvest = tool("stage-harvest")
    harvest["stage"](source, homes, sdk, inputs, offline=True, apply=True)
    tool("stage-recipes")["deploy"](source, [client, server], True)
    world = server / WORLD
    report = tool("stage-content")["stage"](
        ROOT / "database/content-catalog.json", source, homes, cache, inputs, apply=True, world=world)
    if report["required_blockers"]:
        raise ValueError(f"Blocked packages: {report['required_blockers']}")
    tool("stage-automation")["stage"](source, sdk, inputs, offline=True, apply=True)
    if workshop:
        tool("stage-automation")["stage"](source, sdk, inputs, offline=True, apply=True, workshop=True)
    if foundry_jei:
        tool("stage-automation")["stage"](source, sdk, inputs, offline=True, apply=True, foundry_jei=True)
        # The stock 32-project digest was checked before adding the native viewer.
        routing = runpy.run_path(str(ROOT / "integrations/automation/route-commands.py"))
        routing["apply_local"](source / "dimstorage")
        for home in (client, server):
            remove_trial_viewer(home)
    (server / "server.toml").write_text(
        '[server]\nbind = "127.0.0.1"\nonline_mode = true\n\n[world]\nname = "InfinityHarvest"\n\n[engine]\npath = "REQUIRES_VERIFIED_NATIVE_BUILD.exe"\n', "utf8")
    tool("install-world-registrations")["install"](
        server, [client], cache / "combined-registrations.hmod", apply=True, fresh=True)
    addons = [(QUEST, ROOT / "progression/build", QUEST_HASH)]
    if workshop:
        addons.append((MATERIAL, ROOT / "integrations/materials/build", MATERIAL_HASH))
    for key, folder, checksum in addons:
        addon = folder / f"{key}-0.1.0.hmod"
        if digest(addon) != checksum:
            raise ValueError(f"Combined add-on differs from pin: {key}")
        for _, home in homes:
            (home / "horizon-mods" / addon.name).hardlink_to(addon)
            with (home / "horizon-mods.txt").open("ab") as stream:
                stream.write(f"\nmod.{key}:true\n".encode())
    reference = read("tests/combined-trial.json")
    profiles = verify_profiles(root, reference, workshop=workshop, foundry_jei=foundry_jei)
    datapacks = world / "datapacks"
    tool("install-world-fixes")["install"](server, source, datapacks, apply=True)
    world_files = verify_world(world, expected_world_hashes(reference))
    if workshop:
        client_world = client / "saves" / WORLD
        stage_workshop_certus(datapacks, client_world, server / "horizon-mods", client / "horizon-mods")
        expected_world = expected_world_hashes(reference, workshop=True)
        world_files = verify_world(world, expected_world)
        verify_world(client_world, expected_world)
    check = tool("check-trial")
    target, pins = check["native_pins"](automation=True, workshop=workshop, foundry_jei=foundry_jei)
    sources = {key: check["source_hash"](source / key, pin) for key, pin in pins.items()}
    expected = dict(reference["native"])
    if workshop:
        expected.update({k: v["version"] for k, v in read("pack/workshop.json")["packages"].items()})
    if foundry_jei:
        expected["jei_hzn"] = read("pack/foundry-jei.json")["packages"]["jei_hzn"]["version"]
    if ({k: v["version"] for k, v in pins.items()} != expected
            or {p.name for p in source.iterdir() if p.is_dir()} != set(expected)):
        raise ValueError("Native projects differ from the Automation build")
    if outlands:
        # Only change the temporary, unpublished Workshop + Outlands stage.
        upgrade = read("pack/workshop-lootr.json")
        tool("workshop-lootr")["install"](source / "lootr", cache, upgrade)
        sources["lootr"] = check["source_hash"](source / "lootr", pins["lootr"])
        if sources["lootr"] != upgrade["source"]:
            raise ValueError("Unexpected Lootr revision after staging")
        chest = read("pack/workshop-dimstorage.json")
        tool("workshop-dimstorage")["install"](source / "dimstorage", chest)
        sources["dimstorage"] = chest["source"]
        terminal = read("pack/workshop-terminal.json")
        tool("workshop-terminal")["install_jei"](source / "jei_hzn", terminal)
        sources["jei_hzn"] = terminal["jei"]["source"]
        additions = add_outlands(homes, source, inputs, cache)
        textures = runpy.run_path(str(ROOT / "integrations/textures/build-elevator-textures.py"))
        elevator = read("pack/workshop.json")["packages"]["elevatorid"]
        local_pack = textures["prepare"](inputs / tool("trial-sources")["released_filename"](elevator["url"]))
        folder = client / "resourcepacks"
        folder.mkdir(exist_ok=True)
        with (folder / "elevator-chunkmap.zip").open("xb") as output:
            output.write(local_pack)
        if pins["xnet"]["version"] != "0.2.51":
            raise ValueError("Review XNet block models for the new version")
        render = runpy.run_path(str(ROOT / "integrations/textures/build-xnet-models.py"))
        with (folder / "infinity-xnet.zip").open("xb") as output:
            output.write(render["prepare"]())
        crystal = read("pack/workshop-crystalite.json")
        if digest(client / "horizon-mods/regions_unexplored.hmod") != crystal["regions_unexplored"]:
            raise ValueError("Review Blue Crystalite for this Regions Unexplored version")
        tool("workshop-layers")["relocate"](source, folder, sources, check["source_hash"],
                                           read("pack/workshop-outlands.json")["native"],
                                           read("pack/workshop-layers.json") | crystal | read("pack/workshop-cinnamon.json"))
        with (client / "options.txt").open("x", encoding="utf8") as options:
            options.write('resourcePacks:["file/elevator-chunkmap.zip","file/infinity-xnet.zip","file/infinity-layers.zip"]\n')
        profiles = verify_profiles(root, reference, workshop=workshop, foundry_jei=foundry_jei, outlands=additions)
    return {"target": target, "native_sources": sources, "profiles": profiles, "world": world_files,
            "excluded": sorted(report["rejected"])}


def stage(destination, sdk, local=None, *, workshop=False, foundry_jei=False, outlands=False):
    foundry_jei = foundry_jei or outlands
    workshop = workshop or foundry_jei
    if destination.exists() or destination.is_symlink():
        raise FileExistsError("Keep the existing stage and its saves. Choose an unused destination.")
    cache = Path(os.getenv("INFINITY_CACHE", ROOT / ".cache")).resolve()
    tool("stage-harvest")["FIT"]["load_sdk"](sdk)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="combined-", dir=destination.parent) as tmp:
        temp = Path(tmp)
        inputs, root = temp / "inputs", temp / "trial"
        additions = {"outlands": True} if outlands else {}
        archives(inputs, cache / "combined", local, workshop=workshop, foundry_jei=foundry_jei, **additions)
        receipt = prepare(root, sdk, cache, inputs, workshop=workshop, foundry_jei=foundry_jei, **additions)
        (root / "combined.json").write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n", "utf8")
        if destination.exists() or destination.is_symlink():
            raise FileExistsError("Destination changed during staging")
        root.rename(destination)
    return receipt


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--sdk", type=Path, required=True)
    parser.add_argument("--archives", type=Path, help="Reuse verified local .hmod files on this drive")
    parser.add_argument("--workshop", action="store_true", help="include seven additional native projects")
    parser.add_argument("--foundry-jei", action="store_true", help="Workshop with native JEI in place of WASM JEI")
    parser.add_argument("--outlands", action="store_true", help="Foundry JEI with eight Outlands WASM mods and Workshop Capstone")
    args = parser.parse_args()
    try:
        result = stage(args.destination.absolute(), args.sdk, args.archives, workshop=args.workshop,
                       foundry_jei=args.foundry_jei, outlands=args.outlands)
    except (ValueError, OSError, KeyError, BadZipFile, subprocess.CalledProcessError) as error:
        parser.exit(1, f"Combined staging failed: {error}\n")
    for side, packages in result["profiles"].items():
        print(side, len(packages), "runtime packages plus", len(result["native_sources"]), "native projects")
    print(len(result["world"]), "world packs. Review the sources before building.")
