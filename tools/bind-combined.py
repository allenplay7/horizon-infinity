"""Select a verified native Windows client as the engine for a fresh dedicated trial."""
import argparse
import json
from pathlib import Path
import runpy
import tempfile
import tomllib

TOOLS = Path(__file__).resolve().parent
CHECK = runpy.run_path(str(TOOLS / "check-trial.py"))
COMBINED = runpy.run_path(str(TOOLS / "stage-combined.py"))
PLACEHOLDER = "REQUIRES_VERIFIED_NATIVE_BUILD.exe"


def bind(root, build, resources, *, workshop=False, foundry_jei=False, outlands=False, apply=False):
    foundry_jei = foundry_jei or outlands
    workshop = workshop or foundry_jei
    source, server = root / "native-source", root / "server"
    config = server / "server.toml"
    if config.is_symlink() or server.is_symlink():
        raise ValueError("Expected ordinary staged server paths")
    original = config.read_bytes()
    settings = tomllib.loads(original.decode("utf-8"))
    if (settings["world"]["name"] != COMBINED["WORLD"] or settings["server"]["bind"] != "127.0.0.1"
            or settings.get("engine") != {"path": PLACEHOLDER}):
        raise ValueError("Expected a new combined stage with the pending engine setting")
    world = server / COMBINED["WORLD"]
    reference = COMBINED["read"]("tests/combined-trial.json")
    expected_world = COMBINED["expected_world_hashes"](reference, workshop=workshop)
    solo = root / "client" / "saves" / COMBINED["WORLD"]
    COMBINED["verify_world"](world, expected_world)
    if workshop:
        COMBINED["verify_world"](solo, expected_world)
    additional = {}
    if outlands:
        pins = COMBINED["outlands_pins"]()
        pins[COMBINED["CAPSTONE"]] = {
            "version": "0.1.0", "sha256": COMBINED["CAPSTONE_HASH"], "side": "both",
        }
        additional["outlands"] = pins
    COMBINED["verify_profiles"](root, reference, workshop=workshop, foundry_jei=foundry_jei, **additional)
    executable = (build / "horizon-client.exe").resolve(strict=True)
    resources = resources.resolve(strict=True)
    if (not executable.is_file() or executable.parent != build.resolve()
            or not all((resources / d).is_dir() for d in ("assets", "data", "worldgen"))):
        raise ValueError("Select the native client directory and prepared game resources")
    target, pins = CHECK["native_pins"](automation=True, workshop=workshop, foundry_jei=foundry_jei)
    if {p.name for p in source.iterdir() if p.is_dir()} != set(pins):
        raise ValueError("Select the same Workshop option used when staging")
    if outlands:
        pins = CHECK["client_layers"](source, pins)
    expected = {k: (v["version"], CHECK["source_hash"](source / k, v)) for k, v in pins.items()}
    CHECK["verify"](build, "client", target, expected)
    fragment = f'path = "{PLACEHOLDER}"'
    if original.count(fragment.encode()) != 1:
        raise ValueError("Unexpected engine section")
    paths = {"path": executable.as_posix(), "resources": resources.as_posix()}
    replacement = "\n".join(f"{k} = {json.dumps(v, ensure_ascii=False)}" for k, v in paths.items())
    output = original.replace(fragment.encode(), replacement.encode())
    if tomllib.loads(output.decode())["engine"] != paths:
        raise ValueError("Engine path failed TOML round trip")
    if apply:
        with tempfile.TemporaryDirectory(dir=server) as tmp:
            pending = Path(tmp) / "server.toml"
            pending.write_bytes(output)
            if config.read_bytes() != original:
                raise ValueError("Server changed while checking the build")
            COMBINED["verify_world"](world, expected_world)
            if workshop:
                COMBINED["verify_world"](solo, expected_world)
            pending.replace(config)
    return paths


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("stage", type=Path)
    cli.add_argument("--client", type=Path, required=True)
    cli.add_argument("--resources", type=Path, required=True)
    cli.add_argument("--workshop", action="store_true")
    cli.add_argument("--apply", action="store_true")
    cli.add_argument("--foundry-jei", action="store_true")
    cli.add_argument("--outlands", action="store_true")
    args = cli.parse_args()
    try:
        paths = bind(args.stage, args.client, args.resources, workshop=args.workshop, foundry_jei=args.foundry_jei, outlands=args.outlands, apply=args.apply)
    except (ValueError, KeyError, OSError) as exc:
        cli.exit(1, f"Engine selection refused: {exc}\n")
    print("Configured" if args.apply else "Verified without changes", paths["path"])
