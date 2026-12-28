"""Prepare and verify the experimental Workshop mining set from pinned local inputs."""

import argparse
from hashlib import sha256
from io import BytesIO
import json
import shutil
from pathlib import Path
import runpy
import subprocess
import tempfile
from zipfile import BadZipFile, ZipFile


ROOT = Path(__file__).resolve().parents[1]
MINING = runpy.run_path(str(ROOT / "tools/workshop-mining.py"))
PINS = MINING["PINS"]
AE2, VEIN, PICKUP = MINING["KEYS"]
REFS = {
    VEIN: "8a5a9592666e6d3aa1e27ffd6d3849d226581c5c",
    PICKUP: "9d61cc9145d2ec675a8d52500f702b72b4e0aec1:horizon",
}
PATCHES = {
    AE2: ("terminal", [f"ae2-controls-{name}" for name in ("guard", "owner", "notice", "collector")]),
    VEIN: ("veinminer", ["crafting-job", "block-xp"]),
    PICKUP: ("autopickup", ["block-xp", "mining-pair", "mining-history", "furnace-xp"]),
}
# The measured AutoPickup checkout used CRLF for these unchanged text files.
WINDOWS_TEXT = ["README.md", "assets/autopickup/lang/en_us.json"] + [
    f"src/{name}.rs" for name in ("command", "files", "java_client", "menu", "pickup",
                                  "settings", "share", "toggle", "xp")
]


def checked(data, digest, label):
    actual = sha256(data).hexdigest()
    if digest != actual:
        raise ValueError(f"{label} differs from the reviewed input (got {actual})")
    return data


def source(key, location, folder, *, legacy=False):
    """Extract an exact Git tree or the controls archive. Never edit the caller's checkout."""
    if key == AE2:
        pin = json.loads((ROOT / "pack/outlands-controls.json").read_bytes())
        stock = checked(location.read_bytes(), pin["original"], "Registry AE2")
        apply = runpy.run_path(str(ROOT / "tools/outlands-ae2.py"))["_controls_payload"]
        data = checked(apply(stock, pin), pin["sha256"], "AE2 controls")
    else:
        data = subprocess.check_output(
            ["git", "-c", "core.autocrlf=false", "archive", "--format=zip", REFS[key]], cwd=location)
    area, changes = PATCHES[key]
    if key == PICKUP and legacy:
        changes = changes[:2]
    with ZipFile(BytesIO(data)) as archive:
        for name in archive.namelist():
            if name not in ("mod.wasm", "uses.json", ".gitignore", "DESCRIPTION.md"):
                archive.extract(name, folder)
    for patch in changes:
        path = ROOT / "integrations" / area / (patch + ".patch")
        subprocess.run(["git", "-c", "core.autocrlf=false", "apply", path], cwd=folder, check=True)
    if key == PICKUP:
        for name in WINDOWS_TEXT:
            path = folder / name
            path.write_bytes(path.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))


def source_digest(items):
    digest = sha256()
    for name, data in sorted(items):
        digest.update(name.encode() + b"\0")
        digest.update(len(data).to_bytes(8, "little"))
        digest.update(data)
    return digest.hexdigest()


def prepare(key, location, folder, *, legacy=False):
    folder.mkdir()
    source(key, location, folder, legacy=legacy)
    items = ((p.relative_to(folder).as_posix(), p.read_bytes())
             for p in folder.rglob("*") if p.is_file())
    digest = source_digest(items)
    if digest != MINING["trial_pins"](legacy=legacy)[key]["source_sha256"]:
        raise ValueError(f"Unexpected {key} source tree ({digest})")
    print(key, "source verified", flush=True)


def package(key, path, base, *, legacy=False):
    """Accept only the measured binary, including its exact embedded SDK report."""
    data = path.read_bytes()
    pin = MINING["trial_pins"](legacy=legacy)[key]
    if key == AE2 and sha256(data).hexdigest() == pin["before_repack"]:
        repack = runpy.run_path(str(ROOT / "integrations/terminal/repack.py"))["reuse_members"]
        data = repack(base, data)
    checked(data, pin["sha256"], key + " archive")
    with ZipFile(BytesIO(data)) as archive:
        digest = source_digest((n, archive.read(n)) for n in archive.namelist()
                               if n not in ("mod.wasm", "uses.json"))
    if digest != pin["source_sha256"]:
        raise ValueError(f"{key} package does not match the reviewed source tree")
    return data


def stage(output, stock, repos=None, archives=None, *, legacy=False):
    if (repos is None) == (archives is None):
        raise ValueError("Choose source checkouts or built archives")
    if output.exists() or output.is_symlink():
        raise ValueError(f"Choose an unused output directory: {output}")
    # Keep patch application outside the user's Git checkout. Publish the
    # complete set only after all inputs pass. No installed profile is touched.
    with tempfile.TemporaryDirectory() as temporary:
        scratch = Path(temporary) / "mining"
        scratch.mkdir()
        if repos is not None:
            for key, location in zip(MINING["KEYS"], (stock, *repos), strict=True):
                prepare(key, location, scratch / key, legacy=legacy)
        else:
            pin = json.loads((ROOT / "pack/outlands-controls.json").read_bytes())
            base = checked(stock.read_bytes(), pin["original"], "Registry AE2")
            for key, path in zip(MINING["KEYS"], archives, strict=True):
                data = package(key, path, base, legacy=legacy)
                (scratch / (key + ".hmod")).write_bytes(data)
                print(key, "archive verified")
        for name in ("autopickup", "veinminer"):
            license_file = ROOT / "integrations" / name / "LICENSE"
            (scratch / (name + "-LICENSE")).write_bytes(license_file.read_bytes())
        if scratch.stat().st_dev == output.parent.stat().st_dev:
            if output.exists() or output.is_symlink():
                raise ValueError(f"Output directory appeared during staging: {output}")
            scratch.rename(output)
            return
        # Allow a different output volume. Never merge with an existing folder.
        with tempfile.TemporaryDirectory(dir=output.parent) as pending:
            ready = Path(pending) / "ready"
            shutil.copytree(scratch, ready)
            if output.exists() or output.is_symlink():
                raise ValueError(f"Output directory appeared during staging: {output}")
            ready.rename(output)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--ae2", type=Path, required=True, help="Original registry AE2 Preview 12.1 archive")
    options = cli.add_mutually_exclusive_group(required=True)
    options.add_argument("--sources", type=Path, nargs=2, metavar=("VEIN_REPO", "PICKUP_REPO"),
                         help="Prepare patched sources from the two pinned local Git repositories")
    options.add_argument("--archives", type=Path, nargs=3, metavar=("AE2", "VEIN", "PICKUP"),
                         help="Check locally built .hmod files and repack the reviewed AE2 build")
    cli.add_argument("--out", type=Path, required=True, help="New directory under an existing parent")
    cli.add_argument("--legacy-mining-trial", action="store_true",
                     help="Reproduce or verify the original AutoPickup .2 set for evidence replay")
    args = cli.parse_args()
    try:
        stage(args.out.absolute(), args.ae2, args.sources, args.archives, legacy=args.legacy_mining_trial)
    except (OSError, ValueError, subprocess.CalledProcessError, BadZipFile) as error:
        cli.exit(1, f"Mining trial preparation failed: {error}\n")
    print("Prepared", "sources only" if args.sources else "reviewed archives", "in", args.out)


if __name__ == "__main__":
    main()
