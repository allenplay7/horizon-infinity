"""Assemble the local Outlands world in a new instance, before first launch."""
import hashlib
import json
from pathlib import Path
import runpy
import tempfile
from urllib.parse import urlparse
from urllib.request import urlopen
from zipfile import BadZipFile, ZipFile

ROOT = Path(__file__).resolve().parents[1]
STAGE = runpy.run_path(str(ROOT / "tools/stage-world-packs.py"))
REGISTRATIONS = runpy.run_path(str(ROOT / "tools/world-registrations.py"))
FEATURES = runpy.run_path(str(ROOT / "integrations/features/build-feature-overlay.py"))
WORLD = "InfinityOutlandsPlus"
NETHER_TRIALS_URL = "https://edge.forgecdn.net/files/7445/277/HellishTrials-neoforge-1.0.5.jar"
CURSEFORGE_CDN = {"edge.forgecdn.net", "mediafilez.forgecdn.net"}


def read_nether_source(jar, size):
    if jar is not None:
        with jar.open("rb") as stream:
            return stream.read(size + 1)
    with urlopen(NETHER_TRIALS_URL, timeout=30) as stream:
        endpoint = urlparse(stream.geturl())
        if endpoint.scheme != "https" or endpoint.hostname not in CURSEFORGE_CDN:
            raise ValueError("Unexpected Nether Trials download redirect")
        return stream.read(size + 1)


def preflight_structures(jar=None, *, warship_jar=None):
    """Verify and convert Nether Trials before requesting the Warship source."""
    nether = runpy.run_path(str(ROOT / "tools/build-nether-trials-local.py"))
    try:
        source = read_nether_source(jar, nether["SOURCE"]["size"])
        nether_payload = nether["convert"](source)
    except (OSError, ValueError, BadZipFile) as error:
        raise ValueError(
            f"Nether Trials could not be prepared: {error}. "
            "Retry or supply the exact file with --atm-structures PATH."
        ) from error
    warship = runpy.run_path(str(ROOT / "tools/stage-warship.py"))
    try:
        warship_payload = warship["convert"](warship["read_source"](warship_jar))
    except (OSError, ValueError, BadZipFile) as error:
        raise ValueError(
            f"Illager Warship could not be prepared: {error}. "
            "Retry the download. For Max and Workshop you can supply --warship-jar PATH."
        ) from error
    return warship_payload, nether_payload


def preflight(cache, *, jar=None, include_structures=True, small_structures=False):
    """Verify every world download before the installer creates a profile."""
    try:
        if small_structures and not include_structures:
            raise ValueError("Small Structures requires the full eight-ZIP Outlands setup")
        structures = preflight_structures(jar) if include_structures else None
        if small_structures:
            supplements = runpy.run_path(str(ROOT / "tools/stage-supplements.py"))
            supplements["preflight_small_structures"](cache)
        with tempfile.TemporaryDirectory() as temporary:
            STAGE["stage"](Path(temporary) / WORLD, cache, apply=False, verbose=False)
    except (OSError, ValueError, BadZipFile) as error:
        raise ValueError(f"Outlands world preparation failed: {error}") from error
    return structures


def stage_structures(world, payloads):
    warship_payload, nether_payload = payloads
    warship = runpy.run_path(str(ROOT / "tools/stage-warship.py"))
    nether = runpy.run_path(str(ROOT / "tools/build-nether-trials-local.py"))
    warship["stage"](world, warship_payload, apply=True)
    nether["write"](world / "datapacks" / nether["FILENAME"], nether_payload)


CERTUS = "data/infinity_nexus_miner/recipe/miner/ae2/certus_crystal.json"
FEATURE_ZIP = "infinity_features.zip"


def patch_certus(entries, mods):
    """Use the installed mod ID for the condition while retaining AE2 resource IDs."""
    pins = json.loads((ROOT / "pack/pack.lock.json").read_bytes())
    paths = {}
    for name in ("ae2_horizon", "infinity_nexus_miner"):
        pin = pins[name]
        path = mods / pin["url"].split("/")[-1]
        if name == "infinity_nexus_miner" and not path.exists():
            pin = json.loads((ROOT / "pack/miner-inventory.json").read_bytes())[name]
            path = mods / pin["file"]
        if name == "ae2_horizon":
            runpy.run_path(str(ROOT / "tools/outlands-ae2.py"))["check"](path, pin)
        else:
            FEATURES["HELPER_CHECK"](path, name, pin)
        paths[name] = path
    with ZipFile(paths["infinity_nexus_miner"]) as miner:
        recipe = json.loads(miner.read(CERTUS))
    expected = [{"type": "neoforge:mod_loaded", "modid": "ae2"}]
    if (CERTUS in entries or recipe.get("neoforge:conditions") != expected
            or recipe.get("ingredient") != "ae2:quartz_cluster"
            or recipe.get("output") != {"id": "ae2:certus_quartz_crystal"}
            or recipe.get("type") != "infinity_nexus_miner:mining"):
        raise ValueError("Review the Certus mining integration before updating")
    recipe["neoforge:conditions"][0]["modid"] = "ae2_horizon"
    entries[CERTUS] = recipe
    return paths


def patch_block_drops(entries, mods, sources):
    stock = json.loads((ROOT / "pack/expansion.lock.json").read_bytes())["mods"]["refined_storage_horizon"]
    patched = json.loads((ROOT / "pack/miner-power.json").read_bytes())
    stock_archive, patched_archive = (mods / pin["file"] for pin in (stock, patched))
    if patched_archive.exists() or patched_archive.is_symlink():
        if stock_archive.exists() or stock_archive.is_symlink():
            raise ValueError("Expected one Refined Storage archive for the self-drop repairs")
        storage, pin = patched_archive, patched
    else:
        storage, pin = stock_archive, stock
    FEATURES["HELPER_CHECK"](storage, "refined_storage_horizon", pin)
    repair = runpy.run_path(str(ROOT / "integrations/features/self_drops.py"))["repairs"]
    repaired = repair({**sources, "refined_storage_horizon": storage})
    if entries.keys() & repaired.keys():
        raise ValueError("Self-drop repair would overwrite an existing compatibility entry")
    entries.update({name: json.loads(payload) for name, payload in repaired.items()})


def feature_entries(mods, full):
    entries = FEATURES["prepare"](mods / "silentgems.hmod", mods / "repurposed_structures.hmod")
    if full:
        sources = patch_certus(entries, mods)
        patch_block_drops(entries, mods, sources)
    return entries


def verify_feature(feature):
    pin = json.loads((ROOT / "pack/block-drops.json").read_bytes())
    if (pin["file"] != feature.name
            or hashlib.sha256(feature.read_bytes()).hexdigest() != pin["sha256"]):
        raise ValueError("Generated Outlands feature ZIP differs from the reviewed self-drop pin")


def prepare(profile, cache, *, server=False, atm_structures=None, small_structures=False):
    if small_structures and atm_structures is None:
        raise ValueError("Small Structures requires the full eight-ZIP Outlands setup")
    mods = profile / "horizon-mods"
    world = (profile if server else profile / "saves") / WORLD
    options = profile / "horizon-mods.txt"
    companion = mods / (REGISTRATIONS["MOD_ID"] + ".hmod")
    if (world.exists() or world.is_symlink() or companion.exists() or companion.is_symlink()
            or not mods.is_dir() or not options.is_file()):
        raise ValueError("Expected a freshly staged Outlands profile")
    original = options.read_bytes()
    if REGISTRATIONS["MOD_ID"].encode() in original:
        raise ValueError("Companion already configured")
    lock = json.loads((ROOT / "pack/world-packs.json").read_bytes())
    entries = feature_entries(mods, atm_structures is not None)
    with tempfile.TemporaryDirectory(dir=profile) as scratch:
        staged = Path(scratch) / WORLD
        STAGE["stage"](staged, cache, apply=True, verbose=False)
        packs = staged / "datapacks"
        payload, review = REGISTRATIONS["prepare_reviewed"](packs, lock)
        feature = packs / FEATURE_ZIP
        FEATURES["HELPERS"]["write"](feature, entries)
        if atm_structures is not None:
            verify_feature(feature)
            stage_structures(staged, atm_structures)
        if small_structures:
            supplements = runpy.run_path(str(ROOT / "tools/stage-supplements.py"))
            supplements["stage"](profile, staged, None, ["small-structures"],
                                 apply=True, cache=cache, stock_outlands=True)
        world_pack_count = len(list(packs.glob("*.zip")))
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
    print(f'{WORLD}: {world_pack_count} world ZIPs, {len(entries)-1} compatibility fixes, '
          f'{len(review["definitions"])} local registrations')
    return review
