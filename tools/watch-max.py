"""Compare the complete Max Modpacks candidate with the current public catalog.

The scheduled job reports gaps without modifying pins. A revoked package,
ambiguous index, or changed file for an already listed pack version is an error.
"""
import argparse
from collections import Counter
from hashlib import sha256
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


def packages_ready(report):
    """The registry must accept all versions before the pack itself can be listed."""
    return not report["gaps"] and not report["invalid_registry_versions"]


def package_plan(catalog, target, report):
    """Group unresolved pins by public owner without treating a local match as publication."""
    projects = {row["id"]: row for row in catalog["projects"]}
    expected = TAB["pins"](target) | {TAB["PACK_ID"]: TAB["metadata"](target)}
    invalid = report["invalid_registry_versions"]
    groups = {}
    for key in sorted(report["gaps"].keys() | invalid.keys()):
        project = projects.get(key, {})
        owners = tuple(sorted(project.get("owners", [])))
        pin = expected[key]
        gap = report["gaps"].get(key, {})
        groups.setdefault(owners, []).append(dict(
            id=key, version=pin["version"], sha256=pin["sha256"],
            reason=gap.get("reason"), current=gap.get("current"),
            needs_plain_version=key in invalid, signing_key_registered=bool(project.get("key"))))
    return dict(candidate=report["candidate"], matched=report["matched"], expected=report["expected"],
                listed=report["listed"], packages_ready=packages_ready(report),
                groups=[dict(owners=list(owners), projects=rows) for owners, rows in sorted(groups.items())])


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
    return {"version": result["version"], "verified": result["verified"], "activation": result["activation"]}


CURRENT = "atlas-resources"
EDITIONS = {"horizon_infinity": "Outlands", "horizon_infinity_plus": "Plus", TAB["PACK_ID"]: "Max"}


def publication(catalog, target, report, digest):
    """Add a public-feed inventory. Never call this for a combined test catalog."""
    plan = runpy.run_path(str(ROOT / "tools/max_registry_plan.py"))
    projects = {row["id"]: row for row in catalog["projects"]}
    pins = TAB["pins"](target)
    candidate = TAB["metadata"](target)
    pack = dict(kind="modpack", version=candidate["version"], sha256=candidate["sha256"])
    exact = plan["releases"](catalog, pins, report["gaps"])
    problem = plan["pack_problem"](pins, pack, catalog)
    editions = []
    for key, label in EDITIONS.items():
        project = projects.get(key)
        release = project["versions"][0] if project and project["versions"] else None
        if release:
            if project["kind"] != "modpack":
                raise ValueError(f"Unexpected edition kind for {key}")
            plan["require_remote"](release, key)
        editions.append(dict(id=key, name=label, version=release["version"] if release else None,
                             count=len(release["requires"]) if release else None))
    files = []
    for key, pin in sorted(pins.items()):
        project = projects.get(key, {})
        releases = project.get("versions", [])
        files.append(dict(id=key, name=project.get("name") or key, kind=pin["kind"],
                          required=pin["version"], current=releases[0]["version"] if releases else None,
                          reason=report["gaps"].get(key, {}).get("reason"),
                          signing_key_registered=bool(project.get("key"))))
    return dict(index_sha256=digest, editions=editions, files=files,
                signed_matches=sum(bool(row.get("signature")) for row in exact.values()),
                pack_problem=problem, public_ready=bool(report["listed"] and not problem and packages_ready(report)))


def history(catalog):
    """Retain the earlier candidate comparisons in the scheduled inventory."""
    report = compare(catalog)
    for target in TAB["REPAIRED"]:
        section = "experimental" if target == "repaired" else target
        other = compare(catalog, target)
        detail = summarize_trial(report, other)
        if target not in TAB["PREFLIGHT_TARGETS"]:
            del detail["changed_gaps"], detail["reasons"]
        if target in TAB["FEEDBACK_TARGETS"]:
            detail["invalid_registry_versions"] = other["invalid_registry_versions"]
        report[section] = detail
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--index", type=Path, help="Use a saved Horizon catalog")
    parser.add_argument("--output", type=Path, help="Save a report to this path instead of database/")
    parser.add_argument("--target", choices=(*TAB["STOCK_TARGETS"], *TAB["TRIAL_TARGETS"]),
                        help=f"Default {CURRENT}. Use registered for historical comparisons.")
    parser.add_argument("--index-sha256", help="Digest from Horizon's verified public envelope for --index")
    parser.add_argument("--require-public", action="store_true",
                        help="Require the exact public Max listing and all public packages. "
                             "Saved indexes require --index-sha256 from a verified envelope.")
    parser.add_argument("--require-listed", action="store_true", help="Require the pins and Max entry in the selected catalog, including local catalogs")
    parser.add_argument("--owner-plan", type=Path,
                        help="Write unresolved files, version rules and signing requirements by registry owner")
    parser.add_argument("--require-packages", action="store_true",
                        help="Require every file and registry-compatible versions before submitting Max")
    parser.add_argument("--installed-home", type=Path,
                        help="Also verify a launcher import against the catalog and all installed files")
    args = parser.parse_args()
    scheduled = not (args.target or args.index or args.output or args.installed_home)
    args.target = args.target or CURRENT
    if args.installed_home and args.target not in (*TAB["PREFLIGHT_TARGETS"], *TAB["TRIAL_TARGETS"]):
        parser.error("--installed-home needs a supported target such as --target zoom")
    if args.index and args.require_public and not args.index_sha256:
        parser.error("Supply the verified public digest with --index-sha256 or omit --index")
    data = args.index.read_bytes() if args.index else VERIFY["download"](VERIFY["INDEX"], 32 * 1024 * 1024)
    digest = sha256(data).hexdigest()
    if args.index_sha256 and digest != args.index_sha256:
        parser.error("Catalog differs from the expected SHA-256")
    catalog = json.loads(data)
    report = history(catalog) if args.target == "registered" else compare(catalog, args.target)
    if not args.index or args.index_sha256:
        try:
            report.update(publication(catalog, args.target, report, digest))
        except (ValueError, KeyError, TypeError) as error:
            parser.error(str(error))
    if args.installed_home:
        try:
            report["installed"] = verify_import(args.installed_home, args.target)
        except (OSError, ValueError, KeyError, TypeError, BadZipFile) as error:
            parser.error(str(error))
        if "public_ready" not in report and (not report["listed"] or report["gaps"]):
            parser.error("The installed files passed but this catalog does not supply the complete release")
    filename = "max-registry.json" if scheduled else f"max-{args.target}.json"
    output = args.output or ROOT / "database" / filename
    if args.index and output.resolve() == args.index.resolve():
        parser.error("Use separate paths for the input catalog and report")
    if args.owner_plan:
        if (args.owner_plan.resolve() == output.resolve()
                or args.index and args.owner_plan.resolve() == args.index.resolve()):
            parser.error("Use separate paths for the owner plan, input catalog and report")
        plan = package_plan(catalog, args.target, report)
        args.owner_plan.write_text(json.dumps(plan, indent=2) + "\n", encoding="utf8", newline="\n")
    inventory = {"current": report, **history(catalog)} if scheduled else report
    output.write_text(json.dumps(inventory, indent=2) + "\n", encoding="utf8", newline="\n")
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
        installed = report["installed"]
        activation = installed["activation"]
        print(f"Verified installed Max {installed['version']} with {installed['verified']} mods. "
              f"Enabled: {activation['enabled']}, including {activation['native_enabled']} native mods. "
              f"Withheld at install: {activation['withheld_at_last_install']}.")
    for key, gap in report["gaps"].items():
        if gap["reason"] == "dependency":
            print(f"{key} requires a different dependency in this catalog. Check its exact version and hash.")
    if "public_ready" in report:
        for row in report["editions"]:
            print(f"{row['name']} first catalog entry: {row['version']} ({row['count']} mods)")
        print(f"Public candidate ready: {report['public_ready']}. "
              f"Missing: {dict(Counter(gap['reason'] for gap in report['gaps'].values()))}.")
    else:
        print("Checking a supplied catalog only. Public availability was not assessed.")
    if args.require_public and not report["public_ready"]:
        return 1
    if args.require_packages and not packages_ready(report):
        return 1
    return int(args.require_listed and (not report["listed"] or bool(report["gaps"])))


if __name__ == "__main__":
    raise SystemExit(main())
