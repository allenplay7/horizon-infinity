"""Compare the current registry pack with the public release and the Horizon index."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import runpy
import subprocess
import sys
from urllib.request import urlopen


ROOT = Path(__file__).resolve().parents[1]
BUILD = runpy.run_path(str(ROOT / "tools/build-registry.py"))
RELEASES = "https://github.com/allenplay7/horizon-infinity/releases/download"
INDEX = "https://horizon-rust.github.io/horizon-mods/index.json"


def download(url, limit):
    with urlopen(url, timeout=30) as response:
        data = response.read(limit + 1)
    if len(data) > limit:
        raise ValueError(f"Download exceeds the expected size: {url}")
    return data


def committed_file(name):
    result = subprocess.run(["git", "show", f"HEAD:dist/{name}"], cwd=ROOT, capture_output=True)
    if result.returncode:
        raise ValueError(f"Could not read committed dist/{name} from HEAD")
    return result.stdout


def is_listed(pack, checksum, index):
    pack_id = pack["id"]
    if any(item["id"] == pack_id and item.get("sha256") in (None, checksum) for item in index["revoked"]):
        raise ValueError(f"Registry has revoked {pack_id}")
    projects = [project for project in index["projects"] if project["id"] == pack_id]
    if len(projects) > 1 or (projects and projects[0]["kind"] != "modpack"):
        raise ValueError(f"Unexpected registry listing for {pack_id}")
    versions = [version for project in projects for version in project["versions"]
                if version["version"] == pack["version"]]
    if not versions:
        return False
    if len(versions) != 1 or versions[0]["file"]["sha256"] != checksum:
        raise ValueError(f"Registry lists a different checksum for {pack_id} {pack['version']}")
    return True


def verify(read_local, read_commit, fetch):
    pack, data = BUILD["archive"]()
    name = f"{pack['id']}-{pack['version']}.hpack"
    tag = f"v{pack['version']}"
    checksum = sha256(data).hexdigest()
    assets = {name: data, name + ".sha256": f"{checksum}  {name}\n".encode()}
    for filename, expected in assets.items():
        if read_local(filename) != expected:
            raise ValueError(f"Local dist/{filename} differs from the build")
        if read_commit(filename) != expected:
            raise ValueError(f"Committed dist/{filename} differs from the build")
        if fetch(f"{RELEASES}/{tag}/{filename}", len(expected)) != expected:
            raise ValueError(f"GitHub release {tag} asset {filename} differs from the build")
    index = json.loads(fetch(INDEX, 32 * 1024 * 1024))
    if index.get("schema") != 1:
        raise ValueError("Unsupported Horizon registry index schema")
    BUILD["verify_index"](pack, index)
    return tag, len(pack["mods"]), checksum, is_listed(pack, checksum, index)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--require-listed", action="store_true", help="Fail until this version appears in the index")
    args = parser.parse_args()
    try:
        tag, pins, checksum, listed = verify(lambda name: (ROOT / "dist" / name).read_bytes(), committed_file, download)
    except (KeyError, OSError, ValueError) as error:
        print(f"Release verification failed: {error}", file=sys.stderr)
        return 1
    status = "listed" if listed else "not yet listed"
    print(f"{tag}: both release assets match, {pins} registry pins verified ({status})\nSHA-256 {checksum}")
    return int(args.require_listed and not listed)


if __name__ == "__main__":
    sys.exit(main())
