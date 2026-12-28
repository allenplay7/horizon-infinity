"""Enable or remove the reviewed Infinity item icons in a stopped client."""

import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import tempfile


ROOT = Path(__file__).resolve().parents[1]
NAME = "infinity-items-0.1.0-rc.3.zip"
ENTRY = "file/" + NAME
PREFIX = b"resourcePacks:"
BOM = b"\xef\xbb\xbf"


def ordinary(path):
    for part in (path, *path.parents):
        if part.is_symlink() or getattr(part, "is_junction", lambda: False)():
            raise ValueError(f"Refusing redirected path: {part}")


def load(root=ROOT):
    archive = root / "dist" / NAME
    fields = archive.with_suffix(".zip.sha256").read_text("ascii").split()
    if (not fields or not re.fullmatch("[a-fA-F0-9]{64}", fields[0])
            or fields[1:] not in ([], [NAME], ["*" + NAME])):
        raise ValueError("Invalid Infinity icons SHA-256 sidecar")
    data = archive.read_bytes()
    if sha256(data).hexdigest() != fields[0].lower():
        raise ValueError("Infinity icons archive differs from its SHA-256 sidecar")
    return data


def read_options(data):
    bom = BOM if data.startswith(BOM) else b""
    lines = data[len(bom):].splitlines(keepends=True)
    found = [i for i, line in enumerate(lines) if line.startswith(PREFIX)]
    if len(found) > 1:
        raise ValueError("Multiple resourcePacks entries in options.txt")
    index = found[0] if found else None
    packs = [] if index is None else json.loads(lines[index][len(PREFIX):])
    if not isinstance(packs, list) or any(not isinstance(pack, str) for pack in packs):
        raise ValueError("Invalid resourcePacks entry in options.txt")
    return bom, lines, index, packs


def write_options(data, change):
    bom, lines, index, packs = read_options(data)
    updated = change(packs.copy())
    if updated == packs:
        return data
    newline = b"\r\n" if b"\r\n" in data else b"\n"
    value = PREFIX + json.dumps(updated, separators=(",", ":")).encode("ascii")
    if index is None:
        if lines and not lines[-1].endswith((b"\n", b"\r")):
            lines[-1] += newline
        lines.append(value + newline)
    else:
        ending = lines[index][len(lines[index].rstrip(b"\r\n")):]
        lines[index] = value + ending
    return bom + b"".join(lines)


def merge_selection(staged, previous):
    """Keep the stage's reviewed packs, followed by user-selected file overrides."""
    _, _, _, old = read_options(previous)

    def merge(packs):
        builtins = [pack for pack in old if not pack.startswith("file/") and pack not in packs]
        overrides = [pack for pack in old if pack.startswith("file/") and pack not in packs]
        return builtins + packs + overrides

    return write_options(staged, merge)


def publish(path, data, *, replace):
    with tempfile.TemporaryDirectory(dir=path.parent) as scratch:
        pending = Path(scratch) / path.name
        pending.write_bytes(data)
        if replace:
            os.replace(pending, path)
        else:
            os.link(pending, path)


def stage(home, data=None, *, remove=False):
    home = home.absolute()
    ordinary(home)
    if not home.is_dir():
        raise ValueError("Choose an existing client profile directory")
    if data is None:
        data = load()
    options = home / "options.txt"
    target = home / "resourcepacks" / NAME
    ordinary(options)
    ordinary(target)
    present = target.exists()
    if present and (not target.is_file() or target.read_bytes() != data):
        raise ValueError(f"Unexpected existing Infinity icons archive: {target}")
    had_options = options.exists()
    before = options.read_bytes() if had_options else b""

    def select(packs):
        if remove:
            return [pack for pack in packs if pack != ENTRY]
        if packs.count(ENTRY) > 1:
            raise ValueError("Infinity icons are selected more than once")
        if ENTRY not in packs:
            first_file = next((i for i, pack in enumerate(packs) if pack.startswith("file/")), len(packs))
            packs.insert(first_file, ENTRY)
        return packs

    after = write_options(before, select)
    added = not remove and not present
    if added:
        target.parent.mkdir(exist_ok=True)
        publish(target, data, replace=False)
    try:
        if after != before:
            publish(options, after, replace=had_options)
        if remove and present:
            try:
                target.unlink()
            except OSError:
                if after != before:
                    publish(options, before, replace=True)
                raise
    except BaseException:
        if added:
            target.unlink()
        raise
    return added or (remove and present) or after != before


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("client", type=Path, help="Path to a stopped client profile")
    parser.add_argument("--remove", action="store_true", help="Remove the reviewed local pack and its selection")
    args = parser.parse_args()
    try:
        changed = stage(args.client, remove=args.remove)
    except (OSError, ValueError) as error:
        parser.exit(1, f"Infinity icons: {error}\n")
    print(("Removed" if args.remove else "Enabled") + " Infinity icons." if changed
          else "Infinity icons already match the requested state.")


if __name__ == "__main__":
    main()
