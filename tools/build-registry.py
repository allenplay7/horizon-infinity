"""Build the standalone Horizon registry archive without downloading or bundling mod code."""
from hashlib import sha256
from io import BytesIO
import argparse
import json
from pathlib import Path
import re
import tomllib
from zipfile import ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "registry"
MANIFEST = "horizon-modpack.toml"


def check_manifest(text):
    pack = tomllib.loads(text)
    if (pack["format"], pack["id"], pack["game"]) != (1, "horizon_infinity", "26.4.1"):
        raise ValueError("Unexpected pack format, ID or game")
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+(?:-[a-z0-9.]+)?", pack["version"]):
        raise ValueError("Invalid release version")
    seen = set()
    for pin in pack["mods"]:
        key = pin["id"]
        if (key in seen or not re.fullmatch(r"[a-z0-9_]{1,64}", key) or
                not re.fullmatch("[a-f0-9]{64}", pin["sha256"]) or not pin["version"] or
                set(pin) != {"id", "version", "sha256"}):
            raise ValueError(f"Invalid or duplicate pin for {key}")
        seen.add(key)
    if not seen:
        raise ValueError("No mods selected")
    return pack


def verify_index(pack, index):
    projects = {p["id"]: p for p in index["projects"]}
    if len(projects) != len(index["projects"]):
        raise ValueError("Duplicate IDs in registry index")
    revoked = {(r["id"], r.get("sha256")) for r in index["revoked"]}
    for pin in pack["mods"]:
        key = pin["id"]
        project = projects.get(key, {})
        versions = [v for v in project.get("versions", []) if v["version"] == pin["version"]]
        if (len(versions) != 1 or project.get("kind") != "mod" or
                versions[0]["file"]["sha256"] != pin["sha256"] or
                (key, pin["sha256"]) in revoked or (key, None) in revoked):
            raise ValueError(f"Unpublished, mismatched or revoked registry entry for {key}")
        version = versions[0]
        if (version.get("requires") or version.get("dependencies") or version["api"] != "0.2" or
                version["game"] not in ("26.3", pack["game"])):
            raise ValueError(f"Review dependencies or API for {key}")


def listed_version(pack, data, index):
    """Return the exact published record, or None before publication."""
    key = pack["id"]
    checksum = sha256(data).hexdigest()
    if any(r["id"] == key and r.get("sha256") in (None, checksum) for r in index["revoked"]):
        raise ValueError(f"Registry has revoked {key}")
    project = next((p for p in index["projects"] if p["id"] == key), None)
    if project is None:
        return None
    if project["kind"] != "modpack":
        raise ValueError(f"Unexpected registry listing for {key}")
    matches = [v for v in project["versions"] if v["version"] == pack["version"]]
    if not matches:
        return None
    if len(matches) != 1 or matches[0]["file"]["sha256"] != checksum:
        raise ValueError(f"Registry lists a different checksum for {key} {pack['version']}")
    record = matches[0]
    file = record["file"]
    tag = f"{key}-{pack['version']}"
    name = f"{tag}.hpack"
    url = f"https://github.com/horizon-rust/horizon-mods/releases/download/{tag}/{name}"
    if (file["name"] != name or file["size"] != len(data) or file["url"] != url or
            record["game"] != pack["game"] or record["api"] != str(pack["format"]) or
            sorted(record["requires"], key=lambda m: m["id"]) != sorted(pack["mods"], key=lambda m: m["id"])):
        raise ValueError(f"Registry file, game, format or dependency list differs for {key}")
    return record


def archive():
    manifest = (SOURCE / MANIFEST).read_text(encoding="utf-8")
    pack = check_manifest(manifest)
    mods = {m["id"] for m in pack["mods"]}
    files = {MANIFEST: manifest.encode()}
    for key, values in json.loads((SOURCE / "settings.json").read_bytes()).items():
        if key not in mods:
            raise ValueError(f"Unlisted settings provider {key}")
        for field, value in values.items():
            if not re.fullmatch(r"[a-z0-9_]+", field) or type(value) not in (bool, int):
                raise ValueError(f"Unsupported setting {key}/{field}")
            path = f"overrides/horizon-mods/.horizon-mod-data/{key}/{field}"
            files[path] = json.dumps(value).encode()
    out = BytesIO()
    with ZipFile(out, "w") as z:
        for path, raw in sorted(files.items()):
            info = ZipInfo(path)
            info.create_system = 0
            z.writestr(info, raw)
    return pack, out.getvalue()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--index", type=Path, help="Downloaded Horizon index.json to check")
    parser.add_argument("--check", action="store_true", help="Require byte-identical committed outputs")
    args = parser.parse_args()
    pack, data = archive()
    if args.index:
        verify_index(pack, json.loads(args.index.read_bytes()))
    name = f"{pack['id']}-{pack['version']}.hpack"
    checksum = sha256(data).hexdigest()
    for filename, content in [(name, data), (name + ".sha256", f"{checksum}  {name}\n".encode())]:
        path = ROOT / "dist" / filename
        if args.check:
            if path.read_bytes() != content:
                raise ValueError(f"Rebuild {filename}")
        else:
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(content)
    print(name, len(pack["mods"]), "registry pins", checksum)


if __name__ == "__main__":
    main()
