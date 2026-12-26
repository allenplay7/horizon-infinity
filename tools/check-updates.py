"""Test registry changes without replacing installed mods, locks or published artifacts."""
import contextlib
import io
import json
from pathlib import Path
import runpy
import subprocess
import tempfile
from zipfile import BadZipFile

TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parent
builder = runpy.run_path(str(TOOLS / "build-pack.py"))
audit = runpy.run_path(str(TOOLS / "audit-native.py"))
load = builder["read"]


def registry_pins(pins, ports):
    # Extra metadata in expansion locks does not belong in the registry validator.
    return {key: next((v for v in ports.get(key, {}).get("versions", [])
                       if v["sha256"] == pin["sha256"]), pin) for key, pin in pins.items()}


def review(key, release, registry, trial, scratch):
    path = builder["registry_file"](key, release, scratch)
    package, findings, _, _ = audit["inspect"](path, None, audit["TARGET"])
    if package["id"] != key or package["version"] != release["version"]:
        raise ValueError("Archive identity differs from the registry")
    issues = [code for level,code,_ in findings if level == "error"]
    if release["game"] != audit["TARGET"]["game"]:
        issues.append("different-game-target")
    pins = (registry if key in registry else trial) | {key:release}
    for dependency, rule in package["dependencies"].items():
        optional = isinstance(rule, dict) and rule.get("optional")
        requirement = rule["version"] if isinstance(rule, dict) else rule
        if dependency not in pins:
            if not optional:
                issues.append("missing " + dependency)
        elif not audit["version_matches"](requirement, pins[dependency]["version"]):
            issues.append("incompatible " + dependency)
    for other, rule in package["incompatible"].items():
        requirement = rule["version"] if isinstance(rule, dict) else rule
        if other in pins and audit["version_matches"](requirement, pins[other]["version"]):
            issues.append("conflict " + other)
    if issues:
        raise ValueError(", ".join(issues))
    if key not in registry:
        return "Trial manifest and dependencies checked. Rebuild both sides before gameplay review."
    # The changed archive stays in scratch. All unchanged packages use the shared verified cache.
    report = io.StringIO()
    with contextlib.redirect_stdout(report):
        builder["build"](pins, candidate=(key, scratch))
    return report.getvalue().strip().splitlines()[-1]


def evaluate(ports, registry, trial):
    results = {}
    registry = registry_pins(registry, ports)
    for key, old in sorted((trial | registry).items()):
        versions = ports.get(key, {}).get("versions", [])
        if not versions:
            results[key] = {"status":"Unavailable"}
            continue
        new = versions[0]
        if old["sha256"] == new["sha256"]:
            continue
        record = {"version":new["version"], "sha256":new["sha256"],
                  "pinned":old["version"], "profile":"registry" if key in registry else "trial"}
        results[key] = record
        if old["url"].startswith("https://github.com/horizon-rust/horizon-mods/releases/download/"):
            if not any(v["sha256"] == old["sha256"] for v in versions):
                record["pin_warning"] = "Pinned archive absent from the active registry"
        else:
            record["note"] = "Independent upstream pin. Registry differences can be older builds."
        try:
            with tempfile.TemporaryDirectory() as folder:
                record["result"] = review(key, new, registry, trial, Path(folder))
            record["status"] = "Requires gameplay review"
        except (OSError, ValueError, KeyError, TypeError, BadZipFile, subprocess.SubprocessError) as error:
            record["status"] = "Static checks failed"
            record["result"] = str(error)[:350] if isinstance(error, (ValueError, KeyError)) else type(error).__name__
    return results


if __name__ == "__main__":
    public = load("pack/pack.lock.json") | load("pack/expansion.lock.json")["mods"]
    optional = (load("pack/next-trials.json")["candidates"] | load("pack/native.lock.json")
                | load("pack/field-trial.json") | load("pack/harvest.json")["packages"]
                | load("pack/frontier.json")["packages"] | load("pack/automation.json")["packages"])
    for key, pin in load("database/content-catalog.json")["packages"].items():
        if pin["status"] == "feasible":
            optional.setdefault(key, pin)
    report = evaluate(load("database/horizon-ports.json"), public, optional)
    (ROOT / "database/candidates.json").write_text(json.dumps(report, indent=2, sort_keys=True)+"\n", "utf8")
    print(len(report), "registry differences inspected")

