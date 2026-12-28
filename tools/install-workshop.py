"""Install the full Workshop pair in a new Horizon launcher instance on Windows."""
from functools import partial
import json
import os
from pathlib import Path
import re
import runpy
import subprocess
import tempfile
import tomllib


ROOT = Path(__file__).resolve().parents[1]
PAIR = runpy.run_path(str(ROOT / "tools/complete-workshop.py"))
STAGE, tool = PAIR["STAGE"], PAIR["tool"]
NATIVE = tool("install-native")
SEEDS = tool("workshop-seeds")
QUARRY = tool("workshop-quarry")
MEK = tool("workshop-mekanism")
BASE, COMMIT = NATIVE["VERSION"], NATIVE["SDK_COMMIT"]
NAME = "Horizon Infinity Workshop"
MAX_NAME = "Horizon Infinity Max 119"
EXTRA = "Workshop"
PENDING = ".infinity-workshop-pending"
SDK = {
    "sdk.json": (24982, "71eecbca0599a1aa042d04e66567a86277bc8ac87f4be35560a899c335634a47"),
    "surface.json": (9823878, "04d4a61635e125057c8e72dbb7e7350ebc5f20b800c850f7f9fd1597a5e0460f"),
}


def sdk_files(cache, launcher_home, supplied):
    """Use a verified cached SDK, or fetch only the two data files used by staging."""
    cached = launcher_home / "native/sdk" / COMMIT
    folder = supplied or (cached if all((cached / n).is_file() for n in SDK)
                          else cache / ("sdk-" + COMMIT))
    for name, (size, digest) in SDK.items():
        path = folder / name
        if supplied is None and folder != cached and not path.exists():
            folder.mkdir(parents=True, exist_ok=True)
            existing = cache / f"sdk-{COMMIT}-{name}"
            if existing.is_file() and not existing.is_symlink() and NATIVE["sha"](existing) == digest:
                path.hardlink_to(existing)
            else:
                with tempfile.TemporaryDirectory(dir=folder) as tmp:
                    file = Path(tmp) / name
                    subprocess.run(["curl", "-fsSL", "--proto", "=https", "--retry", "2",
                                    "--max-filesize", str(size), "-o", str(file),
                                    f"https://dl.playhorizon.dev/sdk-{COMMIT}/{name}"], check=True)
                    if file.stat().st_size != size or NATIVE["sha"](file) != digest:
                        raise ValueError(f"Unexpected Workshop SDK download: {name}")
                    file.rename(path)
        if path.is_symlink() or path.stat().st_size != size or NATIVE["sha"](path) != digest:
            raise ValueError(f"Unexpected Workshop SDK: {path}")
    return folder


def projects(*, legacy=False, atm_seeds=False, safe_quarry=False, mek_upgrades=False):
    sources = PAIR["read"]("pack/workshop-outlands.json")["native"]
    sources.update(PAIR["read"]("pack/workshop-layers.json")["native"])
    sources["lootr"] = PAIR["read"]("pack/workshop-lootr.json")["source"]
    chest = PAIR["read"]("pack/workshop-dimstorage.json")
    if sources["dimstorage"] != chest["original"]:
        raise ValueError("Unexpected base DimStorage source")
    if legacy == "menus":
        sources["dimstorage"] = chest["menus"]
    elif legacy in (False, "hoppers", "terminal"):
        sources["dimstorage"] = chest["source"]
    _, pins = tool("check-trial")["native_pins"](foundry_jei=True)
    if len(sources) != 33 or sources.keys() != pins.keys():
        raise ValueError("Unexpected Workshop project list")
    if legacy in (False, "terminal"):
        viewer = PAIR["read"]("pack/workshop-terminal.json")["jei"]
        if sources["jei_hzn"] != viewer["original"]:
            raise ValueError("Unexpected original Workshop viewer")
        prefix = "previous_" if legacy == "terminal" else ""
        sources["jei_hzn"] = viewer[prefix + "source"]
        pins["jei_hzn"] = pins["jei_hzn"] | {"version": viewer[prefix + "version"]}
    for enabled, rules in ((atm_seeds, SEEDS), (safe_quarry, QUARRY), (mek_upgrades, MEK)):
        if enabled:
            key = rules["MOD"]
            if legacy or sources.get(key) != rules["STOCK"] or pins[key]["version"] != rules["VERSION"]:
                raise ValueError(f"{key} option requires the current Workshop source set")
            sources[key] = rules["CANDIDATE"]
    return {k: {"version": pins[k]["version"], "sha256": v} for k, v in sources.items()}


def verify_engine(versions, tag, expected):
    folder = NATIVE["verify_build"](versions, tag, expected).parent
    for name in (".installed", "horizon-client.exe", "horizon-server.exe"):
        file = folder / name
        if file.is_symlink() or not file.is_file():
            raise ValueError(f"Missing installed build component: {name}")
    return folder


def reuse_engine(versions, expected):
    for path in sorted(versions.glob("native-0342a42-*")):
        if not re.fullmatch(r"native-0342a42-[a-f0-9]{12}", path.name):
            continue
        receipt = path / "native-mods.json"
        if path.is_symlink() or not receipt.is_file() or receipt.is_symlink():
            continue
        try:
            data = json.loads(receipt.read_bytes())
            sources = {m["id"]: m["sha256"] for m in data["mods"]}
        except (OSError, ValueError, KeyError, TypeError):
            # An unrelated broken or partial receipt cannot be used as a match.
            continue
        if sources == {k: p["sha256"] for k, p in expected.items()}:
            # A damaged matching build must be repaired, not silently trusted or replaced.
            return verify_engine(versions, path.name, expected)
    return None


def consent(versions):
    # The native-build CLI owns this preference. Never set it by editing launcher data.
    settings = versions.parent / "settings.json"
    return (settings.is_file() and not settings.is_symlink()
            and json.loads(settings.read_bytes()).get("native_mods_allowed_at") is not None)


def prepared_resources(versions):
    base = versions / BASE
    resources = base / ".local/horizon-client/26.4.1"
    if not (base / ".installed").is_file() or not all(
            (resources / d).is_dir() for d in ("assets", "data", "worldgen")):
        raise ValueError(f"Install and prepare {BASE} with this launcher first")
    return resources


def native_options(hashes):
    digest = hashes.get(SEEDS["MOD"])
    if digest not in (SEEDS["STOCK"], SEEDS["CANDIDATE"]):
        raise ValueError("Unexpected Mystical Agriculture source in Workshop")
    atm_seeds = digest == SEEDS["CANDIDATE"]
    quarry = hashes.get(QUARRY["MOD"])
    if quarry not in (QUARRY["STOCK"], QUARRY["CANDIDATE"]):
        raise ValueError("Unexpected RFTools Builder source in Workshop")
    safe_quarry = quarry == QUARRY["CANDIDATE"]
    return atm_seeds, safe_quarry


def mek_option(hashes):
    value = hashes.get(MEK["MOD"])
    if value not in (MEK["STOCK"], MEK["CANDIDATE"]):
        raise ValueError("Unexpected Mekanism source in Workshop")
    return value == MEK["CANDIDATE"]


def installed_projects(hashes):
    """Resolve all current pins independently of the installed source tree."""
    atm_seeds, safe_quarry = native_options(hashes)
    expected = projects(atm_seeds=atm_seeds, safe_quarry=safe_quarry, mek_upgrades=mek_option(hashes))
    if hashes != {name: pin["sha256"] for name, pin in expected.items()}:
        raise ValueError("Workshop source receipt does not match a reviewed build")
    return expected


def check_home(instance, versions, *, legacy=False, prior_archive=False):
    """Verify an installation, allowing a published prior AE2 pair only for repair."""
    if legacy and prior_archive:
        raise ValueError("Ambiguous Workshop migration")
    if not consent(versions):
        raise ValueError("Native permission is off in this launcher. Do not open Workshop on the stock version.")
    home = Path(instance["home"]).absolute()
    extra = home / EXTRA
    for path in (home, extra):
        PAIR["ordinary"](path)
    settings = tomllib.loads((extra / "server/server.toml").read_text("utf-8-sig"))
    if Path(settings["engine"]["resources"]).resolve() != prepared_resources(versions).resolve():
        raise ValueError("Workshop server resources differ from the prepared nightly")
    if settings["server"].get("online_mode") is not True:
        raise ValueError("Workshop server authentication is disabled")
    receipt = extra / "combined.json"
    PAIR["ordinary"](receipt)
    hashes = json.loads(receipt.read_bytes())["native_sources"]
    atm_seeds, safe_quarry = native_options(hashes)
    mek_upgrades = mek_option(hashes)
    full_max = instance.get("name", "").casefold() == MAX_NAME.casefold()
    if full_max and (not atm_seeds or not safe_quarry or mek_upgrades):
        raise ValueError("Max needs the reviewed quarry, seed and standard Mekanism configuration")
    if (atm_seeds or safe_quarry or mek_upgrades) and (legacy or prior_archive):
        raise ValueError("Native options require the current Workshop build")
    try:
        build = verify_engine(versions, instance["version"],
                              projects(legacy=legacy, atm_seeds=atm_seeds, safe_quarry=safe_quarry,
                                       mek_upgrades=mek_upgrades))
    except ValueError as error:
        if legacy or atm_seeds or safe_quarry or mek_upgrades:
            raise
        for previous in (True, "menus", "hoppers", "terminal"):
            try:
                verify_engine(versions, instance["version"], projects(legacy=previous))
                break
            except ValueError:
                continue
        else:
            raise error from None
        if previous in ("hoppers", "terminal"):
            raise ValueError("AE2 terminals can stop responding on this Workshop build. "
                             "Stop both games and run python tools/repair-workshop.py --trust-native-code")
        raise ValueError("This Workshop build can lose or duplicate DimStorage items across dimensions. "
                         "Stop both games and run python tools/repair-workshop.py --trust-native-code") from error
    if Path(settings["engine"]["path"]).resolve() != (build / "horizon-client.exe").resolve():
        raise ValueError("The server and launcher use different engines")
    if full_max:
        icons = tool("infinity-icons")
        icon_zip = home / "resourcepacks" / icons["NAME"]
        options = home / "options.txt"
        icons["ordinary"](icon_zip)
        icons["ordinary"](options)
        if not icon_zip.is_file() or icon_zip.read_bytes() != icons["load"]():
            raise ValueError("Missing or changed Infinity item textures in Max")
        if icons["read_options"](options.read_bytes())[3].count(icons["ENTRY"]) != 1:
            raise ValueError("Enable the Infinity item textures exactly once in Max")
        native = tool("max_native")
        expected = installed_projects(hashes)
        native["verify_libraries"](build, json.loads((build / "native-mods.json").read_bytes()), expected)
        native["verify_trees"](build, hashes, expected)
        tool("max_fungus")["check_max"](extra, home, PAIR)
    elif legacy == "terminal":
        PAIR["check"](extra, client=home, previous_ae2=True)
    elif prior_archive:
        PAIR["check"](extra, client=home, prior_archive=True)
    else:
        PAIR["check"](extra, client=home)
    if mek_upgrades:
        upgrade_settings(home)


def upgrade_settings(home):
    return {"solo": MEK["resolve_config"](home),
            "server": MEK["resolve_config"](home / EXTRA / "server", server=True)}


def fresh_home(instance, before, *, pending=False, name=NAME):
    home = Path(instance["home"]).absolute()
    PAIR["ordinary"](home)
    if (instance["name"] != name or not home.is_dir()
            or any(instance["id"] == row["id"] or home == Path(row["home"]).resolve() for row in before)):
        raise ValueError("Expected a new Workshop instance")
    if pending:
        marker = home / PENDING
        if (not marker.is_file() or marker.is_symlink()
                or marker.read_text("utf8") != instance["id"]):
            if name == MAX_NAME:
                raise ValueError("Existing Max 119 instance. Keep its saves. Use --check-max to verify it.")
            raise ValueError("Existing Workshop instance. Keep its saves. Use --check-workshop to verify it.")
    for path in home.iterdir():
        if pending and path.name == PENDING:
            continue
        if path.name not in ("options.txt", "horizon-player.txt") or path.is_symlink() or not path.is_file():
            raise ValueError(f"Unexpected existing Workshop file: {path.name}")
    return home


def publish(root, home, verify):
    """Move a fully checked stage onto this volume. Preserve fresh launcher preferences."""
    client = root / "client"
    old = home / "options.txt"
    if old.exists():
        lines = [s for s in old.read_text("utf-8-sig").splitlines() if not s.startswith("resourcePacks:")]
        options = client / "options.txt"
        icons = tool("infinity-icons")
        if (client / "resourcepacks" / icons["NAME"]).is_file():
            options.write_bytes(icons["merge_selection"](options.read_bytes(), old.read_bytes()))
        if lines:
            options.write_bytes(("\n".join(lines) + "\n").encode() + options.read_bytes())
    moved = []

    def move(src, dst):
        if dst.exists() or dst.is_symlink():
            raise FileExistsError(dst)
        src.rename(dst)
        moved.append((dst, src))

    try:
        if old.exists():
            move(old, root / "launcher-options.txt")
        for entry in sorted(client.iterdir()):
            move(entry, home / entry.name)
        move(root, home / EXTRA)
        verify()
    except BaseException:
        for src, dst in reversed(moved):
            if dst.exists() or dst.is_symlink():
                raise ValueError(f"Concurrent change during Workshop rollback: {dst}")
            src.rename(dst)
        raise


def finish(stage, build, resources, cache, reuse, *, full_max=False):
    tool("bind-combined")["bind"](stage, build, resources, outlands=True, apply=True)
    PAIR["complete"](stage, cache, reuse=reuse, apply=True)
    PAIR["check"](stage)
    if full_max:
        tool("max_fungus")["stage_max"](stage, PAIR)


def stage_mek_upgrades(stage, receipt, archive):
    def substitute(project):
        # The installer owns this temporary stage. Never edit hardlinked source files.
        with tempfile.TemporaryDirectory(dir=stage) as folder:
            pending = Path(folder) / project.name
            MEK["stage_project"](archive, pending)
            project.rename(Path(folder) / "stock")
            pending.rename(project)

    return stage_native_variant(stage, receipt, MEK | {"patch_project": substitute})


def stage_native_variant(stage, receipt, rules):
    path = stage / "combined.json"
    PAIR["ordinary"](path)
    original = path.read_bytes()
    key = rules["MOD"]
    if json.loads(original) != receipt or receipt["native_sources"].get(key) != rules["STOCK"]:
        raise ValueError("Expected the original Workshop source receipt")
    rules["patch_project"](stage / "native-source" / key)
    updated = receipt | {"native_sources": receipt["native_sources"] | {key: rules["CANDIDATE"]}}
    with tempfile.TemporaryDirectory(dir=stage) as temporary:
        pending = Path(temporary) / path.name
        pending.write_text(json.dumps(updated, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        if path.read_bytes() != original:
            raise ValueError("Workshop source receipt changed during staging")
        pending.replace(path)
    return updated


def stage_atm_seeds(stage, receipt):
    return stage_native_variant(stage, receipt, SEEDS)


def install(launcher, versions, args):
    atm_seeds = getattr(args, "atm_seeds", False)
    safe_quarry = getattr(args, "safe_quarry", False)
    archive = getattr(args, "mek_upgrades", None)
    if archive is not None and args.check_workshop:
        raise ValueError("--mek-upgrades requires a fresh Workshop installation")
    if atm_seeds and args.check_workshop:
        raise ValueError("--atm-seeds requires a fresh Workshop installation")
    if safe_quarry and args.check_workshop:
        raise ValueError("--safe-quarry requires a fresh Workshop installation")
    if archive is not None:
        MEK["verify_archive"](archive)
    full_max = getattr(args, "max", False) or getattr(args, "check_max", False)
    name = MAX_NAME if full_max else NAME
    finish_pair = partial(finish, full_max=True) if full_max else finish
    if full_max and not args.check_workshop and (not atm_seeds or not safe_quarry or archive is not None):
        raise ValueError("Max needs the reviewed quarry, seed and standard Mekanism configuration")
    query = launcher.query
    before = query("instance", "list")
    present = [x for x in before if x["name"].casefold() == name.casefold()]
    if args.check_workshop:
        if len(present) != 1:
            raise ValueError(f"Expected exactly one installed instance of {name}")
        check_home(present[0], versions)
        receipt = Path(present[0]["home"]) / EXTRA / PAIR["RECEIPT"]
        resources = json.loads(receipt.read_bytes())["resources"]
        if resources.get("infinity-layers.zip") == PAIR["read"]("pack/workshop-cinnamon.json")["previous_sha256"]:
            print("Cinnamon saplings can display as missing blocks on this installation. "
                  "Run python tools/repair-workshop.py --trust-native-code to update the client textures.")
        return present[0]
    if not args.trust_native_code:
        raise ValueError("Workshop requires explicit --trust-native-code")
    if len(present) > 1:
        raise ValueError("Ambiguous Workshop instances")
    icons = tool("infinity-icons")
    icons_payload = icons["load"]()
    other = [x for x in before if x not in present]
    if present:
        fresh_home(present[0], other, pending=True, name=name)
    previous, = (row["id"] for row in before if row["selected"])
    resources = prepared_resources(versions)
    cache = Path(os.getenv("INFINITY_CACHE", ROOT / ".cache")).resolve()
    cache.mkdir(parents=True, exist_ok=True)
    # All launcher-managed Horizon homes live on the game volume.
    game_home = next((Path(x["home"]) for x in before if x["id"] == "horizon"), None)
    if game_home and game_home.is_dir() and game_home.stat().st_dev != cache.stat().st_dev:
        raise ValueError("Set INFINITY_CACHE to a folder on the launcher game drive")
    sdk = sdk_files(cache, versions.parent, args.sdk)
    stock = projects()
    expected = (projects(atm_seeds=atm_seeds, safe_quarry=safe_quarry, mek_upgrades=archive is not None)
                if atm_seeds or safe_quarry or archive is not None else stock)
    build = reuse_engine(versions, expected) if consent(versions) else None
    print("Reusing verified build " + build.name if build else "A native Workshop build will be required.", flush=True)
    with tempfile.TemporaryDirectory(prefix=".ws-", dir=cache) as tmp:
        stage = Path(tmp) / "pair"
        reuse = args.reuse_structures
        if reuse is None:
            warship = getattr(args, "warship_jar", None)
            options = {"warship_jar": warship} if warship else {}
            structures = tool("outlands-world")["preflight_structures"](args.atm_structures, **options)
            reuse = Path(tmp) / "structures"
            reuse.mkdir()
            for filename, payload in zip(PAIR["STRUCTURES"], structures, strict=True):
                (reuse / filename).write_bytes(payload)
        PAIR["verified_structures"](reuse)
        print("Preparing the Workshop client and server together...", flush=True)
        receipt = STAGE["stage"](stage, sdk, outlands=True)
        if receipt["native_sources"] != {k: v["sha256"] for k, v in stock.items()}:
            raise ValueError("Workshop source hashes changed before build")
        if atm_seeds:
            receipt = stage_atm_seeds(stage, receipt)
        if safe_quarry:
            receipt = stage_native_variant(stage, receipt, QUARRY)
        if archive is not None:
            stage_mek_upgrades(stage, receipt, archive)
        if build:
            finish_pair(stage, build, resources, cache, reuse)
        try:
            fresh = present[0] if present else query("instance", "create", name)
            ident = fresh["id"]
            home = fresh_home(fresh, other, pending=bool(present), name=name)
            if not present:
                with (home / PENDING).open("x", encoding="utf8") as marker:
                    marker.write(ident)
            if stage.stat().st_dev != home.stat().st_dev:
                raise ValueError("Set INFINITY_CACHE to a folder on the launcher game drive")
            if build:
                query("instance", "version", ident, build.name)
            else:
                query("instance", "version", ident, BASE)
                launcher.build(stage / "native-source", ident)
                selected = next(x for x in query("instance", "list") if x["id"] == ident)
                build = verify_engine(versions, selected["version"], expected)
                finish_pair(stage, build, resources, cache, reuse)
            if archive is not None:
                MEK["seed_fallback"](stage / "client")
                MEK["seed_fallback"](stage / "server", server=True)
            icons["stage"](stage / "client", icons_payload)
            current = next(x for x in query("instance", "list") if x["id"] == ident)
            if fresh_home(current, other, pending=True, name=name) != home or current["version"] != build.name:
                raise ValueError("Launcher did not keep the verified Workshop version")
            publish(stage, home, lambda: check_home(current, versions))
            (home / PENDING).unlink()
            return current
        finally:
            if not any(x["id"] == previous and x["selected"] for x in query("instance", "list")):
                query("instance", "select", previous)


def main(args):
    executable = Path(args.launcher) if args.launcher else (
        Path(os.environ["LOCALAPPDATA"]) / "Programs/Horizon Launcher/horizon-launcher.exe")
    versions = NATIVE["launcher_data_folder"]().resolve() / "versions"
    instance = install(NATIVE["Launcher"](executable), versions, args)
    receipt = Path(instance["home"]) / EXTRA / "combined.json"
    hashes = json.loads(receipt.read_bytes())["native_sources"]
    source = hashes[SEEDS["MOD"]]
    installed = json.loads((receipt.parent / PAIR["RECEIPT"]).read_bytes())
    print(f"Verified 119 client packages, 104 server packages and {len(installed['world'])} world ZIPs per side.")
    silver = PAIR["read"]("pack/workshop-silver.json")
    if installed["world"].get(silver["file"]) == silver["sha256"]:
        print("Workshop salt ore tag installed.")
    else:
        print("Workshop salt ore tag missing. Run the Workshop repair to update both world packs.")
    ae2 = PAIR["read"]("pack/workshop-terminal.json")["ae2"]
    digest = installed["client"]["ae2_horizon"]
    if PAIR["MINING"]["active"](installed):
        mining = PAIR["MINING"]
        originals = mining["previous"](receipt.parent / mining["BACKUP"], PAIR["controls_pin"](ae2)["sha256"],
                                       PAIR["ordinary"])
        print("Experimental Workshop mining trial installed.", len(originals), "rollback archives verified.")
        for key, pin in mining["installed_pins"](installed).items():
            print(key, pin["version"])
    elif digest == ae2["sha256"]:
        print("Workshop AE2", ae2["version"], "(standard)")
    else:
        controls = PAIR["controls_pin"](ae2)
        if digest == controls["sha256"]:
            print("Workshop AE2", controls["version"], "(job controls)")
        else:
            print("Workshop AE2 legacy build. Run the Workshop repair before playing.")
    print("Workshop seed drops:", {SEEDS["CANDIDATE"]: "ATM10 (extra seeds disabled)",
                                   SEEDS["STOCK"]: "standard (extra seeds enabled)"}[source])
    print("Workshop quarry:", {QUARRY["CANDIDATE"]: "verified output rollback",
                               QUARRY["STOCK"]: "standard"}[hashes[QUARRY["MOD"]]])
    if hashes.get(MEK["MOD"]) == MEK["CANDIDATE"]:
        for role, setting in upgrade_settings(Path(instance["home"])).items():
            print(f"Workshop Mekanism {role} multiplier {setting.multiplier} ({setting.source})")
    else:
        print("Workshop Mekanism multiplier 10 (standard)")
    print("Server directory:", Path(instance["home"]) / EXTRA / "server")
    print("Start solo from PowerShell:")
    version = instance["version"]
    name = MAX_NAME if getattr(args, "max", False) or getattr(args, "check_max", False) else NAME
    print(f'& "{executable}" play --instance "{name}" --version "{version}" --world InfinityHarvest')
