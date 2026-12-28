"""Audit a registered Max upgrade before native activation, including same-version replacements."""
from argparse import ArgumentParser
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import runpy
from zipfile import BadZipFile

REGISTERED = runpy.run_path(str(Path(__file__).with_name("max_registered.py")))
TAB = REGISTERED["TAB"]
NATIVE = REGISTERED["NATIVE"]


def check_files(home, rows, pins):
    """Derive paths from the reviewed lock. Never follow a file name from the local ledger."""
    if Counter(row["project"] for row in rows) != Counter(pins.keys()):
        raise ValueError("Expected one local mod browser entry per project")
    entries = {row["project"]: row for row in rows}
    problems = {}
    if not all(pin["kind"] in {"mod", "native-mod"} for pin in pins.values()):
        raise ValueError("Unexpected project kind")
    for kind, folder in (("mod", "horizon-mods"), ("native-mod", "horizon-native-mods")):
        root = NATIVE["NATIVE"]["directory"](home / folder)
        projects = {key for key, pin in pins.items() if pin["kind"] == kind}
        extra = {f.name for f in root.iterdir() if f.suffix.lower() == ".hmod"} - {
            f"{key}.hmod" for key in projects
        }
        if extra:
            raise ValueError(f"Unexpected mod archives in {folder}: {sorted(extra)}")
        for key in sorted(projects):
            pin = pins[key]
            row = entries[key]
            path = root / (key + ".hmod")
            if row["source"] != "horizon" or row["file"] != f"{folder}/{key}.hmod":
                raise ValueError(f"Unexpected installation entry for {key}")
            actual = sha256(NATIVE["regular"](path).read_bytes()).hexdigest() if path.exists() else None
            if (actual != pin["sha256"] or row["checksum"] != "SHA-256:" + pin["sha256"]
                    or row["version"] != pin["version"]):
                problems[key] = {"version_matches": row["version"] == pin["version"],
                                 "ledger_matches": row["checksum"] == "SHA-256:" + pin["sha256"],
                                 "expected": pin["sha256"], "installed": actual}
    return problems


def audit(home, target):
    home = NATIVE["NATIVE"]["directory"](home.absolute())
    pins = TAB["pins"](target)
    pack = TAB["metadata"](target)
    record = REGISTERED["read"](home.parent / "pack.json")
    if (record["id"] != TAB["PACK_ID"] or record["version"] != pack["version"]
            or record["sha256"] != pack["sha256"]
            or sorted(record["mods"]) != sorted(k + " " + p["version"] for k, p in pins.items())):
        raise ValueError("Installed pack record does not match the requested release")
    defaults = REGISTERED["check_overrides"](home, pack)
    problems = check_files(home, REGISTERED["read"](home / "mod-browser.json")["entries"], pins)
    return {"version": pack["version"], "record_matches": True, "expected": len(pins),
            "verified": len(pins) - len(problems), "mismatches": problems, "defaults": defaults}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("home", type=Path)
    parser.add_argument("--target", required=True, choices=TAB["PREFLIGHT_TARGETS"])
    args = parser.parse_args()
    try:
        result = audit(args.home, args.target)
    except (KeyError, ValueError, TypeError, OSError, BadZipFile) as error:
        parser.error(str(error))
    print(json.dumps(result, indent=2))
    defaults = result["defaults"]
    return int(bool(result["mismatches"]) or not defaults["resource_packs_match"]
               or not defaults.get("resource_selection", {}).get("matches", True))


if __name__ == "__main__":
    raise SystemExit(main())
