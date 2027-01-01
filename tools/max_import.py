"""Maintainer smoke test for Max discovery, installation and selection on stock Horizon."""
import argparse
from collections import Counter
from hashlib import sha256, sha512
from io import BytesIO
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import tomllib
from urllib.parse import urlsplit
from zipfile import BadZipFile, ZipFile

TAB = runpy.run_path(str(Path(__file__).with_name("max_tab.py")))
PACK = TAB["PACK_ID"]
INSTANCE = f"pack:{PACK}"
TRIAL_TARGETS = TAB["TRIAL_TARGETS"]
TARGETS = (*TAB["STOCK_TARGETS"], *TRIAL_TARGETS)
COUNTS = {"mod": 86, "native-mod": 33}


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")


def local_archive(url):
    uri = urlsplit(url)
    if (not url.startswith("file:///") or url.startswith("file:////")
            or uri.netloc or uri.query or uri.fragment):
        raise ValueError("The selected catalog must reference a local pack archive")
    literal = uri.path[1:] if os.name == "nt" and uri.path[2:3] == ":" else uri.path
    # Match stock Horizon, which opens literal file URLs without decoding escapes.
    path = Path(literal)
    if not path.is_absolute():
        raise ValueError("Expected an absolute pack archive URL")
    return path.read_bytes()


def check_wasm_metadata(key, release, manifest, archive):
    """A listed SDK describes the guest archive, independently of the selected game."""
    if "wasm" not in release:
        # The stock launcher also accepts older rows with no SDK declaration.
        return
    build = release["wasm"]
    sdk = build.get("sdk") if isinstance(build, dict) else None
    # Horizon emits an empty object for a linked guest such as Nexus Core
    # when the group build generated no uses.json for that member.
    uses_count = archive.namelist().count("uses.json")
    unknown_sdk = build == {} and uses_count == 0
    if not unknown_sdk and (not isinstance(sdk, str) or len(sdk) != 40
                            or any(c not in "0123456789abcdef" for c in sdk)):
        raise ValueError(f"Invalid catalog WASM SDK: {key}")
    wasm = manifest.get("wasm")
    if (not isinstance(wasm, dict) or archive.namelist().count("mod.wasm") != 1
            or (not unknown_sdk and uses_count != 1)):
        raise ValueError(f"Missing or ambiguous WASM metadata: {key}")
    if sha512(archive.read("mod.wasm")).hexdigest() != wasm.get("sha512"):
        raise ValueError(f"WASM payload differs from the manifest: {key}")
    if unknown_sdk:
        return
    uses = json.loads(archive.read("uses.json"))
    if not isinstance(uses, dict) or uses.get("made_for") != sdk:
        raise ValueError(f"Local WASM SDK differs from the catalog: {key}")


def check_local_format(key, kind, release, payload):
    """Match the local archive's declared format to its own registry row."""
    with ZipFile(BytesIO(payload)) as archive:
        if archive.namelist().count("horizon-mod.toml") != 1:
            raise ValueError(f"Expected one mod manifest: {key}")
        manifest = tomllib.loads(archive.read("horizon-mod.toml").decode("utf-8"))
        if kind == "mod":
            check_wasm_metadata(key, release, manifest, archive)
    if manifest.get("id") != key or manifest.get("version") != release["version"]:
        raise ValueError(f"Local manifest ID or version differs from the catalog: {key}")
    native = manifest.get("native")
    if (native is not None) != (kind == "native-mod"):
        raise ValueError(f"Local mod kind differs from the catalog: {key}")
    if native is not None:
        # The catalog encodes both native revisions. An older SDK can still
        # fit this engine, but the listing must identify the archive exactly.
        if not isinstance(native, dict) or any(not native.get(field) for field in ("horizon", "mixins", "game")):
            raise ValueError(f"Missing native format details: {key}")
        if native["game"] != release.get("game"):
            raise ValueError(f"Local native game differs from the catalog: {key}")
        api = f'native-1/{native["horizon"]}/{native["mixins"]}'
    else:
        api = manifest.get("api")
    if not api or api != release.get("api"):
        raise ValueError(f"Local pack format differs from the catalog: {key}")
    return manifest.get("namespaces", [])


def check_namespaces(owners, key, extra):
    """Horizon can accept both archives alone, then skip one on combined load."""
    if not isinstance(extra, list) or any(not isinstance(s, str) or not s for s in extra):
        raise ValueError(f"Invalid namespace list for {key}")
    for name in extra:
        previous = owners.setdefault(name, key)
        if previous != key:
            raise ValueError(f"Namespace {name} claimed by both {previous} and {key}")


def preflight(index, target, *, public_files=None):
    """Only an authenticated catalog may defer exact public files to the launcher."""
    public_files = public_files or {}
    expected = TAB["pins"](target)
    meta = TAB["metadata"](target)
    # The later trials inherit the full Apiary preflight, with their own file locks.
    checks = "apiary" if target in TRIAL_TARGETS else target
    if Counter(pin["kind"] for pin in expected.values()) != COUNTS:
        raise ValueError("The target must lock 86 content and 33 native mods")
    pack_pin = {"kind": "modpack", "version": meta["version"], "sha256": meta["sha256"]}
    blockers = TAB["blockers"]({**expected, PACK: pack_pin}, index)
    if blockers:
        raise ValueError(f"Catalog disagrees with the Max lock: {blockers}")
    # Include the primary IDs of deferred public archives before seeing any local aliases.
    owners = {key: key for key in expected}
    for project in index["projects"]:
        key = project["id"]
        if key not in expected:
            continue
        release = next(row for row in project["versions"] if row["version"] == expected[key]["version"])
        if checks in TAB["PREFLIGHT_TARGETS"]:
            file = release["file"]
            if key in public_files:
                if file != public_files[key] or urlsplit(file["url"]).scheme != "https":
                    raise ValueError(f"Public download differs from the reviewed catalog: {key}")
            else:
                payload = local_archive(file["url"])
                if len(payload) != file["size"] or sha256(payload).hexdigest() != expected[key]["sha256"]:
                    raise ValueError(f"Mod archive differs from the reviewed lock: {key}")
                extra = check_local_format(key, expected[key]["kind"], release, payload)
                check_namespaces(owners, key, extra)
    project = next(row for row in index["projects"] if row["id"] == PACK)
    versions = project["versions"]
    # Search/install selects a catalog release, not a caller-supplied version.
    if len(versions) != 1 or versions[0]["version"] != pack_pin["version"]:
        raise ValueError("Isolated QA catalog must offer only the selected Max release")
    record = versions[0]
    desired = {key: {field: pin[field] for field in ("version", "sha256")}
               for key, pin in expected.items()}

    def require_exact(rows, description):
        indexed = {row["id"]: {field: row[field] for field in ("version", "sha256")} for row in rows}
        if len(rows) != len(indexed) or indexed != desired:
            raise ValueError(f"{description} does not match all 119 exact Max pins")

    require_exact(record["requires"], "Catalog pack requirements")
    def checked_providers(keys, description):
        providers = {}
        for project in index["projects"]:
            provider = project["id"]
            if provider in keys:
                pin = expected[provider]
                row = next(row for row in project["versions"] if row["version"] == pin["version"])
                payload = local_archive(row["file"]["url"])
                if sha256(payload).hexdigest() != pin["sha256"]:
                    raise ValueError(f"{description} provider differs from reviewed archive: {provider}")
                providers[provider] = BytesIO(payload)
        return providers

    # A future public match can supply an art or placement provider. In that
    # case verify the whole group from the installed files, as verify_install already does.
    placement = TAB["PLACEMENT_FEATURES"]
    art = TAB["ART_PROVIDERS"]
    placement_providers = set(placement)
    if checks in TAB["KITCHEN_TARGETS"]:
        placement_providers.add("infinity_local_world_registrations")
    if checks in TAB["PLACEMENT_TARGETS"] and not public_files.keys() & placement_providers:
        archives = checked_providers(placement, "Placement")
        structures = regions = None
        if checks in TAB["KITCHEN_TARGETS"]:
            refs = runpy.run_path(str(Path(__file__).with_name("max_references.py")))
            provider = refs["PROVIDER"]
            files = checked_providers({provider}, "World Registrations")
            with ZipFile(files[provider]) as package, ZipFile(archives["repurposed_structures"]) as source:
                digest = expected[provider]["sha256"]
                version = refs["GEM_PROVIDERS"][digest]
                garden = digest in refs["GARDEN_PROVIDERS"]
                structures = refs["normalize_placements"](source, package, garden=garden, version=version)
                if garden:
                    records = refs["garden_additions"](package, version=version)
                    regions = refs["placed_regions"](records)
        TAB["placement_records"](archives, structures=structures, regions=regions)
    if checks in TAB["ART_TARGETS"] and not public_files.keys() & art:
        TAB["verify_art"](checked_providers(art, "Embedded art"))
    data = local_archive(record["file"]["url"])
    if len(data) != record["file"]["size"] or sha256(data).hexdigest() != pack_pin["sha256"]:
        raise ValueError("Pack archive differs from the reviewed lock")
    with ZipFile(BytesIO(data)) as archive:
        if archive.namelist().count("horizon-modpack.toml") != 1:
            raise ValueError("Expected exactly one pack manifest")
        manifest = tomllib.loads(archive.read("horizon-modpack.toml").decode())
        if target == "drawers":
            lock = TAB["drawer_trial"]()
            if sha256(archive.read(TAB["ATLAS_OVERLAY"])).hexdigest() != lock["layer_sha256"]:
                raise ValueError("Drawer overlay differs from its reviewed digest")
    if (manifest["id"], manifest["version"]) != (PACK, pack_pin["version"]):
        raise ValueError("Pack manifest has an unexpected ID or version")
    require_exact(manifest["mods"], "Archive pack requirements")
    return pack_pin, data


def launcher_game_path(game, index):
    """Allow space for Horizon's temporary downloads in deep Windows profiles."""
    if os.name != "nt":
        return str(game)
    return windows_game_path(game.resolve(), index)


def windows_game_path(game, index):
    # A pack import writes .<archive>.<random>.part in a step directory
    # before renaming it. Count UTF-16 code units, excluding the trailing NUL.
    if len(game.drive) != 2 or not game.is_absolute():
        return str(game)
    parts = [entry.get("file", {}).get("name", "") for project in index["projects"]
             if project["kind"] != "modpack" for entry in project["versions"]]
    leaf = max((len(name.encode("utf-16-le")) // 2 for name in parts if isinstance(name, str)), default=0)
    staging = game / "horizon-packs" / PACK / "home/mod-browser/downloads/.tmpXXXXXX/step-118/.XXXXXX.part"
    # One extra dot between the archive name and the random suffix.
    if len(str(staging).encode("utf-16-le")) // 2 + leaf + 1 >= 260:
        return "\\\\?\\" + str(game)
    return str(game)


def same_home(actual, expected):
    if actual.resolve() == expected.resolve():
        return True
    # Windows can report a verbatim path for the same existing directory.
    # Check file identities instead of stripping or trusting a path prefix.
    try:
        return actual.is_dir() and expected.is_dir() and actual.samefile(expected)
    except OSError:
        return False


def installed_instance(rows, home):
    matches = [row for row in rows if row["id"] == INSTANCE]
    if len(matches) != 1:
        raise ValueError(f"Expected one newly registered {INSTANCE} instance, found {len(matches)}")
    entry = matches[0]
    if entry["kind"] != "pack" or not same_home(Path(entry["home"]), home):
        raise ValueError("Launcher registered Max in an unexpected directory")
    return entry


def verify_download_trust(home, public_files):
    rows = json.loads((home / "mod-browser.json").read_bytes())["entries"]
    verdicts = {row["project"]: row.get("verdict") for row in rows}
    for key, file in public_files.items():
        expected = "Verified" if file.get("signature") else "Unsigned"
        if verdicts.get(key) != expected:
            raise ValueError(f"Public download trust verdict differs for {key}")
    return sum(bool(file.get("signature")) for file in public_files.values())


def stage_nightly(source, launcher_home, tag):
    """Reuse a stock Windows game release in a fresh QA profile, without user state."""
    source = Path(source).resolve(strict=True)
    required = (".installed", "horizon-client.exe")
    if source.name != tag or not all((source / name).is_file() and not (source / name).is_symlink()
                                     for name in required):
        raise ValueError(f"Expected an installed Horizon release folder named {tag}")
    destination = launcher_home / "versions" / tag
    destination.mkdir(parents=True)
    for name in (*required, ".horizon-game-architecture.json", "dxcompiler.dll", "horizon-ctl.exe",
                 "horizon-server.exe", "horizon-prepare.exe", "horizon-wasm-std.wasm", "research-lock.json"):
        path = source / name
        if path.is_symlink() or not path.is_file():
            continue
        dest = destination / name
        # The launcher only reads release binaries during a modpack import.
        if path.suffix in {".exe", ".dll", ".wasm"}:
            try:
                dest.hardlink_to(path)
                continue
            except OSError:
                pass  # Different volumes or a filesystem without hard links.
        shutil.copyfile(path, dest)


def select_nightly(command, tag):
    """Refresh the signed version list so the launcher can look up WASM compatibility."""
    versions = command("versions", "versions")
    if not any(row["tag"] == tag and row["installed"] for row in versions):
        raise ValueError(f"Stock Horizon does not recognize the installed Nightly {tag}")
    if (command("nightly", "settings", "selected-version", tag).get("selected_version") != tag
            or command("settings", "settings").get("selected_version") != tag):
        raise ValueError(f"Stock Horizon did not retain Nightly {tag}")


def pin_import(command, home, tag):
    """Pin only the freshly imported QA instance, after Horizon has registered it."""
    command("pin", "instance", "version", INSTANCE, tag, read_json=False)
    row = installed_instance(command("pinned", "instance", "list"), home)
    if row.get("pinned") != tag or row.get("version") != tag:
        raise ValueError("The Max instance did not keep its requested Nightly pin")
    return tag


def smoke(launcher, index_path, target, output, *, run=subprocess.run, public_index=None, nightly=None,
          cached=False, pin_nightly=False):
    if target not in TARGETS:
        raise ValueError("Expected a stock Max target")
    if pin_nightly and (not nightly or target not in TRIAL_TARGETS or public_index is None):
        raise ValueError("--pin-nightly needs a reviewed Max trial, --nightly and --public-index")
    if cached and (target not in TRIAL_TARGETS or public_index is None):
        raise ValueError("Cached imports require a reviewed Max trial and the reviewed --public-index")
    if (target in TAB["PUBLIC_WASM_TARGETS"] or target in TRIAL_TARGETS) and nightly is None:
        raise ValueError(f"The {target} target needs --nightly for Horizon's WASM compatibility check")
    launcher = Path(launcher).resolve(strict=True)
    index_path = Path(index_path).resolve(strict=True)
    output = Path(output).absolute()
    if not launcher.is_file() or not index_path.is_file():
        raise ValueError("Expected a stock launcher executable and local index file")
    if os.path.lexists(output):
        raise ValueError("Smoke test output directory must be new")
    index_bytes = index_path.read_bytes()
    index = json.loads(index_bytes)
    public_files = None
    if public_index is not None:
        helper = runpy.run_path(str(Path(__file__).with_name("max_catalog.py")))
        snapshot = helper["verified_snapshot"](public_index, target)
        public_files = helper["review"](snapshot, index, target, cached=cached)
    # Re-read every local archive even when it has a public registry match.
    pack, data = preflight(index, target, public_files=None if cached else public_files)
    output.mkdir()

    game = output / "game"
    game.mkdir()
    home = game / "horizon-packs" / PACK / "home"
    isolated_index = output / "index.json"
    isolated_index.write_bytes(index_bytes)
    env = dict(os.environ, HORIZON_HOME=launcher_game_path(game, index), HORIZON_MOD_INDEX=str(isolated_index),
               HORIZON_LAUNCHER_HOME=str(output / "launcher"),
               HORIZON_LAUNCHER_LOCATION_FILE=str(output / "location.json"),
               HORIZON_LAUNCHER_NO_SELF_UPDATE="1", HORIZON_NO_KEYCHAIN="1", HORIZON_TELEMETRY_URL="off")
    write_json(output / "preflight.json", {"target": target, "pack": PACK, **pack})

    def command(label, *args, read_json=True):
        result = run([str(launcher), *args, "--json"], cwd=output, env=env, capture_output=True,
                     encoding="utf-8", errors="replace")
        (output / f"{label}.stdout").write_text(result.stdout, encoding="utf-8")
        (output / f"{label}.stderr").write_text(result.stderr, encoding="utf-8")
        if result.returncode:
            raise ValueError(f"Launcher {label} failed with exit {result.returncode}")
        if read_json:
            return json.loads(result.stdout)

    try:
        if nightly is not None:
            tag = TAB["metadata"](target)["base"]
            stage_nightly(nightly, output / "launcher", tag)
            select_nightly(command, tag)
        fresh = command("fresh", "instance", "list")
        if any(row["id"] == INSTANCE for row in fresh):
            raise ValueError("The isolated launcher already has Max registered")
        query = "Horizon Infinity" if public_index is not None else "Horizon Infinity Max"
        discovery = command("search", "mods", "search", "--source", "horizon", "--kind", "modpack", query)
        expected_editions = ({p["id"] for p in index["projects"] if p["kind"] == "modpack"}
                             if public_index is not None else {PACK})
        found_editions = Counter(row["id"] for row in discovery if row["id"] in expected_editions)
        if found_editions != Counter(expected_editions):
            raise ValueError("Stock Horizon search did not uniquely discover the expected editions")
        command("install", "mods", "install", PACK, "--source", "horizon", read_json=False)
        initial = installed_instance(command("installed", "instance", "list"), home)
        installed = TAB["verify_install"](home, target, data)
        receipt = installed.copy()
        if nightly is not None:
            receipt["selected_version"] = tag
            receipt["initial_instance_pin"] = initial.get("pinned")
        if pin_nightly:
            receipt["instance_pin"] = pin_import(command, home, tag)
            if TAB["verify_install"](home, target, data) != installed:
                raise ValueError("Changing the Nightly pin also changed the installed pack")
        if public_files is not None:
            receipt["public_downloads"] = 0 if cached else len(public_files)
            if cached:
                receipt.update(cached_mods=119, public_matches=len(public_files))
            receipt["public_signatures_verified"] = verify_download_trust(home, public_files)
            receipt["discovered_editions"] = sorted(found_editions)
        files_expected = TAB["pins"](target)
        if (receipt["verified"] != 119 or receipt["enabled"] != 86
                or set(receipt["held_native"]) != {key for key, pin in files_expected.items()
                                                   if pin["kind"] == "native-mod"}):
            raise ValueError("Expected 119 verified packages, 86 enabled content and 33 held native")
        owners = {key: key for key in files_expected}
        for kind, directory in (("mod", "horizon-mods"), ("native-mod", "horizon-native-mods")):
            actual = {path.name for path in (home / directory).glob("*.hmod")}
            if actual != {f"{key}.hmod" for key, pin in files_expected.items() if pin["kind"] == kind}:
                raise ValueError(f"Unexpected installed files under {directory}")
            for filename in sorted(actual):
                with ZipFile(home / directory / filename) as archive:
                    manifest = tomllib.loads(archive.read("horizon-mod.toml").decode("utf-8"))
                if manifest.get("id") != Path(filename).stem:
                    raise ValueError(f"Installed mod ID differs from its filename: {filename}")
                check_namespaces(owners, Path(filename).stem, manifest.get("namespaces", []))
        receipt["namespaces_verified"] = len(owners)
        for attempt in (1, 2):
            command(f"select-{attempt}", "instance", "select", INSTANCE, read_json=False)
            rows = command(f"selected-{attempt}", "instance", "list")
            selected = installed_instance(rows, home)
            if pin_nightly and (selected.get("pinned") != tag or selected.get("version") != tag):
                raise ValueError(f"Max lost its Nightly pin on selection {attempt}")
            if [row for row in rows if row["selected"]] != [selected]:
                raise ValueError(f"Launcher did not select Max on attempt {attempt}")
    except (OSError, KeyError, TypeError, ValueError, BadZipFile) as error:
        write_json(output / "report.json", {"ok": False, "target": target, "error": str(error)})
        raise

    report = {"ok": True, "target": target, "id": PACK, "version": pack["version"], "sha256": pack["sha256"],
              "instance": INSTANCE, "selection_checks": 2, **receipt}
    write_json(output / "report.json", report)
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--launcher", type=Path, required=True)
    parser.add_argument("--index", type=Path, required=True)
    parser.add_argument("--nightly", type=Path, help="Existing installed Windows game release folder for isolated QA")
    parser.add_argument("--pin-nightly", action="store_true",
                        help="Pin the new QA instance to the tested Nightly after import and recheck the files")
    parser.add_argument("--public-index", type=Path, help="Reviewed snapshot used by max_catalog.py")
    parser.add_argument("--cached", action="store_true",
                        help="Recheck the signed public records and all 119 local archives before import")
    parser.add_argument("--target", choices=TARGETS, default="loot")
    parser.add_argument("--output", type=Path, required=True, help="New short directory with an existing parent")
    args = parser.parse_args(argv)
    try:
        report = smoke(args.launcher, args.index, args.target, args.output, public_index=args.public_index,
                       nightly=args.nightly, cached=args.cached, pin_nightly=args.pin_nightly)
    except (OSError, KeyError, TypeError, ValueError, BadZipFile) as error:
        parser.exit(1, f"Max import smoke test failed: {error}\n")
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
