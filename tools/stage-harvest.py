"""Verify and opt in to the separate Harvest trial on an existing disposable profile."""
import argparse
import errno
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import shutil
import stat
import tempfile
import tomllib
from urllib.request import Request, urlopen
from zipfile import BadZipFile, ZipFile

ROOT = Path(__file__).resolve().parents[1]
FIT = runpy.run_path(str(ROOT / "tools/fit-candidates.py"))
AUDIT = runpy.run_path(str(ROOT / "tools/audit-native.py"))
TRIAL = runpy.run_path(str(ROOT / "tools/trial-sources.py"))
LOCK = ROOT / "pack/harvest.json"
FLAG = re.compile(r"mod\.([a-z0-9_]+)\s*:\s*(true|false)")
NATIVE_RESULTS = {"surface-match", "exact-pin"}
MAX_BYTES = 32 * 1024**2


def read_json(relative):
    return json.loads((ROOT / relative).read_bytes())


def obtain(pin, scratch, archives, offline):
    if not 0 < pin["size"] <= MAX_BYTES:
        raise ValueError(f"invalid pinned size for {pin['file']}")
    local = archives / pin["file"] if archives else None
    if local is not None and local.is_file():
        return local
    if offline:
        raise ValueError(f"missing local archive: {pin['file']}")
    path = scratch / pin["file"]
    with urlopen(Request(pin["url"], headers={"User-Agent": "Horizon-Infinity-Harvest/1"}), timeout=30) as response:
        if not response.geturl().startswith("https://"):
            raise ValueError("archive download left HTTPS")
        data = FIT["read_limited"](response, pin["size"])
    path.write_bytes(data)
    return path


def reviewed_archive(mod_id, pin):
    if mod_id == "jei_hzn":
        return (pin["url"] == "https://github.com/allenplay7/iron-furnaces-horizon/releases/download/"
                "foundry-v0.3.5-dev.17/jei_hzn-0.10.12%2Bfoundry.17.hmod"
                and pin["sha256"] == "f5b513b486a09238668c1ed919c5a21a4657103ef8821de0365dac8ce4968071")
    return pin["url"].startswith(f'{FIT["REGISTRY"]}/{mod_id}-{pin["version"]}/')


def verify_archive(path, mod_id, pin, sdk, surface):
    if (
        TRIAL["released_filename"](pin["url"]) != pin["file"]
        or not reviewed_archive(mod_id, pin)
        or path.stat().st_size != pin["size"]
        or AUDIT["file_digest"](path) != pin["sha256"]
    ):
        raise ValueError(f"archive identity or digest differs for {mod_id}")
    with ZipFile(path) as archive:
        TRIAL["check_paths"](archive)
        if archive.testzip() is not None:
            raise ValueError(f"archive integrity failure for {mod_id}")
        report = FIT["analyze"](archive, sdk, surface, None)
        reading = {
            "id": mod_id, "version": pin["version"], "api": pin["api"], "side": pin["side"],
            "kind": pin["kind"], "license": pin["manifest_license"],
            "dependencies": pin["dependencies"], "incompatible": pin["incompatible"],
            "result": pin["fit"],
        }
        if any(report[key] != value for key, value in reading.items()) or report["external_jars"]:
            raise ValueError(f"archive metadata differs for {mod_id}")
        notices = sorted(name for name in archive.namelist()
                         if "/" not in name and name.upper().startswith(("LICENSE", "COPYING", "NOTICE")))
        if not notices or notices != pin["notices"] or not pin["license"]:
            raise ValueError(f"license notices differ for {mod_id}")
        cargo_names = [name for name in archive.namelist() if name.endswith("Cargo.toml")]
        if pin["kind"] == "native":
            if report["result"] not in NATIVE_RESULTS:
                raise ValueError(f"{mod_id} does not fit the locked SDK")
            if any(report[k] != v for k, v in pin["native"].items()):
                raise ValueError(f"{mod_id} source pins differ from the lock")
            cargo = tomllib.loads(archive.read("Cargo.toml").decode())
            if cargo.get("package", {}).get("license") != pin["cargo_license"]:
                raise ValueError(f"Cargo license metadata differs for {mod_id}")
        elif pin["kind"] == "content":
            if pin["game"] != sdk["build"]["game"] or cargo_names or any(
                name.startswith("src/") or Path(name).suffix.lower() in (".wasm", ".jar", ".dll", ".exe", ".so", ".dylib")
                for name in archive.namelist()
            ):
                raise ValueError(f"{mod_id} is not data-only for the locked game")
        else:
            raise ValueError(f"unsupported runtime kind for {mod_id}")
        if any(value is not None and value != pin["license"] for value in (
            pin["manifest_license"], pin["cargo_license"]
        )):
            raise ValueError(f"license declaration differs from registry for {mod_id}")
        return tomllib.loads(archive.read("horizon-mod.toml").decode())


def ordinary_directory(path):
    attrs = getattr(path.lstat(), "st_file_attributes", 0)
    if not path.is_dir() or path.is_symlink() or attrs & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        raise ValueError(f"expected ordinary directory: {path}")
    return path.resolve()


def verify_existing_source(path, archive_path):
    with ZipFile(archive_path) as archive:
        expected = {row.filename for row in archive.infolist() if not row.is_dir()}
        found = set()
        for root, subdirs, files in os.walk(path):
            for name in subdirs:
                ordinary_directory(Path(root) / name)
            for name in files:
                file = Path(root) / name
                rel = file.relative_to(path).as_posix()
                if file.is_symlink() or rel not in expected or file.read_bytes() != archive.read(rel):
                    raise ValueError(f"existing native source differs: {rel} in {path.name}")
                found.add(rel)
        if found != expected:
            raise ValueError(f"existing native source missing archive files: {path.name}")


def source_plan(source, manifests, artifacts, pins):
    base = read_json("pack/native.lock.json")
    base.update({k: v for k, v in read_json("pack/next-trials.json")["candidates"].items()
                 if v["kind"] == "native"})
    installed = {}
    present_names = set()
    for directory in source.iterdir():
        if not directory.is_dir():
            continue
        ordinary_directory(directory)
        mod_id = directory.name
        pin = base.get(mod_id)
        if mod_id in pins and pins[mod_id]["kind"] == "native":
            verify_existing_source(directory, artifacts[mod_id])
            present_names.add(mod_id)
            continue
        if pin is None or not (directory / "horizon-mod.toml").is_file():
            raise ValueError(f"unexpected project in native build directory: {directory.name}")
        data = tomllib.loads((directory / "horizon-mod.toml").read_text("utf-8"))
        native = data["native"]
        commit = pin["native"] if isinstance(pin["native"], str) else pin["native"]["horizon"]
        if (data["id"], data["version"], native["horizon"]) != (mod_id, pin["version"], commit):
            raise ValueError(f"unexpected pre-existing native pin: {mod_id}")
        installed[mod_id] = data
    if installed.keys() != base.keys():
        raise ValueError(f"missing base native sources: {', '.join(sorted(base.keys() - installed.keys()))}")
    native = {key: manifests[key] for key, pin in pins.items() if pin["kind"] == "native"}
    return installed | native, sorted(native.keys() - present_names)


def read_flags(path):
    original = path.read_bytes()
    flags = {}
    for line in original.decode("utf-8-sig").splitlines():
        match = FLAG.fullmatch(line.strip())
        if match:
            mod_id, value = match.groups()
            if mod_id in flags:
                raise ValueError(f"duplicate flag for {mod_id} in {path}")
            flags[mod_id] = value == "true"
    return original, flags


def dependency_check(installed, incoming):
    selected = installed | incoming
    graph = {}
    for mod_id, data in selected.items():
        graph[mod_id] = set()
        for field in ("dependencies", "incompatible", "conflicts"):
            for other, rule in AUDIT["rule_table"](data, field).items():
                if mod_id not in incoming and other not in incoming:
                    continue
                target = selected.get(other)
                optional = isinstance(rule, dict) and rule.get("optional", False)
                requirement = rule["version"] if isinstance(rule, dict) else rule
                if field == "dependencies" and target is None and not optional:
                    raise ValueError(f"{mod_id} requires missing package {other}")
                if target is None:
                    continue
                matches = field != "dependencies" and requirement == "*"
                matches = matches or AUDIT["version_matches"](requirement, target["version"])
                if field == "dependencies":
                    if not optional:
                        graph[mod_id].add(other)
                    if not matches:
                        raise ValueError(f"{mod_id} requires {other} {requirement}, found {target['version']}")
                elif matches:
                    raise ValueError(f"conflicting packages: {mod_id} and {other}")
    from graphlib import CycleError, TopologicalSorter
    try:
        list(TopologicalSorter(graph).static_order())
    except CycleError as exc:
        raise ValueError("harvest dependency cycle: " + " -> ".join(exc.args[1])) from exc


def profile_plan(home, side, native, manifests, artifacts, pins):
    mods = ordinary_directory(home / "horizon-mods")
    flag_path = home / "horizon-mods.txt"
    if flag_path.is_symlink():
        raise ValueError(f"refusing a symlink flag file in {home}")
    original, flags = read_flags(flag_path)
    present = {}
    incoming = {key: data for key, data in manifests.items()
                if data.get("side") in ("both", side)}
    runtime = {key for key in incoming if pins[key]["kind"] == "content"}
    files = {path.name.casefold(): path for path in mods.glob("*.hmod")}
    for path in files.values():
        with ZipFile(path) as archive:
            desc = tomllib.loads(FIT["member"](archive, "horizon-mod.toml").decode())
        mod_id = desc["id"]
        if mod_id in present or mod_id in native or "native" in desc:
            raise ValueError(f"duplicate or native runtime archive {mod_id} in {home}")
        present[mod_id] = (path, desc)
    additions = []
    for mod_id in sorted(runtime):
        pin = pins[mod_id]
        existing = present.get(mod_id)
        if existing:
            if existing[0].name != pin["file"] or AUDIT["file_digest"](existing[0]) != pin["sha256"]:
                raise ValueError(f"existing archive differs for {mod_id} in {home}")
        elif pin["file"].casefold() in files:
            raise ValueError(f"archive filename occupied: {pin['file']} in {home}")
        else:
            additions.append((artifacts[mod_id], mods / pin["file"], pin["sha256"]))
        if flags.get(mod_id) is False:
            raise ValueError(f"existing mod flag disables {mod_id} in {home}")
    base_runtime = {key: desc for key, (_, desc) in present.items()
                    if key not in runtime and flags.get(key) is True and desc.get("side") in ("both", side)}
    dependency_check({k: v for k, v in native.items() if k not in pins} | base_runtime, incoming)
    newline = b"\r\n" if b"\r\n" in original else b"\n"
    updated = original
    missing_flags = runtime - flags.keys()
    if missing_flags:
        if original and not original.endswith(b"\n"):
            updated += newline
        updated += b"".join(f"mod.{key}:true".encode("ascii") + newline for key in sorted(missing_flags))
    return additions, (flag_path, original, updated)


def replace_flags(path, previous, update):
    if previous == update:
        return
    if path.is_symlink() or path.read_bytes() != previous:
        raise ValueError(f"flag file changed during staging: {path}")
    with tempfile.NamedTemporaryFile(mode="wb", dir=path.parent, delete=False) as temp:
        pending = Path(temp.name)
        temp.write(update)
    try:
        pending.replace(path)
    finally:
        pending.unlink(missing_ok=True)


def publish_archive(source, target, digest):
    if AUDIT["file_digest"](source) != digest:
        raise ValueError(f"archive changed before publication: {source.name}")
    try:
        target.hardlink_to(source)
    except OSError as exc:
        if exc.errno not in (errno.EXDEV, errno.ENOTSUP) and getattr(exc, "winerror", None) not in (17, 50):
            raise
        with source.open("rb") as incoming, target.open("xb") as output:
            try:
                shutil.copyfileobj(incoming, output)
            except OSError:
                output.close()
                target.unlink()
                raise
    if AUDIT["file_digest"](target) != digest:
        target.unlink()
        raise ValueError(f"published archive digest differs: {target}")


def publish(source, scratch, new_native, artifacts, pins, runtime, edits):
    sources = scratch / "sources"
    sources.mkdir()
    for mod_id in new_native:
        dest = sources / mod_id
        with ZipFile(artifacts[mod_id]) as archive:
            if AUDIT["file_digest"](artifacts[mod_id]) != pins[mod_id]["sha256"]:
                raise ValueError(f"archive changed before extraction: {mod_id}")
            TRIAL["check_paths"](archive)
            dest.mkdir()
            archive.extractall(dest)
            verify_existing_source(dest, artifacts[mod_id])
    written_sources = []
    written_files = []
    written_flags = []
    try:
        for mod_id in new_native:
            dest = source / mod_id
            if dest.exists() or dest.is_symlink():
                raise FileExistsError(dest)
            (sources / mod_id).rename(dest)
            written_sources.append(mod_id)
        for original, target, digest in runtime:
            publish_archive(original, target, digest)
            written_files.append((target, digest))
        for path, old, new in edits:
            if old != new:
                replace_flags(path, old, new)
                written_flags.append((path, old, new))
    except (OSError, ValueError) as failure:
        rollback_errors = []
        for path, old, new in reversed(written_flags):
            try:
                replace_flags(path, new, old)
            except (OSError, ValueError) as exc:
                rollback_errors.append(str(exc))
        for target, digest in reversed(written_files):
            try:
                if target.is_symlink() or AUDIT["file_digest"](target) != digest:
                    raise ValueError(f"published file changed: {target}")
                target.unlink()
            except (OSError, ValueError) as exc:
                rollback_errors.append(str(exc))
        for mod_id in reversed(written_sources):
            target = source / mod_id
            try:
                ordinary_directory(target)
                if target.resolve().parent != source or (sources / mod_id).resolve().parent != sources.resolve():
                    raise ValueError(f"rollback directory escaped its workspace: {target}")
                verify_existing_source(target, artifacts[mod_id])
                target.rename(sources / mod_id)
            except (OSError, ValueError) as exc:
                rollback_errors.append(str(exc))
        if rollback_errors:
            raise ValueError(f"{failure}; rollback requires review: {'; '.join(rollback_errors)}") from failure
        raise


def stage(source, profiles, sdk_dir, archives=None, *, offline=False, apply=False):
    lock = json.loads(LOCK.read_bytes())
    if lock["schema"] != 1 or lock["experimental_only"] is not True:
        raise ValueError("harvest must use the experimental lock schema")
    sdk, surface = FIT["load_sdk"](sdk_dir)
    expected = {"game": sdk["build"]["game"], "horizon": sdk["build"]["commit"],
                "mixins": sdk["mixins"]["rev"], "api": sdk["content_api"], "surface": sdk["surface"]["hash"]}
    if lock["target"] != expected:
        raise ValueError("SDK does not match the Harvest trial target")
    pins = lock["packages"]
    if not pins or any(not re.fullmatch(r"[a-z0-9_]+", key) for key in pins):
        raise ValueError("invalid package IDs in harvest lock")
    if len({pin["file"].casefold() for pin in pins.values()}) != len(pins):
        raise ValueError("archive filenames collide in harvest lock")
    source = ordinary_directory(source)
    profiles = [(side, ordinary_directory(home)) for side, home in profiles]
    if len({home for _, home in profiles}) != len(profiles):
        raise ValueError("pass each profile once")
    if {side for side, _ in profiles} != {"client", "server"}:
        raise ValueError("pass one server and at least one client")
    with tempfile.TemporaryDirectory(prefix="harvest-review-", dir=source.parent) as temporary:
        scratch = Path(temporary)
        artifacts = {}
        manifests = {}
        for mod_id, pin in sorted(pins.items()):
            valid_name = TRIAL["released_filename"](pin["url"])
            if valid_name != pin["file"] or not pin["url"].startswith(
                f'{FIT["REGISTRY"]}/{mod_id}-{pin["version"]}/'
            ):
                raise ValueError(f"unexpected registry release target for {mod_id}")
            path = obtain(pin, scratch, archives, offline)
            manifests[mod_id] = verify_archive(path, mod_id, pin, sdk, surface)
            artifacts[mod_id] = path
        native, new_native = source_plan(source, manifests, artifacts, pins)
        runtime, edits = [], []
        for side, home in profiles:
            files, edit = profile_plan(home, side, native, manifests, artifacts, pins)
            runtime.extend(files)
            edits.append(edit)
        if apply:
            publish(source, scratch, new_native, artifacts, pins, runtime, edits)
    return {
        "mode": "applied" if apply else "verified",
        "native_projects_to_add": new_native,
        "runtime_links_to_add": len(runtime),
        "flag_files_to_update": sum(old != new for _, old, new in edits),
        "packages": {key: {"version": pin["version"], "fit": pin["fit"], "license": pin["license"]}
                     for key, pin in sorted(pins.items())},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sdk", required=True, type=Path, help="local pinned SDK directory")
    parser.add_argument("--stage", type=Path, help="existing stage-trial.py directory")
    parser.add_argument("--source", type=Path, help="existing ten-project native source directory")
    parser.add_argument("--server", type=Path, help="existing disposable server profile")
    parser.add_argument("--client", action="append", type=Path, help="existing disposable client profile; repeatable")
    parser.add_argument("--archives", type=Path, help="prefer archives from this existing directory")
    parser.add_argument("--offline", action="store_true", help="require all archives locally")
    parser.add_argument("--apply", action="store_true", help="publish verified sources, archives and flags")
    args = parser.parse_args()
    if args.stage:
        if args.source or args.server or args.client:
            parser.error("use --stage or supply --source, --server and --client")
        source = args.stage / "native-source"
        profiles = [("server", args.stage / "server"), ("client", args.stage / "client")]
    else:
        if not (args.source and args.server and args.client):
            parser.error("supply --stage or --source, --server and at least one --client")
        source = args.source
        profiles = [("server", args.server), *(("client", path) for path in args.client)]
    try:
        report = stage(source, profiles, args.sdk, args.archives, offline=args.offline, apply=args.apply)
    except (OSError, ValueError, KeyError, TypeError, BadZipFile) as exc:
        parser.exit(1, f"Harvest verification failed: {exc}\n")
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
