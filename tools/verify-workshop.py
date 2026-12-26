"""Check eight native releases and the exact local DimStorage edit without executing mod code."""
import os
from pathlib import Path
import runpy
import tempfile
import tomllib
from zipfile import ZipFile

TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parent
STAGE = runpy.run_path(str(TOOLS / "stage-combined.py"))
CHECK = STAGE["tool"]("check-trial")
HARVEST = STAGE["tool"]("stage-harvest")
ROUTE = runpy.run_path(str(ROOT / "integrations/automation/route-commands.py"))


def verify():
    cache = Path(os.getenv("INFINITY_CACHE", ROOT / ".cache")).resolve()
    cache.mkdir(parents=True, exist_ok=True)
    _, original = CHECK["native_pins"](workshop=True)
    _, integrated = CHECK["native_pins"](foundry_jei=True)
    pins = STAGE["read"]("pack/workshop.json")["packages"] | {
        "dimstorage": original["dimstorage"], "jei_hzn": integrated["jei_hzn"]}
    with tempfile.TemporaryDirectory(dir=cache) as tmp:
        scratch = Path(tmp)
        for key, pin in pins.items():
            if (not HARVEST["reviewed_archive"](key, pin)
                    or HARVEST["TRIAL"]["released_filename"](pin["url"]) != pin["file"]):
                raise ValueError(f"Unreviewed release for {key}")
            candidates = (cache / pin["file"], cache / "combined" / (pin["sha256"] + ".hmod"))
            path = next((f for f in candidates if f.is_file() and not f.is_symlink()
                         and STAGE["digest"](f) == pin["sha256"]), None)
            if path is None:
                path = HARVEST["obtain"](pin, scratch, None, False)
            if path.stat().st_size != pin["size"] or STAGE["digest"](path) != pin["sha256"]:
                raise ValueError(f"Release hash or size changed for {key}")
            source = scratch / key
            with ZipFile(path) as archive:
                HARVEST["TRIAL"]["check_paths"](archive)
                manifest = tomllib.loads(archive.read("horizon-mod.toml").decode())
                if ((manifest["id"], manifest["version"]) != (key, pin["version"])
                        or any(not archive.read(notice) for notice in pin["notices"])):
                    raise ValueError(f"Manifest or notices changed for {key}")
                archive.extractall(source)
            CHECK["source_hash"](source, pin)
            if key == "dimstorage":
                ROUTE["apply_local"](source)
                CHECK["source_hash"](source, integrated[key])
            print(key, pin["version"], "verified")


if __name__ == "__main__":
    verify()
