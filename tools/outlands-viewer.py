"""Switch a stopped Outlands installation between WASM and native recipe viewers."""

import argparse
from contextlib import ExitStack, contextmanager
import hashlib
import json
import os
from pathlib import Path
import runpy
import subprocess
import tempfile
from zipfile import BadZipFile

ROOT = Path(__file__).resolve().parents[1]


def tool(name):
    return runpy.run_path(str(ROOT / "tools" / (name + ".py")))


INSTALL = tool("install-native")
FILES = tool("viewer-files")
CHECK = tool("check-outlands")
LOCK = json.loads((ROOT / "pack/foundry-jei.json").read_bytes())
PIN = LOCK["packages"]["jei_hzn"]
STOCK = INSTALL["VERSION"]


@contextmanager
def lock(home):
    if not home.is_dir() or home.is_symlink():
        raise ValueError(f"Not a local profile: {home}")
    marker = home / ".infinity-viewer.lock"
    with marker.open("xb"):
        pass
    try:
        yield
    finally:
        marker.unlink()


def source(folder, cache):
    archive = tool("trial-sources")
    path = folder / "jei_hzn"
    with archive["verified_archive"](PIN, cache) as data:
        native = dict(PIN["native"])
        native["horizon"] = native.pop("made_for")
        archive["unpack"](data, path, "jei_hzn", {**PIN, "native": native}, LOCK["target"])
    tool("check-trial")["source_hash"](path, PIN)
    return path


def verify(versions, tag):
    expected = {"jei_hzn": {"version": PIN["version"], "sha256": PIN["source_sha256"]}}
    return INSTALL["verify_build"](versions, tag, expected).parent


def instance(launcher, ident):
    matches = [row for row in launcher.query("instance", "list") if ident in (row["name"], row["id"])]
    if len(matches) != 1:
        raise ValueError(f"Expected one installed Outlands instance matching {ident!r}")
    return matches[0]


def validate(homes, native):
    layouts = set()
    wasm_versions = set()
    storage_editions = set()
    shared_editions = {key: set() for key in CHECK["SHARED_PATCHES"]}
    core = CHECK["OPTIONS"]["core_pins"](ROOT)
    for index, home in enumerate(homes):
        server = index == 1
        wasm_versions.add(FILES["check"](home, native))
        errors = CHECK["check"](home, server=server, native_jei=native)
        if errors:
            raise ValueError(f"{home}: " + ", ".join(errors))
        pins = CHECK["expected"](server)
        _, storage = CHECK["storage_pins"](home / "horizon-mods", pins)
        storage_editions.add((storage["file"], storage["sha256"]) if storage else None)
        for key, editions in shared_editions.items():
            _, active = CHECK["shared_patch_pins"](home / "horizon-mods", pins, key)
            editions.add((active["version"], active["sha256"]) if active else None)
        layouts.add((
            CHECK["has_small_structures"](home, server, "InfinityOutlandsPlus"),
            (home / "horizon-mods" / CHECK["COMPACT_FILE"]).is_file(),
            (home / "horizon-mods" / CHECK["EXPEDITION_FILE"]).is_file(),
            tuple(hashlib.sha256(path.read_bytes()).digest() if path.is_file() else None
                  for path in (home / "horizon-mods" / pin["file"] for pin in core.values())),
        ))
    if len(layouts) != 1:
        raise ValueError("Client and server must use the same world packs and shared add-ons")
    if len(wasm_versions) != 1:
        raise ValueError("Client and server must use the same WASM JEI edition before switching viewers")
    if len(storage_editions) != 1:
        raise ValueError("Client and server must use the same Refined Storage edition")
    for key, editions in shared_editions.items():
        if len(editions) != 1:
            label, _ = CHECK["SHARED_PATCHES"][key]
            raise ValueError(f"Client and server must use the same {label} edition")


def change(launcher, versions, ident, server, target, trust=False):
    """None checks, True switches to native, False restores the parked WASM viewer."""
    if target is True and not trust:
        raise ValueError("Read the native code notice and use --trust-native-code to build JEI")
    client = instance(launcher, ident)
    original = client["version"]
    native = original != STOCK
    build = verify(versions, original) if native else None
    homes = [Path(client["home"])]
    if server is not None:
        homes.append(server)
    if target is None:
        validate(homes, native)
        return build
    if target == native:
        raise ValueError("That viewer is already selected. Use --check to verify the installation.")
    previous = next(row["id"] for row in launcher.query("instance", "list") if row["selected"])
    with ExitStack() as stack:
        for home in homes:
            stack.enter_context(lock(home))
        validate(homes, native)
        project = None
        if target:
            temp = stack.enter_context(tempfile.TemporaryDirectory())
            project = source(Path(temp), Path(os.getenv("INFINITY_CACHE", ROOT / ".cache")))
        switched = []
        try:
            for home in homes:
                FILES["switch"](home, target)
                switched.append(home)
            if target:
                launcher.build(project, client["id"])
            else:
                launcher.query("instance", "version", client["id"], STOCK)
            current = instance(launcher, client["id"])["version"]
            if target:
                build = verify(versions, current)
            elif current != STOCK:
                raise ValueError("Launcher did not restore the pinned nightly")
            else:
                build = None
            validate(homes, target)
        except BaseException:
            # Try every rollback, even if restoring the launcher itself fails.
            with ExitStack() as undo:
                for home in switched:
                    undo.callback(FILES["switch"], home, native)
                launcher.query("instance", "version", client["id"], original)
            raise
        finally:
            if not any(row["id"] == previous and row["selected"]
                       for row in launcher.query("instance", "list")):
                launcher.query("instance", "select", previous)
        return build


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--native", action="store_true", help="Build the reviewed native replacement with the launcher")
    mode.add_argument("--stock", action="store_true", help="Restore the parked WASM package and pinned engine")
    mode.add_argument("--check", action="store_true", help="Verify the active viewer and installed files")
    parser.add_argument("--instance", default="Horizon Infinity Experimental 4", help="Installed Outlands name or ID")
    parser.add_argument("--server", type=Path, help="Also switch a matching stopped Outlands host on this computer")
    parser.add_argument("--launcher", type=Path)
    parser.add_argument("--trust-native-code", action="store_true",
                        help="This launcher remembers native trust. Native code runs with your account permissions.")
    args = parser.parse_args()
    if args.native != args.trust_native_code:
        parser.error("Only --native requires and accepts --trust-native-code")
    launcher = args.launcher or Path(os.environ["LOCALAPPDATA"]) / "Programs/Horizon Launcher/horizon-launcher.exe"
    if not launcher.is_file():
        parser.error("Horizon Launcher not found. Pass --launcher PATH.")
    try:
        versions = INSTALL["launcher_data_folder"]() / "versions"
        result = change(INSTALL["Launcher"](launcher), versions, args.instance, args.server,
                        None if args.check else args.native, args.trust_native_code)
    except (OSError, ValueError, KeyError, StopIteration, BadZipFile, subprocess.CalledProcessError) as error:
        parser.exit(1, f"Viewer check or switch failed: {error}\n")
    print("Verified native JEI " + PIN["version"] if result else "Verified WASM JEI and pinned nightly.")
    if args.server:
        folder = result or versions / STOCK
        print("Matching local server program:", folder / "horizon-server.exe")
        print("Prepared resources for [engine] in server.toml:",
              (versions / STOCK / ".local/horizon-client/26.4.1").as_posix())


if __name__ == "__main__":
    main()
