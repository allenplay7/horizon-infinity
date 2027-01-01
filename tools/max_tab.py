"""Build Max Modpacks candidates, compare exact catalog pins and check real imports.

No launcher preferences, game files or native permissions are changed.
"""
import argparse
from collections import Counter
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
import runpy
import tomllib
from zipfile import ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
EDITIONS = runpy.run_path(str(ROOT / "tools/build-editions.py"))
LOCK = json.loads((ROOT / "registry/max-tab.json").read_bytes())
PACK_ID = "horizon_infinity_max"
WORLD_PREFIX = "overrides/new-world-datapacks/"
RESOURCE_PREFIX = "overrides/resourcepacks/"
ATLAS_OVERLAY = RESOURCE_PREFIX + "infinity-layers.zip"
ATLAS_PROVIDERS = {"farmersdelight", "expandeddelight", "toms_storage"}
NIGHTLY_PORTS = {"craftingpad", "easymagic", "grindenchantments", "ironfurnaces_foundry",
                 "radiantgear", "things", "trinkets", "universalbonemeal", "yungsbridges"}
NIGHTLY_HARVEST = "infinity_expedition_harvest"

PLACEMENT_FEATURES = {
    "repurposed_structures": ("huge_crimson_fungus", "huge_warped_fungus"),
    "regions_unexplored": ("mineral_pool", "moss_patch_with_water", "moss_patch_with_water_rare",
                          "moss_patch_with_water_uncommon"),
}
JEI_TRIALS = {"plain-jei": "0.10.13", "grid": "0.10.14"}
PUBLIC_WASM = {"clickthrough", "clumps", "item_scroller", "nismos_better_double_doors", "right_click_crops"}
ORE_LOOT_TARGETS = ("orchard", "apiary")
REGIONS_TARGETS = ("garden", *ORE_LOOT_TARGETS)
KITCHEN_TARGETS = ("kitchen", "juicer", *REGIONS_TARGETS)
GEM_TARGETS = ("world-gems", *KITCHEN_TARGETS)
PUBLIC_WASM_TARGETS = ("official-five", *GEM_TARGETS)
INTAKE_TARGETS = ("intake", "process", *JEI_TRIALS, *PUBLIC_WASM_TARGETS)
FEEDBACK_TARGETS = ("feedback", *INTAKE_TARGETS)
PROCESS_MODULES = {"infinity_expedition_mechanical", "infinity_materials", "infinity_workshop",
                   "infinity_workshop_capstone"}
VALOR_TARGETS = ("valor", *FEEDBACK_TARGETS)
INTAKE_PORTS = {"ironfurnaces_foundry", "lootr"}
NIGHTLY_TARGETS = ("nightly", *VALOR_TARGETS)
TRIAL_TARGETS = ("panels", "inscriber", "zoom", "jade", "quest-atlas", "drawers", "atlas-resources", "atlas-drops", "atlas-storage", "atlas-terminal", "atlas-trail", "ae2-fuel", "xnet-items")
# Keep the private target out of discovery until its reviewed lock is installed.
if (ROOT / "registry/max-occultism-art-trial.json").is_file():
    TRIAL_TARGETS += ("occultism-art",)
if (ROOT / "registry/max-atlas-ritual-trial.json").is_file():
    TRIAL_TARGETS += ("atlas-ritual",)
if (ROOT / "registry/max-atlas-crusher-trial.json").is_file():
    TRIAL_TARGETS += ("atlas-crusher",)
if (ROOT / "registry/max-atlas-coop-trial.json").is_file():
    TRIAL_TARGETS += ("atlas-coop",)
FLOWERS_TARGETS = ("flowers", "unified", *NIGHTLY_TARGETS)
ATLAS_TARGETS = ("atlas", "unified", *NIGHTLY_TARGETS)
PREFLIGHT_TARGETS = ("preflight", "flowers", "atlas", "unified", *NIGHTLY_TARGETS)
REFERENCE_TARGETS = ("references", *PREFLIGHT_TARGETS)
HYACINTH_TARGETS = ("hyacinth", *REFERENCE_TARGETS)
ART_TARGETS = ("art", *HYACINTH_TARGETS)
STATION_TARGETS = ("station", *ART_TARGETS)
PLACEMENT_TARGETS = ("placement", *STATION_TARGETS)
ART_PROVIDERS = {"infinity_core", "infinity_expedition_core", "infinity_materials",
                 "infinity_workshop", "infinity_workshop_capstone"}
INTAKE_MODULES = ART_PROVIDERS | {NIGHTLY_HARVEST, "infinity_expedition_frontier",
                                  "infinity_local_world_registrations"}
LOOT = ("loot", *PLACEMENT_TARGETS)
REPAIRED = ("repaired", "terrain", *LOOT)
CURRENT_SDK = ("registered", "seeded", *REPAIRED)
STOCK_TARGETS = ("registered", *REPAIRED)


def registry_version(value):
    """Horizon registry::plain_version, distinct from the private launcher's parser."""
    return bool(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}", value))


def pins(target):
    if target == "drawers":
        return pins("quest-atlas")
    if target in TRIAL_TARGETS or target in ("occultism-art", "atlas-ritual", "atlas-crusher", "atlas-coop"):
        trial = runpy.run_path(str(ROOT / "tools/max_registry_trial.py"))
        name = "panel" if target == "panels" else target.replace("-", "_")
        return trial[name + "_pins"]()
    base, _ = list(EDITIONS["editions"]())[-1]
    if base["id"] != PACK_ID:
        raise ValueError("Max edition missing")
    if target == "viewers":
        content = {m["id"]: dict(version=m["version"], sha256=m["sha256"]) for m in base["mods"]}
        content.update(LOCK["viewers"]["add"])
        native = {}
        if len(content) != 58 or not {"jade_horizon", "jei_horizon"} <= content.keys():
            raise ValueError("Unexpected viewer set")
    else:
        content, native = LOCK["full"]["mod"], LOCK["full"]["native-mod"]
        original = json.loads((ROOT / "tests/max119.json").read_bytes())["mods"]
        expected = set(original) - {"gearbox_waila"} | {"jade_horizon"}
        if (len(content) != 86 or len(native) != 33 or set(content) | set(native) != expected
                or set(native) != {k for k, v in original.items() if v["package"] == "native"}
                or content["jade_horizon"] != LOCK["viewers"]["add"]["jade_horizon"]):
            raise ValueError("Unexpected Max 119 package set")
        for key, record in (content | native).items():
            if key != "jade_horizon" and original[key]["version"] != record["version"]:
                raise ValueError(f"Unreviewed Max version for {key}")
    if target == "cold" or target in CURRENT_SDK:
        repairs = LOCK["cold"]["replace"]
        if set(repairs) != {"clickthrough", "clumps", "item_scroller",
                            "nismos_better_double_doors", "right_click_crops"}:
            raise ValueError("Unexpected cold install rebuilds")
        content = content | repairs
    if target in CURRENT_SDK:
        hooks = LOCK["registered"]["ports"]
        if set(hooks) != {"craftingpad", "easymagic", "grindenchantments", "ironfurnaces_foundry",
                          "radiantgear", "things", "trinkets", "universalbonemeal", "yungsbridges"}:
            raise ValueError("Unexpected set of native hook ports")
        native = native.copy()
        for key, update in hooks.items():
            if (update["version"] != native[key]["version"] + "+hz.0ee5716"
                    or not re.fullmatch("[0-9a-f]{64}", update["source_sha256"])):
                raise ValueError(f"Unexpected native port {key}")
            native[key] = dict(version=update["version"], sha256=update["sha256"])
    if target in REPAIRED:
        patch = LOCK["repaired"]["replace"]
        if set(patch) != {"chunkmap", "powah", "repurposed_structures"}:
            raise ValueError("Unexpected changes in the data and HUD test")
        content = content | {key: patch[key] for key in ("chunkmap", "repurposed_structures")}
        native = native | {"powah": patch["powah"]}
    if target in ("terrain", *LOOT):
        patch = LOCK["terrain"]["replace"]
        if set(patch) != {"regions_unexplored", "silentgems"}:
            raise ValueError("Unexpected changes in the terrain test")
        content = content | patch
    if target in LOOT:
        patch = LOCK["loot"]["replace"]
        frontier = "infinity_expedition_frontier"
        if set(patch) != {"lootr", frontier}:
            raise ValueError("Expected Lootr and Frontier together")
        content = content | {frontier: patch[frontier]}
        native = native | {"lootr": patch["lootr"]}
    if target in PLACEMENT_TARGETS:
        patch = LOCK["placement"]["replace"]
        if patch.keys() != PLACEMENT_FEATURES.keys():
            raise ValueError("Unexpected provider changes in the placement trial")
        content = content | patch
    if target in STATION_TARGETS:
        patch = LOCK["station"]["replace"]
        if patch.keys() != {"jei_hzn"} or "jei_hzn" not in native:
            raise ValueError("Unexpected changes in the JEI station trial")
        native = native | patch
    if target in ART_TARGETS:
        patch = LOCK["art"]["replace"]
        if patch.keys() != ART_PROVIDERS or not ART_PROVIDERS <= content.keys():
            raise ValueError("Unexpected provider changes in the embedded art trial")
        content = content | patch
    if target in HYACINTH_TARGETS:
        patch = LOCK["hyacinth"]["replace"]
        if patch.keys() != {"regions_unexplored"}:
            raise ValueError("Only Regions Unexplored can change in the Hyacinth trial")
        content = content | patch
    if target in REFERENCE_TARGETS:
        patch = LOCK["references"]["replace"]
        if patch.keys() != {"infinity_local_world_registrations"}:
            raise ValueError("Only world registrations can change in the reference trial")
        content = content | patch
    if target in PREFLIGHT_TARGETS:
        patch = LOCK["preflight"]["replace"]
        if (patch.keys() != {"jei_hzn"}
                or patch["jei_hzn"]["version"] != "0.10.12+foundry.17.4"):
            raise ValueError("Only the JEI station preflight release can change in this trial")
        native = native | patch
    if target in FLOWERS_TARGETS:
        patch = LOCK["flowers"]["replace"]
        if (patch.keys() != {"regions_unexplored"}
                or patch["regions_unexplored"]["version"] != "0.5.12+infinity.offset.hyacinth.flowers.2"):
            raise ValueError("Only the strict Regions Unexplored flower release can change in this trial")
        content = content | patch
    if target in ATLAS_TARGETS:
        patch = LOCK["atlas"]["replace"]
        if (patch.keys() != ATLAS_PROVIDERS or not ATLAS_PROVIDERS <= native.keys()
                or any(pin["version"] != native[key]["version"] or pin["sha256"] == native[key]["sha256"]
                       for key, pin in patch.items())):
            raise ValueError("Expected only the three public native atlas archive replacements")
        native = native | patch
    if target in NIGHTLY_TARGETS:
        patch = LOCK["nightly"]["replace"]
        if (patch.keys() != NIGHTLY_PORTS | {NIGHTLY_HARVEST}
                or not NIGHTLY_PORTS <= native.keys() or NIGHTLY_HARVEST not in content
                or any(pin["version"] == (native | content)[key]["version"]
                       or pin["sha256"] == (native | content)[key]["sha256"] for key, pin in patch.items())):
            raise ValueError("Unexpected changes in the Nightly native refresh")
        native = native | {key: patch[key] for key in NIGHTLY_PORTS}
        content = content | {NIGHTLY_HARVEST: patch[NIGHTLY_HARVEST]}
    if target in VALOR_TARGETS:
        patch = LOCK["valor"]["replace"]
        if (patch.keys() != {"vaststar", "infinity_workshop_capstone"}
                or patch["vaststar"]["version"] != content["vaststar"]["version"]
                or patch["infinity_workshop_capstone"]["version"] == content["infinity_workshop_capstone"]["version"]
                or any(p["sha256"] == content[k]["sha256"] for k, p in patch.items())):
            raise ValueError("Expected the public Vast Star and revised Capstone pair")
        content = content | patch
    if target in FEEDBACK_TARGETS:
        patch = LOCK["feedback"]["replace"]
        if (patch.keys() != {"jei_hzn"} or "jei_hzn" not in native
                or any(patch["jei_hzn"][f] == native["jei_hzn"][f] for f in ("version", "sha256"))):
            raise ValueError("Expected a new native JEI version and archive only")
        native = native | patch
    if target in INTAKE_TARGETS:
        patch = LOCK["intake"]["replace"]
        prior = native | content
        updated = INTAKE_PORTS | INTAKE_MODULES
        if (patch.keys() != updated or not INTAKE_PORTS <= native.keys()
                or not INTAKE_MODULES <= content.keys()
                or any("+" not in prior[k]["version"] or p["sha256"] == prior[k]["sha256"]
                       or not registry_version(p["version"]) for k, p in patch.items())):
            raise ValueError("Expected eight Infinity modules and two native releases with plain versions")
        native.update({k: patch[k] for k in INTAKE_PORTS})
        content.update({k: patch[k] for k in INTAKE_MODULES})
    jei = "grid" if target in PUBLIC_WASM_TARGETS else target
    if jei in JEI_TRIALS:
        patch = LOCK[jei]["replace"]
        if (patch.keys() != {"jei_hzn"} or patch["jei_hzn"]["version"] != JEI_TRIALS[jei]
                or patch["jei_hzn"]["sha256"] == native["jei_hzn"]["sha256"]):
            raise ValueError("Expected only the local plain-version JEI trial")
        native.update(patch)
    if target in PUBLIC_WASM_TARGETS:
        patch = LOCK["official-five"]["replace"]
        if (patch.keys() != PUBLIC_WASM or not PUBLIC_WASM <= content.keys()
                or any(not registry_version(p["version"]) or p["sha256"] == content[k]["sha256"]
                       or content[k]["version"].split("+", 1)[0] != p["version"]
                       for k, p in patch.items())):
            raise ValueError("Expected five original WASM releases matching the private version lines")
        content.update(patch)
    if target in GEM_TARGETS:
        patch = LOCK["world-gems"]["replace"]
        if (patch.keys() != {"silentgems", "infinity_local_world_registrations"}
                or patch["silentgems"]["version"] != "5.2.0"
                or patch["infinity_local_world_registrations"]["version"] != "0.1.2"
                or any(p["sha256"] == content[k]["sha256"] for k, p in patch.items())):
            raise ValueError("Expected the public Silent Gems and World Registrations pair")
        content.update(patch)
    if target in KITCHEN_TARGETS:
        patch = LOCK["kitchen"]["replace"]
        versions = {"repurposed_structures": "0.1.11", "infinity_local_world_registrations": "0.1.3",
                    "jei_hzn": "0.10.15"}
        previous = content | native
        if ({k: v["version"] for k, v in patch.items()} != versions
                or any(v["sha256"] == previous[k]["sha256"] for k, v in patch.items())):
            raise ValueError("Expected Repurposed Structures, World Registrations and JEI Kitchen")
        content.update({k: v for k, v in patch.items() if k in content})
        native["jei_hzn"] = patch["jei_hzn"]
    if target in REGIONS_TARGETS:
        patch = LOCK["orchard" if target == "apiary" else target]["replace"]
        world = "infinity_local_world_registrations"
        regions = "regions_unexplored"
        version = "0.1.5" if target == "garden" else "0.1.6"
        expected = {regions, world, "powah"}
        if (patch.keys() != expected
                or patch[regions] != LOCK["full"]["mod"][regions]
                or patch["powah"] != LOCK["full"]["native-mod"]["powah"]
                or patch[world]["version"] != version
                or patch[world]["sha256"] == content[world]["sha256"]):
            raise ValueError("Unexpected public donors or World Registrations version")
        content.update({k: patch[k] for k in (world, regions)})
        native["powah"] = patch["powah"]
        if target == "apiary":
            apiary = LOCK[target]["replace"]
            if (apiary.keys() != {world} or apiary[world]["version"] != "0.1.7"
                    or apiary[world]["sha256"] == content[world]["sha256"]):
                raise ValueError("Expected only the Apiary World Registrations update")
            content.update(apiary)
    if target == "process":
        patch = LOCK[target]["replace"]
        if (patch.keys() != PROCESS_MODULES | {"mekanism_process"}
                or "mekanism" not in native or "mekanism_process" in native | content
                or not PROCESS_MODULES <= content.keys()
                or any(not registry_version(p["version"]) for p in patch.values())
                or any(patch[k]["version"] == content[k]["version"]
                       or patch[k]["sha256"] == content[k]["sha256"] for k in PROCESS_MODULES)
                or patch["mekanism_process"]["sha256"] == native["mekanism"]["sha256"]):
            raise ValueError("Expected Process Edition and four relocked modules")
        del native["mekanism"]
        native["mekanism_process"] = patch["mekanism_process"]
        content.update({k: patch[k] for k in PROCESS_MODULES})
    result = {}
    for key, pin in sorted((content | native).items()):
        if (set(pin) != {"version", "sha256"} or not pin["version"]
                or not re.fullmatch("[a-z0-9_]{1,64}", key)
                or not re.fullmatch("[0-9a-f]{64}", pin["sha256"])):
            raise ValueError(f"Invalid pin for {key}")
        result[key] = dict(kind="native-mod" if key in native else "mod", **pin)
    return result


matches_version = runpy.run_path(str(ROOT / "tools/audit-native.py"))["stock_version_matches"]


def dependency_fits(dep, expected):
    """Check a registry dependency against the release Max actually selects."""
    fields = ("id", "version", "sha256")
    if not isinstance(dep, dict) or any(not isinstance(dep.get(field), str) for field in fields):
        return False
    pin = expected.get(dep["id"])
    if not pin or pin["kind"] not in {"mod", "native-mod"}:
        return False
    rule = dep["version"]
    if dep["sha256"]:
        # File requirements name a concrete version, including its build suffix.
        return rule == pin["version"] and dep["sha256"] == pin["sha256"]
    # Digestless ranges follow Horizon's SemVer rules. The pack's own
    # 119 file requirements still lock every build suffix and byte digest.
    try:
        return matches_version(rule, pin["version"])
    except ValueError:
        return False


def targets_game(kind, release):
    """Horizon 0.2.151 Version::targets for Max's Minecraft 26.4.1 builds."""
    game = release.get("game")
    if game == "26.4.1":
        return True
    if game not in {"26.3", "26.4"}:
        return False
    return kind == "native-mod" or (kind == "mod" and release.get("api") == "0.2")


def blockers(expected, index):
    """Return every missing or mismatched pin. Reject ambiguous or revoked data."""
    projects = {p["id"]: p for p in index["projects"]}
    if index["schema"] != 1 or len(projects) != len(index["projects"]):
        raise ValueError("Unrecognized catalog or duplicate project ID")
    revoked = {(r["id"], r.get("sha256")) for r in index["revoked"]}
    result = {}
    for key, pin in expected.items():
        if (key, None) in revoked or (key, pin["sha256"]) in revoked:
            raise ValueError(f"Revoked package {key}")
        p = projects.get(key)
        if p is None:
            result[key] = "unlisted"
            continue
        versions = [v for v in p["versions"] if v["version"] == pin["version"]]
        if len(versions) > 1:
            raise ValueError(f"Duplicate version for {key}")
        if p["kind"] != pin["kind"]:
            result[key] = "kind"
        elif not versions:
            result[key] = "version"
        elif versions[0]["file"]["sha256"] != pin["sha256"]:
            result[key] = "sha256"
        elif not targets_game(pin["kind"], versions[0]):
            result[key] = "game"
        elif pin["kind"] in {"mod", "native-mod"}:
            # The launcher falls back to requires when dependencies is empty.
            # A range satisfied only by another installed edition cannot satisfy Max.
            release = versions[0]
            requirements = release.get("dependencies") or release.get("requires", [])
            if any(not dependency_fits(dep, expected) for dep in requirements):
                result[key] = "dependency"
    return result


def atlas_overlay(raw):
    """Replace the five moved atlas sources while retaining the other overlay members."""
    expected = LOCK["atlas"]["overlay_sha256"]
    if sha256(raw).hexdigest() == expected:
        return raw
    if sha256(raw).hexdigest() != LOCK["full"]["overrides"][ATLAS_OVERLAY]:
        raise ValueError("Changed Max atlas overlay")
    blocks = "assets/minecraft/atlases/blocks.json"
    items = "assets/minecraft/atlases/items.json"
    with ZipFile(BytesIO(raw)) as archive:
        files = {name: archive.read(name) for name in archive.namelist()}
    sources = json.loads(files[blocks])["sources"]
    retained = [entry for entry in sources if entry["type"].split(":", 1)[0] not in ATLAS_PROVIDERS]
    files[blocks] = (json.dumps({"sources": retained}, indent=2, sort_keys=True) + "\n").encode()
    del files[items]
    buffer = BytesIO()
    with ZipFile(buffer, "w") as archive:
        for name, blob in sorted(files.items()):
            info = ZipInfo(name)
            info.create_system = 0
            archive.writestr(info, blob)
    result = buffer.getvalue()
    if sha256(result).hexdigest() != expected:
        raise ValueError("Rebuilt atlas overlay differs from reviewed archive")
    return result


def nightly_overlay(raw):
    """Preserve the model fixes after the standalone Things mod supplies its atlas."""
    expected = LOCK["nightly"]["overlay_sha256"]
    if sha256(raw).hexdigest() == expected:
        return raw
    blocks = "assets/minecraft/atlases/blocks.json"
    buffer = BytesIO()
    with ZipFile(BytesIO(atlas_overlay(raw))) as source, ZipFile(buffer, "w") as archive:
        for name in source.namelist():
            if name != blocks:
                info = ZipInfo(name)
                info.create_system = 0
                archive.writestr(info, source.read(name))
    result = buffer.getvalue()
    if sha256(result).hexdigest() != expected:
        raise ValueError("Rebuilt Nightly overlay differs from reviewed archive")
    return result


def overlays(source, worlds, *, art=False, atlas=False, nightly=False):
    row = LOCK["full"]
    removed = LOCK["art"]["removed_zip"] if art else None
    for name, expected in row["overrides"].items():
        if name == removed:
            continue
        if name == "overrides/options.txt":
            raw = (row["options"] + "\n").encode()
        else:
            prefix, _, filename = name.rpartition("/")
            if not re.fullmatch(r"[a-zA-Z0-9_.-]+\.zip", filename):
                raise ValueError(f"Invalid override filename {name}")
            if prefix + "/" == WORLD_PREFIX:
                if not worlds:
                    continue
                folder = source / "saves/InfinityHarvest/datapacks"
            elif prefix + "/" == RESOURCE_PREFIX:
                folder = source / "resourcepacks"
            else:
                raise ValueError(f"Unknown override type {name}")
            raw = (folder / filename).read_bytes()
        if atlas and name == ATLAS_OVERLAY:
            raw = nightly_overlay(raw) if nightly else atlas_overlay(raw)
        elif sha256(raw).hexdigest() != expected:
            raise ValueError(f"Changed Max override {name}")
        if art and name == "overrides/options.txt":
            packs = json.loads(raw.decode().removeprefix("resourcePacks:"))
            old = "file/" + Path(removed).name
            if packs.count(old) != 1:
                raise ValueError("Expected the reviewed legacy Infinity items resource pack")
            packs.remove(old)
            raw = ("resourcePacks:" + json.dumps(packs, separators=(",", ":")) + "\n").encode()
        yield name, raw


def native_sources(target):
    if target == "atlas-coop":
        runpy.run_path(str(ROOT / "tools/max_registry_trial.py"))["atlas_coop_lock"]()
        return native_sources("atlas-crusher")
    if target == "atlas-crusher":
        runpy.run_path(str(ROOT / "tools/max_registry_trial.py"))["atlas_crusher_lock"]()
        return native_sources("atlas-ritual")
    if target == "atlas-ritual":
        runpy.run_path(str(ROOT / "tools/max_registry_trial.py"))["atlas_ritual_lock"]()
        return native_sources("occultism-art")
    if target == "occultism-art":
        trial = runpy.run_path(str(ROOT / "tools/max_registry_trial.py"))["occultism_art_lock"]()
        return trial["native_sources"]
    if target in ("inscriber", "zoom", "jade", "quest-atlas", "drawers", "atlas-resources", "atlas-drops", "atlas-storage", "atlas-terminal", "atlas-trail", "ae2-fuel", "xnet-items"):
        trial = runpy.run_path(str(ROOT / "tools/max_registry_trial.py"))
        return trial["inscriber_sources"]()
    result = LOCK["native_sources"].copy()
    if target in CURRENT_SDK:
        result.update({k: p["source_sha256"] for k, p in LOCK["registered"]["ports"].items()})
    if target in REPAIRED and target not in REGIONS_TARGETS:
        result["powah"] = LOCK["repaired"]["powah_source"]
    if target in LOOT:
        result["lootr"] = LOCK["loot"]["lootr_source"]
    if target in STATION_TARGETS:
        baseline = "preflight" if target in PREFLIGHT_TARGETS else "station"
        digest = LOCK[baseline]["jei_source"]
        if target in FEEDBACK_TARGETS:
            if digest == LOCK["feedback"]["jei_source"]:
                raise ValueError("Expected updated JEI feedback sources")
            digest = LOCK["feedback"]["jei_source"]
        jei = "grid" if target in PUBLIC_WASM_TARGETS else target
        if jei in JEI_TRIALS:
            if digest == LOCK[jei]["jei_source"]:
                raise ValueError("Expected distinct JEI sources for the plain-version trial")
            digest = LOCK[jei]["jei_source"]
        if target in KITCHEN_TARGETS:
            if digest == LOCK["kitchen"]["jei_source"]:
                raise ValueError("Expected updated JEI recipe display source")
            digest = LOCK["kitchen"]["jei_source"]
        if not re.fullmatch("[a-f0-9]{64}", digest):
            raise ValueError("Invalid JEI station source hash")
        result["jei_hzn"] = digest
    if target in ATLAS_TARGETS:
        hashes = LOCK["atlas"]["native_sources"]
        if (hashes.keys() != ATLAS_PROVIDERS
                or any(not re.fullmatch("[a-f0-9]{64}", digest) or digest == result[key]
                       for key, digest in hashes.items())):
            raise ValueError("Invalid native atlas source hash")
        result.update(hashes)
    if target in NIGHTLY_TARGETS:
        hashes = LOCK["nightly"]["native_sources"]
        if (hashes.keys() != NIGHTLY_PORTS
                or any(not re.fullmatch("[a-f0-9]{64}", digest) or digest == result[key]
                       for key, digest in hashes.items())):
            raise ValueError("Invalid Nightly native source hash")
        result.update(hashes)
    if target in INTAKE_TARGETS:
        hashes = LOCK["intake"]["native_sources"]
        if (hashes.keys() != INTAKE_PORTS
                or any(not re.fullmatch("[a-f0-9]{64}", digest) or digest == result[key]
                       for key, digest in hashes.items())):
            raise ValueError("Expected new Foundry and Lootr sources")
        result.update(hashes)
    if target == "process":
        digest = LOCK[target]["process_source"]
        if not re.fullmatch("[a-f0-9]{64}", digest) or digest == result["mekanism"]:
            raise ValueError("Expected a distinct Process Edition source")
        del result["mekanism"]
        result["mekanism_process"] = digest
    return result


def juicer_overlay(raw):
    """Add a single original menu sprite to the selected Nightly resource pack."""
    key = "assets/expandeddelight/textures/gui/juicer_gui.png"
    lock = LOCK["juicer"]
    sprite = (ROOT / "integrations/textures/juicer_gui.png").read_bytes()
    if sha256(sprite).hexdigest() != lock["sprite_sha256"]:
        raise ValueError("Changed Juicer sprite")
    buffer = BytesIO()
    with ZipFile(BytesIO(nightly_overlay(raw))) as source, ZipFile(buffer, "w") as archive:
        if key in source.namelist():
            raise ValueError("Juicer sprite already in baseline")
        for name in sorted([*source.namelist(), key]):
            info = ZipInfo(name)
            info.create_system = 0
            archive.writestr(info, sprite if name == key else source.read(name))
    result = buffer.getvalue()
    if sha256(result).hexdigest() != lock["overlay_sha256"]:
        raise ValueError("Unexpected Juicer overlay")
    return result


def drawer_trial():
    return json.loads((ROOT / "registry/max-drawer-trial.json").read_bytes())


def metadata(target):
    if target == "atlas-coop":
        trial = runpy.run_path(str(ROOT / "tools/max_registry_trial.py"))["atlas_coop_lock"]()
        return metadata("atlas-crusher") | {key: trial[key] for key in ("version", "sha256")}
    if target == "atlas-crusher":
        trial = runpy.run_path(str(ROOT / "tools/max_registry_trial.py"))["atlas_crusher_lock"]()
        return metadata("atlas-ritual") | {key: trial[key] for key in ("version", "sha256")}
    if target == "atlas-ritual":
        trial = runpy.run_path(str(ROOT / "tools/max_registry_trial.py"))["atlas_ritual_lock"]()
        return metadata("occultism-art") | {key: trial[key] for key in ("version", "sha256")}
    if target == "occultism-art":
        trial = runpy.run_path(str(ROOT / "tools/max_registry_trial.py"))["occultism_art_lock"]()
        return metadata("xnet-items") | {key: trial[key] for key in ("version", "sha256")}
    if target == "xnet-items":
        trial = runpy.run_path(str(ROOT / "tools/max_registry_trial.py"))["xnet_items_lock"]()
        return metadata("ae2-fuel") | {key: trial[key] for key in ("version", "sha256")}
    if target == "ae2-fuel":
        trial = runpy.run_path(str(ROOT / "tools/max_registry_trial.py"))["ae2_fuel_lock"]()
        return metadata("atlas-trail") | {key: trial[key] for key in ("version", "sha256")}
    if target == "atlas-trail":
        trial = runpy.run_path(str(ROOT / "tools/max_registry_trial.py"))["atlas_trail_lock"]()
        return metadata("atlas-terminal") | {key: trial[key] for key in ("version", "sha256")}
    if target == "atlas-terminal":
        trial = runpy.run_path(str(ROOT / "tools/max_registry_trial.py"))["ATLAS_TERMINAL"]
        parent = metadata("atlas-storage")
        if trial["parent_sha256"] != parent["sha256"]:
            raise ValueError("Unexpected Atlas terminal trial parent")
        return parent | {key: trial[key] for key in ("version", "sha256")}
    if target == "atlas-storage":
        trial = runpy.run_path(str(ROOT / "tools/max_registry_trial.py"))["ATLAS_STORAGE"]
        parent = metadata("atlas-drops")
        if trial["parent_sha256"] != parent["sha256"]:
            raise ValueError("Unexpected Atlas storage trial parent")
        return parent | {key: trial[key] for key in ("version", "sha256")}
    if target == "atlas-drops":
        trial = runpy.run_path(str(ROOT / "tools/max_registry_trial.py"))["ATLAS_DROPS"]
        parent = metadata("atlas-resources")
        if trial["parent_sha256"] != parent["sha256"]:
            raise ValueError("Unexpected Atlas drops trial parent")
        return parent | {key: trial[key] for key in ("version", "sha256")}
    if target == "atlas-resources":
        trial = runpy.run_path(str(ROOT / "tools/max_registry_trial.py"))["ATLAS_RESOURCES"]
        return metadata("quest-atlas") | {key: trial[key] for key in ("version", "sha256")}
    if target == "drawers":
        trial = drawer_trial()
        parent = metadata("quest-atlas")
        if trial["parent_sha256"] != parent["sha256"]:
            raise ValueError("Unexpected drawer trial parent")
        return parent | {key: trial[key] for key in ("version", "sha256")}
    if target == "quest-atlas":
        trial = runpy.run_path(str(ROOT / "tools/max_registry_trial.py"))["QUEST_ATLAS"]
        return metadata("jade") | {key: trial[key] for key in ("version", "sha256")}
    if target == "jade":
        trial = runpy.run_path(str(ROOT / "tools/max_registry_trial.py"))["JADE"]
        return metadata("zoom") | {key: trial[key] for key in ("version", "sha256")}
    if target == "zoom":
        trial = runpy.run_path(str(ROOT / "tools/max_registry_trial.py"))["ZOOM"]
        return metadata("inscriber") | {key: trial[key] for key in ("version", "sha256")}
    if target == "inscriber":
        trial = json.loads((ROOT / "registry/max-inscriber-trial.json").read_bytes())
        return metadata("panels") | {key: trial[key] for key in ("version", "sha256")}
    if target == "panels":
        trial = json.loads((ROOT / "registry/max-submission.json").read_bytes())
        return metadata("apiary") | trial["panels"]
    if target == "apiary":
        return metadata("orchard") | LOCK[target]
    if target in REGIONS_TARGETS:
        return metadata("juicer") | LOCK[target]
    if target == "juicer":
        return metadata("kitchen") | LOCK[target]
    if target in PLACEMENT_TARGETS:
        return (LOCK["registered"] | LOCK["loot"] | LOCK["placement"]
                | (LOCK["station"] if target in STATION_TARGETS else {}) | LOCK[target])
    if target == "seeded" or target in REPAIRED:
        return LOCK["registered"] | LOCK[target]
    if target == "registered":
        return LOCK[target]
    if target == "cold":
        return LOCK["full"] | LOCK["cold"]
    return LOCK["viewers" if target == "viewers" else "full"]


def build(target, source=None):
    base, archive = list(EDITIONS["editions"]())[-1]
    row = metadata(target)
    mods = [dict(id=k, version=v["version"], sha256=v["sha256"]) for k, v in pins(target).items()]
    base.update(version=row["version"], description=row["description"], mods=mods)
    with ZipFile(BytesIO(archive)) as z:
        files = {name: z.read(name) for name in z.namelist()}
    manifest = EDITIONS["BUILD"]["MANIFEST"]
    text = files[manifest].decode().split("format = ", 1)[0]

    def fields(obj):
        return "".join(f"{k} = {json.dumps(v, ensure_ascii=False)}\n" for k, v in obj.items())

    text += fields({k: v for k, v in base.items() if k != "mods"})
    text += "".join("\n[[mods]]\n" + fields(m) for m in mods)
    if tomllib.loads(text) != base:
        raise ValueError("Invalid manifest")
    files[manifest] = text.encode()
    if target != "viewers":
        if source is None:
            raise ValueError("Supply the verified Max 119 profile for the private asset pins")
        files.update(overlays(source, target in ("worlds", "seeded"), art=target in ART_TARGETS,
                              atlas=target in ATLAS_TARGETS, nightly=target in NIGHTLY_TARGETS))
        if target in ("juicer", *REGIONS_TARGETS):
            files[ATLAS_OVERLAY] = juicer_overlay(files[ATLAS_OVERLAY])
        if target in ART_TARGETS:
            files.pop(LOCK["art"]["removed_zip"], None)
    buf = BytesIO()
    with ZipFile(buf, "w") as z:
        for name, raw in sorted(files.items()):
            info = ZipInfo(name)
            info.create_system = 0
            z.writestr(info, raw)
    data = buf.getvalue()
    if sha256(data).hexdigest() != row["world_sha256" if target == "worlds" else "sha256"]:
        raise ValueError("Candidate differs from reviewed archive")
    return base, data


def placement_records(archives, *, structures=None, regions=None):
    """Read and check the six reviewed data-only placements from their providers."""
    if structures is not None:
        keys = {"repurposed_structures:" + name for name in PLACEMENT_FEATURES["repurposed_structures"]}
        if set(structures) != keys:
            raise ValueError("Expected both reviewed fungus placements")
    if regions is not None:
        keys = {"regions_unexplored:" + name for name in PLACEMENT_FEATURES["regions_unexplored"]}
        if set(regions) != keys:
            raise ValueError("Expected all four reviewed Regions placements")
    records = {}
    for provider, features in PLACEMENT_FEATURES.items():
        with ZipFile(archives[provider]) as archive:
            members = archive.namelist()
            for name in features:
                key = f"{provider}:{name}"
                path = f"data/{provider}/worldgen/placed_feature/{name}.json"
                if members.count(path) != 1:
                    raise ValueError(f"Missing or duplicate placement {key}")
                record = json.loads(archive.read(path))
                if provider == "repurposed_structures":
                    block = "minecraft:" + name.removeprefix("huge_")
                    if structures is not None:
                        if record["placement"][0]["predicate"]["state"] != {"Name": block}:
                            raise ValueError(f"Unexpected original placement {key}")
                        record = structures[key]
                    valid = record == {"feature": block, "placement": [{
                        "type": "minecraft:block_predicate_filter",
                        "predicate": {"type": "minecraft:would_survive", "state": block},
                    }]}
                else:
                    feature = name if name == "mineral_pool" else "moss_patch_with_water"
                    if regions is not None:
                        original = {"type": "minecraft:random_offset", "xz_spread": 0, "y_spread": 1}
                        if record["placement"][-2] != original:
                            raise ValueError(f"Unexpected original placement {key}")
                        record["placement"][-2] = {"type": "minecraft:offset", "x": 0, "y": 1, "z": 0}
                        if record != regions[key]:
                            raise ValueError(f"Unexpected Regions override {key}")
                    steps = record["placement"]
                    types = [step["type"] for step in steps]
                    valid = (record["feature"] == f"{provider}:{feature}"
                             and "minecraft:random_offset" not in types
                             and types[-3:] == ["minecraft:environment_scan", "minecraft:offset", "minecraft:biome"]
                             and types.count("minecraft:offset") == 1
                             and steps[-2] == {"type": "minecraft:offset", "x": 0, "y": 1, "z": 0})
                if not valid:
                    raise ValueError(f"Unexpected placement payload {key}")
                records[key] = record
    return records


def installed_placements(home, target):
    """Check placements supplied by the base archives and required server pack."""
    structures = regions = None
    if target in KITCHEN_TARGETS:
        refs = runpy.run_path(str(ROOT / "tools/max_references.py"))
        structures = refs["structure_placements"](home)
    if target in REGIONS_TARGETS:
        regions = refs["regions_placements"](home)
    return placement_records(placement_archives(home), structures=structures, regions=regions)


def placement_archives(home):
    return {key: home / "horizon-mods" / f"{key}.hmod" for key in PLACEMENT_FEATURES}


def override_differences(home, data):
    """Compare every bundled default, keeping absent files distinct from player edits."""
    missing, changed = [], []
    with ZipFile(BytesIO(data)) as pack:
        for entry in pack.infolist():
            if not entry.filename.startswith("overrides/") or entry.is_dir():
                continue
            name = entry.filename.removeprefix("overrides/")
            path = home / name
            if not path.resolve().is_relative_to(home.resolve()) or "\\" in name or ".." in name.split("/"):
                raise ValueError("Unsafe Max override path")
            if not path.is_file():
                missing.append(name)
            elif path.read_bytes() != pack.read(entry):
                changed.append(name)
    return {"missing": sorted(missing), "changed": sorted(changed)}



def verify_art(archives):
    """Validate the exact provider and bytes for the 15 reviewed embedded assets."""
    assets = LOCK["art"]["assets"]
    grouped = {}
    for name, row in assets.items():
        provider = row["provider"]
        if not name.startswith(f"assets/{provider}/"):
            raise ValueError(f"Asset ownership differs for {name}")
        grouped.setdefault(provider, {})[name] = row["sha256"]
    if (len(assets), set(grouped)) != (15, ART_PROVIDERS - {"infinity_expedition_core"}):
        raise ValueError("Expected 15 embedded Infinity assets across four providers")
    if archives.keys() != ART_PROVIDERS:
        raise ValueError("Missing provider archive for embedded Infinity assets")
    for provider, expected in grouped.items():
        with ZipFile(archives[provider]) as archive:
            members = Counter(archive.namelist())
            for name, checksum in expected.items():
                if members[name] != 1 or sha256(archive.read(name)).hexdigest() != checksum:
                    raise ValueError(f"Missing or changed embedded Infinity asset: {name}")
    return len(assets)


def art_archives(home):
    return {provider: home / "horizon-mods" / f"{provider}.hmod" for provider in ART_PROVIDERS}

def check_wasm_dependencies(home, expected):
    """a397cae resolves WASM dependencies only against executable peers.

    Data packages still count toward the pack and its data dependency rules.
    They cannot satisfy a WASM module's loader graph.
    """
    executable = {key for key, pin in expected.items() if pin["kind"] == "native-mod"}
    dependencies = {}
    for key in expected.keys() - executable:
        with ZipFile(home / "horizon-mods" / f"{key}.hmod") as archive:
            manifest = tomllib.loads(archive.read("horizon-mod.toml").decode())
        if manifest["id"] != key:
            raise ValueError(f"Unexpected module identity for {key}")
        if "wasm" in manifest:
            dependencies[key] = set(manifest.get("dependencies", {}))
    executable.update(dependencies)
    for key, required in sorted(dependencies.items()):
        missing = required - executable
        if missing:
            raise ValueError(f"{key}: missing WASM or native providers: {', '.join(sorted(missing))}")


def verify_install(home, target, data):
    """Read back the registry receipt, downloaded packages, flags and fresh overrides."""
    expected = pins(target)
    checks = "apiary" if target in TRIAL_TARGETS else target
    record = json.loads((home.parent / "pack.json").read_bytes())
    rows = json.loads((home / "mod-browser.json").read_bytes())["entries"]
    entries = {r["project"]: r for r in rows}
    if (record["id"] != PACK_ID or record["sha256"] != sha256(data).hexdigest()
            or record["version"] != metadata(target)["version"]
            or sorted(record["mods"]) != sorted(k + " " + p["version"] for k, p in expected.items())
            or entries.keys() != expected.keys() or len(rows) != len(expected)):
        raise ValueError("Unexpected launcher record")
    flags = (home / "horizon-mods.txt").read_text(encoding="utf-8-sig").splitlines()
    if len({s.partition(":")[0] for s in flags}) != len(flags):
        raise ValueError("Duplicate enablement flags")
    enabled = {line[4:-5] for line in flags if line.startswith("mod.") and line.endswith(":true")}
    if not enabled <= expected.keys():
        raise ValueError("Unknown mod enabled")
    held = []
    for key, p in expected.items():
        row = entries[key]
        native = p["kind"] == "native-mod"
        path = ("horizon-native-mods/" if native else "horizon-mods/") + key + ".hmod"
        if (row["file"] != path or row["version"] != p["version"] or row["source"] != "horizon"
                or row["checksum"] != "SHA-256:" + p["sha256"]
                or sha256((home / path).read_bytes()).hexdigest() != p["sha256"]):
            raise ValueError(f"Unexpected installed file for {key}")
        if key not in enabled:
            if not native:
                raise ValueError(f"Disabled content mod {key}")
            held.append(key)
    if Counter(entries[k]["title"] for k in held) != Counter(record.get("held_off", [])):
        raise ValueError("Native hold list disagrees with activation flags")
    if checks in NIGHTLY_TARGETS:
        check_wasm_dependencies(home, expected)
    differences = override_differences(home, data)
    if any(differences.values()):
        raise ValueError(f"Max overrides differ from a fresh installation: {differences}")
    if checks in PLACEMENT_TARGETS:
        installed_placements(home, checks)
    result = dict(verified=len(entries), enabled=len(enabled), held_native=held)
    if checks in ART_TARGETS:
        if (home / LOCK["art"]["removed_zip"].removeprefix("overrides/")).exists():
            raise ValueError("Legacy Infinity items resource pack exists in the fresh art profile")
        result["embedded_assets_verified"] = verify_art(art_archives(home))
    if checks in REFERENCE_TARGETS:
        result["registrations"] = references(home, expected)
    return result


def references(home, expected, **kwargs):
    tool = runpy.run_path(str(ROOT / "tools/max_references.py"))
    return tool["verify"](home, expected[tool["PROVIDER"]], **kwargs)


def runtime_files(home, cache, receipt, target):
    """Validate a running client's set separately from a launcher's install receipt."""
    expected = pins(target)
    enabled = json.loads((cache / "horizon-enabled-mods.json").read_bytes())
    shared = {key for key, side in enabled.items() if side != "client"}
    biomes = json.loads((cache / "biome-modifiers.json").read_bytes())
    if (enabled.keys() != expected.keys() or len(shared) != 104
            or shared != set(biomes["enabled_mods"])):
        raise ValueError("Unexpected client or server mod set")
    native = {k for k, pin in expected.items() if pin["kind"] == "native-mod"}
    built = {m["id"]: m["sha256"] for m in receipt["mods"]}
    if (receipt["left_out"] or len(receipt["mods"]) != len(native)
            or built.keys() != native or built != native_sources(target)
            or any(m["version"] != expected[m["id"]]["version"] for m in receipt["mods"])):
        raise ValueError("Incomplete or different native build")
    files = {p.stem: p for p in (home / "horizon-mods").glob("*.hmod")}
    if files.keys() != expected.keys() - native:
        raise ValueError("Unexpected content mod set")
    for key, path in files.items():
        if sha256(path.read_bytes()).hexdigest() != expected[key]["sha256"]:
            raise ValueError(f"Runtime package differs for {key}")
    if target in NIGHTLY_TARGETS:
        check_wasm_dependencies(home, expected)
    return files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", choices=["viewers", "full", "worlds", "cold", *CURRENT_SDK])
    parser.add_argument("--source", type=Path, help="Verified Max 119 profile containing the asset ZIPs")
    parser.add_argument("--index", type=Path, help="Audit catalog pins, failing on absent or mismatched versions")
    parser.add_argument("--output", type=Path, help="Save the reviewed .hpack in this directory")
    parser.add_argument("--check-home", type=Path, help="Check a fresh install's home directory")
    args = parser.parse_args()
    if args.index:
        index = json.loads(args.index.read_bytes())
        expected = pins(args.target)
        missing = blockers(expected, index)
        print(f"Catalog matches {len(expected) - len(missing)}/{len(expected)}")
        if missing:
            for key, reason in missing.items():
                print(key, expected[key]["kind"], reason)
            raise SystemExit(1)
        if not args.output and not args.check_home and not args.source and args.target != "viewers":
            return
    pack, data = build(args.target, args.source)
    if args.index and args.target == "viewers":
        EDITIONS["BUILD"]["verify_index"](pack, index)
    name = f"{PACK_ID}-{pack['version']}.hpack"
    digest = sha256(data).hexdigest()
    print(name, len(pack["mods"]), digest)
    if args.check_home:
        print(json.dumps(verify_install(args.check_home, args.target, data), indent=2))
    if args.output:
        args.output.mkdir(exist_ok=True, parents=True)
        for filename, payload in [(name, data), (name + ".sha256", f"{digest}  {name}\n".encode())]:
            path = args.output / filename
            if path.exists():
                if path.read_bytes() != payload:
                    raise ValueError(f"Refusing to overwrite a different file {path}")
            else:
                with path.open("xb") as stream:
                    stream.write(payload)


if __name__ == "__main__":
    main()
