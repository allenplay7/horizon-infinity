"""The reviewed Mystical Agriculture source change for Workshop."""

from pathlib import Path
import runpy
from tempfile import TemporaryDirectory


MOD = "mysticalagriculture"
VERSION = "0.2.46"
STOCK = "34725b86d9f720b10c25201de42d334fb94fade169b811a3dc361284b76fb320"
CANDIDATE = "4b446869e5fe4ad6c637ff16ff7bc98040766584a7196d439129fe4f7d24038d"
RUNTIME = Path("src/runtime.rs")
BEFORE = b"pub const SECONDARY_SEED_DROPS: bool = true;\n"
AFTER = b"pub const SECONDARY_SEED_DROPS: bool = false;\n"
SOURCE_HASH = runpy.run_path(str(Path(__file__).with_name("check-trial.py")))["source_hash"]


def changed_runtime(data):
    if data.count(BEFORE) != 1 or BEFORE not in data.splitlines(keepends=True):
        raise ValueError("Expected exactly one original secondary-seed setting line")
    return data.replace(BEFORE, AFTER, 1)


def patch_project(project):
    """Patch the verified source in a private, unpublished Workshop stage."""
    if project.is_symlink() or project.resolve() != project.absolute() or SOURCE_HASH(project) != STOCK:
        raise ValueError("Expected the original Mystical Agriculture source")
    runtime = project / RUNTIME
    original = runtime.read_bytes()
    updated = changed_runtime(original)
    with TemporaryDirectory(prefix=".workshop-seeds-", dir=project.parent) as temporary:
        scratch = Path(temporary)
        pending, backup = scratch / "pending", scratch / "original"
        pending.write_bytes(updated)
        backup.hardlink_to(runtime)
        if runtime.read_bytes() != original:
            raise ValueError("Mystical Agriculture source changed during staging")
        pending.replace(runtime)
        try:
            if SOURCE_HASH(project) != CANDIDATE:
                raise ValueError("Patched Mystical Agriculture source differs from the reviewed digest")
        except BaseException:
            backup.replace(runtime)
            raise
