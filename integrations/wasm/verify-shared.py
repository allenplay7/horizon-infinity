"""Reconstruct and check source-bearing, shared Outlands WASM archives."""
from hashlib import sha256, sha512
import json
from pathlib import Path
import runpy
from zipfile import ZipFile


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def verify(cache, stock_pin, key, label, lock, folder, members):
    pin = json.loads((ROOT / "pack" / lock).read_bytes())
    patch = HERE.parent / folder
    tools = runpy.run_path(str(ROOT / "tools/build-frontier.py"))
    sdk = tools["BASE"]["read"]("pack/frontier.json")
    if pin["id"] != key or pin["sdk"] != sdk["horizon"] or pin["horizon"] != sdk["horizon"]:
        raise ValueError(f"Unexpected {label} package or Horizon build")
    apply = runpy.run_path(str(HERE / "delta.py"))["apply_delta"]
    build = runpy.run_path(str(HERE / "materialize.py"))["materialize"]
    path = build(cache, stock_pin, pin, patch / f"{key}.delta", apply, label)
    tools["check_archive"](key, pin, path)
    with ZipFile(cache / pin["source"]["file"]) as base, ZipFile(path) as archive:
        if sorted(archive.namelist()) != sorted(base.namelist()):
            raise ValueError(f"{label} package members changed")
        changed = {"mod.wasm", "horizon-mod.toml", "Cargo.lock", "Cargo.toml", "uses.json", "README.md"}
        for name in set(base.namelist()) - changed - set(members):
            if archive.read(name) != base.read(name):
                raise ValueError(f"Unexpected change to {label} {name}")
        if archive.read("LICENSE") != (patch / "LICENSE").read_bytes():
            raise ValueError(f"Missing or changed {label} license")
        if sha512(archive.read("mod.wasm")).hexdigest() != pin["wasm_sha512"]:
            raise ValueError(f"Unexpected {label} WASM")
        usage = archive.read("uses.json")
        if sha256(usage).hexdigest() != pin["uses_sha256"]:
            raise ValueError(f"{label} SDK use differs from the reviewed build")
        for name, field in members.items():
            if sha256(archive.read(name)).hexdigest() != pin[field]:
                raise ValueError(f"Unexpected {label} source for {name}")
    surface = tools["load_sdk"](cache, "surface.json", sdk["sdk_files"]["surface.json"])
    tools["check_sdk"](key, json.loads(usage), pin["sdk"], {pin["horizon"]},
                       dict(tools["surface_hashes"](surface)))
    return path, pin["sha256"]
