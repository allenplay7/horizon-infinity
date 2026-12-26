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
QUEST = "infinity_expedition_harvest"
MATERIAL = "infinity_workshop"
MATERIAL_HASH = "d1b0b1c72453eb474284368335dde572a45e4710097eab6abbf2b52c5e70e37e"
QUEST_HASH = "e717cd78c2a6f42e6930bf9f1f7b9a89bded2cc8ac14fc459ccaf4027ec2be1f"


def tool(name):
    return runpy.run_path(str(TOOLS / (name + ".py")))


def read(name):
    return json.loads((ROOT / name).read_bytes())


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def archives(folder, cache, local, *, workshop=False, foundry_jei=False):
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


def verify_profiles(root, reference, *, workshop=False, foundry_jei=False):
    expected = reference["profiles"]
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
        del wanted["vaststar"]
        wanted[QUEST] = {"version": "0.1.0", "sha256": QUEST_HASH}
        if workshop:
            wanted[MATERIAL] = {"version": "0.1.0", "sha256": MATERIAL_HASH}
        if foundry_jei:
            del wanted["jei_horizon"]
            if "jei_horizon" in flags:
                raise ValueError("Unexpected WASM viewer flag")
        if wanted != actual:
            diff = sorted(k for k in wanted.keys() | actual.keys() if wanted.get(k) != actual.get(k))
            raise ValueError(f"Unexpected {side} package set: {diff}")
        profiles[side] = actual
    return profiles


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


def prepare(root, sdk, cache, inputs, *, workshop=False, foundry_jei=False):
    trial = tool("stage-trial")
    trial["stage"](root, inputs, share=True)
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
    world_files = {path.name: digest(path) for path in sorted(datapacks.iterdir())}
    if world_files != reference["world"]:
        raise ValueError("World data differs from the reviewed nine ZIPs")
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
    return {"target": target, "native_sources": sources, "profiles": profiles, "world": world_files,
            "excluded": sorted(report["rejected"])}


def stage(destination, sdk, local=None, *, workshop=False, foundry_jei=False):
    workshop = workshop or foundry_jei
    if destination.exists() or destination.is_symlink():
        raise FileExistsError("Keep the existing stage and its saves. Choose an unused destination.")
    cache = Path(os.getenv("INFINITY_CACHE", ROOT / ".cache")).resolve()
    tool("stage-harvest")["FIT"]["load_sdk"](sdk)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="combined-", dir=destination.parent) as tmp:
        temp = Path(tmp)
        inputs, root = temp / "inputs", temp / "trial"
        archives(inputs, cache / "combined", local, workshop=workshop, foundry_jei=foundry_jei)
        receipt = prepare(root, sdk, cache, inputs, workshop=workshop, foundry_jei=foundry_jei)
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
    args = parser.parse_args()
    try:
        result = stage(args.destination.absolute(), args.sdk, args.archives, workshop=args.workshop, foundry_jei=args.foundry_jei)
    except (ValueError, OSError, KeyError, BadZipFile, subprocess.CalledProcessError) as error:
        parser.exit(1, f"Combined staging failed: {error}\n")
    for side, packages in result["profiles"].items():
        print(side, len(packages), "runtime packages plus", len(result["native_sources"]), "native projects")
    print(len(result["world"]), "world packs. Review the sources before building.")
