"""Verify and materialize the matched Outlands Infinity Nexus WASM patches."""
from hashlib import sha256
import json
import os
import tempfile
from pathlib import Path
import runpy
import tomllib
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
PATCH = ROOT / "integrations/miner"
WASM = ROOT / "integrations/wasm"
CORE = "infinity_nexus_core"
MINER = "infinity_nexus_miner"
KEYS = (CORE, MINER)


def tool(path):
    return runpy.run_path(str(path))


def verify_sources(package, expected, has_usage):
    compiler_files = {"mod.wasm", "uses.json"} if has_usage else {"mod.wasm"}
    names = package.namelist()
    if len(names) != len(set(names)) or set(names) != set(expected) | compiler_files:
        raise ValueError("Infinity Nexus rebuild package members differ from the reviewed source")
    for name, original in expected.items():
        data = package.read(name)
        if name == "horizon-mod.toml":
            data = data.partition(b"[wasm]")[0]
        if data != original:
            raise ValueError(f"Unexpected Infinity Nexus rebuild input: {name}")


def verify(cache, pins):
    """Return the checked archive and SHA-256 for each member of the group."""
    release = json.loads((ROOT / "pack/miner-inventory.json").read_bytes())
    if not isinstance(release, dict) or set(release) != set(KEYS):
        raise ValueError("Expected the two pinned Infinity Nexus releases")
    frontier = tool(ROOT / "tools/build-frontier.py")
    lock = frontier["BASE"]["read"]("pack/frontier.json")
    prepare = tool(PATCH / "prepare.py")
    sdk = prepare["SDK"]
    if sdk != lock["horizon"]:
        raise ValueError("Infinity Nexus group must use the pinned Outlands SDK")
    links = {CORE: {}, MINER: {CORE: release[CORE]["wasm_sha512"]}}
    for key in KEYS:
        pin = release[key]
        stock_pin = pins.get(key)
        if stock_pin is None:
            raise ValueError(f"Missing stock Infinity Nexus pin: {key}")
        stock_version, stock_sha = prepare["PINS"][key]
        stock_file = stock_pin["url"].rsplit("/", 1)[-1]
        if (pin["id"] != key or pin["sdk"] != sdk or pin["horizon"] != sdk
                or pin["game"] != lock["game"] or pin["side"] != "both" or pin["kind"] != "wasm"
                or pin["api"] != stock_pin["api"] or pin["version"] != stock_version + "+infinity.1"):
            raise ValueError(f"Unexpected Infinity Nexus identity or SDK pin: {key}")
        if (stock_pin["version"], stock_pin["sha256"]) != (stock_version, stock_sha) or (
            pin["source"] != {"file": stock_file, "version": stock_version, "sha256": stock_sha}
        ):
            raise ValueError(f"Unexpected stock Infinity Nexus pin: {key}")
        if pin["linked"] != links[key]:
            raise ValueError(f"Unexpected Infinity Nexus group link pin: {key}")

    materialize = tool(WASM / "materialize.py")["materialize"]
    apply = tool(WASM / "delta.py")["apply_delta"]
    surface_hashes = None
    toolchain = None
    result = {}
    for key in KEYS:
        pin = release[key]
        stock = cache / pin["source"]["file"]
        if stock.is_symlink() or not stock.is_file():
            raise ValueError(f"Expected the stock Infinity Nexus archive in the cache: {key}")
        expected = prepare["sources"](stock, key)
        archive = materialize(cache, pins[key], pin, PATCH / f"{key}.delta", apply, key)
        frontier["check_archive"](key, pin, archive)
        with ZipFile(archive) as package:
            verify_sources(package, expected, pin["uses_sha256"] is not None)
            wasm = tomllib.loads(package.read("horizon-mod.toml").decode())["wasm"]
            if wasm.get("linked", {}) != links[key]:
                raise ValueError(f"Embedded WASM group link differs for {key}")
            compiler = wasm.get("toolchain")
            if not isinstance(compiler, str) or not compiler or (toolchain is not None and compiler != toolchain):
                raise ValueError(f"WASM group toolchain differs for {key}")
            toolchain = compiler
            cargo = tomllib.loads(package.read("Cargo.toml").decode())
            if cargo["package"]["metadata"]["horizon"]["sdk"] != sdk:
                raise ValueError(f"Embedded build SDK differs for {key}")
            if pin["uses_sha256"] is not None:
                usage = package.read("uses.json")
                if sha256(usage).hexdigest() != pin["uses_sha256"]:
                    raise ValueError(f"Unexpected Infinity Nexus SDK usage record: {key}")
                if surface_hashes is None:
                    surface = frontier["load_sdk"](cache, "surface.json", lock["sdk_files"]["surface.json"])
                    surface_hashes = dict(frontier["surface_hashes"](surface))
                frontier["check_sdk"](key, json.loads(usage), sdk, {sdk}, surface_hashes)
        result[key] = (archive, pin["sha256"])
    return result


def check_full(cache):
    """Reproduce the ten-ZIP profile's feature overlay using local, verified inputs."""
    pins = json.loads((ROOT / "pack/pack.lock.json").read_bytes())
    pair = verify(cache, pins)
    world = tool(ROOT / "tools/outlands-world.py")
    stock = json.loads((ROOT / "pack/expansion.lock.json").read_bytes())["mods"]["refined_storage_horizon"]
    storage = tool(ROOT / "tools/miner-power.py")["verify"](cache, stock)[0]
    with tempfile.TemporaryDirectory(dir=cache) as folder:
        mods = Path(folder)
        for name in (pins["ae2_horizon"]["url"].rsplit("/", 1)[-1], "silentgems.hmod", "repurposed_structures.hmod"):
            (mods / name).hardlink_to(cache / name)
        for archive in (pair[CORE][0], pair[MINER][0], storage):
            (mods / archive.name).hardlink_to(archive)
        entries = world["feature_entries"](mods, True)
        feature = mods / world["FEATURE_ZIP"]
        world["FEATURES"]["HELPERS"]["write"](feature, entries)
        world["verify_feature"](feature)
        print("Verified Core, Miner and", sum("/loot_table/blocks/" in k for k in entries), "block drops")


if __name__ == "__main__":
    check_full(Path(os.getenv("INFINITY_CACHE", ROOT / ".cache")))
