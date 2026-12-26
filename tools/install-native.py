"""Stage or explicitly install the locked Horizon Infinity native preview on Windows."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import runpy
import shutil
import subprocess
import tempfile
import tomllib
from urllib.parse import unquote, urlparse
from zipfile import BadZipFile, ZipFile

TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parent
VERSION = "nightly-2026-12-25-0342a42"
SDK_COMMIT = "0342a42bd8279d6d5ba4b06ef6f3271b797f5667"
MIXINS_COMMIT = "4b21053b491513f3991272cca1898e39889de06c"
INSTANCE = "Horizon Infinity Native Preview"
BUILD = runpy.run_path(str(TOOLS / "build-pack.py"))
NATIVE = runpy.run_path(str(TOOLS / "stage-native.py"))
CONFIG = runpy.run_path(str(TOOLS / "generate-configs.py"))
AUDIT = runpy.run_path(str(TOOLS / "audit-native.py"))
CONTENT_DIRECTORIES = {
    "infinity_core": "dist",
    "infinity_expedition": "progression/build",
    "infinity_expedition_core": "progression/build",
    "infinity_expedition_frontier": "progression/build",
    "infinity_expedition_mechanical": "progression/build",
    "infinity_materials": "integrations/materials/build",
}


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def archive_name(pin):
    return PurePosixPath(unquote(urlparse(pin["url"]).path)).name


def manifest(path, mod_id, version):
    with ZipFile(path) as archive:
        data = tomllib.loads(archive.read("horizon-mod.toml").decode())
    if (data.get("id"), data.get("version"), data.get("api")) != (mod_id, version, "0.2"):
        raise ValueError(f"unexpected package metadata in {path.name}")
    if data.get("side") not in ("both", "client", "server"):
        raise ValueError(f"unexpected package side in {path.name}")
    return data


def locked_wasm(archives):
    pins = BUILD["read"]("pack/pack.lock.json")
    valid = {}
    # build-pack.inspect takes its cache directory from INFINITY_CACHE. Explicit inputs are
    # already checked before using it so a bad local archive never triggers a download.
    previous = os.environ.get("INFINITY_CACHE")
    if archives is not None:
        for mod_id, pin in pins.items():
            path = archives / archive_name(pin)
            if sha(path) != pin["sha256"]:
                raise ValueError(f"hash mismatch for {mod_id}")
        os.environ["INFINITY_CACHE"] = str(archives)
    try:
        cache = Path(os.getenv("INFINITY_CACHE", ROOT / ".cache"))
        for item in sorted(pins.items()):
            mod_id, data, _, _ = BUILD["inspect"](item)
            pin = item[1]
            path = cache / archive_name(pin)
            with ZipFile(path) as archive:
                wasm = archive.read("mod.wasm")
            if not wasm.startswith(b"\x00asm\x01\x00\x00\x00") or hashlib.sha512(
                wasm
            ).hexdigest() != data.get("wasm", {}).get("sha512"):
                raise ValueError(f"invalid embedded WASM for {mod_id}")
            valid[mod_id] = (path, data, pin["sha256"], "wasm")
        BUILD["resolve"]({mod_id: row[1] for mod_id, row in valid.items()})
    finally:
        if archives is not None:
            if previous is None:
                del os.environ["INFINITY_CACHE"]
            else:
                os.environ["INFINITY_CACHE"] = previous
    return valid


def content_packages():
    packages = {}
    pins = BUILD["read"]("pack/content.lock.json")
    if pins.keys() != CONTENT_DIRECTORIES.keys():
        raise ValueError("content package directories do not match the lock")
    for mod_id, pin in pins.items():
        path = ROOT / CONTENT_DIRECTORIES[mod_id] / pin["file"]
        data = manifest(path, mod_id, pin["version"])
        with ZipFile(path) as archive:
            names = list(AUDIT["archive_members"](archive))
            if any(name.endswith((".rs", ".wasm", ".dll", ".exe")) for name in names):
                raise ValueError(f"expected content-only package {path.name}")
            if "native" in data or "wasm" in data or "jar" in data or data["side"] != "both":
                raise ValueError(f"expected both-side content package {path.name}")
            if archive.testzip() is not None:
                raise ValueError(f"corrupted archive {path.name}")
        digest = sha(path)
        if digest != pin["sha256"]:
            raise ValueError(f"locked checksum mismatch for {path.name}")
        sidecar = path.with_name(path.name + ".sha256")
        if sidecar.exists() and sidecar.read_text("ascii").split() != [digest, path.name]:
            raise ValueError(f"checksum mismatch for {path.name}")
        packages[mod_id] = (path, data, digest, "content")
    return packages


def source_digest(archive, directory):
    """Verify the review tree against pinned archive members and hash launcher source bytes."""
    expected = sorted(AUDIT["archive_members"](archive))
    actual = []
    for root, subdirs, files in os.walk(directory):
        for name in (*subdirs, *files):
            candidate = Path(root) / name
            if candidate.is_symlink() or getattr(candidate, "is_junction", lambda: False)():
                raise ValueError("native review source contains a redirect")
        actual.extend((Path(root) / name).relative_to(directory).as_posix() for name in files)
    if sorted(actual) != expected:
        raise ValueError(f"native review source file list changed for {directory.name}")
    digest = hashlib.sha256()
    for name in expected:
        contents = archive.read(name)
        if (directory / name).read_bytes() != contents:
            raise ValueError(f"native review source changed for {directory.name}: {name}")
        digest.update(name.encode("utf-8"))
        digest.update(len(contents).to_bytes(8, "little"))
        digest.update(contents)
    return digest.hexdigest()


def directory(path):
    if not path.is_dir() or path.is_symlink() or getattr(path, "is_junction", lambda: False)():
        raise ValueError(f"expected ordinary directory: {path}")
    return path


def native_packages(stage):
    receipts = {}
    pins = BUILD["read"]("pack/native.lock.json")
    sources = directory(stage / "native-source")
    archives = directory(stage / "native-archives")
    if {p.name for p in sources.iterdir()} != pins.keys():
        raise ValueError("unexpected native source directory")
    if {p.name for p in archives.iterdir()} != {archive_name(pin) for pin in pins.values()}:
        raise ValueError("unexpected native package archive")
    for mod_id, pin in pins.items():
        directory(sources / mod_id)
        path = archives / archive_name(pin)
        NATIVE["verify"](path, pin)
        data = manifest(path, mod_id, pin["version"])
        expected = {"game": "26.4.1", "horizon": SDK_COMMIT, "mixins": MIXINS_COMMIT}
        if data["side"] != "both" or any(data["native"].get(key) != value for key, value in expected.items()):
            raise ValueError(f"unexpected SDK pins in {path.name}")
        with ZipFile(path) as archive:
            digest = source_digest(archive, sources / mod_id)
        receipts[mod_id] = {"version": data["version"], "sha256": digest, "archive_sha256": pin["sha256"]}
    return receipts


def configuration(home, package_ids, side):
    CONFIG["seed_native"](home)
    if side == "client":
        CONFIG["apply"](home)
        return
    with tempfile.TemporaryDirectory() as temp:
        template = Path(temp)
        CONFIG["apply"](template)
        for mod_id, rule in BUILD["read"]("configs/settings.json").items():
            if mod_id in package_ids and rule["scope"] == "common" and rule["file"]:
                relative = Path("config") / rule["file"]
                (home / relative).parent.mkdir(parents=True, exist_ok=True)
                CONFIG["seed_missing"](home / relative, (template / relative).read_text("utf8"))


def check_dependencies(packages, natives, source):
    data = {mod_id: row[1] for mod_id, row in packages.items()}
    for mod_id in natives:
        data[mod_id] = tomllib.loads((source / mod_id / "horizon-mod.toml").read_text("utf-8"))
    for mod_id, desc in data.items():
        for dependency, rule in desc.get("dependencies", {}).items():
            optional = isinstance(rule, dict) and rule.get("optional", False)
            requirement = rule["version"] if isinstance(rule, dict) else rule
            if dependency not in data:
                if not optional:
                    raise ValueError(f"missing dependency {dependency} for {mod_id}")
                continue
            if not AUDIT["version_matches"](requirement, data[dependency]["version"]):
                raise ValueError(f"incompatible dependency {dependency} for {mod_id}")


def stage_profile(destination, side, native_archives=None, wasm_archives=None):
    if destination.exists() or destination.is_symlink():
        raise FileExistsError(f"choose a new stage directory: {destination}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    packages = locked_wasm(wasm_archives)
    packages.update(content_packages())
    if side == "server":
        packages = {mod_id: row for mod_id, row in packages.items() if row[1]["side"] != "client"}
    with tempfile.TemporaryDirectory(dir=destination.parent) as temp:
        candidate = Path(temp) / "profile"
        candidate.mkdir()
        NATIVE["stage"](candidate / "native-source", native_archives, candidate / "native-archives")
        native = native_packages(candidate)
        check_dependencies(packages, native, candidate / "native-source")
        mods = candidate / "horizon-mods"
        mods.mkdir()
        records = {}
        for mod_id, (path, data, digest, kind) in sorted(packages.items()):
            installed = mods / path.name
            if installed.exists():
                raise ValueError(f"duplicate package filename {installed.name}")
            shutil.copyfile(path, installed)
            if sha(installed) != digest:
                raise ValueError(f"staged package changed: {path.name}")
            records[mod_id] = {"file": path.name, "version": data["version"], "sha256": digest, "kind": kind}
        (candidate / "horizon-mods.txt").write_text(flags(records), encoding="ascii")
        configuration(candidate, records, side)
        review = {"schema": 1, "nightly": VERSION, "side": side, "native": native, "runtime": records}
        (candidate / "stage.json").write_text(json.dumps(review, indent=2, sort_keys=True) + "\n", "utf-8")
        candidate.rename(destination)
    return review


def flags(packages):
    return "".join(f"mod.{mod_id}:true\n" for mod_id in sorted(packages))


def verify_for_install(stage):
    directory(stage)
    review = json.loads((stage / "stage.json").read_bytes())
    if (review.get("schema"), review.get("nightly"), review.get("side")) != (1, VERSION, "client"):
        raise ValueError("installation requires a reviewed client stage for the pinned Nightly")
    runtime = directory(stage / "horizon-mods")
    locked = locked_wasm(runtime)
    locked.update(content_packages())
    natives = native_packages(stage)
    if natives != review["native"] or locked.keys() != review["runtime"].keys():
        raise ValueError("reviewed package manifest changed")
    if {path.name for path in runtime.iterdir()} != {row[0].name for row in locked.values()}:
        raise ValueError("reviewed stage contains unexpected package files")
    for mod_id, (path, data, digest, kind) in locked.items():
        expected = {"file": path.name, "version": data["version"], "sha256": digest, "kind": kind}
        if review["runtime"][mod_id] != expected or sha(runtime / path.name) != digest:
            raise ValueError(f"reviewed runtime archive changed: {mod_id}")
    return review


def launcher_data_folder():
    override = os.environ.get("HORIZON_LAUNCHER_HOME")
    if override:
        return Path(override)
    appdata = Path(os.environ["APPDATA"])
    pointer = Path(os.environ.get("HORIZON_LAUNCHER_LOCATION_FILE")
                   or appdata / "horizon-launcher-location" / "location.json")
    if pointer.is_file():
        return Path(json.loads(pointer.read_bytes())["roots"]["launcher"])
    return appdata / "horizon-launcher"


def verify_build(versions, tag, native):
    if not isinstance(tag, str) or not re.fullmatch(r"native-0342a42-[0-9a-f]{12}", tag):
        raise ValueError("launcher did not select a native preview build for the new instance")
    folder = directory(versions / tag)
    receipt = json.loads((folder / "native-mods.json").read_bytes())
    if (
        (receipt["base"], receipt["horizon"], receipt["horizon_mixins"], receipt["target"])
        != (VERSION, SDK_COMMIT, MIXINS_COMMIT, "client")
        or receipt["left_out"]
        or receipt.get("external_source") is not True
    ):
        raise ValueError("native build receipt has incorrect SDK or omitted packages")
    versions_and_hashes = {mod["id"]: (mod["version"], mod["sha256"]) for mod in receipt["mods"]}
    if len(versions_and_hashes) != len(receipt["mods"]) or versions_and_hashes != {
        mod_id: (row["version"], row["sha256"]) for mod_id, row in native.items()
    }:
        raise ValueError("native build receipt does not match the reviewed source hashes")
    mod_libraries = set()
    for library in receipt["libraries"]:
        filename = library["file"]
        if not re.fullmatch(r"[A-Za-z0-9_.-]+\.dll", filename):
            raise ValueError("invalid native library filename")
        if sha(folder / filename) != library["sha256"]:
            raise ValueError(f"native build library checksum mismatch: {filename}")
        if library["kind"] == "mod":
            mod_libraries.add(library["mod"])
    if mod_libraries != native.keys():
        raise ValueError("native build omitted a compiled mod library")
    return folder / "native-mods.json"


class Launcher:
    def __init__(self, executable):
        self.executable = executable

    def query(self, *args):
        return json.loads(subprocess.check_output([str(self.executable), *args, "--json"]))

    def build(self, folder, instance):
        subprocess.run([
            str(self.executable), "native-build", str(folder),
            "--instance", instance, "--version", VERSION, "--trust-native-code",
        ], check=True)


def install_profile(stage, launcher, versions, name, *, trust_native_code=False):
    if not trust_native_code:
        raise ValueError("review the staged sources first, then pass --trust-native-code explicitly")
    if not name.strip():
        raise ValueError("the new instance needs a name")
    review = verify_for_install(stage)
    base = versions / VERSION
    if not (base / ".installed").is_file():
        raise ValueError(f"install and prepare {VERSION} in this launcher before installing the profile")
    before = launcher.query("instance", "list")
    if any(existing["name"].casefold() == name.casefold() for existing in before):
        raise ValueError("an instance with that name exists; choose a fresh name")
    previous, = [item["id"] for item in before if item["selected"]]
    previous_homes = {Path(item["home"]).resolve() for item in before}
    previous_ids = {item["id"] for item in before}
    # The reviewed stage remains available for comparison. Compile its independently verified,
    # fresh extraction so local changes to the review folder after validation are not built.
    with tempfile.TemporaryDirectory() as temp:
        sources = Path(temp) / "native-source"
        NATIVE["stage"](sources, stage / "native-archives")
        for mod_id, pin in BUILD["read"]("pack/native.lock.json").items():
            with ZipFile(stage / "native-archives" / archive_name(pin)) as archive:
                if source_digest(archive, directory(sources / mod_id)) != review["native"][mod_id]["sha256"]:
                    raise ValueError(f"verified build input changed for {mod_id}")
        try:
            instance = launcher.query("instance", "create", name)
            instance_id = instance["id"]
            home = directory(Path(instance["home"]))
            if instance_id in previous_ids or home.resolve() in previous_homes:
                raise ValueError("launcher did not return a fresh instance")
            for relative in ("horizon-mods", "horizon-native-mods", "horizon-mods.txt", "saves", "config"):
                candidate = home / relative
                if candidate.exists() or candidate.is_symlink():
                    raise ValueError(f"new instance already has {relative}")
            launcher.query("instance", "version", instance_id, VERSION)
            mods = home / "horizon-mods"
            mods.mkdir()
            for row in review["runtime"].values():
                path = mods / row["file"]
                with (stage / "horizon-mods" / row["file"]).open("rb") as source, path.open("xb") as dest:
                    shutil.copyfileobj(source, dest)
                if sha(path) != row["sha256"]:
                    raise ValueError(f"installed package changed: {path.name}")
            (home / "horizon-mods.txt").write_text(flags(review["runtime"]), "ascii")
            configuration(home, review["runtime"], "client")
            launcher.build(sources, instance_id)
            current = next(item for item in launcher.query("instance", "list") if item["id"] == instance_id)
            return verify_build(versions, current["version"], review["native"])
        finally:
            if not any(item["id"] == previous and item["selected"]
                       for item in launcher.query("instance", "list")):
                launcher.query("instance", "select", previous)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", type=Path, help="new staging directory or previously reviewed client stage")
    parser.add_argument("--stage-only", action="store_true", help="prepare files without contacting the launcher")
    parser.add_argument("--side", choices=("client", "server"), default="client")
    parser.add_argument("--native-archives", type=Path, help="local folder containing the three locked native archives")
    parser.add_argument("--wasm-archives", type=Path, help="local folder containing all 15 locked WASM archives")
    parser.add_argument("--trust-native-code", action="store_true", help="build only after reviewing the client stage")
    parser.add_argument("--launcher", type=Path, help="path to horizon-launcher.exe")
    parser.add_argument("--launcher-data", type=Path, help="launcher data folder for native-build receipt verification")
    parser.add_argument("--instance-name", default=INSTANCE)
    args = parser.parse_args()
    try:
        stage = args.stage.absolute()
        if args.stage_only:
            if args.trust_native_code:
                parser.error("stage-only does not take native-code trust")
            report = stage_profile(stage, args.side, args.native_archives, args.wasm_archives)
            print(f"Staged {len(report['native'])} native source projects and "
                  f"{len(report['runtime'])} runtime packages at {stage}")
            return
        if not args.trust_native_code:
            parser.error("first run --stage-only and review the source; installation requires --trust-native-code")
        if args.side != "client" or args.native_archives or args.wasm_archives:
            parser.error("installation takes an existing reviewed client stage; input and side flags are for staging")
        if os.name != "nt":
            parser.error("launcher installation is supported on Windows")
        launcher = args.launcher or Path(os.environ["LOCALAPPDATA"]).joinpath(
            "Programs", "Horizon Launcher", "horizon-launcher.exe"
        )
        if not launcher.is_file():
            parser.error("Horizon Launcher executable unavailable; pass --launcher")
        data = args.launcher_data or launcher_data_folder()
        receipt = install_profile(stage, Launcher(launcher), data / "versions",
                                  args.instance_name.strip(), trust_native_code=True)
        print(f"Installed {args.instance_name}. Verified native build receipt at {receipt}")
    except (OSError, ValueError, KeyError, StopIteration, BadZipFile, subprocess.CalledProcessError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
