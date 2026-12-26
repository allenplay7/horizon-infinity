"""Build the local Workshop feature overlay with verified Outlands drop repairs."""

import io
import json
from pathlib import Path
import runpy
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo


ROOT = Path(__file__).resolve().parents[1]
WORLD = runpy.run_path(str(ROOT / "tools/outlands-world.py"))
MEMBERS = runpy.run_path(str(ROOT / "tools/audit-native.py"))["archive_members"]
REPAIRS = runpy.run_path(str(ROOT / "integrations/features/self_drops.py"))["repairs"]
STORAGE = "refined_storage_horizon"


def read(name):
    return json.loads((ROOT / "pack" / name).read_bytes())


def verified_editions(home):
    mods = home / "horizon-mods"
    if not mods.is_dir() or mods.is_symlink():
        raise ValueError("Expected an ordinary Workshop horizon-mods directory")
    certus = {}
    sources = WORLD["patch_certus"](certus, mods)
    miner = read("miner-inventory.json")["infinity_nexus_miner"]
    alternate = (mods / miner["file"] if sources["infinity_nexus_miner"].name != miner["file"]
                 else mods / miner["source"]["file"])
    if alternate.exists() or alternate.is_symlink():
        raise ValueError("Two Infinity Nexus Miner archives found")
    stock = read("expansion.lock.json")["mods"][STORAGE]
    patched = read("miner-power.json")
    active = [(mods / pin["file"], pin) for pin in (stock, patched)
              if (mods / pin["file"]).exists() or (mods / pin["file"]).is_symlink()]
    if len(active) != 1:
        raise ValueError("Expected exactly one reviewed Refined Storage archive per Workshop profile")
    path, pin = active[0]
    WORLD["FEATURES"]["HELPER_CHECK"](path, STORAGE, pin)
    sources[STORAGE] = path
    return sources, certus, pin is patched


def reject_other_claims(client, server, source, sources, claims, native_source=None):
    archive_inputs = {path for home in (client, server) for path in (home / "horizon-mods").glob("*.hmod")}
    if source.parent.name == "datapacks":
        client_packs = client / "saves" / source.parent.parent.name / "datapacks"
        archive_inputs.update(source.parent.glob("*.zip"))
        archive_inputs.update(client_packs.glob("*.zip"))
        mirror = client_packs / source.name
        if mirror.is_file() and not mirror.is_symlink() and mirror.read_bytes() == source.read_bytes():
            archive_inputs.discard(mirror)
    for path in sorted(archive_inputs - (sources | {source})):
        if path.is_symlink():
            raise ValueError(f"Redirected Workshop package: {path.name}")
        with ZipFile(path) as archive:
            overlap = claims.intersection(name.casefold() for name in MEMBERS(archive))
        if overlap:
            raise ValueError(f"Competing data in {path.name}: {min(overlap)}")
    roots = {folder / "native-source" for home in (client, server) for folder in (home, home.parent)}
    if native_source is not None:
        roots.add(native_source)
    for root in sorted(roots):
        if root.is_symlink():
            raise ValueError("Redirected Workshop native-source directory")
        for package in root.glob("*"):
            if not (package / "horizon-mod.toml").is_file():
                continue
            for name in claims:
                member = package / name
                if member.exists() or member.is_symlink():
                    raise ValueError(f"Competing native data in {package.name}: {name}")


def build(client: Path, server: Path, source: Path, *, planned_storage: bool = False, native_source: Path | None = None) -> bytes:
    """Return repaired ZIP bytes. Planned mode requires caller-verified patched RS replacements."""
    if source.is_symlink():
        raise ValueError("Redirected Workshop feature ZIP")
    client_sources, client_certus, client_patched = verified_editions(client)
    server_sources, server_certus, server_patched = verified_editions(server)
    if (client_patched != server_patched or client_certus != server_certus
            or any(client_sources[key].name != path.name for key, path in server_sources.items())):
        raise ValueError("Workshop profiles must use matching drop-repair inputs")
    if not server_patched and not planned_storage:
        raise ValueError("Install verified patched Refined Storage on both profiles before applying these drops")
    additions = REPAIRS(server_sources)
    additions.update({name: (json.dumps(row, indent=2, sort_keys=True) + "\n").encode("utf-8")
                      for name, row in server_certus.items()})
    reject_other_claims(client, server, source, set(client_sources.values()) | set(server_sources.values()),
                        {name.casefold() for name in additions}, native_source)
    old = source.read_bytes()
    merged = io.BytesIO()
    with ZipFile(io.BytesIO(old)) as original:
        names = set(MEMBERS(original))
        if not isinstance(json.loads(original.read("pack.mcmeta")).get("pack"), dict):
            raise ValueError("Expected a Workshop datapack metadata document")
        existing = {name.casefold(): name for name in names}
        for name in sorted(additions):
            if name.casefold() in existing:
                if (name not in names or json.loads(original.read(name)) != json.loads(additions[name])):
                    raise ValueError(f"Feature ZIP already contains conflicting data: {name}")
        with ZipFile(merged, "w") as output:
            output.comment = original.comment
            for member in original.infolist():
                output.writestr(member, original.read(member))
            if additions.keys() <= names:
                return old
            for name in sorted(additions.keys() - names):
                entry = ZipInfo(name)
                entry.create_system = 0
                output.writestr(entry, additions[name], compress_type=ZIP_DEFLATED)
    return merged.getvalue()
