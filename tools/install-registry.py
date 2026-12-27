"""Install or check the standalone Outlands preview in a fresh Horizon registry profile."""
from argparse import ArgumentParser
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import re
import runpy
import subprocess
from tempfile import TemporaryDirectory
from urllib.request import Request, urlopen
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
BUILD = runpy.run_path(str(ROOT / "tools/build-registry.py"))
INDEX = "https://horizon-rust.github.io/horizon-mods/index.json"
MAX_INDEX = 32 << 20
DOWNLOAD = re.compile(r"https://github\.com/horizon-rust/horizon-mods/releases/download/"
                      r"[A-Za-z0-9_.+%-]+/[A-Za-z0-9_.+%-]+\.hmod")


def read_index():
    with urlopen(Request(INDEX, headers={"User-Agent": "Horizon-Infinity-Preview"}), timeout=45) as reply:
        if not reply.geturl().startswith("https://"):
            raise ValueError("Expected an HTTPS registry index")
        raw = reply.read(MAX_INDEX + 1)
    if len(raw) > MAX_INDEX:
        raise ValueError("Registry index exceeds size limit")
    return json.loads(raw)


def preview_index(index, pack, asset, data):
    """Keep official URLs, signatures and revocations. Only the .hpack comes from this project."""
    if index.get("schema") != 1:
        raise ValueError("Unsupported registry schema")
    BUILD["verify_index"](pack, index)
    projects = {p["id"]: p for p in index["projects"]}
    key = pack["id"]
    if len(projects) != len(index["projects"]):
        raise ValueError("Duplicate IDs in registry index")
    checksum = sha256(data).hexdigest()
    if any(r["id"] == key and r.get("sha256") in (None, checksum) for r in index["revoked"]):
        raise ValueError("Horizon has withdrawn this modpack")
    if key in projects:
        current = projects[key]
        if current["kind"] != "modpack" or not any(
            v["version"] == pack["version"] and v["file"]["sha256"] == checksum
            for v in current["versions"]
        ):
            raise ValueError("Different release in Horizon. Check the official listing before installing.")
        raise ValueError("This release is now listed. Install Horizon Infinity: Outlands from Horizon's mod browser.")
    selected = []
    for mod in pack["mods"]:
        project = projects[mod["id"]]
        version = next(v for v in project["versions"] if v["version"] == mod["version"])
        if not DOWNLOAD.fullmatch(version["file"]["url"]):
            raise ValueError("Unexpected archive host or path for " + mod["id"])
        selected.append({**project, "versions": [version]})
    path = asset.resolve().as_posix()
    # Horizon's local index reader treats paths as literal text, including spaces.
    url = "file://" + ("" if path.startswith("/") else "/") + path
    version = {"version": pack["version"], "api": str(pack["format"]), "game": pack["game"],
               "published": "2026-12-27", "requires": pack["mods"],
               "file": {"name": asset.name, "size": len(data), "sha256": checksum, "url": url}}
    selected.append({"id": key, "name": pack["name"], "kind": "modpack", "license": "MIT",
                     "summary": pack["description"], "description": pack["description"],
                     "authors": pack["authors"], "owners": pack["authors"],
                     "source": "https://github.com/allenplay7/horizon-infinity",
                     "versions": [version]})
    return {**index, "projects": selected}


def game_home():
    if os.getenv("HORIZON_HOME"):
        return Path(os.environ["HORIZON_HOME"]).absolute()
    appdata = Path(os.environ["APPDATA"])
    location = Path(os.getenv("HORIZON_LAUNCHER_LOCATION_FILE") or
                    appdata / "horizon-launcher-location/location.json")
    if location.exists():
        roots = json.loads(location.read_bytes())["roots"]
        game = Path(roots["game"])
        if not game.is_absolute() or not game.is_dir():
            raise ValueError("Check the game's data location in Horizon Launcher")
        return game
    return appdata / "horizon"


def verify(profile, pack, data, *, fresh=False):
    home = profile / "home"
    record = json.loads((profile / "pack.json").read_bytes())
    if (record["id"] != pack["id"] or record["version"] != pack["version"]
            or record["sha256"] != sha256(data).hexdigest()
            or sorted(record["mods"]) != sorted(m["id"] + " " + m["version"] for m in pack["mods"])):
        raise ValueError("The installed profile is a different release. Keep it for its original worlds.")
    name = f"{pack['id']}-{pack['version']}.hpack"
    if (profile / name).read_bytes() != data:
        raise ValueError("The installed pack archive differs from the verified release")
    mods = home / "horizon-mods"
    expected = {m["id"] + ".hmod": m["sha256"] for m in pack["mods"]}
    if {f.name for f in mods.glob("*.hmod")} != set(expected):
        raise ValueError("Unexpected or missing .hmod files")
    flags = (home / "horizon-mods.txt").read_text("utf-8-sig").splitlines()
    for name, digest in expected.items():
        if sha256((mods / name).read_bytes()).hexdigest() != digest:
            raise ValueError("Archive differs from release pin: " + name)
        flag = "mod." + name[:-5] + ":"
        if [s for s in flags if s.startswith(flag)] != [flag + "true"]:
            raise ValueError("Mod is disabled or has conflicting settings: " + name)
    if fresh:
        with ZipFile(BytesIO(data)) as archive:
            for key in archive.namelist():
                if key.startswith("overrides/") and (home / key[10:]).read_bytes() != archive.read(key):
                    raise ValueError("Setting was not installed: " + key)


def install(launcher, root, pack, asset, data):
    profile = root / "horizon-packs" / pack["id"]
    if os.path.lexists(profile):
        raise ValueError(f"Existing profile left untouched at {profile}. Use --check to verify it.")
    index = preview_index(read_index(), pack, asset, data)
    with TemporaryDirectory(prefix="infinity-preview-") as tmp:
        candidate = Path(tmp) / "index.json"
        candidate.write_bytes(json.dumps(index).encode())
        env = dict(os.environ, HORIZON_MOD_INDEX=str(candidate), HORIZON_HOME=str(root))
        print(f"Installing {len(pack['mods'])} pinned packages in {profile}. This can take several minutes.", flush=True)
        subprocess.run([str(launcher), "mods", "install", pack["id"], "--source", "horizon", "--json"],
                       env=env, stdout=subprocess.DEVNULL, check=True)
    verify(profile, pack, data, fresh=True)


def release():
    pack, data = BUILD["archive"]()
    asset = ROOT / "dist" / f"{pack['id']}-{pack['version']}.hpack"
    proof = json.loads((ROOT / "tests/registry-outlands.json").read_bytes())
    if asset.read_bytes() != data or proof["sha256"] != sha256(data).hexdigest():
        raise ValueError("The supplied .hpack differs from the tested release")
    return pack, data


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--launcher", type=Path, help="Path to horizon-launcher.exe")
    parser.add_argument("--check", action="store_true", help="Check installed files offline. Keep personal settings.")
    args = parser.parse_args()
    try:
        pack, data = release()
        asset = ROOT / "dist" / f"{pack['id']}-{pack['version']}.hpack"
        root = game_home()
        if not root.is_absolute():
            raise ValueError("Horizon needs an absolute game folder")
        launcher = args.launcher or Path(os.environ["LOCALAPPDATA"]) / "Programs/Horizon Launcher/horizon-launcher.exe"
        if args.check:
            verify(root / "horizon-packs" / pack["id"], pack, data)
        else:
            if not launcher.is_file():
                raise ValueError("Cannot find Horizon Launcher. Supply --launcher PATH.")
            install(launcher, root, pack, asset, data)
        print(f"Verified {pack['name']} {pack['version']} with {len(pack['mods'])} mod packages.")
        print(f'& "{launcher}" modpack play {pack["id"]} --version nightly-2026-12-25-0342a42')
    except (ValueError, KeyError, OSError, subprocess.CalledProcessError, StopIteration) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
