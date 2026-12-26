"""Plan shared Outlands client extras and HUD defaults for Workshop offline."""

import hashlib
import json
import os
from pathlib import Path
import runpy
import tomllib
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
EXTRAS = runpy.run_path(str(ROOT / "tools/stage-client-extras.py"))
FRONTIER = EXTRAS["FRONTIER"]
EXPAND = EXTRAS["EXPAND"]
TRACKED_EXTRAS = runpy.run_path(str(ROOT / "tools/check-outlands.py"))["tracked_extras"]
CONFIGS = ROOT / "configs"
MAP_FILE = "chunkmap-common.toml"
PING_FILE = "betterpingdisplay-client.toml"


def local_path(path):
    if path.is_symlink() or path.resolve() != Path(os.path.abspath(path)):
        raise ValueError(f"Refusing redirected path: {path}")
    return path


def verified_sdk(cache, name, pin):
    path = local_path(cache / f'sdk-{FRONTIER["BUILD"]}-{name}')
    body = path.read_bytes()
    if len(body) != pin["size"] or hashlib.sha256(body).hexdigest() != pin["sha256"]:
        raise ValueError(f"Cached SDK {name} differs from the reviewed pin")
    return json.loads(body)


def verified_additions(cache, pins):
    """Use the existing validators without their network and cache-write paths."""
    read = FRONTIER["BASE"]["read"]
    registry = read("database/horizon-ports.json")
    sdk_pins = read("pack/frontier.json")["sdk_files"]
    calls = verified_sdk(cache, "calls.json", sdk_pins["calls.json"])["loads"]
    surface = verified_sdk(cache, "surface.json", sdk_pins["surface.json"])
    compatible = {FRONTIER["BUILD"], *(calls["sdks"] if calls["unused_calls"] else [])}
    hashes = dict(FRONTIER["surface_hashes"](surface))
    additions = []
    for mod_id, pin in pins.items():
        FRONTIER["check_registry"](mod_id, pin, registry[mod_id])
        if (pin["kind"], pin["side"], pin["file"]) != ("wasm", "client", EXPAND["download_name"](pin["url"])):
            raise ValueError(f"Unexpected client extra pin for {mod_id}")
        path = local_path(cache / pin["file"])
        package = FRONTIER["check_archive"](mod_id, pin, path)
        with ZipFile(path) as archive:
            usage = archive.read("uses.json")
        if hashlib.sha256(usage).hexdigest() != pin["uses_sha256"]:
            raise ValueError(f"Client extra SDK usage differs for {mod_id}")
        FRONTIER["check_sdk"](mod_id, json.loads(usage), pin["sdk"], compatible, hashes)
        additions.append(package)
    return additions


def read_optional(path):
    local_path(path)
    return path.read_bytes() if path.exists() else None


def seed(plan, path, value):
    if read_optional(path) is None:
        plan[path] = value


def toml_defaults(filename, values):
    original = (CONFIGS / "defaults" / filename).read_text("utf-8").splitlines(keepends=True)
    for key, value in values.items():
        index, = (i for i, line in enumerate(original) if line.startswith(key + " = "))
        original[index] = f"{key} = {json.dumps(value)}\n"
    result = "".join(original)
    if any(tomllib.loads(result)[key] != value for key, value in values.items()):
        raise ValueError(f"Unexpected common HUD defaults in {filename}")
    return result.encode()


def hud_plan(client, enabled, flags, plan):
    hud = json.loads((CONFIGS / "outlands-hud.json").read_bytes())
    cfg = client / "config"
    data = client / "horizon-mods/.horizon-mod-data"
    map_on = enabled.get("chunkmap")
    if map_on:
        seed(plan, cfg / MAP_FILE, toml_defaults(MAP_FILE, hud["chunkmap"]))
    if enabled.get("betterpingdisplay"):
        seed(plan, cfg / PING_FILE, toml_defaults(PING_FILE, hud["betterpingdisplay"]))
    if enabled.get("gearbox_waila"):
        seed(plan, data / "gearbox_waila/offset_y", str(hud["gearbox_waila"]["offset_y"]).encode())
    if enabled.get("inventory_hud_next"):
        settings = hud["inventory_hud_next"]
        keys = settings.keys() if map_on else ("inv_offset_y",)
        for key in keys:
            seed(plan, data / "inventory_hud_next" / key, json.dumps(settings[key]).encode())
    if enabled.get("totemcounter"):
        x, y = (data / "totemcounter" / key for key in ("x", "y"))
        if read_optional(x) is None and read_optional(y) is None:
            plan[x] = str(hud["totemcounter"]["x"]).encode()
            plan[y] = str(hud["totemcounter"]["y"]).encode()
    if map_on and enabled.get("blockmeter"):
        options = read_optional(client / "options.txt") or b""
        binding = hud["blockmeter"]["toggle"]
        try:
            keys = flags.decode("utf-8-sig").splitlines() + options.decode("utf-8-sig").splitlines()
        except UnicodeError:
            return b""
        for line in keys:
            key, _, value = line.strip().partition(":")
            if key == "key.blockmeter.toggle" or (key.startswith("key") and binding in value):
                return b""
        return f"key.blockmeter.toggle:{binding}\n".encode()
    return b""


def fps_plan(client, enabled, managed, plan):
    if not enabled.get("chunkmap"):
        return
    corner = client / "horizon-mods/.horizon-mod-data/fps_overlay/corner"
    if read_optional(corner) is not None:
        return
    legacy = read_optional(client / "horizon-extras.txt") or b""
    map_config = client / "config" / MAP_FILE
    try:
        if any(line.partition(":")[0].strip() == "fpsCorner" for line in legacy.decode("utf-8-sig").splitlines()):
            return
        body = plan[map_config] if map_config in plan else read_optional(map_config)
        position = tomllib.loads((body or b"").decode("utf-8-sig")).get("minimap_position")
    except (UnicodeError, tomllib.TOMLDecodeError):
        return
    if isinstance(position, str) and position in EXTRAS["FPS_CORNERS"]:
        value = EXTRAS["FPS_CORNERS"][position]
        plan[corner] = str(value).encode()
        managed.update(fps_corner_seeded=True, fps_corner=value)


def preflight(client: Path, cache: Path) -> dict[Path, bytes | Path]:
    """Plan writes and archive hard links. Apply separately in a stopped client."""
    client, cache = local_path(client.absolute()), local_path(cache.absolute())
    mods = local_path(client / "horizon-mods")
    flags_path = local_path(client / "horizon-mods.txt")
    receipt_path = client / EXTRAS["RECEIPT"]
    if local_path(client / "server.toml").exists() or not mods.is_dir() or not flags_path.is_file():
        raise ValueError("Supply a staged Workshop client directory")
    for path in mods.glob("*.hmod"):
        local_path(path)
    before, enabled = EXTRAS["HARVEST"]["read_flags"](flags_path)
    pins = EXTRAS["read_lock"]()
    for line in before.decode("utf-8-sig").splitlines():
        key, _, value = line.strip().partition(":")
        if key.strip().startswith("mod.") and key.strip()[4:] in pins and (
            key.strip() != key or value not in ("true", "false")
        ):
            raise ValueError(f"Malformed client extra setting for {key.strip()}")
    existing = EXPAND["base_packages"](client)
    if not any(package.manifest.get("side") == "client" for package in existing):
        raise ValueError("Expected client-side packages in the staged Workshop client")
    installed = {package.id: package for package in existing}
    if len(installed) != len(existing):
        raise ValueError("Duplicate mod ID in Workshop client staging")
    filenames = {path.name.casefold() for path in mods.iterdir()}
    receipt_bytes = read_optional(receipt_path)
    managed = json.loads(receipt_bytes) if receipt_bytes is not None else {
        "schema": 1, "mods": {}, "unterminated_flags_sha256": None,
    }
    if receipt_bytes is not None:
        TRACKED_EXTRAS(client, False, pins)
    needed = {}
    for key, pin in pins.items():
        if key in installed:
            path = installed[key].path
            if path.name != pin["file"] or hashlib.sha256(path.read_bytes()).hexdigest() != pin["sha256"]:
                raise ValueError(f"Unexpected installed client extra {key}")
            continue
        if key in enabled or key in managed["mods"] or pin["file"].casefold() in filenames:
            raise ValueError(f"Client extra setting or archive already exists for {key}")
        needed[key] = pin
    additions = verified_additions(cache, needed) if needed else []
    EXPAND["verify_side"]([package for package in existing
                           if package.manifest["side"] != "server" and enabled.get(package.id, True)], additions)
    plan: dict[Path, bytes | Path] = {}
    for package in additions:
        if package.path.stat().st_dev != mods.stat().st_dev:
            raise ValueError("Client extras cache and profile must be on the same drive for hard links")
        plan[mods / package.path.name] = package.path
        managed["mods"][package.id] = EXTRAS["fingerprint"](pins[package.id])
    extras_flags = "".join(f"mod.{key}:true\n" for key in needed).encode()
    hud_flags = hud_plan(client, enabled, before, plan)
    appended = hud_flags + extras_flags
    if appended:
        if before and not before.endswith(b"\n"):
            if extras_flags and not hud_flags:
                managed["unterminated_flags_sha256"] = hashlib.sha256(before).hexdigest()
            appended = b"\n" + appended
        plan[flags_path] = before + appended
    if EXTRAS["FPS_ID"] in needed:
        fps_plan(client, enabled, managed, plan)
    if additions:
        plan[receipt_path] = (json.dumps(managed, indent=2, sort_keys=True) + "\n").encode()
    return plan
