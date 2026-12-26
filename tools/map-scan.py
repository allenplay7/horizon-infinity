"""Verify and reconstruct the paged Chunk Map build for full Outlands."""
from hashlib import sha256, sha512
import json
import os
from pathlib import Path
import runpy
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
WASM = ROOT / "integrations/wasm"
PATCH = ROOT / "integrations/map"
KEY = "chunkmap"


def verify(cache, stock_pin):
    pin = json.loads((ROOT / "pack/map-scan.json").read_bytes())
    tools = runpy.run_path(str(ROOT / "tools/build-frontier.py"))
    sdk = tools["BASE"]["read"]("pack/frontier.json")
    if pin["id"] != KEY or pin["sdk"] != sdk["horizon"] or pin["horizon"] != sdk["horizon"]:
        raise ValueError("Unexpected Chunk Map package or Horizon build")
    apply = runpy.run_path(str(WASM / "delta.py"))["apply_delta"]
    materialize = runpy.run_path(str(WASM / "materialize.py"))["materialize"]
    path = materialize(cache, stock_pin, pin, PATCH / "chunkmap.delta", apply, "Chunk Map")
    tools["check_archive"](KEY, pin, path)
    with ZipFile(cache / pin["source"]["file"]) as base, ZipFile(path) as archive:
        if set(archive.namelist()) != set(base.namelist()):
            raise ValueError("Chunk Map package members changed")
        changed = {"mod.wasm", "src/client.rs", "horizon-mod.toml", "Cargo.lock", "Cargo.toml",
                   "uses.json", "README.md"}
        for name in set(base.namelist()) - changed:
            if archive.read(name) != base.read(name):
                raise ValueError(f"Unexpected change to Chunk Map {name}")
        if archive.read("LICENSE") != (PATCH / "LICENSE").read_bytes():
            raise ValueError("Missing or changed Chunk Map license")
        if sha512(archive.read("mod.wasm")).hexdigest() != pin["wasm_sha512"]:
            raise ValueError("Unexpected Chunk Map WASM")
        usage = archive.read("uses.json")
        if (sha256(usage).hexdigest() != pin["uses_sha256"]
                or sha256(archive.read("src/client.rs")).hexdigest() != pin["client_sha256"]):
            raise ValueError("Chunk Map source or SDK use differs from the reviewed build")
    surface = tools["load_sdk"](cache, "surface.json", sdk["sdk_files"]["surface.json"])
    tools["check_sdk"](KEY, json.loads(usage), pin["sdk"], {pin["horizon"]},
                       dict(tools["surface_hashes"](surface)))
    return path, pin["sha256"]


if __name__ == "__main__":
    pin = json.loads((ROOT / "pack/pack.lock.json").read_bytes())[KEY]
    archive, digest = verify(Path(os.getenv("INFINITY_CACHE", ROOT / ".cache")), pin)
    print(archive.name, digest)
