"""Install the reviewed Valor Core recipe in the private Workshop Vast Star pair."""

import hashlib
import json
from pathlib import Path
import runpy
import tempfile
from zipfile import ZIP_STORED, ZipFile, ZipInfo


ROOT = Path(__file__).resolve().parents[1]
COMPACT = runpy.run_path(str(ROOT / "integrations/recipes/compact.py"))
ALIGN = runpy.run_path(str(ROOT / "tools/align-ores.py"))
MEMBERS = runpy.run_path(str(ROOT / "tools/audit-native.py"))["archive_members"]
VALOR_PATH = COMPACT["VALOR_PATH"]


def locked(path, pin):
    if (path.is_symlink() or path.resolve() != path or not path.is_file()
            or hashlib.sha256(path.read_bytes()).hexdigest() != pin):
        raise ValueError(f"Expected the reviewed Workshop input: {path.name}")


def world_recipe(world, pin):
    if not world.is_dir() or world.resolve() != world or {path.name for path in world.iterdir()} != {"datapacks"}:
        raise ValueError("Expected an uninitialized Workshop world")
    source = world / "datapacks" / COMPACT["NAME"]
    locked(source, pin)
    with ZipFile(source) as archive:
        if VALOR_PATH not in set(MEMBERS(archive)):
            raise ValueError("Missing reviewed Valor Core recipe from the Workshop overlay")
        recipe = archive.read(VALOR_PATH)
    canonical = json.dumps(COMPACT["VALOR"], sort_keys=True).encode()
    if recipe != canonical:
        raise ValueError("Workshop Valor Core recipe differs from the canonical replacement")
    return recipe


def repack(stock, destination, replacement):
    with ZipFile(stock) as original:
        names = sorted(original.namelist())
        files = set(MEMBERS(original))
        if (len(names) != 76 or len({name.casefold() for name in names}) != len(names)
                or not {"LICENSE", "horizon-mod.toml", VALOR_PATH}.issubset(files)):
            raise ValueError("Unexpected members in the reviewed Vast Star archive")
        with ZipFile(destination, "x", compression=ZIP_STORED) as output:
            for name in names:
                entry = ZipInfo(name)
                entry.create_system = 0
                output.writestr(entry, replacement if name == VALOR_PATH else original.read(name))


def materialize(trial: Path) -> str:
    """Replace only the two unpublished Vast Star copies and return their new SHA-256."""
    trial = trial.absolute()
    world = COMPACT["COMBINED"]["WORLD"]
    stock = COMPACT["CATALOG"]["vaststar"]
    overlay = COMPACT["READ"]("tests/late-crafts.json")["world_overlay_sha256"]
    recipe = world_recipe(trial / "server" / world, overlay)
    if world_recipe(trial / "client" / "saves" / world, overlay) != recipe:
        raise ValueError("Workshop worlds use different Valor Core recipes")
    originals = {side: trial / side / "horizon-mods" / stock["file"] for side in ("client", "server")}
    for path in originals.values():
        locked(path, stock["sha256"])
    scratch = Path(tempfile.mkdtemp(prefix=".valor-", dir=trial))
    artifact = scratch / stock["file"]
    try:
        repack(originals["server"], artifact, recipe)
        digest = hashlib.sha256(artifact.read_bytes()).hexdigest()
        ALIGN["replace_pair"]([(side, path, artifact, stock["sha256"]) for side, path in originals.items()], scratch)
    finally:
        if not any(scratch.glob("*.original")):
            artifact.unlink(missing_ok=True)
            scratch.rmdir()
    return digest
