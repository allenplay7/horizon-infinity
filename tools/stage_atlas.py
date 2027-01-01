"""Stage the Atlas source over the verified World Registrations payload."""
import argparse
import json
from pathlib import Path, PurePosixPath
import re
import shutil
from tempfile import TemporaryDirectory
import tomllib
from zipfile import BadZipFile, ZipFile

from build_atlas_game import render
from check_atlas_advancements import MAX_SHA256, MAX_VERSION, sha256
from functional_drawer_models import FORMAT, NAMESPACE, VERSION as DRAWER_VERSION, declarations


SOURCE = Path(__file__).resolve().parents[1] / "progression" / "game"
PACK_ID = "horizon_infinity_max"
MOD_ID = "infinity_local_world_registrations"
BASE_VERSION = "0.1.8"
SOURCE_FILES = ("Cargo.toml", "Cargo.lock", "src/lib.rs", "src/world.rs")
MANIFEST = "horizon-mod.toml"
LEGACY_VERSION = "0.1.9"
MEKANISM_STAGE_VERSION = "0.1.11"
AE2_STAGE_VERSION = "0.1.12"
TRAIL_STAGE_VERSION = "0.1.13"
RITUAL_STAGE_VERSION = "0.1.15"
COOP_STAGE_VERSION = "0.1.16"
# The earlier versions share these lines. Keep their source bytes reproducible
# when staging from the current in-game guide.
PRE_COOP = {
    "chapter_title": '    draw.text("Chapter route", [x + 8.0, y + 6.0], INK, false);\n',
    "chapter_count": (
        "    let scale = (w - 88.0).max(45.0) / count_width;\n"
        "    let scale = scale.min(0.9);\n"
        "    draw.text_scaled(&count, [x + w - count_width * scale - 7.0, y + 6.0], TEAL, false, scale);\n"
    ),
    "caster": (
        '        "Put one ingot in each outer bowl.",\n'
        '        "Bind a fresh Foliot book with the Dictionary.",\n'
        '        "Use it on the golden bowl. Wait about 40s.",\n'
    ),
}
COOP_BLOCK = re.compile(
    r"^[ \t]*// ATLAS_COOP_BEGIN (\w+)\n(.*?)^[ \t]*// ATLAS_COOP_END\n",
    re.MULTILINE | re.DOTALL,
)
TRAIL_SOURCE = "src/trail.rs"
RITUAL_SOURCE = "src/ritual.rs"
TRAIL_BLOCK = re.compile(
    r"^[ \t]*// ATLAS_TRAIL_BEGIN\n(.*?)^[ \t]*// ATLAS_TRAIL_END\n",
    re.MULTILINE | re.DOTALL,
)
RITUAL_BLOCK = re.compile(
    r"^[ \t]*// ATLAS_RITUAL_BEGIN\n(.*?)^[ \t]*// ATLAS_RITUAL_END\n",
    re.MULTILINE | re.DOTALL,
)
DRAWER_PACK = f"assets/{MOD_ID}/resourcepacks/drawers"
DRAWER_TITLE = "Max Functional Storage drawer models"
POWAH_LOOT_PACK = f"data/{MOD_ID}/datapacks/powah_ore_loot"


def verify_parent(pack, baseline):
    if sha256(pack) != MAX_SHA256:
        raise ValueError(f"Expected the Max {MAX_VERSION} pack archive")
    with ZipFile(pack) as archive:
        manifest = tomllib.loads(archive.read("horizon-modpack.toml").decode("utf-8"))
    if manifest["id"] != PACK_ID or manifest["version"] != MAX_VERSION:
        raise ValueError(f"Expected the {PACK_ID} {MAX_VERSION} manifest")
    pins = [mod for mod in manifest["mods"] if mod["id"] == MOD_ID]
    if len(pins) != 1 or pins[0]["version"] != BASE_VERSION or pins[0]["sha256"] != sha256(baseline):
        raise ValueError(f"The Max parent requires its pinned {MOD_ID} {BASE_VERSION} archive")
    return manifest["mods"]


def source_manifest(original, version):
    previous = tomllib.loads(original)
    if previous["id"] != MOD_ID or previous["version"] != BASE_VERSION or "wasm" not in previous:
        raise ValueError(f"Expected the built {MOD_ID} {BASE_VERSION} manifest")
    text, separator, _ = original.partition("\n[wasm]\n")
    if not separator:
        raise ValueError("Expected the build metadata after the source manifest")
    updated, count = re.subn(
        rf'^version = "{re.escape(BASE_VERSION)}"$',
        f'version = "{version}"',
        text,
        count=1,
        flags=re.MULTILINE,
    )
    expected = {key: value for key, value in previous.items() if key != "wasm"}
    expected["version"] = version
    if count != 1 or tomllib.loads(updated) != expected:
        raise ValueError("Staging changed unexpected World Registrations manifest fields")
    return updated.rstrip() + "\n"


def copy_payload(archive, destination):
    copied = set()
    for member in archive.infolist():
        name = member.filename
        if member.is_dir() or not name.startswith(("data/", "assets/")):
            continue
        parts = PurePosixPath(name).parts
        if ".." in parts or "\\" in name or ":" in name or name in copied:
            raise ValueError(f"Unsafe or duplicate World Registrations entry: {name}")
        output = destination.joinpath(*parts)
        output.parent.mkdir(parents=True, exist_ok=True)
        with archive.open(member) as source, output.open("xb") as target:
            shutil.copyfileobj(source, target)
        copied.add(name)
    return len(copied)


def source_bytes(path, source_version, stage_version, *, drawers, trail=False, ritual=False):
    text = (SOURCE / path).read_text(encoding="utf-8")
    if path in ("src/lib.rs", RITUAL_SOURCE) and ("// ATLAS_COOP_" in text or stage_version == COOP_STAGE_VERSION):
        expected = ["caster"] if path == RITUAL_SOURCE else ["chapter_title", "chapter_count"]
        if ([block[0] for block in COOP_BLOCK.findall(text)] != expected
                or text.count("// ATLAS_COOP_") != 2 * len(expected)):
            raise ValueError(f"Expected paired Co-op guide markers in {path}")
        use_current = stage_version == COOP_STAGE_VERSION
        text = COOP_BLOCK.sub(lambda m: m[2] if use_current else PRE_COOP[m[1]], text)
    if path == "src/lib.rs":
        markers = text.count("// ATLAS_TRAIL_BEGIN") + text.count("// ATLAS_TRAIL_END")
        text, blocks = TRAIL_BLOCK.subn(r"\1" if trail else "", text)
        if 2 * blocks != markers or (trail and blocks == 0):
            raise ValueError("Expected paired Trail source markers in src/lib.rs")
        markers = text.count("// ATLAS_RITUAL_BEGIN") + text.count("// ATLAS_RITUAL_END")
        text, blocks = RITUAL_BLOCK.subn(r"\1" if ritual else "", text)
        if 2 * blocks != markers or (ritual and blocks == 0):
            raise ValueError("Expected paired Ritual source markers in src/lib.rs")
    if path in {"Cargo.toml", "Cargo.lock"} and stage_version != source_version:
        name = 'name = "infinity-expedition-atlas"\n'
        current = f'{name}version = "{source_version}"'
        if text.count(current) != 1:
            raise ValueError(f"Expected one Atlas package version in {path}")
        text = text.replace(current, f'{name}version = "{stage_version}"', 1)
    if path == "Cargo.lock":
        return text.encode("utf-8")
    if path == "src/world.rs":
        start = text.index("    if event.packs.pack_type() == PackType::ClientResources {\n")
        end = text.index("    if event.packs.pack_type() != PackType::ServerData {\n", start)
        before, client, after = text[:start], text[start:end], text[end:]
        # The reviewed client branch used LF within the existing CRLF source.
        return (before.replace("\n", "\r\n") + (client if drawers else "")
                + after.replace("\n", "\r\n")).encode("utf-8")
    return text.replace("\n", "\r\n").encode("utf-8")


def stage_drawers(project, storage, pins):
    matches = [row for row in pins if row["id"] == NAMESPACE]
    if (len(matches) != 1 or matches[0]["version"] != DRAWER_VERSION
            or matches[0]["sha256"] != sha256(storage)):
        raise ValueError("The Max parent requires its pinned Functional Storage archive")
    additions = declarations(storage)
    pack = project / DRAWER_PACK
    for path, data in additions.items():
        item = pack / path
        item.parent.mkdir(parents=True, exist_ok=True)
        with item.open("xb") as target:
            target.write(data)
    metadata = {"pack": {"description": DRAWER_TITLE, "min_format": FORMAT, "max_format": FORMAT}}
    with (pack / "pack.mcmeta").open("xb") as target:
        target.write(json.dumps(metadata).encode("utf-8"))


def stage_loot(project, archive, pins, *, mod_id, name, loot_declarations):
    matches = [row for row in pins if row["id"] == mod_id]
    if len(matches) != 1 or matches[0]["sha256"] != sha256(archive):
        raise ValueError(f"The Max parent requires its pinned {name} archive")
    pack = project / POWAH_LOOT_PACK
    if not (pack / "pack.mcmeta").is_file():
        raise ValueError("The World Registrations payload is missing the Powah ore loot pack")
    additions = loot_declarations(archive)
    for path, data in additions.items():
        if path == "pack.mcmeta":
            continue
        table = pack / path
        table.parent.mkdir(parents=True, exist_ok=True)
        with table.open("xb") as target:
            target.write(data)


def stage(pack, baseline, destination, *, storage=None, mekanism=None, ae2=None, trail=False, ritual=False, coop=False):
    if coop and not ritual:
        raise ValueError("--coop requires --ritual")
    if ritual and not trail:
        raise ValueError("--ritual requires --trail")
    if trail and (ae2 is None or mekanism is None or storage is None):
        raise ValueError("--trail requires --ae2, --mekanism and --drawers")
    if ae2 is not None and (mekanism is None or storage is None):
        raise ValueError("--ae2 requires --mekanism and --drawers")
    if mekanism is not None and storage is None:
        raise ValueError("--mekanism requires --drawers")
    pins = verify_parent(pack, baseline)
    if destination.exists() or destination.is_symlink():
        raise FileExistsError(f"Choose a new staging directory: {destination}")

    cargo = tomllib.loads((SOURCE / "Cargo.toml").read_text(encoding="utf-8"))
    source_version = cargo["package"]["version"]
    stage_version = source_version if storage is not None else LEGACY_VERSION
    if ritual:
        stage_version = COOP_STAGE_VERSION if coop else RITUAL_STAGE_VERSION
    elif trail:
        stage_version = TRAIL_STAGE_VERSION
    elif ae2 is not None:
        stage_version = AE2_STAGE_VERSION
    elif mekanism is not None:
        stage_version = MEKANISM_STAGE_VERSION
    quests = render(trail=True) if trail else render()
    destination.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".atlas-stage-", dir=destination.parent) as temporary:
        project = Path(temporary) / "project"
        (project / "src").mkdir(parents=True)

        with ZipFile(baseline) as archive:
            original = archive.read(MANIFEST).decode("utf-8")
            (project / MANIFEST).write_bytes(source_manifest(original, stage_version).encode("utf-8"))
            payload_count = copy_payload(archive, project)

        if storage is not None:
            stage_drawers(project, storage, pins)
        if mekanism is not None:
            from mekanism_drops import declarations as mekanism_loot

            stage_loot(project, mekanism, pins, mod_id="mekanism", name="Mekanism", loot_declarations=mekanism_loot)
        if ae2 is not None:
            from ae2_drops import declarations as ae2_loot

            stage_loot(project, ae2, pins, mod_id="ae2_horizon", name="AE2", loot_declarations=ae2_loot)

        # These sources are included in the .hmod. Reproduce the Windows build
        # bytes from a Git checkout or an LF-normalized source archive.
        for path in SOURCE_FILES:
            (project / path).write_bytes(
                source_bytes(path, source_version, stage_version, drawers=storage is not None,
                             trail=trail, ritual=ritual)
            )
        if trail:
            shutil.copyfile(SOURCE / TRAIL_SOURCE, project / TRAIL_SOURCE)
        if ritual:
            (project / RITUAL_SOURCE).write_bytes(
                source_bytes(RITUAL_SOURCE, source_version, stage_version, drawers=True, trail=True, ritual=True)
            )
        (project / "src/quests.rs").write_bytes(quests)
        project.rename(destination)
    return payload_count


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pack", type=Path, help="Max 119.8.25 .hpack archive")
    parser.add_argument("baseline", type=Path, help="Pinned World Registrations 0.1.8 .hmod archive")
    parser.add_argument("destination", type=Path, help="New local build directory")
    parser.add_argument("--drawers", type=Path, metavar="HMOD",
                        help="Pinned Functional Storage archive for the Atlas 0.1.10 build")
    parser.add_argument("--mekanism", type=Path, metavar="HMOD",
                        help="Pinned Mekanism archive for the Atlas 0.1.11 build with --drawers")
    parser.add_argument("--ae2", type=Path, metavar="HMOD",
                        help="Pinned AE2 archive for the Atlas 0.1.12 build with --mekanism and --drawers")
    parser.add_argument("--trail", action="store_true",
                        help="Stage the Atlas 0.1.13 Treasure UI with --ae2, --mekanism and --drawers")
    parser.add_argument("--ritual", action="store_true",
                        help="Stage 0.1.15 with the Janitor and Crusher ritual diagrams (requires --trail)")
    parser.add_argument("--coop", action="store_true",
                        help="Stage 0.1.16 with multiplayer ritual instructions (requires --ritual)")
    args = parser.parse_args()
    try:
        count = stage(args.pack, args.baseline, args.destination,
                      storage=args.drawers, mekanism=args.mekanism, ae2=args.ae2,
                      trail=args.trail, ritual=args.ritual, coop=args.coop)
    except (OSError, BadZipFile, KeyError, ValueError) as error:
        parser.exit(1, f"{error}\n")
    print(f"Staged Atlas sources and {count} pinned World Registrations files in {args.destination}")


if __name__ == "__main__":
    main()
