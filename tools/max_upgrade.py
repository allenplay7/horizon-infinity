"""Audit a registered Max installation before or after enabling mods."""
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
REVIEW_TARGETS = TAB["TRIAL_TARGETS"]


def check_files(home, rows, pins):
    """Derive paths from the reviewed lock. Never follow a file name from the local ledger."""
    projects = Counter(row["project"] for row in rows)
    if ("mekanism_process" in pins and "mekanism" not in pins
            and projects["mekanism"] and projects["mekanism_process"]):
        raise ValueError("Horizon retained both Mekanism providers. Use a fresh Process instance. "
                         "Keep existing saves and config files with the original instance.")
    if projects != Counter(pins.keys()):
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


def activation(home, pins, record):
    """Report current switches separately from this transaction's consent warnings."""
    flags = NATIVE["regular"](home / "horizon-mods.txt").read_text(encoding="utf-8-sig")
    seen = set()
    enabled = set()
    for line in flags.splitlines():
        key, _, value = line.partition(":")
        project = key.removeprefix("mod.")
        if (not key.startswith("mod.") or project not in pins or project in seen
                or value not in {"true", "false"}):
            raise ValueError(f"Unexpected or duplicate activation flag: {line}")
        seen.add(project)
        if value == "true":
            enabled.add(project)
    native = {k for k, pin in pins.items() if pin["kind"] == "native-mod"}
    return {"enabled": len(enabled), "native_enabled": len(native & enabled),
            "native_disabled": sorted(native - enabled),
            "content_disabled": sorted(pins.keys() - native - enabled),
            "withheld_at_last_install": len(record.get("held_off", []))}


def target_lock(target):
    if target == "panels":
        trial = runpy.run_path(str(Path(__file__).with_name("max_registry_trial.py")))
        panels = trial["TRIAL"]["panels"]
        metadata = TAB["metadata"]("apiary") | {key: panels[key] for key in ("version", "sha256")}
        return trial["panel_pins"](), metadata
    return TAB["pins"](target), TAB["metadata"](target)


def audit(home, target):
    home = NATIVE["NATIVE"]["directory"](home.absolute())
    pins, pack = target_lock(target)
    record = REGISTERED["read"](home.parent / "pack.json")
    if record["id"] == TAB["PACK_ID"] and record["version"] != pack["version"]:
        raise ValueError(f"Horizon installed Max {record['version']} ({len(record['mods'])} mods), "
                         f"expected {pack['version']} ({len(pins)} mods). "
                         "Check the catalog for missing releases or an older fallback.")
    if (record["id"] != TAB["PACK_ID"] or record["sha256"] != pack["sha256"]
            or sorted(record["mods"]) != sorted(k + " " + p["version"] for k, p in pins.items())):
        raise ValueError("Installed pack record does not match the requested release")
    defaults = REGISTERED["check_overrides"](home, pack)
    problems = check_files(home, REGISTERED["read"](home / "mod-browser.json")["entries"], pins)
    return {"version": pack["version"], "record_matches": True, "expected": len(pins),
            "verified": len(pins) - len(problems), "mismatches": problems, "defaults": defaults,
            "activation": activation(home, pins, record)}


def ready(result, *, require_enabled=False):
    if require_enabled:
        state = result["activation"]
        if (state["enabled"] != result["expected"]
                or state["native_disabled"] or state["content_disabled"]):
            return False
    defaults = result["defaults"]
    return (not result["mismatches"] and defaults["resource_packs_match"]
            and defaults.get("resource_selection", {}).get("matches", True))


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("home", type=Path)
    parser.add_argument("--target", required=True, choices=[*TAB["PREFLIGHT_TARGETS"], *REVIEW_TARGETS])
    parser.add_argument("--require-enabled", action="store_true",
                        help="Also fail if any expected mod is off. Does not verify a native build.")
    args = parser.parse_args()
    try:
        result = audit(args.home, args.target)
    except (KeyError, ValueError, TypeError, OSError, BadZipFile) as error:
        parser.error(str(error))
    print(json.dumps(result, indent=2))
    return int(not ready(result, require_enabled=args.require_enabled))


if __name__ == "__main__":
    raise SystemExit(main())
