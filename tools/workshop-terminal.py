"""Install the pinned Workshop terminal compatibility fixes."""
from hashlib import sha256
import json
from pathlib import Path
import runpy
import shutil
from tempfile import TemporaryDirectory
import tomllib


ROOT = Path(__file__).resolve().parents[1]
TERMINAL = ROOT / "integrations" / "terminal"
JEI_FILES = ("src/render.rs", "horizon-mod.toml", "NOTICE")
SOURCE_HASH = runpy.run_path(str(ROOT / "tools" / "check-trial.py"))["source_hash"]
APPLY_DELTA = runpy.run_path(str(ROOT / "integrations" / "wasm" / "delta.py"))["apply_delta"]


def install_jei(project: Path, pin) -> None:
    _patch_jei(project, pin, "original", "before")


def upgrade_jei(project: Path, pin) -> None:
    _patch_jei(project, pin, "previous_source", "previous")


def _patch_jei(project: Path, pin, digest: str, fragment: str) -> None:
    expected = pin["jei"]
    if SOURCE_HASH(project) != expected[digest]:
        raise ValueError(f"Unexpected original JEI source in {project}")

    entries = json.loads((TERMINAL / "jei.json").read_bytes())
    if len(entries) != len(JEI_FILES) or {entry["path"] for entry in entries} != set(JEI_FILES):
        raise ValueError("The JEI patch must cover exactly the three reviewed files")

    with TemporaryDirectory(prefix=".workshop-terminal-", dir=project.parent) as scratch:
        stage = Path(scratch) / project.name
        shutil.copytree(project, stage)
        for entry in entries:
            path = stage / entry["path"]
            before = entry[fragment].encode("utf-8")
            after = entry["after"].encode("utf-8")
            data = path.read_bytes()
            if not before or data.count(before) != 1:
                raise ValueError(f"Unexpected original fragment in {entry['path']}")
            path.write_bytes(data.replace(before, after, 1))

        manifest = tomllib.loads((stage / "horizon-mod.toml").read_text(encoding="utf-8"))
        if manifest["version"] != expected["version"] or SOURCE_HASH(stage) != expected["source"]:
            raise ValueError("Patched JEI source does not match the Workshop pin")

        # Replace directory entries so a hardlinked stock staging tree stays intact.
        backup = Path(scratch) / "original"
        for name in JEI_FILES:
            path = backup / name
            path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(project / name, path)
        replaced = []
        try:
            for name in JEI_FILES:
                (stage / name).replace(project / name)
                replaced.append(name)
            if SOURCE_HASH(project) != expected["source"]:
                raise ValueError("Installed JEI source does not match the Workshop pin")
        except (OSError, ValueError):
            for name in reversed(replaced):
                (backup / name).replace(project / name)
            raise


def ae2_payload(original: bytes, pin) -> bytes:
    expected = pin["ae2"]
    if sha256(original).hexdigest() != expected["original"]:
        raise ValueError("Original AE2 package does not match the Workshop pin")
    delta = (TERMINAL / "ae2.delta").read_bytes()
    if sha256(delta).hexdigest() != expected["delta_sha256"]:
        raise ValueError("AE2 delta does not match the Workshop pin")
    patched = APPLY_DELTA(original, delta)
    if sha256(patched).hexdigest() != expected["sha256"]:
        raise ValueError("Patched AE2 package does not match the Workshop pin")
    return patched
