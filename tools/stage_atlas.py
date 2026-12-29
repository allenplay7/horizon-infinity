"""Stage the Atlas source over the verified World Registrations payload."""
import argparse
from pathlib import Path, PurePosixPath
import re
import shutil
from tempfile import TemporaryDirectory
import tomllib
from zipfile import BadZipFile, ZipFile

from build_atlas_game import render
from check_atlas_advancements import MAX_SHA256, MAX_VERSION, sha256


SOURCE = Path(__file__).resolve().parents[1] / "progression" / "game"
PACK_ID = "horizon_infinity_max"
MOD_ID = "infinity_local_world_registrations"
BASE_VERSION = "0.1.8"
SOURCE_FILES = ("Cargo.toml", "Cargo.lock", "src/lib.rs", "src/world.rs")
MANIFEST = "horizon-mod.toml"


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


def stage(pack, baseline, destination):
    verify_parent(pack, baseline)
    if destination.exists() or destination.is_symlink():
        raise FileExistsError(f"Choose a new staging directory: {destination}")

    cargo = tomllib.loads((SOURCE / "Cargo.toml").read_text(encoding="utf-8"))
    version = cargo["package"]["version"]
    quests = render()
    destination.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".atlas-stage-", dir=destination.parent) as temporary:
        project = Path(temporary) / "project"
        (project / "src").mkdir(parents=True)

        with ZipFile(baseline) as archive:
            original = archive.read(MANIFEST).decode("utf-8")
            (project / MANIFEST).write_bytes(source_manifest(original, version).encode("utf-8"))
            payload_count = copy_payload(archive, project)

        # These sources are included in the .hmod. Reproduce the Windows build
        # bytes from a Git checkout or an LF-normalized source archive.
        for path in SOURCE_FILES:
            newline = "\n" if path == "Cargo.lock" else "\r\n"
            text = (SOURCE / path).read_text(encoding="utf-8")
            (project / path).write_text(text, encoding="utf-8", newline=newline)
        (project / "src/quests.rs").write_bytes(quests)
        project.rename(destination)
    return payload_count


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pack", type=Path, help="Max 119.8.25 .hpack archive")
    parser.add_argument("baseline", type=Path, help="Pinned World Registrations 0.1.8 .hmod archive")
    parser.add_argument("destination", type=Path, help="New local build directory")
    args = parser.parse_args()
    try:
        count = stage(args.pack, args.baseline, args.destination)
    except (OSError, BadZipFile, KeyError, ValueError) as error:
        parser.exit(1, f"{error}\n")
    print(f"Staged Atlas sources and {count} pinned World Registrations files in {args.destination}")


if __name__ == "__main__":
    main()
