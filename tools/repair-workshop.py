"""Repair DimStorage in an existing Horizon Infinity Workshop installation."""

import argparse
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import tomllib


TOOLS = Path(__file__).resolve().parent
WORKSHOP = runpy.run_path(str(TOOLS / "install-workshop.py"))
CHECK = WORKSHOP["tool"]("check-trial")
PAIR = WORKSHOP["PAIR"]
FIX = WORKSHOP["tool"]("workshop-dimstorage")
SUPPORT = Path("native-source/dimstorage/src/support.rs")


def verify_sources(source, expected):
    PAIR["ordinary"](source)
    if {path.name for path in source.iterdir()} != expected.keys():
        raise ValueError("Unexpected Workshop native source directories")
    _, pins = CHECK["native_pins"](foundry_jei=True)
    for ident, project in expected.items():
        path = source / ident
        PAIR["ordinary"](path)
        if not path.is_dir():
            raise ValueError(f"Expected the Workshop source directory for {ident}")
        # source_hash checks the local Occultism report against its separate review pin.
        usage = None if ident == "occultism_horizon" else pins[ident]
        checked_pin = None if usage is None else usage | {"source_sha256": project["sha256"]}
        if CHECK["source_hash"](path, checked_pin) != project["sha256"]:
            raise ValueError(f"Changed source for {ident}")


def replace_engine(content, executable):
    settings = tomllib.loads(content.decode("utf-8-sig"))
    previous = json.dumps(settings["engine"]["path"], ensure_ascii=False)
    target = executable.as_posix()
    old = f"\npath = {previous}".encode()
    new = f"\npath = {json.dumps(target, ensure_ascii=False)}".encode()
    if content.count(old) != 1:
        raise ValueError("Unexpected Workshop server engine setting")
    updated = content.replace(old, new)
    settings["engine"]["path"] = target
    if tomllib.loads(updated.decode("utf-8-sig")) != settings:
        raise ValueError("Workshop server engine path failed TOML round trip")
    return updated


def replace_receipt(content, field, old, new):
    data = json.loads(content)
    if data[field] != old:
        raise ValueError(f"Unexpected Workshop receipt field {field}")
    data[field] = new
    return (json.dumps(data, indent=2, sort_keys=True) + "\n").encode()


def repair(launcher, versions):
    query = launcher.query

    def instances():
        return query("instance", "list")

    rows = instances()
    matches = [row for row in rows if row["name"].casefold() == WORKSHOP["NAME"].casefold()]
    selected = [row["id"] for row in rows if row["selected"]]
    if len(matches) != 1 or len(selected) != 1:
        raise ValueError("Expected one installed Workshop and one selected launcher profile")
    original = matches[0]
    ident, old_version = original["id"], original["version"]
    home = Path(original["home"]).absolute()
    root = home / WORKSHOP["EXTRA"]
    for path in (home, root):
        PAIR["ordinary"](path)

    def current():
        matches = [row for row in instances() if row["id"] == ident]
        if len(matches) != 1 or any(matches[0][key] != original[key] for key in ("home", "name")):
            raise ValueError("Workshop profile changed during repair")
        return matches[0]

    def restore_selection():
        if not any(row["id"] == selected[0] and row["selected"] for row in instances()):
            query("instance", "select", selected[0])
            if not any(row["id"] == selected[0] and row["selected"] for row in instances()):
                raise ValueError("Launcher did not restore the previously selected profile")

    old = WORKSHOP["projects"](legacy=True)
    new = WORKSHOP["projects"]()
    pin = PAIR["read"]("pack/workshop-dimstorage.json")
    legacy_dimstorage = old["dimstorage"]
    if (legacy_dimstorage["sha256"] != pin["original"]
            or new != old | {"dimstorage": legacy_dimstorage | {"sha256": pin["source"]}}):
        raise ValueError("Unexpected Workshop repair pins")
    relative_files = (SUPPORT, Path("combined.json"), Path(PAIR["RECEIPT"]),
                      Path("server/server.toml"), SUPPORT.with_name("lib.rs"))
    for name in relative_files:
        PAIR["ordinary"](root / name)
    combined = json.loads((root / "combined.json").read_bytes())["native_sources"]
    old_hashes = {key: value["sha256"] for key, value in old.items()}
    new_hashes = {key: value["sha256"] for key, value in new.items()}

    scratch = root / ".repair-dimstorage"
    PAIR["ordinary"](scratch)
    if scratch.exists():
        raise ValueError(f"A repair is in progress or was interrupted. Inspect {scratch} before continuing")
    if combined == new_hashes:
        WORKSHOP["check_home"](original, versions)
        verify_sources(root / "native-source", new)
        return original, False
    revision = True
    if "menus" in pin and combined == old_hashes | {"dimstorage": pin["menus"]}:
        revision = "menus"
        old = old | {"dimstorage": legacy_dimstorage | {"sha256": pin["menus"]}}
        old_hashes = old_hashes | {"dimstorage": pin["menus"]}
    if combined != old_hashes:
        raise ValueError("Unrecognized Workshop source receipt")
    WORKSHOP["check_home"](original, versions, legacy=revision)
    verify_sources(root / "native-source", old)
    scratch.mkdir()
    keep_backups = False
    changed = []
    launcher_changed = False
    try:
        originals = [(root / name).read_bytes() for name in relative_files]
        combined_receipt = replace_receipt(originals[1], "native_sources", old_hashes, new_hashes)
        workshop_receipt = replace_receipt(originals[2], "native", old_hashes, new_hashes)
        build = WORKSHOP["reuse_engine"](versions, new)
        stage = scratch / "native-source"
        if build is None:
            shutil.copytree(root / "native-source", stage, symlinks=True)
            staged_old, staged_new = old, new
        else:
            shutil.copytree(root / "native-source/dimstorage", stage / "dimstorage", symlinks=True)
            staged_old, staged_new = {"dimstorage": old["dimstorage"]}, {"dimstorage": new["dimstorage"]}
        verify_sources(stage, staged_old)
        FIX["install"](stage / "dimstorage", pin)
        verify_sources(stage, staged_new)
        if current()["version"] != old_version:
            raise ValueError("Workshop launcher version changed during repair")
        launcher_changed = True
        if build is None:
            print("Building the reviewed native Workshop sources with the launcher.", flush=True)
            launcher.build(stage, ident)
            build = WORKSHOP["verify_engine"](versions, current()["version"], new)
        else:
            query("instance", "version", ident, build.name)
        if build.name == old_version or current()["version"] != build.name:
            raise ValueError("Launcher did not select the repaired Workshop version")

        updated = (
            (scratch / SUPPORT).read_bytes(),
            combined_receipt,
            workshop_receipt,
            replace_engine(originals[3], build / "horizon-client.exe"),
            (scratch / SUPPORT.with_name("lib.rs")).read_bytes(),
        )
        for index, (name, before, after) in enumerate(zip(relative_files, originals, updated, strict=True)):
            path = root / name
            PAIR["ordinary"](path)
            if path.read_bytes() != before:
                raise ValueError(f"Workshop file changed during repair: {name}")
            backup, pending = scratch / f"{index}.original", scratch / f"{index}.updated"
            backup.write_bytes(before)
            pending.write_bytes(after)
            pending.replace(path)
            changed.append((path, backup, after))
        repaired = current()
        WORKSHOP["check_home"](repaired, versions)
        verify_sources(root / "native-source", new)
        restore_selection()
        return current(), True
    except BaseException as error:
        failures = []
        for path, backup, after in reversed(changed):
            try:
                PAIR["ordinary"](path)
                if path.read_bytes() != after:
                    raise ValueError(f"Concurrent change to {path}")
                backup.replace(path)
            except (OSError, ValueError) as exc:
                failures.append(str(exc))
        if launcher_changed:
            try:
                if current()["version"] != old_version:
                    query("instance", "version", ident, old_version)
                    if current()["version"] != old_version:
                        raise ValueError("Launcher did not restore the previous Workshop version")
            except Exception as exc:
                failures.append(str(exc))
            try:
                restore_selection()
            except Exception as exc:
                failures.append(str(exc))
        if failures:
            keep_backups = True
            raise RuntimeError(f"Repair rollback incomplete. Keep Workshop closed and retain {scratch}. "
                               + " / ".join(failures)) from error
        raise
    finally:
        if not keep_backups:
            PAIR["ordinary"](scratch)
            shutil.rmtree(scratch)


def main():
    cli = argparse.ArgumentParser(description=__doc__, epilog="Close Workshop solo and the dedicated server before repair.")
    cli.add_argument("--trust-native-code", action="store_true", required=True,
                     help="Allow the launcher to compile and install the reviewed native sources")
    cli.add_argument("--launcher", type=Path, help="Path to horizon-launcher.exe")
    args = cli.parse_args()
    native = WORKSHOP["NATIVE"]
    try:
        executable = args.launcher or Path(os.environ["LOCALAPPDATA"]) / "Programs/Horizon Launcher/horizon-launcher.exe"
        versions = native["launcher_data_folder"]().resolve() / "versions"
        instance, changed = repair(native["Launcher"](executable), versions)
    except (OSError, ValueError, KeyError, RuntimeError, subprocess.SubprocessError) as exc:
        cli.exit(1, f"Workshop repair failed: {exc}\n")
    print("Repaired Workshop" if changed else "Workshop already repaired", instance["version"])


if __name__ == "__main__":
    main()
