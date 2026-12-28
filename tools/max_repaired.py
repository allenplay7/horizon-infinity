"""Compare the data repairs in two stopped Max installs without extracting mods."""
import argparse
from collections import Counter
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import runpy
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
TAB = runpy.run_path(str(ROOT / "tools/max_tab.py"))
LOOT = runpy.run_path(str(ROOT / "integrations/loot/build-powah-loot.py"))
FEATURE = runpy.run_path(str(ROOT / "integrations/features/build-feature-overlay.py"))


def package(home, kind, name, pin):
    folder = "horizon-native-mods" if kind == "native-mod" else "horizon-mods"
    data = (home / folder / (name + ".hmod")).read_bytes()
    if sha256(data).hexdigest() != pin:
        raise ValueError(f"Unexpected archive for {name}")
    return ZipFile(BytesIO(data))


def weights(pool, *, check=False):
    result = Counter()
    for entry in pool["elements"]:
        weight = entry["weight"]
        if type(weight) is not int or weight < 1 or (check and weight > 150):
            raise ValueError("Invalid pool weight")
        key = json.dumps({k: v for k, v in entry.items() if k != "weight"}, sort_keys=True)
        result[key] += weight
    return result


def compare_pool(original, repaired):
    def metadata(pool):
        return {k: v for k, v in pool.items() if k != "elements"}

    if metadata(original) != metadata(repaired) or weights(original) != weights(repaired, check=True):
        raise ValueError("Pool changed an element, probability or metadata")


def fixes(source, name):
    if name == "powah":
        for ore, count in LOOT["COUNTS"].items():
            path = f'{LOOT["DIRECTORY"]}/{ore}.json'
            yield path, LOOT["repair"](json.loads(source.read(path)), ore, count)
    else:
        paths = FEATURE["HELPER_PATHS"](source)
        for path, corrected in FEATURE["repair_pools"](source, paths).items():
            compare_pool(json.loads(source.read(paths[path])), corrected)
            yield path, corrected


def compare(previous, current):
    before = TAB["pins"]("registered")
    after = TAB["pins"]("repaired")
    report = {}
    for key, count in (("powah", 6), ("repurposed_structures", 60)):
        kind = before[key]["kind"]
        with (package(previous, kind, key, before[key]["sha256"]) as source,
              package(current, kind, key, after[key]["sha256"]) as candidate):
            files = set(source.namelist())
            if (len(source.namelist()) != len(files) or len(candidate.namelist()) != len(files)
                    or set(candidate.namelist()) != files):
                raise ValueError(f"Changed or duplicate entries in {key}")
            expected = dict(fixes(source, key))
            changed = {p for p in files if source.read(p) != candidate.read(p)}
            if len(expected) != count or changed != expected.keys() | {"horizon-mod.toml"}:
                raise ValueError(f"Wrong change set in {key}")
            for path, value in expected.items():
                if json.loads(candidate.read(path)) != value:
                    raise ValueError(f"Wrong data in {path}")
            manifest = source.read("horizon-mod.toml")
            old = f'version = "{before[key]["version"]}"'.encode()
            new = f'version = "{after[key]["version"]}"'.encode()
            if manifest.count(old) != 1 or candidate.read("horizon-mod.toml") != manifest.replace(old, new):
                raise ValueError(f"Unexpected metadata changes in {key}")
            report[key] = len(expected)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("registered", type=Path, help="Original rc.119.2 pack home")
    parser.add_argument("repaired", type=Path, help="Experimental 119.5 pack home")
    args = parser.parse_args()
    print(json.dumps(compare(args.registered, args.repaired), indent=2))
