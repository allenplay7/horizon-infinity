"""Prepare a private three-edition QA catalog with verified public downloads.

Only the private Max entry and unresolved mod archives use local origins. This
does not publish a registry or change any launcher settings.
"""
import argparse
from collections import Counter
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import runpy
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
TAB = runpy.run_path(str(HERE / "max_tab.py"))
PACK = TAB["PACK_ID"]
# Independently verified registry snapshot. A new catalog requires renewed review.
SNAPSHOT = "67278d76374d9bbc2ccda2aff8087569da51f65523e714c2fdb2cbf65207fa9f"
RELEASES = "https://github.com/horizon-rust/horizon-mods/releases/download/"
TARGETS = ("unified", *TAB["NIGHTLY_TARGETS"], *TAB["TRIAL_TARGETS"])
PANEL_SNAPSHOT = "e38ac7474a1d5afc2df4f81e681751b65878f1cf12e6245c2a66fcb08ab7a758"
ZOOM_SNAPSHOT = "ac5d34b8f0643a9b86499e3bff7d64894e9cfae5605351f11b765584da579dd5"


def snapshot_for(target):
    if target in ("occultism-art", "atlas-ritual", "atlas-crusher", "atlas-coop"):
        return "11c8b077b956c1650c77d2d2e45ade33e7c405d9bb4c42192d61f717208a7ad5"
    if target in ("zoom", "jade", "quest-atlas", "drawers", "atlas-resources", "atlas-drops", "atlas-storage", "atlas-terminal", "atlas-trail", "ae2-fuel", "xnet-items"):
        return ZOOM_SNAPSHOT
    return PANEL_SNAPSHOT if target in TAB["TRIAL_TARGETS"] else SNAPSHOT


def verified_snapshot(path, target=None):
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != snapshot_for(target):
        raise ValueError("Expected the reviewed Horizon public index snapshot")
    return json.loads(raw)


def release(project, pin):
    rows = [v for v in project["versions"] if v["version"] == pin["version"]]
    if len(rows) != 1 or rows[0]["file"]["sha256"] != pin["sha256"]:
        raise ValueError(f"Expected one exact release for {project['id']}")
    return rows[0]


def public_file(project, row):
    file = row["file"]
    url = urlsplit(file["url"])
    if (not file["url"].startswith(RELEASES) or url.query or url.fragment
            or not file["name"].endswith((".hmod", ".hpack")) or file["size"] <= 0):
        raise ValueError(f"Unexpected public download for {project['id']}")
    if bool(project.get("key")) != bool(file.get("signature")):
        raise ValueError(f"Incomplete public signature data for {project['id']}")
    return file


def select(public, private, target):
    """Combine an authenticated public snapshot with reviewed local exceptions."""
    if target not in TARGETS:
        raise ValueError("Expected a reviewed three-edition target")
    pins = TAB["pins"](target)
    meta = TAB["metadata"](target)
    max_pin = {"kind": "modpack", "version": meta["version"], "sha256": meta["sha256"]}
    projects = {row["id"]: row for row in public["projects"]}
    local = {row["id"]: row for row in private["projects"]}
    gaps = TAB["blockers"](pins, public)
    if any(reason not in {"sha256", "unlisted", "version"} for reason in gaps.values()):
        raise ValueError("An existing public project changed kind or dependencies")
    if target in ("occultism-art", "atlas-ritual", "atlas-crusher", "atlas-coop"):
        key = "occultism_horizon"
        if key in gaps:
            raise ValueError("Expected the reviewed official Occultism release in the signed snapshot")
        file = public_file(projects[key], release(projects[key], pins[key]))
        name = "occultism_horizon-0.14.1-alpha.1.hmod"
        if file["name"] != name or file["size"] != 2139596 or file["url"] != RELEASES + name[:-5] + "/" + name:
            raise ValueError("Unexpected official Occultism release asset")
    needed = {k: pins[k] for k in gaps} | {PACK: max_pin}
    if private["schema"] != 1 or len(local) != len(private["projects"]) or set(local) not in (set(needed), set(pins) | {PACK}):
        raise ValueError("Unexpected or duplicate local project")
    all_pins = pins | {PACK: max_pin}
    for revoked in private["revoked"]:
        pin = all_pins.get(revoked["id"])
        if pin and revoked.get("sha256") in (None, pin["sha256"]):
            raise ValueError("Revoked private release")
    merged = {}
    official = {}
    for key, pin in all_pins.items():
        if key in needed:
            project = local[key]
            row = release(project, pin)
            url = row["file"]["url"]
            origin = urlsplit(url)
            if (project["kind"] != pin["kind"] or len(project["versions"]) != 1
                    or not url.startswith("file:///") or url.startswith("file:////")
                    or origin.netloc or origin.query or origin.fragment):
                raise ValueError(f"Expected one local release for {key}")
        else:
            project = projects[key]
            row = release(project, pin)
            official[key] = public_file(project, row)
        merged[key] = dict(project, versions=[row])

    # The two other entries and their exact dependencies come from upstream.
    # Preserve different versions when e.g. Outlands and Max pin different mods.
    for doc, data in TAB["EDITIONS"]["editions"]():
        key = doc["id"]
        if key == PACK:
            continue
        pin = dict(kind="modpack", version=doc["version"], sha256=sha256(data).hexdigest())
        required = {i["id"]: dict(kind="mod", version=i["version"], sha256=i["sha256"]) for i in doc["mods"]}
        if TAB["blockers"](required | {key: pin}, public):
            raise ValueError(f"The public catalog cannot install the reviewed {key}")
        project = projects[key]
        row = release(project, pin)
        public_file(project, row)
        if sorted(row["requires"], key=lambda r: r["id"]) != sorted(doc["mods"], key=lambda r: r["id"]):
            raise ValueError(f"Unexpected public pack requirements for {key}")
        merged[key] = dict(project, versions=[row])
        for mod, rule in required.items():
            upstream = projects[mod]
            extra = release(upstream, rule)
            public_file(upstream, extra)
            entry = merged.setdefault(mod, dict(upstream, versions=[]))
            if any(v["version"] == rule["version"] for v in entry["versions"]):
                release(entry, rule)
                continue
            if upstream.get("key") != entry.get("key"):
                raise ValueError(f"Public and local signing keys differ for {mod}")
            merged[mod] = dict(upstream, versions=[*entry["versions"], extra])
    catalog = dict(public, projects=[merged[key] for key in sorted(merged)])
    if TAB["blockers"](pins | {PACK: max_pin}, catalog):
        raise ValueError("Merged catalog does not satisfy Max's exact pins")
    return catalog, official


def review(public, index, target, *, cached=False):
    """Recreate the whole index from local releases and trusted public rows."""
    local = dict(index, projects=[])
    for project in index["projects"]:
        rows = [v for v in project["versions"] if urlsplit(v["file"]["url"]).scheme == "file"]
        if rows:
            local["projects"].append(dict(project, versions=rows))
    reviewed, approved = select(public, local, target)
    if cached:
        if target not in TAB["TRIAL_TARGETS"]:
            raise ValueError("Cached delivery requires a reviewed Max trial")
        # select shares upstream version rows. Keep both evidence inputs intact.
        reviewed = deepcopy(reviewed)
        local_delivery(reviewed, local, TAB["pins"](target))
    if index != reviewed:
        raise ValueError("Unexpected edits to the combined catalog")
    return approved


def compact_names(catalog):
    """Shorten the local staging filenames under Horizon's nested Windows downloads folder."""
    for project in catalog["projects"]:
        key = project["id"]
        if project["kind"] == "modpack":
            continue
        for row in project["versions"]:
            file = row["file"]
            name = key + ".hmod"
            if urlsplit(file["url"]).scheme == "file" and len(name) < len(file["name"]):
                # The result of select() may also contain the public version of this mod.
                row["file"] = dict(file, name=name)


def local_delivery(catalog, local, pins):
    """Keep the selected metadata and signatures when using cached Max files."""
    projects = {row["id"]: row for row in local["projects"]}
    if set(projects) != set(pins) | {PACK} or len(projects) != len(local["projects"]):
        raise ValueError("Expected one cached release for every Max project")
    for project in catalog["projects"]:
        key = project["id"]
        if key not in pins:
            continue
        source = projects[key]
        selected = release(project, pins[key])
        if (source["kind"] != project["kind"] or source.get("key") != project.get("key")
                or len(source["versions"]) != 1):
            raise ValueError(f"Cached project metadata differs for {key}")
        file = release(source, pins[key])["file"]
        name = file["name"]
        if (not name.endswith(".hmod") or "/" in name or chr(92) in name or ":" in name
                or file != dict(selected["file"], name=name, url=file["url"])):
            raise ValueError(f"Cached file metadata differs for {key}")
        # preflight reads the local URI and verifies the size, digest and format.
        selected["file"] = dict(file)


def prepare(public_path, private_path, target, *, compact=False, cached=False):
    if cached and compact:
        raise ValueError("Choose compact public delivery or a full local cache")
    public = verified_snapshot(public_path, target)
    local = json.loads(private_path.read_bytes())
    catalog, downloads = select(public, local, target)
    if compact:
        compact_names(catalog)
        if review(public, catalog, target) != downloads:
            raise ValueError("Shortening local filenames changed the public downloads")
    check = runpy.run_path(str(HERE / "max_import.py"))
    if cached:
        if target not in TAB["TRIAL_TARGETS"]:
            raise ValueError("Cached delivery requires a reviewed Max trial")
        local_delivery(catalog, local, TAB["pins"](target))
        pack, _ = check["preflight"](catalog, target)
    else:
        pack, _ = check["preflight"](catalog, target, public_files=downloads)
    raw = (json.dumps(catalog, indent=2, ensure_ascii=False, sort_keys=True) + "\n").encode()
    pins = TAB["pins"](target)
    report = dict(target=target, version=pack["version"], sha256=pack["sha256"],
                  index_sha256=sha256(raw).hexdigest(), snapshot_sha256=snapshot_for(target),
                  public=len(downloads), private=len(pins) - len(downloads),
                  public_bytes=sum(x["size"] for x in downloads.values()),
                  public_signatures=sum(bool(x.get("signature")) for x in downloads.values()),
                  public_kinds=dict(sorted(Counter(pins[k]["kind"] for k in downloads).items())),
                  remaining=sorted(pins.keys() - downloads.keys()))
    if cached:
        report.update(cached_mods=len(pins), remote_mods=0)
    return raw, report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--public", type=Path, required=True, help="Reviewed public snapshot")
    parser.add_argument("--local", type=Path, required=True, help="Private catalog or its local rows")
    parser.add_argument("--target", choices=TARGETS, required=True)
    parser.add_argument("--output", type=Path, required=True, help="New local development index")
    delivery = parser.add_mutually_exclusive_group()
    delivery.add_argument("--compact", action="store_true",
                        help="Stage local mods as ID.hmod to leave more space in Windows download paths")
    delivery.add_argument("--cached", action="store_true",
                        help="Use a complete local trial cache after checking all 119 files")
    args = parser.parse_args()
    try:
        raw, report = prepare(args.public, args.local, args.target, compact=args.compact, cached=args.cached)
        with args.output.open("xb") as stream:
            stream.write(raw)
    except (OSError, KeyError, TypeError, ValueError) as error:
        parser.error(str(error))
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
