"""Build the private Max drawer trial using the verified Quest Atlas mod cache."""

import argparse
from copy import copy
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import runpy
import tomllib
from zipfile import ZipFile


HERE = Path(__file__).resolve().parent
IMPORT = runpy.run_path(str(HERE / "max_import.py"))
TAB = IMPORT["TAB"]
PACK = TAB["PACK_ID"]
MANIFEST = "horizon-modpack.toml"
LAYER = TAB["ATLAS_OVERLAY"]
VERSION = "0.1.0-experimental.119.8.27"
SUMMARY = (f"Max {VERSION.removeprefix('0.1.0-experimental.')} · Press J for the Quest Atlas. "
           "Choose the Dec 28 Nightly a397cae and review the 33 native mods before building.")
CHANGELOG = "Restore 39 Functional Storage icons, including the Simple Compacting Drawer in Jade."


def digest(data):
    return sha256(data).hexdigest()


def pack_bytes(parent, layer):
    base = TAB["metadata"]("quest-atlas")
    if digest(parent) != base["sha256"]:
        raise ValueError("Expected the exact Max Quest Atlas pack")
    with ZipFile(BytesIO(layer)) as overlay:
        names = overlay.namelist()
        if len(names) != len(set(names)) or overlay.testzip() is not None:
            raise ValueError("Invalid drawer overlay ZIP")
    buffer = BytesIO()
    with ZipFile(BytesIO(parent)) as old, ZipFile(buffer, "w") as new:
        new.comment = old.comment
        manifest = old.read(MANIFEST)
        token = f'version = "{base["version"]}"'.encode()
        if manifest.count(token) != 1 or old.read(LAYER) == layer:
            raise ValueError("Expected one pack version and a different drawer overlay")
        updated = manifest.replace(token, f'version = "{VERSION}"'.encode(), 1)
        expected = tomllib.loads(manifest.decode()) | {"version": VERSION}
        if tomllib.loads(updated.decode()) != expected or len(expected["mods"]) != 119:
            raise ValueError("Pack requirements changed")
        replacements = {MANIFEST: updated, LAYER: layer}
        for entry in old.infolist():
            data = replacements[entry.filename] if entry.filename in replacements else old.read(entry)
            new.writestr(copy(entry), data)
    result = buffer.getvalue()
    with ZipFile(BytesIO(parent)) as old, ZipFile(BytesIO(result)) as new:
        if new.namelist() != old.namelist() or new.testzip() is not None:
            raise ValueError("Invalid drawer pack ZIP")
        if {name for name in old.namelist() if old.read(name) != new.read(name)} != replacements.keys():
            raise ValueError("Unexpected pack member changes")
    return result


def replace_pack(index, path, data):
    base = TAB["metadata"]("quest-atlas")
    project, = (row for row in index["projects"] if row["id"] == PACK)
    original, = project["versions"]
    if (project["kind"] != "modpack" or original["version"] != base["version"]
            or original["file"]["sha256"] != base["sha256"] or "signature" in original["file"]):
        raise ValueError("Expected the private Max Quest Atlas catalog entry")
    # Launcher search shows the project summary even when the release row has changed.
    project["summary"] = SUMMARY
    project["versions"] = [dict(
        original, version=VERSION, changelog=CHANGELOG,
        file=dict(name=path.name, sha256=digest(data), size=len(data), url=path.as_uri()),
    )]
    return index


def build(base, layer_path, snapshot, output):
    lock = TAB["drawer_trial"]()
    source = base.resolve(strict=True)
    output = output.resolve()
    if output.exists():
        raise ValueError("Output directory must be new")
    layer = layer_path.read_bytes()
    if digest(layer) != lock["layer_sha256"]:
        raise ValueError("Drawer overlay differs from its reviewed digest")
    local = json.loads((source / "catalog.json").read_bytes())
    editions = json.loads((source / "editions.json").read_bytes())
    provenance = runpy.run_path(str(HERE / "max_catalog.py"))
    public = provenance["verified_snapshot"](snapshot, "drawers")
    pack, parent = IMPORT["preflight"](local, "quest-atlas")
    if pack["sha256"] != lock["parent_sha256"]:
        raise ValueError("Catalog pack differs from the reviewed parent")
    data = pack_bytes(parent, layer)
    if digest(data) != lock["sha256"]:
        raise ValueError("Drawer pack differs from its reviewed digest")
    path = output / f"{PACK}-{VERSION}.hpack"
    local = replace_pack(local, path, data)
    editions = replace_pack(editions, path, data)
    official = provenance["review"](public, editions, "drawers", cached=True)
    output.mkdir()
    path.write_bytes(data)
    IMPORT["preflight"](editions, "drawers")
    for name, index in (("catalog.json", local), ("editions.json", editions)):
        IMPORT["write_json"](output / name, index)
    receipt = dict(version=VERSION, pack_sha256=digest(data), layer_sha256=digest(layer),
                   parent_sha256=lock["parent_sha256"], unchanged_pins=119,
                   public_matches=len(official), public_signatures=sum(bool(f.get("signature")) for f in official.values()))
    IMPORT["write_json"](output / "receipt.json", receipt)
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path, help="Private Quest Atlas directory containing both catalogs")
    parser.add_argument("layer", type=Path, help="Reviewed drawer resource ZIP")
    parser.add_argument("snapshot", type=Path, help="Reviewed public provenance index")
    parser.add_argument("output", type=Path, help="New private catalog directory")
    args = parser.parse_args()
    try:
        receipt = build(args.base, args.layer, args.snapshot, args.output)
    except (OSError, KeyError, TypeError, ValueError) as error:
        parser.error(str(error))
    print(json.dumps(receipt, indent=2))


if __name__ == "__main__":
    main()
