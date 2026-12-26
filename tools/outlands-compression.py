"""Add the reviewed Compact Blocks exchanges to a fresh full Outlands setup."""
import hashlib
import os
from pathlib import Path
import runpy

ROOT = Path(__file__).resolve().parents[1]
RECIPES = runpy.run_path(str(ROOT / "integrations/recipes/compact.py"))
LOCK = RECIPES["READ"]("pack/compression.json")
MOD = RECIPES["MOD"]
VAST = "vastcompressed"
OVERLAY = "zzz_infinity_compression.zip"


def preflight(cache):
    if (LOCK["overlay"]["file"] != OVERLAY or LOCK["materials"] != RECIPES["MATERIALS"]
            or LOCK["tiers"] != 3 or set(LOCK["inputs"]) != {MOD, VAST}):
        raise ValueError("Unexpected compression review")
    paths = []
    for key in (MOD, VAST):
        pin = RECIPES["CATALOG"][key]
        if LOCK["inputs"][key] != {k: pin[k] for k in ("version", "file", "sha256")}:
            raise ValueError(f"Compression pin differs from catalog for {key}")
        path = RECIPES["FRONTIER"]["BASE"]["registry_file"](key, pin, cache)
        if path.name != pin["file"]:
            raise ValueError(f"Unexpected {key} filename")
        paths.append(path)
    payload, incoming = RECIPES["prepare"](*paths, with_valor=False)
    if hashlib.sha256(payload).hexdigest() != LOCK["overlay"]["sha256"]:
        raise ValueError("Compression ZIP differs from review")
    return payload, incoming


def stage(profile, payload, *, server=False, world="InfinityOutlandsPlus"):
    if not world or world in (".", "..") or Path(world).name != world:
        raise ValueError("Use one world directory name")
    mods = profile / "horizon-mods"
    base = profile if server else profile / "saves"
    world_dir = base / world
    packs = world_dir / "datapacks"
    flags = profile / "horizon-mods.txt"
    if (any(p.is_symlink() or not p.is_dir() or p.resolve() != Path(os.path.abspath(p))
            for p in (mods, base, world_dir, packs)) or flags.is_symlink() or not flags.is_file()
            or (world_dir / "level.dat").exists()):
        raise ValueError("Expected a fresh, local Outlands world")
    overlay, incoming = payload
    if hashlib.sha256(overlay).hexdigest() != LOCK["overlay"]["sha256"]:
        raise ValueError("Compression ZIP differs from review")
    original = flags.read_bytes()
    keys = [line.split(":", 1)[0].strip() for line in original.decode("utf-8-sig").splitlines()]
    if ("mod." + MOD in keys or keys.count("mod." + VAST) != 1
            or b"mod.vastcompressed:true" not in original.splitlines()):
        raise ValueError("Expected VastCompressed enabled once and no Compact Blocks flag")
    vast = mods / LOCK["inputs"][VAST]["file"]
    target = mods / LOCK["inputs"][MOD]["file"]
    output = packs / OVERLAY
    for dest in (target, output):
        if dest.is_symlink() or dest.exists():
            raise ValueError(f"Already installed: {dest.name}")
    if (vast.is_symlink() or not vast.is_file()
            or hashlib.sha256(vast.read_bytes()).hexdigest() != LOCK["inputs"][VAST]["sha256"]):
        raise ValueError("Unexpected installed VastCompressed archive")
    compact = incoming.path.read_bytes()
    if incoming.id != MOD or hashlib.sha256(compact).hexdigest() != LOCK["inputs"][MOD]["sha256"]:
        raise ValueError("Compact Blocks archive changed after preflight")
    expand = RECIPES["EXPAND"]
    expand["verify_side"](expand["base_packages"](profile), [incoming])
    created = []
    try:
        for dest, content in ((target, compact), (output, overlay)):
            with dest.open("xb") as stream:
                created.append(dest)
                stream.write(content)
        with flags.open("ab") as stream:
            if not original.endswith(b"\n"):
                stream.write(b"\n")
            stream.write(b"mod.compact_blocks:true\n")
    except OSError:
        for path in created:
            path.unlink(missing_ok=True)
        if flags.read_bytes() != original:
            flags.write_bytes(original)
        raise
    print(f"Added Compact Blocks and 102 stonecutter exchanges. {len(list(packs.glob('*.zip')))} world ZIPs in total.")


def verify_release(cache):
    """Replay the recipe checks against the pinned releases without a launcher."""
    checker = runpy.run_path(str(ROOT / "tools/check-outlands.py"))
    extras = runpy.run_path(str(ROOT / "tools/stage-client-extras.py"))
    expand = RECIPES["EXPAND"]
    _, incoming = preflight(cache)
    pins = checker["expected"]()
    server = checker["expected"](True)
    archive = RECIPES["FRONTIER"]["BASE"]["registry_file"]
    shared = {}
    for key, pin in pins.items():
        path = archive(key, pin, cache)
        package = expand["inspect"](path)
        if package.id != key or package.manifest["version"] != pin["version"]:
            raise ValueError(f"Unexpected Outlands package identity for {key}")
        shared[key] = package
    options = checker["OPTIONS"]
    options["read_expedition"](ROOT)
    expedition = expand["inspect"](ROOT / "progression/build" / options["EXPEDITION_FILE"])
    client_only = extras["verify_additions"](cache, extras["read_lock"]())
    expand["verify_side"]([shared[key] for key in server] + [expedition], [incoming])
    expand["verify_side"](list(shared.values()) + [expedition] + client_only, [incoming])
    print("Compression recipes match both Outlands package sets.")


if __name__ == "__main__":
    verify_release(Path(os.getenv("INFINITY_CACHE", ROOT / ".cache")))
