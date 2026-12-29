"""Check native client and server build receipts against one reviewed source tree."""
import argparse
import hashlib
import json
import os
import runpy
import stat
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# The launcher hashes the source tree without uses.json. Pair each reviewed
# Occultism release with its own report so a report cannot migrate across builds.
OCCULTISM_REPORTS = {
    "41387ff99c75cf46f34df30c0c3bf3a84443a3ed6e6c14c4c24226acca01e790":
        "b30b101547ac9668283e045055ef3c29c4beb67ddfcb159588c323651fc2ea78",
    "473e467ea8eec54dd94e0fc61e8394169f7b0a52527513997f67ebbac7f5419d":
        "dd31174dd87c9206ac4765ccedaac94a368dd7e2fd51acf36bae2f1b793e2343",
}


def read(path):
    return json.loads(path.read_bytes())


def source_hash(root, pin=None):
    if pin and "source_sha256" in pin:
        table = root / "uses.json"
        actual = hashlib.sha256(table.read_bytes()).hexdigest() if table.is_file() else None
        if actual != pin.get("uses_sha256"):
            raise ValueError(f"Changed SDK usage report for {root.name}")

    def checked_stat(path):
        info = os.lstat(path)
        if (stat.S_ISLNK(info.st_mode)
                or (os.name == "nt" and info.st_reparse_tag == stat.IO_REPARSE_TAG_MOUNT_POINT)):
            raise ValueError(f"Unexpected redirect {os.path.basename(path)}")
        return info

    files = []
    directories = [(root, "")] if root.is_dir() else []
    while directories:
        directory, prefix = directories.pop()
        with os.scandir(directory) as entries:
            for entry in entries:
                relative = prefix + entry.name
                if entry.is_dir(follow_symlinks=False):
                    checked_stat(entry.path)
                    directories.append((entry.path, relative + "/"))
                else:
                    files.append((relative, entry.path))

    digest = hashlib.sha256()
    for relative, path in sorted(files):
        # Check redirects just before reading. This also checks the root usage report,
        # whose bytes are verified separately instead of entering the launcher digest.
        info = checked_stat(path)
        if os.path.normcase(relative) == "uses.json" or not stat.S_ISREG(info.st_mode):
            continue
        with open(path, "rb") as stream:
            data = stream.read()
        digest.update(relative.encode())
        digest.update(len(data).to_bytes(8, "little"))
        digest.update(data)
    actual = digest.hexdigest()
    if root.name == "occultism_horizon":
        expected = OCCULTISM_REPORTS.get(actual)
        report = root / "uses.json"
        if not expected or not report.is_file() or hashlib.sha256(report.read_bytes()).hexdigest() != expected:
            raise ValueError("Changed Occultism internals report")
    if pin and "source_sha256" in pin and actual != pin["source_sha256"]:
        raise ValueError(f"Changed source for {root.name}")
    return actual


def verify(folder, side, target, expected):
    receipt = read(folder / "native-mods.json")
    if (receipt["target"], receipt["horizon"], receipt["horizon_mixins"]) != (
            side, target["horizon"], target["mixins"]) or receipt["left_out"]:
        raise ValueError(f"Unexpected SDK, target or excluded mods in {side}")
    mods = {m["id"]: (m["version"], m["sha256"]) for m in receipt["mods"]}
    if mods != expected or len(receipt["mods"]) != len(expected):
        raise ValueError(f"Unexpected versions or source hashes in {side}")
    built = set()
    for library in receipt["libraries"]:
        name = library["file"]
        if Path(name).name != name or not name.endswith(".dll"):
            raise ValueError("Unexpected library name")
        if hashlib.sha256((folder / name).read_bytes()).hexdigest() != library["sha256"]:
            raise ValueError(f"Bad library hash in {side} for {name}")
        if library["kind"] == "mod":
            built.add(library["mod"])
    if built != set(expected):
        raise ValueError(f"Incomplete {side} libraries")
    print(f"{side}: {len(built)} mods, {len(receipt['libraries'])} verified libraries")


def variant_pins(pins, receipt, rules):
    """Allow only a reviewed stock or optional source digest."""
    mod = rules["MOD"]
    original = pins[mod]
    if (original["version"], original["source_sha256"]) != (rules["VERSION"], rules["STOCK"]):
        raise ValueError(f"Unexpected Workshop source baseline for {mod}")
    source = receipt["native_sources"].get(mod)
    if source == rules["STOCK"]:
        return pins
    if source != rules["CANDIDATE"]:
        raise ValueError(f"Unrecognized Workshop source hash for {mod}")
    revised = original | {"source_sha256": source}
    if "USES_SHA256" in rules:
        revised["uses_sha256"] = rules["USES_SHA256"]
    return pins | {mod: revised}


def seed_pins(pins, receipt, rules):
    return variant_pins(pins, receipt, rules)


def mekanism_pins(pins, rules, receipt=None):
    """Bind Workshop Mekanism to its stock tree or the verified source option."""
    mod = rules["MOD"]
    stock = read(ROOT / "pack/workshop-outlands.json")["native"][mod]
    if stock != rules["STOCK"]:
        raise ValueError("Unexpected Workshop Mekanism source baseline")
    bound = pins | {mod: pins[mod] | {"source_sha256": stock}}
    return bound if receipt is None else variant_pins(bound, receipt, rules)


def client_layers(source, pins):
    """Select the exact revised source hashes only with the paired resource pack."""
    mek = runpy.run_path(str(Path(__file__).with_name("workshop-mekanism.py")))
    client = Path(os.path.abspath(source)).parent / "client"
    path = client / "resourcepacks/infinity-layers.zip"
    if not path.exists() and not path.is_symlink():
        return mekanism_pins(pins, mek)
    layer = read(ROOT / "pack/workshop-layers.json")
    if (path.resolve() != path.absolute() or not path.is_file()
            or hashlib.sha256(path.read_bytes()).hexdigest() not in {
                layer["resource_sha256"], read(ROOT / "pack/workshop-crystalite.json")["resource_sha256"],
                read(ROOT / "pack/workshop-cinnamon.json")["resource_sha256"]}):
        raise ValueError("Unexpected Workshop client atlas pack")
    if set(layer["native"]) != {"expandeddelight", "farmersdelight", "toms_storage", "things"}:
        raise ValueError("Unexpected Workshop atlas projects")
    revised = pins | {k: pins[k] | {"source_sha256": sha} for k, sha in layer["native"].items()}
    chest = read(ROOT / "pack/workshop-dimstorage.json")
    if pins["dimstorage"]["source_sha256"] != chest["original"]:
        raise ValueError("Review the DimStorage mirror fix for this revision")
    installed = source_hash(source / "dimstorage")
    if installed in (chest["menus"], chest["source"]):
        revised["dimstorage"] = pins["dimstorage"] | {"source_sha256": installed}
    viewer = read(ROOT / "pack/workshop-terminal.json")["jei"]
    if "jei_hzn" in revised and source_hash(source / "jei_hzn") == viewer["source"]:
        if installed != chest["source"] or pins["jei_hzn"]["source_sha256"] != viewer["original"]:
            raise ValueError("Unexpected Workshop viewer combination")
        revised["jei_hzn"] = pins["jei_hzn"] | {
            "version": viewer["version"], "source_sha256": viewer["source"]}
    receipt = client.parent / "combined.json"
    if receipt.is_file():
        if receipt.is_symlink():
            raise ValueError("Unexpected Workshop receipt link")
        record = read(receipt)
        for name in ("workshop-seeds.py", "workshop-quarry.py"):
            rules = runpy.run_path(str(Path(__file__).with_name(name)))
            if rules["MOD"] in revised:
                revised = variant_pins(revised, record, rules)
                if (revised[rules["MOD"]]["source_sha256"] == rules["CANDIDATE"]
                        and revised.get("jei_hzn", {}).get("source_sha256") != viewer["source"]):
                    raise ValueError("Workshop source options require the current native build")
        selected = mekanism_pins(revised, mek, record)
        if (selected[mek["MOD"]]["source_sha256"] == mek["CANDIDATE"]
                and selected.get("jei_hzn", {}).get("source_sha256") != viewer["source"]):
            raise ValueError("Mekanism upgrades require the current Workshop native build")
        return selected
    return mekanism_pins(revised, mek)


def native_pins(*, harvest=False, automation=False, workshop=False, foundry_jei=False):
    trial = read(ROOT / "pack/next-trials.json")
    pins = read(ROOT / "pack/native.lock.json")
    pins.update({k: v for k, v in trial["candidates"].items() if v["kind"] == "native"})
    workshop = workshop or foundry_jei
    automation = automation or workshop
    layers = (("harvest", harvest or automation), ("automation", automation), ("workshop", workshop), ("foundry-jei", foundry_jei))
    for layer, enabled in layers:
        if enabled:
            batch = read(ROOT / f"pack/{layer}.json")
            pins.update({k: v for k, v in batch["packages"].items() if v["kind"] == "native"})
    if foundry_jei:
        route = read(ROOT / "pack/foundry-jei.json")["local_integrations"]["dimstorage"]
        if pins["dimstorage"]["source_sha256"] != route["original_source_sha256"]:
            raise ValueError("Review the command handler for the new DimStorage source")
        pins["dimstorage"] = pins["dimstorage"] | {"source_sha256": route["source_sha256"]}
    return trial["target"], pins


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sources", type=Path)
    parser.add_argument("client", type=Path)
    parser.add_argument("--server", type=Path)
    parser.add_argument("--harvest", action="store_true")
    parser.add_argument("--automation", action="store_true", help="check Harvest plus the separate automation top-up")
    parser.add_argument("--workshop", action="store_true", help="check the combined 32-project build")
    parser.add_argument("--foundry-jei", action="store_true", help="check Workshop with the native JEI companion")
    args = parser.parse_args()
    target, pins = native_pins(harvest=args.harvest, automation=args.automation, workshop=args.workshop, foundry_jei=args.foundry_jei)
    if args.foundry_jei:
        pins = client_layers(args.sources, pins)
    expected = {k: (p["version"], source_hash(args.sources / k, p)) for k, p in pins.items()}
    verify(args.client, "client", target, expected)
    if args.server:
        verify(args.server, "server", target, expected)
