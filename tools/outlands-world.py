"""Assemble the local Outlands world in a new instance, before first launch."""
import json
from pathlib import Path
import runpy
import tempfile

ROOT = Path(__file__).resolve().parents[1]
STAGE = runpy.run_path(str(ROOT / "tools/stage-world-packs.py"))
REGISTRATIONS = runpy.run_path(str(ROOT / "tools/world-registrations.py"))
FEATURES = runpy.run_path(str(ROOT / "integrations/features/build-feature-overlay.py"))
WORLD = "InfinityOutlandsPlus"


def prepare(profile, cache, *, server=False):
    mods = profile / "horizon-mods"
    world = (profile if server else profile / "saves") / WORLD
    options = profile / "horizon-mods.txt"
    companion = mods / (REGISTRATIONS["MOD_ID"] + ".hmod")
    if world.exists() or companion.exists() or not mods.is_dir() or not options.is_file():
        raise ValueError("Expected a freshly staged Outlands profile")
    original = options.read_bytes()
    if REGISTRATIONS["MOD_ID"].encode() in original:
        raise ValueError("Companion already configured")
    lock = json.loads((ROOT / "pack/world-packs.json").read_bytes())
    entries = FEATURES["prepare"](mods / "silentgems.hmod", mods / "repurposed_structures.hmod")
    with tempfile.TemporaryDirectory(dir=profile) as scratch:
        staged = Path(scratch) / WORLD
        STAGE["stage"](staged, cache, apply=True, verbose=False)
        packs = staged / "datapacks"
        payload, review = REGISTRATIONS["prepare_reviewed"](packs, lock)
        FEATURES["HELPERS"]["write"](packs / "infinity_features.zip", entries)
        world.parent.mkdir(exist_ok=True)
        with companion.open("xb") as stream:
            stream.write(payload)
        try:
            staged.rename(world)
        except OSError:
            companion.unlink()
            raise
        with options.open("ab") as stream:
            if original and not original.endswith(b"\n"):
                stream.write(b"\n")
            stream.write(("mod." + review["mod_id"] + ":true\n").encode())
    print(f'{WORLD}: {len(lock)} world packs, {len(entries)-1} feature fixes, '
          f'{len(review["definitions"])} local registrations')
    return review
