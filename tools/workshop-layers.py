"""Move the original custom sprite sources into a client pack before native build."""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import runpy
from zipfile import ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
CHECK = runpy.run_path(str(ROOT / "tools/check-workshop-atlases.py"))
NAME = "infinity-layers.zip"


def render(*, crystalite=False, cinnamon=False):
    # Keep native sprite callbacks, masks and override handling. Only the atlas
    # declarations are client-only. No textures are copied into this ZIP.
    files = {"pack.mcmeta": {"pack": {"description": "Infinity | Workshop layered textures",
                                      "min_format": [104, 0], "max_format": [104, 0]}}}
    for atlas in ("blocks", "items"):
        sources = [{"type": f"{mod}:layers"} for mod, (atlases, _, _) in CHECK["EXPECTED"].items()
                   if atlas in atlases]
        files[f"assets/minecraft/atlases/{atlas}.json"] = {"sources": sources}
    if crystalite:
        # All six directional block states and the cluster template belong to Regions.
        files[CHECK["CRYSTALITE"]] = CHECK["CRYSTAL_MODEL"]
    if cinnamon:
        if not crystalite:
            raise ValueError("Cinnamon requires the Workshop Crystalite layer")
        files[CHECK["CINNAMON"]] = CHECK["CINNAMON_MODEL"]
    data = BytesIO()
    with ZipFile(data, "w") as output:
        for name, document in files.items():
            info = ZipInfo(name)
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            output.writestr(info, json.dumps(document, sort_keys=True, separators=(",", ":")).encode())
    return data.getvalue()


def relocate(source, folder, sources, source_hash, original, pin):
    """Only called inside the unpublished staging directory, after source validation."""
    check, _ = CHECK["inspect_sources"](source)
    if set(check) != set(pin["native"]) or any(sources[key] != original[key] for key in check):
        raise ValueError("Unexpected original Workshop atlas source")
    if "expandeddelight" in pin and pin["expandeddelight"] != pin["native"]["expandeddelight"]:
        raise ValueError("Review the cinnamon sapling model for this Expanded Delight version")
    data = render(crystalite="regions_unexplored" in pin, cinnamon="expandeddelight" in pin)
    if sha256(data).hexdigest() != pin["resource_sha256"]:
        raise ValueError("Workshop layer resource pack differs from pin")
    with (folder / NAME).open("xb") as f:
        f.write(data)
    for key, (atlases, _, _) in CHECK["EXPECTED"].items():
        for atlas in atlases:
            # Unlink the staged reference, never change a shared input in place.
            (source / key / "assets/minecraft/atlases" / (atlas + ".json")).unlink()
        sources[key] = source_hash(source / key)
        if sources[key] != pin["native"][key]:
            raise ValueError(f"Unexpected relocated atlas source for {key}")
