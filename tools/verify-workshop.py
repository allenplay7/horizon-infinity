"""Verify Workshop source pins and terminal fixes without executing mod code."""
from io import BytesIO
import json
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
        terminal = STAGE["read"]("pack/workshop-terminal.json")
        tools = STAGE["tool"]("workshop-terminal")
        ae2 = terminal["ae2"]
        base = STAGE["read"]("pack/pack.lock.json")["ae2_horizon"]
        if (base["sha256"] != ae2["original"] or not base["url"].endswith("/" + ae2["original_file"])):
            raise ValueError("Unexpected Workshop AE2 input")
        stock = HARVEST["obtain"](base | {"file": ae2["original_file"]}, scratch, cache, False)
        fixed = tools["ae2_payload"](stock.read_bytes(), terminal)
        repair = STAGE["tool"]("repair-workshop")
        controls = repair["PAIR"]["controls_pin"](ae2)
        alternate = repair["controls_payload"](stock.read_bytes(), ae2)
        manifests, resources = [], []
        for pin, payload in ((ae2, fixed), (controls, alternate)):
            with ZipFile(BytesIO(payload)) as package:
                HARVEST["TRIAL"]["check_paths"](package)
                manifest = tomllib.loads(package.read("horizon-mod.toml").decode())
                if (manifest["id"] != "ae2_horizon" or manifest.pop("version") != pin["version"]
                        or package.testzip() is not None):
                    raise ValueError("Unexpected Workshop AE2 replacement")
                manifest.pop("wasm")
                manifests.append(manifest)
                resources.append({name: package.read(name) for name in package.namelist()
                                  if name.startswith(("data/", "assets/"))})
            print("ae2_horizon", pin["version"], "verified")
        if manifests[0] != manifests[1] or not resources[0] or resources[0] != resources[1]:
            raise ValueError("AE2 job controls changed Workshop dependencies, data or assets")
        viewer = STAGE["tool"]("tool-wear")
        stock = HARVEST["obtain"](viewer["STOCK"], scratch, cache, False)
        viewer["payload"](stock.read_bytes())
        print("durabilityviewer", STAGE["read"]("pack/tool-wear.json")["version"], "verified")
        silver = STAGE["tool"]("workshop-silver")
        ores = STAGE["read"]("database/content-catalog.json")["packages"]["vastores"]
        stock = HARVEST["obtain"](ores, scratch, cache, False)
        silver["verify_inputs"](stock.read_bytes())
        silver["verify_anchor"](fixed)
        print("Vast Ores silver and AE2 anchor recipes verified")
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
            if key == "jei_hzn":
                tools["install_jei"](source, terminal)
                # Also exercise the published .17.1 upgrade with real source bytes.
                entries = json.loads((tools["TERMINAL"] / "jei.json").read_bytes())
                for entry in entries:
                    target = source / entry["path"]
                    data = target.read_bytes()
                    after = entry["after"].encode()
                    if data.count(after) != 1:
                        raise ValueError("Unrecognized Workshop JEI upgrade fragment")
                    target.write_bytes(data.replace(after, entry["previous"].encode(), 1))
                tools["upgrade_jei"](source, terminal)
                print("Workshop JEI", terminal["jei"]["version"], "verified")
            print(key, pin["version"], "verified")


if __name__ == "__main__":
    verify()
