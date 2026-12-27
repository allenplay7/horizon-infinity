"""Stage the reviewed Lootr advancement repair on the locked native source."""

from contextlib import ExitStack
import os
from pathlib import Path
import re
import runpy
import shutil
import stat
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZipFile


SOURCE_HASH = runpy.run_path(str(Path(__file__).with_name("check-trial.py")))["source_hash"]
FILES = ("src/lib.rs", "src/advancements.rs", *(
    f"data/lootr/advancement/{name}.json" for name in (
        "root", "1barrel", "1chest", "1shulker", "trapped_chest",
        "10loot", "25loot", "50loot", "100loot",
    )
))
ARCHIVE_LIMIT = 16 * 1024 ** 2
MEMBER_LIMIT = 2 * 1024 ** 2


def replacements(archive, commit):
    if archive.is_symlink() or not archive.is_file() or archive.stat().st_size > ARCHIVE_LIMIT:
        raise ValueError("Expected a bounded Lootr source archive")
    names = {f"lootr-horizon-{commit}/{name}": name for name in FILES}
    with ZipFile(archive) as bundle:
        entries = {}
        for item in bundle.infolist():
            name = item.orig_filename
            if name not in names:
                continue
            if (name in entries or item.filename != name or item.is_dir()
                    or stat.S_IFMT(item.external_attr >> 16) not in (0, stat.S_IFREG)
                    or item.file_size > MEMBER_LIMIT):
                raise ValueError(f"Invalid Lootr archive member: {name}")
            entries[name] = item
        if entries.keys() != names.keys():
            raise ValueError("Lootr archive is missing a reviewed replacement")
        for name, item in entries.items():
            with bundle.open(item) as data:
                content = data.read(MEMBER_LIMIT + 1)
            if len(content) != item.file_size:
                raise ValueError(f"Invalid Lootr archive member size: {name}")
            yield names[name], content


def install(source, cache, pin):
    """Verify and publish a patched Lootr directory in the disposable staging tree."""
    commit, original, expected = (pin[key] for key in ("commit", "original", "source"))
    if any(not isinstance(value, str) or not re.fullmatch(rf"[0-9a-f]{{{length}}}", value)
           for value, length in ((commit, 40), (original, 64), (expected, 64))):
        raise ValueError("Invalid Lootr source pin")
    if (source.name != "lootr" or not source.is_dir() or source.is_symlink()
            or getattr(source, "is_junction", lambda: False)()
            or SOURCE_HASH(source) != original):
        raise ValueError("Lootr source differs from the locked stock package")

    cached = cache / f"lootr-horizon-{commit}.zip"
    with ExitStack() as stack:
        archive = cached
        if not cached.exists() and not cached.is_symlink():
            cache.mkdir(parents=True, exist_ok=True)
            download = Path(stack.enter_context(TemporaryDirectory(dir=cache)))
            archive = download / cached.name
            subprocess.run([
                "curl", "--proto", "=https", "--proto-redir", "=https", "-fsSL",
                "--max-filesize", str(ARCHIVE_LIMIT), "--retry", "3", "--max-time", "120",
                f"https://codeload.github.com/allenplay7/lootr-horizon/zip/{commit}",
                "-o", str(archive),
            ], check=True)

        stage = Path(stack.enter_context(TemporaryDirectory(dir=source.parent)))
        patched = stage / source.name
        shutil.copytree(source, patched, copy_function=os.link)
        for name, content in replacements(archive, commit):
            path = patched / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.unlink(missing_ok=True)
            path.write_bytes(content)
        (patched / "uses.json").unlink(missing_ok=True)
        if SOURCE_HASH(patched) != expected:
            raise ValueError("Patched Lootr source differs from the reviewed digest")
        if archive != cached:
            archive.replace(cached)

        backup = stage / "stock"
        source.rename(backup)
        try:
            patched.rename(source)
        except OSError:
            backup.rename(source)
            raise
    return expected
