"""Install the verified Refined Storage integration for the full Outlands pack."""
from hashlib import sha256
import json
import os
from pathlib import Path
import runpy
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
PATCH = ROOT / "integrations/energy/controller"
WASM = ROOT / "integrations/wasm"
PIN = json.loads((ROOT / "pack/miner-power.json").read_bytes())
KEY = "refined_storage_horizon"
MINER = "infinity_nexus_miner"


def verify(cache, stock_pin):
    tools = runpy.run_path(str(ROOT / "tools/build-frontier.py"))
    read = tools["BASE"]["read"]
    lock = read("pack/frontier.json")
    if PIN["id"] != KEY or PIN["sdk"] != lock["horizon"] or PIN["horizon"] != lock["horizon"]:
        raise ValueError("Refined Storage integration must use the pinned Outlands SDK")
    if read("pack/pack.lock.json")[MINER]["sha256"] != PIN["miner_sha256"]:
        raise ValueError("Infinity Nexus Miner changed. Recheck the energy connection.")
    rebuild = runpy.run_path(str(WASM / "materialize.py"))["materialize"]
    apply = runpy.run_path(str(WASM / "delta.py"))["apply_delta"]
    archive = rebuild(cache, stock_pin, PIN, PATCH / "controller.delta", apply, "Refined Storage")
    tools["check_archive"](KEY, PIN, archive)
    with ZipFile(archive) as package:
        usage = package.read("uses.json")
        if sha256(usage).hexdigest() != PIN["uses_sha256"]:
            raise ValueError("Unexpected Refined Storage SDK usage record")
        for notice in ("LICENSE", "LICENSE_REFINED_STORAGE.md"):
            if package.read(notice) != (PATCH / notice).read_bytes():
                raise ValueError(f"Refined Storage license changed: {notice}")
    surface = tools["load_sdk"](cache, "surface.json", lock["sdk_files"]["surface.json"])
    tools["check_sdk"](KEY, json.loads(usage), PIN["sdk"], {lock["horizon"]},
                       dict(tools["surface_hashes"](surface)))
    return archive, PIN["sha256"]


def verify_sources(cache, archive):
    prepare = runpy.run_path(str(PATCH / "prepare.py"))
    sources = prepare["sources"](cache / PIN["source"]["file"])
    with ZipFile(archive) as package:
        if set(package.namelist()) != set(sources) | {"mod.wasm", "uses.json"}:
            raise ValueError("Refined Storage package contents changed")
        for name, expected in sources.items():
            content = package.read(name)
            if name == "horizon-mod.toml":
                content = content.partition(b"[wasm]")[0]
            if content != expected:
                raise ValueError(f"Unexpected rebuild input: {name}")


if __name__ == "__main__":
    base = runpy.run_path(str(ROOT / "tools/build-pack.py"))
    cache = Path(os.getenv("INFINITY_CACHE", ROOT / ".cache"))
    stock = base["read"]("pack/expansion.lock.json")["mods"][KEY]
    base["registry_file"](KEY, stock, cache)
    archive, _ = verify(cache, stock)
    verify_sources(cache, archive)
    print(archive.name, "verified with original recipes, assets and source patch")
