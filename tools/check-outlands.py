"""Verify a stopped Outlands profile against the reviewed eight-, nine-, or ten-ZIP layouts, without network access."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import runpy
import tomllib

ROOT = Path(__file__).resolve().parents[1]
OPTIONS = runpy.run_path(str(Path(__file__).with_name("outlands-options.py")))
COMPANION = "infinity_local_world_registrations"
EXPEDITION = OPTIONS["EXPEDITION_ID"]
EXPEDITION_FILE = OPTIONS["EXPEDITION_FILE"]
SMALL_STRUCTURES = "supplement-small-structures.zip"
COMPACT = "compact_blocks"
COMPACT_FILE = "compact_blocks-0.1.0.hmod"
COMPACT_FILES = runpy.run_path(str(Path(__file__).with_name("compression-versions.py")))["reviewed_compact_files"]()
COMPRESSION_FILE = "zzz_infinity_compression.zip"
EXTRAS_RECEIPT = ".infinity-client-extras.json"
STORAGE = "refined_storage_horizon"
SHARED_PATCHES = {
    "chunkmap": ("Chunk Map", "pack/map-scan.json"),
    "gearbox_waila": ("GearBox WAILA", "pack/waila-replies.json"),
}


def read(path):
    return json.loads((ROOT / path).read_bytes())


def expected(server=False):
    extra = (read("pack/expansion.lock.json")["mods"] | read("pack/frontier.json")["packages"]
             | read("pack/outlands.json")["packages"])
    sides = read("database/dependencies.json") | extra
    pins = read("pack/pack.lock.json") | extra
    return {key: pin for key, pin in pins.items() if not server or sides[key]["side"] != "client"}


def storage_pins(mods, pins, *, require_defaults=False):
    """Return the original pin and the edition to verify for this profile."""
    stock = pins.get(STORAGE)
    if stock is None:
        return None, None
    previous = mods / "refined_storage_horizon-2.1.9+infinity.2.hmod"
    if previous.exists() or previous.is_symlink():
        raise ValueError("Found Refined Storage 2.1.9+infinity.2. Importers can lose items when a drive "
                         "rejects a transfer. Disconnect the Importer and see docs/outlands-power.md. "
                         "Keep this save separate from a fresh full install.")
    return shared_patch_pins(mods, pins, STORAGE, require_defaults)


def shared_patch_pins(mods, pins, key, require_defaults=False):
    label, lock = (("Refined Storage", "pack/miner-power.json")
                   if key == STORAGE else SHARED_PATCHES[key])
    stock = pins.get(key)
    if stock is None:
        return None, None
    original = {"file": stock["url"].rsplit("/", 1)[-1],
                "version": stock["version"], "sha256": stock["sha256"]}
    try:
        reviewed = read(lock)
    except FileNotFoundError:
        if require_defaults:
            raise ValueError(f"Missing the reviewed Outlands {label} patch pin") from None
        return original, original
    patched = {field: reviewed[field] for field in ("file", "version", "sha256")}
    if (reviewed["id"] != key or any(reviewed["source"].get(field) != value for field, value in original.items())
            or not re.fullmatch(r"[A-Za-z0-9+._-]+", patched["version"])
            or patched["file"] != f"{key}-{patched['version']}.hmod"
            or patched["file"].casefold() == original["file"].casefold()
            or not re.fullmatch(r"[a-f0-9]{64}", patched["sha256"])):
        raise ValueError(f"Unexpected reviewed {label} pin")
    installed = mods / patched["file"]
    if installed.exists() or installed.is_symlink():
        stock_path = mods / original["file"]
        if stock_path.exists() or stock_path.is_symlink():
            raise ValueError(f"Two {label} archives found. Keep only the original or the reviewed patch.")
        return original, patched
    return original, patched if require_defaults else original


def audit_files(folder, wanted, suffix):
    errors = []
    if not folder.is_dir():
        return [f"Missing directory {folder}"]
    for name, digest in wanted.items():
        path = folder / name
        if path.is_symlink() or not path.is_file():
            errors.append(f"Missing {name}")
        elif digest is not None and hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            errors.append(f"Different SHA-256 for {name}")
    for path in sorted(folder.iterdir()):
        manifest = "pack.mcmeta" if suffix == ".zip" else "horizon-mod.toml"
        if path.name not in wanted and (path.suffix.lower() == suffix or
                                        (path.is_dir() and (path / manifest).is_file())):
            errors.append(f"Extra package {path.name}")
    return errors


def ae2_edition(mods, stock):
    worker = runpy.run_path(str(Path(__file__).with_name("outlands-ae2.py")))
    return worker["inspect"](mods / stock["url"].rsplit("/", 1)[-1], stock)


def select_tool_wear_pin(mods, pins, archives):
    stock = pins.get(OPTIONS["TOOL_WEAR"])
    if stock is None:
        return
    pin = OPTIONS["tool_wear_pin"](ROOT, stock)
    path = mods / pin["file"]
    if not path.is_symlink() and path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest() == pin["sha256"]:
        archives[pin["file"]] = pin["sha256"]


def audit_flags(lines, ids):
    flags = {}
    errors = []
    for line in lines:
        match = re.fullmatch(r"mod\.([^:]+):(true|false)", line.strip())
        if not match:
            continue
        name, value = match.groups()
        if name in flags:
            errors.append(f"Repeated mod setting {name}")
        flags[name] = value
    errors.extend(f"Disabled or missing setting {name}" for name in sorted(ids) if flags.get(name) != "true")
    return errors


def add_quest_pins(mods, lines, archives, enabled, require_defaults):
    flags = {line.partition(":")[0].strip() for line in lines}

    def present(key, filename):
        path = mods / filename
        return f"mod.{key}" in flags or path.exists() or path.is_symlink()

    core = OPTIONS["core_pins"](ROOT)
    require_core = require_defaults or any(present(key, pin["file"]) for key, pin in core.items())
    if require_core or present(EXPEDITION, EXPEDITION_FILE):
        archives[EXPEDITION_FILE] = OPTIONS["EXPEDITION_SHA256"]
        enabled.add(EXPEDITION)
    if require_core:
        archives.update({pin["file"]: pin["sha256"] for pin in core.values()})
        harvest = OPTIONS["HARVEST"]
        path = mods / harvest["FILE"]
        if require_defaults or (not path.is_symlink() and path.is_file() and
                                hashlib.sha256(path.read_bytes()).hexdigest() == harvest["SHA256"]):
            archives[harvest["FILE"]] = harvest["SHA256"]
        enabled.update(core)


def has_small_structures(profile, server, world):
    path = (profile if server else profile / "saves") / world / "datapacks" / SMALL_STRUCTURES
    return path.exists() or path.is_symlink()


def select_miner_pair(mods, pins, archives, require_defaults):
    keys = {"infinity_nexus_core", "infinity_nexus_miner"}
    if not keys.intersection(pins):
        return
    if not keys.issubset(pins):
        raise ValueError("The Miner and Core must be installed together")
    pair = read("pack/miner-inventory.json")
    active = {key for key in keys if (mods / pair[key]["file"]).exists()}
    if not active and not require_defaults:
        return
    if active and active != keys:
        raise ValueError("Expected the matched Outlands Miner and Core. Keep older saves on their original profile.")
    for key in keys:
        original = pins[key]["url"].rsplit("/", 1)[-1]
        if active and ((mods / original).exists() or (mods / original).is_symlink()):
            raise ValueError("Both original and patched Infinity Nexus packages found")
        del archives[original]
        archives[pair[key]["file"]] = pair[key]["sha256"]


def world_pins():
    wanted = read("tests/structures.json")["outlands"]["world_zips"]
    wanted["infinity_features.zip"] = read("tests/outlands-review.json")["retest"]["feature_zip_sha256"]
    return wanted


def select_feature_pin(packs, wanted, require_defaults):
    filename = "infinity_features.zip"
    pin = read("pack/block-drops.json")
    if pin["file"] != filename or not re.fullmatch(r"[a-f0-9]{64}", pin["sha256"]):
        raise ValueError("Invalid reviewed Outlands self-drop ZIP pin")
    feature = packs / filename
    if require_defaults or (not feature.is_symlink() and feature.is_file()
                            and hashlib.sha256(feature.read_bytes()).hexdigest() == pin["sha256"]):
        wanted[filename] = pin["sha256"]


def add_compression_pins(pins, archives, world, *, compact_file=COMPACT_FILE):
    catalog = read("database/content-catalog.json")["packages"]
    lock = read("pack/compression.json")
    overlay = lock["overlay"]

    def input_pin(pin):
        return {"file": pin["url"].rsplit("/", 1)[-1], "version": pin["version"], "sha256": pin["sha256"]}

    compact = input_pin(catalog[COMPACT])
    vast = input_pin(catalog["vastcompressed"])
    if (lock["inputs"] != {COMPACT: compact, "vastcompressed": vast}
            or compact != {"file": COMPACT_FILE, "version": "0.1.0", "sha256": COMPACT_FILES[COMPACT_FILE]}
            or overlay["file"] != COMPRESSION_FILE
            or not re.fullmatch(r"[a-f0-9]{64}", overlay["sha256"])):
        return ["Compression inputs or overlay differ from the reviewed Outlands layout"]
    archives[compact_file] = COMPACT_FILES[compact_file]
    world[overlay["file"]] = overlay["sha256"]
    if "vastcompressed" not in pins or input_pin(pins["vastcompressed"]) != vast:
        return ["Compression requires the reviewed VastCompressed pin"]
    return []



def tracked_extras(profile, server, pins):
    path = profile / EXTRAS_RECEIPT
    if path.is_symlink():
        raise ValueError("Refusing a redirected client extras receipt")
    if not path.exists():
        return {}
    if server:
        raise ValueError("Client extras are prohibited on the server")
    receipt = json.loads(path.read_bytes())
    valid_keys = {"schema", "mods", "unterminated_flags_sha256", "fps_corner_seeded", "fps_corner"}
    if (not isinstance(receipt, dict) or set(receipt) - valid_keys
            or type(receipt.get("schema")) is not int or receipt["schema"] != 1
            or not isinstance(receipt.get("mods"), dict) or not receipt["mods"]
            or "unterminated_flags_sha256" not in receipt
            or type(receipt.get("fps_corner_seeded", False)) is not bool
            or "fps_corner" in receipt and (not receipt.get("fps_corner_seeded")
                or type(receipt["fps_corner"]) is not int or receipt["fps_corner"] not in (2, 3))
            or receipt.get("fps_corner_seeded") and "fps_overlay" not in receipt["mods"]):
        raise ValueError("Invalid client extras receipt")
    original = receipt["unterminated_flags_sha256"]
    if original is not None and (not isinstance(original, str) or re.fullmatch("[0-9a-f]{64}", original) is None):
        raise ValueError("Invalid client extras flag receipt")
    for key, record in receipt["mods"].items():
        pin = pins.get(key)
        if pin is None or record != {field: pin[field] for field in ("file", "version", "sha256")}:
            raise ValueError(f"Client extras receipt differs from the pin for {key}")
    return {key: pins[key] for key in receipt["mods"]}


def check_hud(profile, lines, fps):
    """Compare the stored HUD choices with the current fresh client layout."""
    profile = profile.resolve()
    expected = read("configs/outlands-hud.json")
    files = {"chunkmap": "chunkmap-common.toml", "betterpingdisplay": "betterpingdisplay-client.toml"}
    data = profile / "horizon-mods/.horizon-mod-data"
    if fps:
        expected["fps_overlay"] = {"corner": 2}
    errors = []
    for mod, fields in expected.items():
        for key, wanted in fields.items():
            name = f"{mod}.{key}"
            try:
                if mod == "blockmeter":
                    matches = [line.split(":", 1)[1].strip() for line in lines
                               if line.strip().startswith(f"key.{name}:")]
                    if len(matches) != 1:
                        errors.append(f"Expected one binding for {name}")
                        continue
                    value = matches[0]
                else:
                    path = profile / "config" / files[mod] if mod in files else data / mod / key
                    if path.is_symlink() or path.resolve() != path.absolute():
                        raise ValueError("Redirected HUD path")
                    raw = path.read_text("utf-8-sig")
                    value = tomllib.loads(raw)[key] if mod in files else json.loads(raw)
                if type(value) is not type(wanted) or value != wanted:
                    errors.append(f"{name} differs from fresh default {json.dumps(wanted)}")
            except (FileNotFoundError, KeyError):
                errors.append(f"Missing HUD setting {name}")
            except (ValueError, OSError, RuntimeError, TypeError):
                errors.append(f"Unreadable HUD setting {name}")
    return errors


def check(profile, server=False, world="InfinityOutlandsPlus", native_jei=False, small_structures=False, *,
          require_defaults=False, hud=False, ae2_terminal=False, ae2_controls=False):
    if hud and server:
        raise ValueError("HUD settings apply to clients only")
    if not world or world in (".", "..") or any(c in world for c in "/\\:"):
        raise ValueError("Supply a world folder name only")
    pins = expected(server)
    mods = profile / "horizon-mods"
    if native_jei or "jei_horizon" in pins:
        viewer = runpy.run_path(str(ROOT / "tools/viewer-files.py"))
    if native_jei:
        viewer["check"](profile, True)
        del pins["jei_horizon"]
    extras_pins = read("pack/client-extras.json")["packages"]
    extras = tracked_extras(profile, server, extras_pins)
    archives = {pin["url"].split("/")[-1]: pin["sha256"] for pin in pins.values()}
    if "ae2_horizon" in pins:
        stock = pins["ae2_horizon"]
        filename = stock["url"].rsplit("/", 1)[-1]
        if (mods / filename).is_file():
            archives[filename], version = ae2_edition(mods, stock)
            if ae2_controls and version != stock["version"] + "+infinity.7":
                raise ValueError(f"Expected the AE2 controls trial (+infinity.7), found {version}")
            if ae2_terminal and archives[filename] == stock["sha256"]:
                raise ValueError("Expected the AE2 terminal patch, found registry AE2")
    select_tool_wear_pin(mods, pins, archives)
    select_miner_pair(mods, pins, archives, require_defaults)
    original_storage, active_storage = storage_pins(mods, pins, require_defaults=require_defaults)
    if active_storage != original_storage:
        del archives[original_storage["file"]]
        archives[active_storage["file"]] = active_storage["sha256"]
    for key in SHARED_PATCHES:
        original, active = shared_patch_pins(mods, pins, key, require_defaults)
        if active != original:
            del archives[original["file"]]
            archives[active["file"]] = active["sha256"]
    if "jei_horizon" in pins:
        editions = viewer["wasm_pins"](pins["jei_horizon"])
        active = viewer["active_pins"](mods, editions)
        if active and active[0] != editions[0]:
            del archives[editions[0]["file"]]
            archives[active[0]["file"]] = active[0]["sha256"]
    archives.update({pin["file"]: pin["sha256"] for pin in extras.values()})
    packs = (profile if server else profile / "saves") / world / "datapacks"
    wanted = world_pins()
    select_feature_pin(packs, wanted, require_defaults)
    if require_defaults or small_structures or has_small_structures(profile, server, world):
        pin = read("pack/supplements.json")["packs"]["small-structures"]
        wanted[SMALL_STRUCTURES] = pin["sha256"]
    lines = (profile / "horizon-mods.txt").read_text(encoding="utf-8-sig").splitlines()
    enabled = set(pins) | {COMPANION}
    compression_flags = [line.strip() for line in lines
                         if line.partition(":")[0].strip() == f"mod.{COMPACT}"]
    compact_installed = [name for name in COMPACT_FILES
                         if (mods / name).exists() or (mods / name).is_symlink()]
    overlay = packs / COMPRESSION_FILE
    errors = []
    if require_defaults or compression_flags or compact_installed or overlay.exists() or overlay.is_symlink():
        enabled.add(COMPACT)
        selected = COMPACT_FILE if require_defaults or not compact_installed else compact_installed[0]
        errors.extend(add_compression_pins(pins, archives, wanted, compact_file=selected))
        if len(compact_installed) > 1:
            errors.append("Two Compact Blocks archives found. Keep only one reviewed version.")
        if len(compression_flags) > 1:
            errors.append(f"Expected exactly one enabled compression setting {COMPACT}")
    errors.extend(audit_files(packs, wanted, ".zip"))
    if require_defaults and not server:
        for name in sorted(extras_pins.keys() - extras.keys()):
            errors.append(f"Missing default client extra {name}")
    companion = COMPANION + ".hmod"
    if not errors:
        worker = runpy.run_path(str(ROOT / "tools/world-registrations.py"))
        payload, _ = worker["prepare_reviewed"](packs, read("pack/world-packs.json"))
        archives[companion] = hashlib.sha256(payload).hexdigest()
    else:
        # Do not parse unverified packs to reconstruct the companion.
        archives[companion] = None
    add_quest_pins(mods, lines, archives, enabled, require_defaults)
    errors.extend(audit_files(mods, archives, ".hmod"))
    errors.extend(audit_flags(lines, enabled))
    # Reject untracked extra flags, including a disabled or malformed entry.
    extra_flags = {key: [] for key in extras_pins}
    for line in lines:
        key, _, value = line.strip().partition(":")
        name = key.strip().removeprefix("mod.")
        if key.strip().startswith("mod.") and name in extra_flags:
            extra_flags[name].append(value.strip())
    for name, values in extra_flags.items():
        if name in extras and values != ["true"]:
            errors.append(f"Expected exactly one enabled client extra setting {name}")
        elif name not in extras and values:
            errors.append(f"Unexpected client extra setting {name}")
    if hud:
        errors.extend(check_hud(profile, lines, "fps_overlay" in extras))
    return errors


def check_latest(profile, required=False):
    log = profile / "logs/latest.log"
    if not log.exists() and not log.is_symlink() and not required:
        print("No latest.log yet. Only files were checked. Run again after entering a world.")
        return 0
    if log.is_symlink() or not log.is_file():
        print("Expected a regular session log at", log)
        return 2
    try:
        if not log.stat().st_size:
            print("The latest session log is empty. Start a world before checking.")
            return 2
    except OSError as exc:
        print("Could not inspect latest.log", exc)
        return 2
    print("Checking the last recorded session. It may predate installation changes.")
    scan_log = runpy.run_path(str(ROOT / "tools/check-session.py"))["main"]
    return scan_log([str(log), "--kind", "trap", "--kind", "mod-load", "--kind", "error", "--kind", "notice"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile", type=Path)
    parser.add_argument("--server", action="store_true")
    parser.add_argument("--ae2-terminal", action="store_true", help="Require a reviewed AE2 terminal or controls patch")
    parser.add_argument("--ae2-controls", action="store_true", help="Require the current AE2 controls trial (+infinity.7)")
    parser.add_argument("--world", default="InfinityOutlandsPlus")
    parser.add_argument("--native-jei", action="store_true", help="Expect the reversible native viewer layout")
    parser.add_argument("--small-structures", action="store_true", help="Require Small Structures in the world ZIPs")
    parser.add_argument("--defaults", action="store_true", help="Require the Refined Storage, Chunk Map and GearBox WAILA patches, ten world ZIPs, "
                             "Expedition with the Core pair, Compact Blocks and all three extras on clients")
    parser.add_argument("--hud", action="store_true",
                        help="Compare client HUD choices with fresh defaults, including intentional customizations")
    logs = parser.add_mutually_exclusive_group()
    logs.add_argument("--files-only", action="store_true", help="Ignore the last recorded session")
    logs.add_argument("--last-session", action="store_true", help="Require logs/latest.log even on fresh profiles")
    args = parser.parse_args()
    try:
        errors = check(args.profile, args.server, args.world, args.native_jei, args.small_structures,
                       require_defaults=args.defaults, hud=args.hud, ae2_terminal=args.ae2_terminal,
                       ae2_controls=args.ae2_controls)
        pins = expected(args.server)
        original_storage, active_storage = storage_pins(
            args.profile / "horizon-mods", pins, require_defaults=args.defaults
        )
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.exit(2, str(exc) + "\n")
    if errors:
        parser.exit(1, "\n".join(errors) + "\n")
    if "ae2_horizon" in pins:
        stock = pins["ae2_horizon"]
        digest, version = ae2_edition(args.profile / "horizon-mods", stock)
        if digest == stock["sha256"]:
            print(f"Registry AE2 verified ({version}). Opening a busy CPU can stop AE2. See docs/outlands-terminal.md.")
        else:
            label = "Legacy AE2" if version.endswith("+infinity.6") else "AE2"
            print(f"{label} +{version.split('+', 1)[1]} verified ({version}). Match the host and all clients.")
    if args.hud:
        print("Client HUD matches fresh defaults.")
    if args.native_jei:
        print("WASM viewer parked. Use outlands-viewer.py --check for the native build receipt.")
    elif "jei_horizon" in pins:
        viewer = runpy.run_path(str(ROOT / "tools/viewer-files.py"))
        editions = viewer["wasm_pins"](pins["jei_horizon"])
        active = viewer["active_pins"](args.profile / "horizon-mods", editions)
        if active and active[0] == editions[0]:
            print("Original registry JEI verified. This version can time out on startup.")
        elif active:
            print(f'JEI {active[0]["version"]} with recipe batching verified.')
    packs = (args.profile if args.server else args.profile / "saves") / args.world / "datapacks"
    has_compression = (packs / COMPRESSION_FILE).is_file()
    zip_count = 8 + int(has_small_structures(args.profile, args.server, args.world)) + int(has_compression)
    print(f"{len(pins) - int(args.native_jei)} base packages, companion, enabled settings and {zip_count} world ZIPs match.")
    if active_storage is not None:
        edition = "original registry" if active_storage == original_storage else "reviewed patched"
        print(f'Refined Storage {active_storage["version"]} ({edition}) verified.')
        if active_storage == original_storage:
            print("Original storage lacks the Importer overflow fix. See docs/outlands-power.md.")
    if (args.profile / "horizon-mods" / EXPEDITION_FILE).is_file():
        print("Base Infinity Expedition matches.")
    if any((args.profile / "horizon-mods" / pin["file"]).is_file() for pin in OPTIONS["core_pins"](ROOT).values()):
        print("Infinity Core and its Expedition chapter match.")
        harvest = OPTIONS["HARVEST"]
        core = args.profile / "horizon-mods" / harvest["FILE"]
        if hashlib.sha256(core.read_bytes()).hexdigest() == harvest["SHA256"]:
            print("AE2 pickaxe repair verified. Match the host and all clients.")
        else:
            print("Original Core. Breaking a Charger, Crank or Growth Accelerator can lose it. See docs/outlands-drops.md.")
    if has_compression:
        print("Compact Blocks and its compression recipes match.")
    extras = tracked_extras(args.profile, args.server, read("pack/client-extras.json")["packages"])
    if extras:
        print(f"{len(extras)} tracked client extras match.")
    if not args.files_only:
        raise SystemExit(check_latest(args.profile, args.last_session))


if __name__ == "__main__":
    main()
