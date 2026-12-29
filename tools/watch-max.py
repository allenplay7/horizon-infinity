"""Compare the complete Max Modpacks candidate with the current public catalog.

The scheduled job reports gaps without modifying pins. A revoked package,
ambiguous index, or changed file for an already listed pack version is an error.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import runpy
from zipfile import BadZipFile

ROOT = Path(__file__).resolve().parents[1]
VERIFY = runpy.run_path(str(ROOT / "tools/verify-registry-release.py"))
TAB = runpy.run_path(str(ROOT / "tools/max_tab.py"))


def compare(index, target="registered"):
    expected = TAB["pins"](target)
    candidate = TAB["metadata"](target)
    missing = TAB["blockers"](expected, index)
    projects = {p["id"]: p for p in index["projects"]}
    key = TAB["PACK_ID"]
    pack = projects.get(key)
    if pack and pack["kind"] != "modpack":
        raise ValueError("Max ID belongs to another project kind")
    versions = pack["versions"] if pack else []
    matches = [v for v in versions if v["version"] == candidate["version"]]
    if any(r["id"] == key and r.get("sha256") in (None, candidate["sha256"]) for r in index["revoked"]):
        raise ValueError("Revoked Max candidate")
    if (len(matches) > 1 or matches and (matches[0]["file"]["sha256"] != candidate["sha256"]
            or sorted((m["id"], m["version"], m["sha256"]) for m in matches[0]["requires"])
            != sorted((k, p["version"], p["sha256"]) for k, p in expected.items()))):
        raise ValueError("Listed Max candidate differs from its reviewed archive or requirements")
    if matches and not TAB["targets_game"]("modpack", matches[0]):
        raise ValueError("Listed Max candidate does not target Minecraft 26.4.1")
    result = {}
    for kind in ("mod", "native-mod"):
        keys = {k for k, p in expected.items() if p["kind"] == kind}
        result[kind] = dict(expected=len(keys), matched=len(keys - missing.keys()))
    gaps = {}
    for mod, reason in missing.items():
        project = projects.get(mod, {})
        current = project.get("versions", [])
        gaps[mod] = dict(reason=reason, required=expected[mod]["version"],
                         current=current[0]["version"] if current else None,
                         owners=sorted(project.get("owners", [])))
    return dict(id=key, candidate=candidate["version"], base=candidate["base"],
                public_version=versions[0]["version"] if versions else None,
                listed=bool(matches), expected=len(expected), matched=len(expected) - len(missing),
                counts=result, gaps=gaps,
                invalid_registry_versions={k: p["version"] for k, p in sorted((expected | {key: candidate}).items())
                                           if not TAB["registry_version"](p["version"])})


def summarize_trial(baseline, trial):
    """Keep the new required version visible even when an ID was already blocked."""
    gaps = trial["gaps"]
    original = baseline["gaps"]
    return dict(candidate=trial["candidate"], matched=trial["matched"], listed=trial["listed"],
                additional_gaps=sorted(gaps.keys() - original.keys()),
                resolved_gaps=sorted(original.keys() - gaps.keys()),
                reasons=dict(sorted(Counter(row["reason"] for row in gaps.values()).items())),
                changed_gaps={key: row for key, row in gaps.items() if row != original.get(key)})


def verify_import(home, target):
    """Check which version Horizon actually installed when a listing has multiple releases."""
    upgrade = runpy.run_path(str(ROOT / "tools/max_upgrade.py"))
    result = upgrade["audit"](home, target)
    if not upgrade["ready"](result):
        raise ValueError("Local mod files or resource packs differ. Run max_upgrade.py for details.")
    return {"version": result["version"], "verified": result["verified"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--index", type=Path, help="Use a saved Horizon catalog")
    parser.add_argument("--output", type=Path, help="Save a report to this path instead of database/")
    parser.add_argument("--target", choices=TAB["STOCK_TARGETS"], default="registered",
                        help="Use intake for 119.8.10 or feedback for 119.8.9")
    parser.add_argument("--require-listed", action="store_true", help="Require all exact pins and the Max entry")
    parser.add_argument("--installed-home", type=Path,
                        help="Also verify a launcher import against the catalog and all installed files")
    args = parser.parse_args()
    if args.installed_home and args.target not in TAB["PREFLIGHT_TARGETS"]:
        parser.error("--installed-home needs a supported target such as --target feedback")
    data = args.index.read_bytes() if args.index else VERIFY["download"](VERIFY["INDEX"], 32 * 1024 * 1024)
    catalog = json.loads(data)
    report = compare(catalog, args.target)
    if args.installed_home:
        try:
            report["installed"] = verify_import(args.installed_home, args.target)
        except (OSError, ValueError, KeyError, TypeError, BadZipFile) as error:
            parser.error(str(error))
        if not report["listed"] or report["gaps"]:
            parser.error("The installed files passed but this catalog does not supply the complete release")
    if args.target == "registered":
        for target in TAB["REPAIRED"]:
            section = "experimental" if target == "repaired" else target
            other = compare(catalog, target)
            detail = summarize_trial(report, other)
            if target not in TAB["PREFLIGHT_TARGETS"]:
                del detail["changed_gaps"], detail["reasons"]
            if target in TAB["FEEDBACK_TARGETS"]:
                detail["invalid_registry_versions"] = other["invalid_registry_versions"]
            report[section] = detail
    filename = "max-registry.json" if args.target == "registered" else f"max-{args.target}.json"
    output = args.output or ROOT / "database" / filename
    output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf8", newline="\n")
    print(f"Max {report['candidate']} matches {report['matched']}/{report['expected']} catalog packages. "
          f"Candidate listed: {report['listed']}.")
    if args.target == "registered":
        for target in TAB["PREFLIGHT_TARGETS"]:
            detail = report[target]
            print(f"Max {detail['candidate']} matches {detail['matched']}/{report['expected']}. "
                  f"Candidate listed: {detail['listed']}. Remaining gaps: {detail['reasons']}")
    if report["invalid_registry_versions"]:
        print(f'Horizon registry build rejects {len(report["invalid_registry_versions"])} version names. '
              'See invalid_registry_versions in the report.')
    if "installed" in report:
        print(f"Verified installed Max {report['installed']['version']} with {report['installed']['verified']} mods.")
    for key, gap in report["gaps"].items():
        if gap["reason"] == "dependency":
            print(f"{key} requires a different dependency in this catalog. Check its exact version and hash.")
    return int(args.require_listed and (not report["listed"] or bool(report["gaps"])))


if __name__ == "__main__":
    raise SystemExit(main())
