"""Install or check the published Outlands pack in a fresh Horizon registry profile."""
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
    with urlopen(Request(INDEX, headers={"User-Agent": "Horizon-Infinity-Registry"}), timeout=45) as reply:
        if not reply.geturl().startswith("https://"):
            raise ValueError("Expected an HTTPS registry index")
        raw = reply.read(MAX_INDEX + 1)
    if len(raw) > MAX_INDEX:
        raise ValueError("Registry index exceeds size limit")
    return json.loads(raw)


def pinned_index(index, pack, data):
    """Scope Horizon's published records to one pack version and its exact dependencies."""
    if index.get("schema") != 1:
        raise ValueError("Unsupported registry schema")
    BUILD["verify_index"](pack, index)
    listed = BUILD["listed_version"](pack, data, index)
    if not listed:
        raise ValueError("This release is missing from the official Horizon registry")
    projects = {p["id"]: p for p in index["projects"]}
    selected = []
    for mod in pack["mods"]:
        project = projects[mod["id"]]
        version = next(v for v in project["versions"] if v["version"] == mod["version"])
        if not DOWNLOAD.fullmatch(version["file"]["url"]):
            raise ValueError("Unexpected archive host or path for " + mod["id"])
        selected.append({**project, "versions": [version]})
    selected.append({**projects[pack["id"]], "versions": [listed]})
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
    present = {f.name for f in mods.glob("*.hmod")}
    issues = []
    for label, files in (("Missing", expected.keys() - present), ("Extra", present - expected.keys())):
        if files:
            issues.append(label + ": " + ", ".join(sorted(files)))
    flags = (home / "horizon-mods.txt").read_text("utf-8-sig").splitlines()
    for name, digest in expected.items():
        if name not in present:
            continue
        if sha256((mods / name).read_bytes()).hexdigest() != digest:
            issues.append("Archive differs from release pin: " + name)
        flag = "mod." + name[:-5] + ":"
        if [s for s in flags if s.startswith(flag)] != [flag + "true"]:
            issues.append("Mod is disabled or has conflicting settings: " + name)
    if issues:
        raise ValueError("Check this instance in Horizon's mod manager. Files left untouched.\n" +
                         "\n".join(issues))
    if fresh:
        with ZipFile(BytesIO(data)) as archive:
            for key in archive.namelist():
                if key.startswith("overrides/") and (home / key[10:]).read_bytes() != archive.read(key):
                    raise ValueError("Setting was not installed: " + key)


def install(launcher, root, pack, data, *, launcher_env=None):
    profile = root / "horizon-packs" / pack["id"]
    if os.path.lexists(profile):
        raise ValueError(f"Existing profile left untouched at {profile}. Use --check to verify it.")
    index = pinned_index(read_index(), pack, data)
    with TemporaryDirectory(prefix="infinity-registry-") as tmp:
        candidate = Path(tmp) / "index.json"
        candidate.write_bytes(json.dumps(index).encode())
        env = dict(os.environ if launcher_env is None else launcher_env,
                   HORIZON_MOD_INDEX=str(candidate), HORIZON_HOME=str(root))
        print(f"Installing {len(pack['mods'])} pinned packages in {profile}. This can take several minutes.", flush=True)
        subprocess.run([str(launcher), "mods", "install", pack["id"], "--source", "horizon", "--json"],
                       env=env, stdout=subprocess.DEVNULL, check=True)
    verify(profile, pack, data, fresh=True)


def release():
    pack, data = BUILD["archive"]()
    asset = ROOT / "dist" / f"{pack['id']}-{pack['version']}.hpack"
    proof = json.loads((ROOT / "tests/registry-rc4.json").read_bytes())
    if (asset.read_bytes() != data or proof["sha256"] != sha256(data).hexdigest()
            or proof["version"] != pack["version"] or proof["id"] != pack["id"]):
        raise ValueError("The supplied .hpack differs from the tested release")
    return pack, data


def require_instance(rows, pack, profile):
    instance = "pack:" + pack["id"]
    found = [row for row in rows if row["id"] == instance]
    if len(found) != 1:
        raise ValueError(f"Expected one launcher instance for {instance}, got {len(found)}")
    entry = found[0]
    if entry["kind"] != "pack" or not Path(entry["home"]).samefile(profile / "home"):
        raise ValueError("Launcher registered the wrong pack folder")
    return entry


def select_instance(launcher, pack, profile):
    def checked_rows():
        rows = json.loads(subprocess.check_output([str(launcher), "instance", "list", "--json"]))
        return require_instance(rows, pack, profile), rows

    # Stock launchers select by ID alone. A copied folder can have the same ID.
    target, _ = checked_rows()
    subprocess.run([str(launcher), "instance", "select", target["id"], "--json"],
                   check=True, stdout=subprocess.DEVNULL)
    target, rows = checked_rows()
    if [row for row in rows if row["selected"]] != [target]:
        raise ValueError("Horizon did not select the installed Outlands instance")
    print(f"Selected {pack['name']} for Play. Reopen the launcher if Home still shows another instance.")


def ensure(launcher, root, pack, data):
    """Reuse a verified profile offline, or install if no registered copy exists."""
    profile = root / "horizon-packs" / pack["id"]
    if os.path.lexists(profile):
        if not (profile / "pack.json").is_file():
            raise ValueError(f"Incomplete installation at {profile}. Back it up before retrying.")
        verify(profile, pack, data)
        return
    rows = json.loads(subprocess.check_output([str(launcher), "instance", "list", "--json"]))
    if any(row["id"] == "pack:" + pack["id"] for row in rows):
        raise ValueError("Outlands already exists in another folder. Use Play on its row in Modpacks.")
    install(launcher, root, pack, data)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--launcher", type=Path, help="Path to horizon-launcher.exe")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--ensure", action="store_true",
                      help="Install if absent or check an existing copy without replacing it.")
    mode.add_argument("--check", action="store_true", help="Check installed files offline. Keep personal settings.")
    parser.add_argument("--select", action="store_true",
                        help="Select this verified instance for Play in Horizon Launcher.")
    args = parser.parse_args()
    try:
        pack, data = release()
        root = game_home()
        if not root.is_absolute():
            raise ValueError("Horizon needs an absolute game folder")
        launcher = args.launcher or Path(os.environ["LOCALAPPDATA"]) / "Programs/Horizon Launcher/horizon-launcher.exe"
        if args.check:
            verify(root / "horizon-packs" / pack["id"], pack, data)
        else:
            if not launcher.is_file():
                raise ValueError("Cannot find Horizon Launcher. Supply --launcher PATH.")
            if args.ensure:
                ensure(launcher, root, pack, data)
            else:
                install(launcher, root, pack, data)
        print(f"Verified {pack['name']} {pack['version']} with {len(pack['mods'])} mod packages.")
        if args.select:
            select_instance(launcher, pack, root / "horizon-packs" / pack["id"])
        if args.ensure and args.select:
            print("Open Horizon Launcher. Check Outlands on Home and use Play with nightly 0342a42.")
            return
        print(f'& "{launcher}" modpack play {pack["id"]} --version nightly-2026-12-25-0342a42')
    except (ValueError, KeyError, OSError, subprocess.CalledProcessError, StopIteration) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
