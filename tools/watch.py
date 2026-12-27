"""Report unreviewed release leads and registry drift across the pack profiles."""

from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import re
import tomllib
from urllib.parse import unquote, urlsplit
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parents[1]
GITHUB_API = "https://api.github.com"
REGISTRY_REPO = "horizon-rust/horizon-mods"
GITHUB_SEARCH = GITHUB_API + "/search/repositories?q=horizon+mod+minecraft+language:Rust&per_page=100"
GITLAB_SEARCH = "https://gitlab.com/api/v4/projects?search=horizon&topic=minecraft&simple=true&per_page=100"
LOCKS = (
    ("registry", "pack.lock.json", None),
    ("expanded", "expansion.lock.json", "mods"),
    ("frontier", "frontier.json", "packages"),
    ("outlands", "outlands.json", "packages"),
    ("client-extras", "client-extras.json", "packages"),
    ("compression", "compression.json", "inputs"),
    ("foundry-jei", "foundry-jei.json", "packages"),
    ("workshop", "workshop.json", "packages"),
    ("automation", "automation.json", "packages"),
    ("harvest", "harvest.json", "packages"),
    ("field", "field-trial.json", None),
    ("native", "native.lock.json", None),
    ("next-trials", "next-trials.json", "candidates"),
)


def get(url):
    request = Request(url, headers={"User-Agent": "horizon-infinity"})
    parsed = urlsplit(url)
    token = os.environ.get("GITHUB_TOKEN")
    if token and parsed.scheme == "https" and parsed.netloc == "api.github.com":
        request.add_unredirected_header("Authorization", "Bearer " + token)
    try:
        with urlopen(request, timeout=20) as response:
            return json.load(response)
    except (OSError, ValueError) as error:
        return {"unavailable": getattr(error, "code", True)}


def github_repo(url):
    parsed = urlsplit(url or "")
    if parsed.scheme != "https" or parsed.netloc.lower() != "github.com":
        return None
    parts = parsed.path.strip("/").split("/")
    if len(parts) < 2:
        return None
    owner, repo = parts[:2]
    repo = repo.removesuffix(".git")
    if any(p in {".", ".."} or not re.fullmatch(r"[\w.-]+", p, re.ASCII) for p in (owner, repo)):
        return None
    return f"{owner}/{repo}".lower()


def load_pins(root):
    pins = {}
    inputs = [(profile, root / "pack" / name, key) for profile, name, key in LOCKS]
    catalog = root / "database/content-catalog.json"
    if catalog.exists():
        inputs.append(("content", catalog, "packages"))
    for profile, file, key in inputs:
        data = json.loads(file.read_bytes())
        for mod_id, pin in (data if key is None else data[key]).items():
            artifact = (mod_id, pin["version"], pin["sha256"])
            record = pins.setdefault(artifact, {"id": mod_id, "profiles": []})
            for field, value in pin.items():
                if value is not None:
                    record.setdefault(field, value)
            record["profiles"].append(profile)
    # The combined install approves some catalog entries only with its overlays.
    # Match exact artifacts so a local patch never appears to be the stock file.
    combined = root / "pack/workshop-outlands.json"
    if combined.exists():
        client = json.loads(combined.read_bytes())["client"]
        for (mod_id, _, digest), pin in pins.items():
            if client.get(mod_id) == digest:
                pin["profiles"].append("workshop-outlands")
    manifest = root / "registry/horizon-modpack.toml"
    if manifest.exists():
        for mod in tomllib.loads(manifest.read_text(encoding="utf8"))["mods"]:
            artifact = (mod["id"], mod["version"], mod["sha256"])
            record = pins.setdefault(artifact, {**mod, "profiles": []})
            record["profiles"].append("listed")
    return sorted(pins.values(), key=lambda item: (item["id"], item["version"], item["sha256"]))


def source_for(pin, port):
    direct_native = bool(pin.get("native")) and github_repo(pin.get("url")) != REGISTRY_REPO
    if direct_native:
        # The same registry ID can name another port. Follow the approved release publisher.
        release, url, source = (pin.get(key) for key in ("release", "url", "source"))
        return release or (url if github_repo(url) else source or url), True
    return pin.get("source") or port.get("source"), False


def release_status(rows):
    if isinstance(rows, list):
        return "checked" if rows else "no_releases"
    code = rows.get("unavailable") if isinstance(rows, dict) else None
    if code in (401, 403, 429):
        return "blocked"
    if code in (404, 410):
        return "not_found"
    return "unavailable"


def summary(release):
    return {
        "tag": release.get("tag_name"),
        "prerelease": release.get("prerelease", False),
        "source": release.get("html_url"),
    }


def native_release_report(pin, rows, status):
    tag = re.search(r"/releases/(?:tag|download)/([^/]+)", pin.get("release") or pin.get("url", ""))
    pinned_tag = unquote(tag[1]) if tag else None
    report = {"pinned_tag": pinned_tag, "status": status}
    if status != "checked":
        return report
    pinned_name = unquote(urlsplit(pin.get("url", "")).path.rsplit("/", 1)[-1])
    artifact_pattern = re.compile(re.escape(pin["id"]) + r"(?:[-_][vV]?[0-9][\w.+-]*)?\.hmod")

    def matching_assets(row):
        assets = row.get("assets", [])
        relevant = [
            asset["name"] for asset in assets
            if artifact_pattern.fullmatch(asset.get("name", ""))
            and asset.get("digest") != "sha256:" + pin["sha256"]
        ]
        return {**summary(row), "assets": relevant} if relevant else None

    anchor = next(((index, row) for index, row in enumerate(rows) if row.get("tag_name") == pinned_tag), None)
    if anchor is None:
        report["status"] = "pinned_release_not_seen"
        report["recent_matching_releases"] = [lead for row in rows if (lead := matching_assets(row))]
        return report
    index, pinned = anchor
    published = pinned.get("published_at")
    newer = []
    for position, row in enumerate(rows):
        if position == index:
            continue
        date = row.get("published_at")
        is_newer = date > published if date and published else position < index
        if is_newer and (lead := matching_assets(row)):
            newer.append(lead)
    original = next((asset for asset in pinned.get("assets", []) if asset.get("name") == pinned_name), None)
    digest = original.get("digest") if original else None
    if original is None:
        report["status"] = "pinned_asset_missing"
    elif digest and digest != "sha256:" + pin["sha256"]:
        report["status"] = "pinned_asset_changed"
    else:
        report["status"] = "release_leads" if newer else "no_newer_release_seen"
        report["pinned_digest_verified"] = bool(digest)
    report["newer_releases"] = newer
    return report


def world_releases(root, fetch):
    lock = root / "pack/world-packs.json"
    result = {}
    if not lock.is_file():
        return result
    for name, pin in json.loads(lock.read_bytes()).items():
        if not re.fullmatch(r"[a-zA-Z0-9]+", pin["id"]):
            raise ValueError("Invalid Modrinth project ID")
        rows = fetch(f"https://api.modrinth.com/v2/project/{pin['id']}/version?loaders=%5B%22datapack%22%5D")
        record = {"pin": pin["version_id"], "status": "unavailable"}
        result[name] = record
        if not isinstance(rows, list):
            continue
        current = next((row for row in rows if row.get("id") == pin["version_id"]), None)
        if not current:
            record["status"] = "missing_version"
        elif not any(f.get("hashes", {}).get("sha512") == pin["sha512"] for f in current["files"]):
            record["status"] = "changed_archive"
        else:
            record["status"] = "checked"
            record["newer_exact_targets"] = sorted(
                row["id"] for row in rows if row["date_published"] > current["date_published"]
                and "26.4.1" in row["game_versions"] and row["project_id"] == pin["id"])
    return result


def collect(root=ROOT, fetch=None):
    fetch = fetch or get
    ports = json.loads((root / "database/horizon-ports.json").read_bytes())
    pins = load_pins(root)
    sources = [source_for(pin, ports.get(pin["id"], {})) for pin in pins]
    repos = sorted({repo for url, _ in sources if (repo := github_repo(url))})
    with ThreadPoolExecutor(max_workers=3) as pool:
        results = dict(zip(repos, pool.map(
            fetch, (f"{GITHUB_API}/repos/{repo}/releases?per_page=5" for repo in repos)
        )))

    report = {"pins": {}, "releases": {}, "updates": {}, "upstream_native": {}}
    for pin, (url, direct_native) in zip(pins, sources):
        mod_id = pin["id"]
        repo = github_repo(url)
        rows = results.get(repo)
        status = release_status(rows) if repo else ("unsupported_source" if url else "missing_source")
        record = {key: pin[key] for key in ("profiles", "version", "sha256")}
        record.update(source=url, source_status=status)
        report["pins"].setdefault(mod_id, []).append(record)
        if isinstance(rows, list):
            report["releases"][mod_id] = [summary(row) for row in rows]
        else:
            report["releases"][mod_id] = {"status": status, "source": url}
            if isinstance(rows, dict) and "unavailable" in rows:
                report["releases"][mod_id]["unavailable"] = rows["unavailable"]

        if direct_native:
            report["upstream_native"].setdefault(mod_id, []).append(
                {"version": pin["version"], **native_release_report(pin, rows, status)}
            )
            record["registry_status"] = "upstream_native"
            continue
        versions = ports.get(mod_id, {}).get("versions") or []
        if not versions:
            record["registry_status"] = "missing_registry_release"
            continue
        latest = versions[0]
        matches = all(pin[key] == latest.get(key) for key in ("version", "sha256"))
        record["registry_status"] = "current" if matches else "registry_drift"
        if not matches:
            report["updates"][mod_id] = latest

    report["world_packs"] = world_releases(root, fetch)
    github = fetch(GITHUB_SEARCH)
    gitlab = fetch(GITLAB_SEARCH)
    report["github"] = (
        sorted(item["html_url"] for item in github["items"])
        if isinstance(github, dict) and isinstance(github.get("items"), list) else github
    )
    report["gitlab"] = sorted(item["web_url"] for item in gitlab) if isinstance(gitlab, list) else gitlab
    return report


def main():
    report = collect()
    (ROOT / "database/watch.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n",
                                            encoding="utf-8")
    print("Hosting checks:", len(report["pins"]), "mods,",
          len(report["updates"]), "registry pin changes")


if __name__ == "__main__":
    main()
