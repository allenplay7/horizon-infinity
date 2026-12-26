"""Apply the reviewed JEI compatibility patch to the pinned public WASM archive."""
from hashlib import sha256
import json
import os
from pathlib import Path
import runpy
import tempfile
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
PATCH = ROOT / "integrations/jei"
PIN = json.loads((ROOT / "pack/jei-batches.json").read_bytes())
KEY = "jei_horizon"


def materialize(cache, stock_pin):
    source = PIN["source"]
    if source != {"file": stock_pin["url"].split("/")[-1],
                  "version": stock_pin["version"], "sha256": stock_pin["sha256"]}:
        raise ValueError("Unsupported stock JEI release")
    original = cache / source["file"]
    if original.is_symlink() or not original.is_file():
        raise ValueError("Expected the stock JEI archive in the registry cache")
    stock = original.read_bytes()
    delta = (PATCH / "viewer.delta").read_bytes()
    if sha256(stock).hexdigest() != source["sha256"] or sha256(delta).hexdigest() != PIN["delta_sha256"]:
        raise ValueError("JEI input or patch checksum mismatch")
    target = cache / PIN["file"]
    if PIN["file"] != f'{KEY}-{PIN["version"]}.hmod' or target.name != PIN["file"] or target == original:
        raise ValueError("Invalid JEI output path")
    if target.is_symlink():
        raise ValueError("Refusing redirected JEI output")
    if not target.exists() or sha256(target.read_bytes()).hexdigest() != PIN["sha256"]:
        data = runpy.run_path(str(PATCH / "delta.py"))["apply_delta"](stock, delta)
        if len(data) != PIN["size"] or sha256(data).hexdigest() != PIN["sha256"]:
            raise ValueError("Rebuilt JEI differs from tested bytes")
        with tempfile.TemporaryDirectory(dir=cache) as temp:
            staged = Path(temp) / target.name
            staged.write_bytes(data)
            staged.replace(target)
    return target


def verify(cache, stock_pin):
    path = materialize(cache, stock_pin)
    tools = runpy.run_path(str(ROOT / "tools/build-frontier.py"))
    lock = tools["BASE"]["read"]("pack/frontier.json")
    if PIN["horizon"] != lock["horizon"] or PIN["id"] != KEY:
        raise ValueError("JEI batches target differs from Outlands")
    tools["check_archive"](KEY, PIN, path)
    with ZipFile(path) as package:
        usage = package.read("uses.json")
        if (sha256(usage).hexdigest() != PIN["uses_sha256"] or
                package.read("LICENSE") != (PATCH / "LICENSE").read_bytes()):
            raise ValueError("JEI usage metadata or license differs from review")
    calls, surface = (tools["load_sdk"](cache, name, lock["sdk_files"][name])
                      for name in ("calls.json", "surface.json"))
    # Both the original and this build use the same SDK. This exact patch passed
    # horizon-mod fits against the target using the transport layout comparison.
    # Check the stock SDK, all symbols (including additions) and the named import.
    with ZipFile(cache / PIN["source"]["file"]) as stock:
        original = json.loads(stock.read("uses.json"))
    if original["made_for"] != PIN["sdk"]:
        raise ValueError("JEI patch SDK differs from stock")
    if not any(c["key"] == "Host::recipes_of_type" and not c["export"] for c in calls["calls"]):
        raise ValueError("Missing recipe import on target")
    tools["check_sdk"](KEY, json.loads(usage), PIN["sdk"], {original["made_for"]},
                       dict(tools["surface_hashes"](surface)))
    return path, PIN["sha256"]


def verify_sources(cache, archive):
    """Require the published source recipe to match the tested package in CI."""
    prepare = runpy.run_path(str(PATCH / "prepare.py"))["prepare"]
    with tempfile.TemporaryDirectory(dir=cache) as tmp, ZipFile(archive) as package:
        project = Path(tmp) / "viewer"
        prepare(cache / PIN["source"]["file"], project)
        expected = set(package.namelist()) - {"uses.json", "mod.wasm"}
        actual = {p.relative_to(project).as_posix() for p in project.rglob("*") if p.is_file()}
        # The packager skips the stock release's four historical changelogs.
        actual -= {f"README_0.4.{i}.md" for i in range(4)}
        if expected != actual:
            raise ValueError("JEI rebuild source file list changed")
        for name in sorted(expected):
            content = package.read(name)
            if name == "horizon-mod.toml":
                content = content.partition(b"[wasm]")[0]
            if content != (project / name).read_bytes():
                raise ValueError(f"JEI rebuild input differs from archive: {name}")


if __name__ == "__main__":
    base = runpy.run_path(str(ROOT / "tools/build-pack.py"))
    cache = Path(os.getenv("INFINITY_CACHE", ROOT / ".cache"))
    stock = base["read"]("pack/pack.lock.json")[KEY]
    base["registry_file"](KEY, stock, cache)
    archive, _ = verify(cache, stock)
    verify_sources(cache, archive)
    print(archive.name, "verified with rebuild inputs")
