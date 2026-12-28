"""Complete a bound, unstarted Workshop + Outlands pair without rebuilding native code."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import runpy
import shutil
import tempfile
import tomllib
from types import SimpleNamespace
from zipfile import BadZipFile, ZipFile

ROOT = Path(__file__).resolve().parents[1]
STAGE = runpy.run_path(str(ROOT / "tools/stage-combined.py"))
tool, digest, read = STAGE["tool"], STAGE["digest"], STAGE["read"]
WORLD, FEATURE = STAGE["WORLD"], STAGE["FEATURE_ZIP"]
SIDES = ("server", "client")
RECEIPT = "workshop-outlands.json"
ORE = tool("align-ores")
OUTLANDS = tool("check-outlands")
SEEDS = tool("workshop-seeds")
QUARRY = tool("workshop-quarry")
MEKANISM = tool("workshop-mekanism")
COMPACT = runpy.run_path(str(ROOT / "integrations/recipes/compact.py"))
COMPACT_ID = "compact_blocks"
COMPACT_FILES = tool("compression-versions")["reviewed_compact_files"]()
CORE = tool("ae2-harvest")
MINING = tool("workshop-mining")
STRUCTURES = ("illager-warship-local.zip", "nether-trials-local.zip")


def worlds(root):
    return root / "server" / WORLD, root / "client/saves" / WORLD


def ordinary(path):
    if path.is_symlink() or path.resolve() != path or getattr(path, "is_junction", lambda: False)():
        raise ValueError(f"Unexpected redirected path: {path}")


def snapshot(root):
    """Only unpublished profile trees. Keep the native project and compiled engine in place."""
    files = {}
    for side in SIDES:
        home = root / side
        ordinary(home)
        for path in home.rglob("*"):
            ordinary(path)
            if path.is_file():
                files[path.relative_to(root)] = digest(path)
            elif not path.is_dir():
                raise ValueError(f"Unexpected profile entry: {path}")
    return files


def validate_worlds(root, expected):
    for folder in worlds(root):
        STAGE["verify_world"](folder, expected)


def validate_start(root):
    ordinary(root)
    for side in SIDES:
        home = root / side
        ordinary(home)
        allowed = {"config", "horizon-mods", "horizon-mods.txt", "horizon-mod-data"}
        allowed |= {"server.toml", WORLD} if side == "server" else {"options.txt", "resourcepacks", "saves"}
        extra = {p.name for p in home.iterdir()} - allowed
        if extra:
            raise ValueError(f"Use a fresh, bound stage before launching {side}. Unexpected: {sorted(extra)}")
    if {p.name for p in (root / "client/saves").iterdir()} != {WORLD}:
        raise ValueError("Expected only the unstarted Workshop solo world")
    baseline = STAGE["expected_world_hashes"](read("tests/combined-trial.json"), workshop=True)
    validate_worlds(root, baseline)
    return baseline


def native_check(root, *, previous_ae2=False):
    settings = tomllib.loads((root / "server/server.toml").read_text("utf-8-sig"))
    if settings["world"]["name"] != WORLD or settings["server"]["bind"] != "127.0.0.1":
        raise ValueError("Expected the local Workshop server configuration")
    engine = Path(settings["engine"]["path"])
    if engine.name != "horizon-client.exe" or not engine.is_file():
        raise ValueError("Bind a verified Workshop engine first")
    check = STAGE["tool"]("check-trial")
    target, pins = check["native_pins"](foundry_jei=True)
    receipt = json.loads((root / "combined.json").read_bytes())
    if len(pins) != 33 or receipt["target"] != target or set(receipt["native_sources"]) != pins.keys():
        raise ValueError("Unexpected Workshop native project set")
    viewer = read("pack/workshop-terminal.json")["jei"]
    prefix = "previous_" if previous_ae2 else ""
    mek = MEKANISM["MOD"]
    selected = check["mekanism_pins"](pins, MEKANISM, receipt)
    if selected[mek]["source_sha256"] == MEKANISM["CANDIDATE"]:
        if previous_ae2 or receipt["native_sources"]["jei_hzn"] != viewer["source"]:
            raise ValueError("Mekanism upgrades require the current Workshop build")
        MEKANISM["verify_source"](root / "native-source" / mek)
    if receipt["native_sources"]["jei_hzn"] == viewer[prefix + "source"]:
        pins["jei_hzn"] = pins["jei_hzn"] | {"version": viewer[prefix + "version"]}
    check["verify"](engine.parent, "client", target,
                    {key: (pin["version"], receipt["native_sources"][key]) for key, pin in pins.items()})
    return receipt["native_sources"]


def prepare(root, trial, files):
    # Private, small settings files. Large immutable archives always remain linked.
    for relative in files:
        src, dst = root / relative, trial / relative
        dst.parent.mkdir(exist_ok=True, parents=True)
        if src.suffix in (".hmod", ".zip"):
            dst.hardlink_to(src)
        else:
            shutil.copyfile(src, dst)


def verified_structures(reuse):
    pins = OUTLANDS["world_pins"]()
    payloads = []
    for name in STRUCTURES:
        path = reuse / name
        if path.is_symlink() or digest(path) != pins[name]:
            raise ValueError(f"Unexpected converted archive: {name}")
        payloads.append(path.read_bytes())
    return payloads


def add_structures(root, trial, cache, reuse):
    server, solo = worlds(trial)
    pins = OUTLANDS["world_pins"]()
    staging = tool("outlands-world")
    if reuse is None:
        payloads = staging["preflight_structures"]()
    else:
        payloads = verified_structures(reuse)
    staging["stage_structures"](server, payloads)
    tool("stage-supplements")["stage"](trial / "server", server, root / "native-source",
                                       ["small-structures"], apply=True, cache=cache)
    new = {name: pins[name] for name in STRUCTURES}
    new["supplement-small-structures.zip"] = read("pack/supplements.json")["packs"]["small-structures"]["sha256"]
    for name, sha in new.items():
        src = server / "datapacks" / name
        if digest(src) != sha:
            raise ValueError(f"Unexpected structure hash for {name}")
        (solo / "datapacks" / name).hardlink_to(src)
    return new


def shared_patches(trial, cache):
    args = SimpleNamespace(outlands=True, world_packs=False, bare=False, stock_jei=True,
                           stock_map=False, stock_storage=False, stock_waila=False)
    pins = OUTLANDS["expected"]()
    patches = OUTLANDS["OPTIONS"]["stage_patches"](args, cache, pins)
    reviewed = read("pack/miner-inventory.json")
    for filename in ("map-scan", "miner-power", "waila-replies"):
        pin = read(f"pack/{filename}.json")
        reviewed[pin["id"]] = pin
    if len(patches) != 5 or set(patches) != set(reviewed):
        raise ValueError("Unexpected shared archive selection")
    for key, (archive, sha) in patches.items():
        pin = reviewed[key]
        if (archive.name, sha) != (pin["file"], pin["sha256"]):
            raise ValueError(f"Unexpected replacement: {key}")
        for side in SIDES:
            mods = trial / side / "horizon-mods"
            stock = mods / pin["source"]["file"]
            if digest(stock) != pin["source"]["sha256"]:
                raise ValueError(f"Unexpected Workshop input: {key}")
            (mods / archive.name).hardlink_to(archive)
            stock.unlink()


def patch_terminal(trial):
    pin = read("pack/workshop-terminal.json")
    name = pin["ae2"]["file"]
    if name != pin["ae2"]["original_file"] or Path(name).name != name:
        raise ValueError("Unexpected Workshop terminal file")
    client, server = (trial / side / "horizon-mods" / name for side in ("client", "server"))
    if digest(server) != pin["ae2"]["original"]:
        raise ValueError("Unexpected server AE2 package")
    payload = tool("workshop-terminal")["ae2_payload"](client.read_bytes(), pin)
    # Only detach the links in the private trial. Never edit the cached source.
    client.unlink()
    server.unlink()
    with client.open("xb") as handle:
        handle.write(payload)
    server.hardlink_to(client)


def core_paths(root, client, core):
    name = core["FILE"]
    if name != "infinity_core-0.1.0.hmod":
        raise ValueError("Unexpected Workshop Infinity Core filename")
    return tuple(profile / "horizon-mods" / name for profile in (client, root / "server"))


def core_digest(record, core):
    key = core["KEY"]
    installed = record["client"].get(key)
    if installed not in (core["ORIGINAL"], core["SHA256"]) or record["server"].get(key) != installed:
        raise ValueError("Expected matching reviewed Infinity Core pins on client and server")
    return installed


def core_payload(originals, core, *, expected=None):
    client, server = originals
    if client != server:
        raise ValueError("The client and server Infinity Core archives differ")
    if expected is not None and hashlib.sha256(client).hexdigest() != expected:
        raise ValueError("The installed Infinity Core archive differs from the Workshop receipt")
    return core["payload"](client)


def patch_core(trial):
    client, server = core_paths(trial, trial / "client", CORE)
    for path in (client, server):
        ordinary(path)
    originals = client.read_bytes(), server.read_bytes()
    payload = core_payload(originals, CORE)
    if payload == originals[0]:
        return
    # Detach the private stage from its original hardlinks before writing.
    client.unlink()
    server.unlink()
    with client.open("xb") as output:
        output.write(payload)
    server.hardlink_to(client)


def wear_path(client, pin):
    if (pin["id"] != "durabilityviewer" or pin["file"] != "durabilityviewer.hmod"
            or pin["source"]["file"] != pin["file"]):
        raise ValueError("Unexpected Workshop Durability Viewer filename")
    return client / "horizon-mods" / pin["file"]


def wear_payload(original, pin):
    if hashlib.sha256(original).hexdigest() != pin["source"]["sha256"]:
        raise ValueError("Unexpected stock Workshop Durability Viewer archive")
    patched = tool("tool-wear")["payload"](original)
    if hashlib.sha256(patched).hexdigest() != pin["sha256"]:
        raise ValueError("Unexpected patched Workshop Durability Viewer archive")
    return patched


def patch_wear(trial):
    pin = read("pack/tool-wear.json")
    client = wear_path(trial / "client", pin)
    ordinary(client)
    payload = wear_payload(client.read_bytes(), pin)
    pending = trial / ".tool-wear.hmod"
    with pending.open("xb") as output:
        output.write(payload)
    # The private trial can share the original file with the source and cache.
    pending.replace(client)


def silver_paths(root, client, pin):
    if pin["file"] != "zz_infinity_regions_recipes.zip":
        raise ValueError("Unexpected Workshop silver datapack filename")
    worlds = (root / "server" / WORLD, client / "saves" / WORLD)
    return tuple(world / "datapacks" / pin["file"] for world in worlds)


def silver_payload(originals, pin, *, expected):
    if (expected not in (pin["original"], pin.get("silver_only"), pin.get("silver_anchors"))
            or any(hashlib.sha256(original).hexdigest() != expected for original in originals)):
        raise ValueError("Unexpected original Workshop silver datapack")
    patched = tool("workshop-silver")["payload"](originals[0])
    if hashlib.sha256(patched).hexdigest() != pin["sha256"]:
        raise ValueError("Unexpected patched Workshop silver datapack")
    return patched


def patch_silver(trial):
    pin = read("pack/workshop-silver.json")
    server, client = silver_paths(trial, trial / "client", pin)
    for path in (server, client):
        ordinary(path)
    payload = silver_payload((server.read_bytes(), client.read_bytes()), pin, expected=pin["original"])
    pending = trial / ".workshop-silver.zip"
    link = trial / ".workshop-silver-client.zip"
    with pending.open("xb") as output:
        output.write(payload)
    link.hardlink_to(pending)
    pending.replace(server)
    link.replace(client)
    return {pin["file"]: pin["sha256"]}


def enable_solo_pickup(client, server):
    """Workshop excludes server-only archives from its client. Solo uses an integrated server."""
    key = "autopickup"
    pin = OUTLANDS["expected"]()[key]
    source = server / "horizon-mods" / pin["url"].split("/")[-1]
    if digest(source) != pin["sha256"]:
        raise ValueError("AutoPickup differs from the reviewed archive")
    path = client / "horizon-mods.txt"
    original, flags = tool("stage-harvest")["read_flags"](path)
    if key in flags:
        raise ValueError("Unexpected existing client AutoPickup setting")
    (client / "horizon-mods" / source.name).hardlink_to(source)
    path.write_bytes(original + b"\nmod.autopickup:true\n")
    tool("generate-configs")["seed_expansion"](client)
    settings = Path("config/autopickup/global_config.json")
    if (client / settings).read_bytes() != (server / settings).read_bytes():
        raise ValueError("AutoPickup settings must match on both sides")


def enhance(root, trial, cache, baseline, reuse):
    COMPACT["install"](trial, cache, apply=True)
    ORE["align"](trial, apply=True, source_root=root)
    if (trial / "client/resourcepacks/infinity-layers.zip").is_file():
        # The private trial now has the matching Capstone dependency.
        if tool("workshop-valor")["materialize"](trial) != read("pack/workshop-layers.json")["vaststar_sha256"]:
            raise ValueError("Unexpected Workshop Valor Core archive")
    expected = baseline | {COMPACT["NAME"]: read("tests/late-crafts.json")["world_overlay_sha256"]}
    validate_worlds(trial, expected)
    expected.update(add_structures(root, trial, cache, reuse))
    shared_patches(trial, cache)
    client, server = trial / "client", trial / "server"
    enable_solo_pickup(client, server)
    extras = tool("workshop-extras")
    api = extras["EXTRAS"]
    api["verify_additions"](cache, api["read_lock"]())
    for target, data in extras["preflight"](client, cache).items():
        target.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(data, bytes):
            target.write_bytes(data)
        else:
            target.hardlink_to(data)
    host, solo = (w / "datapacks" / FEATURE for w in worlds(trial))
    payload = tool("workshop-drops")["build"](client, server, host, native_source=root / "native-source")
    # Unlink these two private references before writing. The source ZIP is shared.
    host.unlink()
    solo.unlink()
    with host.open("xb") as stream:
        stream.write(payload)
    solo.hardlink_to(host)
    expected[FEATURE] = hashlib.sha256(payload).hexdigest()
    validate_worlds(trial, expected)
    return expected

def inventory(root, source, *, client=None):
    client = client or root / "client"
    harvest = tool("stage-harvest")
    native = {}
    for path in (source / "native-source").glob("*/horizon-mod.toml"):
        data = tomllib.loads(path.read_text("utf8"))
        native[data["id"]] = data
    if len(native) != 33 or "jei_hzn" not in native:
        raise ValueError("Expected the 33-project native build with JEI")
    result = {}
    for side in SIDES:
        home = client if side == "client" else root / side
        _, flags = harvest["read_flags"](home / "horizon-mods.txt")
        selected, hashes = {}, {}
        for path in sorted((home / "horizon-mods").glob("*.hmod")):
            ordinary(path)
            with ZipFile(path) as archive:
                data = tomllib.loads(archive.read("horizon-mod.toml").decode())
            key = data["id"]
            if key in native or key in selected or key == "jei_horizon" or not flags.get(key):
                raise ValueError(f"Duplicate or disabled {side} mod: {key}")
            sha = digest(path)
            if key == COMPACT_ID and COMPACT_FILES.get(path.name) != sha:
                raise ValueError(f"Unexpected {side} Compact Blocks filename or archive hash: {path.name}")
            selected[key], hashes[key] = data, sha
        if len(hashes) != {"server": 71, "client": 86}[side]:
            raise ValueError(f"Unexpected {side} archive count")
        harvest["dependency_check"]({}, native | selected)
        result[side] = hashes
    if any(result["client"].get(key) != sha for key, sha in result["server"].items()):
        raise ValueError("Shared packages differ across sides")
    result["resources"] = {name: digest(client / "resourcepacks" / name)
                           for name in ("elevator-chunkmap.zip", "infinity-xnet.zip")}
    layer = client / "resourcepacks/infinity-layers.zip"
    if layer.exists() or layer.is_symlink():
        ordinary(layer)
        ordinary(layer.parent)
        options = client / "options.txt"
        ordinary(options)
        entries = [json.loads(line.partition(":")[2]) for line in options.read_text("utf-8-sig").splitlines()
                   if line.startswith("resourcePacks:")]
        if (len(entries) != 1 or not isinstance(entries[0], list)
                or any(entries[0].count("file/" + pack) != 1 for pack in (*result["resources"], layer.name))):
            raise ValueError("Enable all three Workshop resource packs in the client options")
        result["resources"][layer.name] = digest(layer)
    return result


def publish(root, trial, files, record):
    """Swap private directories on the same volume, rolling back both sides on failure."""
    receipt = root / RECEIPT
    if receipt.exists() or receipt.is_symlink() or snapshot(root) != files:
        raise ValueError("Staged profiles changed during preparation")
    pending = trial / RECEIPT
    pending.write_text(json.dumps(record, indent=2, sort_keys=True) + "\n", "utf8")
    # Keep original trees outside the temporary workspace until the swap succeeds.
    backup = Path(tempfile.mkdtemp(prefix=".previous-", dir=root))
    moved = []
    try:
        for side in SIDES:
            live = root / side
            live.rename(backup / side)
            moved.append((backup / side, live))
            (trial / side).rename(live)
            moved.append((live, trial / side))
        pending.rename(receipt)
        moved.append((receipt, pending))
        backup.rename(trial / "originals")
    except BaseException:
        for current, previous in reversed(moved):
            current.rename(previous)
        backup.rmdir()
        raise


def complete(root, cache, *, reuse=None, apply=False):
    root = Path(os.path.abspath(root))
    baseline = validate_start(root)
    files = snapshot(root)
    native = native_check(root)
    with tempfile.TemporaryDirectory(dir=root, prefix=".prepare-") as temporary:
        trial = Path(temporary)
        prepare(root, trial, files)
        packs = enhance(root, trial, cache, baseline, reuse)
        if native["jei_hzn"] == read("pack/workshop-terminal.json")["jei"]["source"]:
            patch_terminal(trial)
        patch_core(trial)
        patch_wear(trial)
        packs.update(patch_silver(trial))
        record = inventory(trial, root) | {"native": native, "world": packs}
        verify_lock(record)
        if apply:
            publish(root, trial, files, record)
    return record


def controls_pin(ae2):
    """Only accept the reviewed controls variant built on this Workshop repair."""
    tools = tool("outlands-ae2")
    stock = read("pack/pack.lock.json")["ae2_horizon"]
    pin = tools["_controls"](stock)
    if (ae2 != tools["TERMINAL"]["ae2"] or pin.get("patch_base") != ae2["sha256"]
            or pin["sha256"] in (ae2["previous_sha256"], ae2["prior_archive"], ae2["earlier_archive"])):
        raise ValueError("AE2 job controls do not match this Workshop repair")
    return pin


def repair_archive_digest(record, ae2):
    """Identify a published AE2-only repair input shared by both profiles."""
    digest = record["client"].get("ae2_horizon")
    if (digest and digest != ae2["sha256"]
            and digest in (ae2.get("prior_archive"), ae2.get("earlier_archive"))
            and record["server"].get("ae2_horizon") == digest):
        return digest
    return None


def verify_lock(record, *, previous_ae2=False, prior_archive=False):
    if previous_ae2 and prior_archive:
        raise ValueError("Ambiguous AE2 repair")
    pins = read("pack/workshop-outlands.json")
    compact = read("pack/compression.json")["inputs"][COMPACT_ID]
    if (COMPACT_FILES.get(compact["file"]) != compact["sha256"]
            or any(pins[side].get(COMPACT_ID) != compact["sha256"] for side in SIDES)):
        raise ValueError("Unexpected base Workshop Compact Blocks pin")
    installed = record["client"].get(COMPACT_ID)
    if installed not in COMPACT_FILES.values() or record["server"].get(COMPACT_ID) != installed:
        raise ValueError("Expected matching reviewed Compact Blocks pins on client and server")
    for side in SIDES:
        pins[side][COMPACT_ID] = installed
    core = core_digest(record, CORE)
    key = CORE["KEY"]
    for side in SIDES:
        if pins[side].get(key) != CORE["ORIGINAL"]:
            raise ValueError("Unexpected base Workshop Infinity Core pin")
        pins[side][key] = core
    models = read("pack/workshop-xnet-models.json")
    name = models["file"]
    if (name != "infinity-xnet.zip" or pins["resources"][name] != models["original"]
            or pins["native"]["xnet"] != models["xnet"]):
        raise ValueError("Unexpected Workshop XNet model pin")
    model_digest = record["resources"].get(name)
    if model_digest in (models["sha256"], models["tested_deflate"]):
        pins["resources"][name] = model_digest
    silver = read("pack/workshop-silver.json")
    name = silver["file"]
    if name != "zz_infinity_regions_recipes.zip" or pins["world"][name] != silver["original"]:
        raise ValueError("Unexpected Workshop silver datapack pin")
    silver_digest = record["world"].get(name)
    if silver_digest and silver_digest in (silver["sha256"], silver.get("silver_only"), silver.get("silver_anchors")):
        pins["world"][name] = silver_digest
    wear = read("pack/tool-wear.json")
    key = wear["id"]
    if key != "durabilityviewer" or pins["client"][key] != wear["source"]["sha256"] or key in pins["server"]:
        raise ValueError("Unexpected Workshop Durability Viewer pin")
    if record["client"].get(key) == wear["sha256"]:
        pins["client"][key] = wear["sha256"]
    # Preserve check support for existing installs of the original 33-project build.
    if record["native"].get("lootr") != pins["native"].get("lootr"):
        upgrade = read("pack/workshop-lootr.json")
        if pins["native"].get("lootr") != upgrade["original"]:
            raise ValueError("Unexpected base Lootr revision")
        pins["native"]["lootr"] = upgrade["source"]
    if record["native"].get("dimstorage") != pins["native"].get("dimstorage"):
        chest = read("pack/workshop-dimstorage.json")
        if (pins["native"]["dimstorage"] != chest["original"]
                or "infinity-layers.zip" not in record["resources"]):
            raise ValueError("Unexpected DimStorage build combination")
        if record["native"].get("dimstorage") == chest["menus"]:
            pins["native"]["dimstorage"] = chest["menus"]
        else:
            pins["native"]["dimstorage"] = chest["source"]
    if "infinity-layers.zip" in record["resources"]:
        layer = read("pack/workshop-layers.json")
        pins["native"].update(layer["native"])
        pins["native"]["lootr"] = read("pack/workshop-lootr.json")["source"]
        crystal = read("pack/workshop-crystalite.json")
        cinnamon = read("pack/workshop-cinnamon.json")
        model_hash = record["resources"]["infinity-layers.zip"]
        if model_hash in (crystal["resource_sha256"], cinnamon["resource_sha256"]):
            if crystal["regions_unexplored"] != pins["client"]["regions_unexplored"]:
                raise ValueError("Blue Crystalite model does not match the Regions Unexplored pin")
            layer.update(crystal)
            if model_hash == cinnamon["resource_sha256"]:
                if (cinnamon["previous_sha256"] != crystal["resource_sha256"]
                        or cinnamon["expandeddelight"] != pins["native"]["expandeddelight"]):
                    raise ValueError("Cinnamon sapling model does not match the Workshop pins")
                layer.update(cinnamon)
        pins["resources"]["infinity-layers.zip"] = layer["resource_sha256"]
        for side in SIDES:
            pins[side]["vaststar"] = layer["vaststar_sha256"]
    terminal = read("pack/workshop-terminal.json")
    viewer = terminal["jei"]["previous_source" if previous_ae2 else "source"]
    if (previous_ae2 or prior_archive) and record["native"].get("jei_hzn") != viewer:
        raise ValueError("Previous AE2 repair requires the matching JEI build")
    if record["native"].get("jei_hzn") == viewer:
        if (pins["native"]["jei_hzn"] != terminal["jei"]["original"]
                or pins["native"]["dimstorage"] != read("pack/workshop-dimstorage.json")["source"]
                or pins["resources"].get("infinity-layers.zip") not in {
                    read("pack/workshop-crystalite.json")["resource_sha256"],
                    read("pack/workshop-cinnamon.json")["resource_sha256"]}):
            raise ValueError("Unexpected terminal build combination")
        pins["native"]["jei_hzn"] = viewer
        ae2 = terminal["ae2"]
        old_archive = repair_archive_digest(record, ae2)
        if prior_archive:
            if old_archive is None:
                raise ValueError("Expected matching previous AE2 archives on both profiles")
            expected = old_archive
        elif previous_ae2:
            expected = ae2["previous_sha256"]
        else:
            if old_archive is not None:
                raise ValueError("Update the AE2 archives before opening this Workshop version. "
                                 "Run python tools/repair-workshop.py --trust-native-code")
            expected = ae2["sha256"]
            if record["client"].get("ae2_horizon") != expected and not MINING["active"](record):
                expected = controls_pin(ae2)["sha256"]
        for side in SIDES:
            if pins[side]["ae2_horizon"] != ae2["original"]:
                raise ValueError("Unexpected base AE2 archive")
            pins[side]["ae2_horizon"] = expected
    if MINING["active"](record):
        if (previous_ae2 or prior_archive or core != CORE["SHA256"]
                or record["native"].get("jei_hzn") != terminal["jei"]["source"]):
            raise ValueError("Mining trial requires the current Workshop engine and Infinity Core")
        MINING["apply_pins"](pins, terminal["ae2"], edition=MINING["installed_pins"](record))
    for rules in (SEEDS, QUARRY, MEKANISM):
        key = rules["MOD"]
        if pins["native"].get(key) != rules["STOCK"]:
            raise ValueError(f"Unexpected base Workshop source pin: {key}")
        if record["native"].get(key) == rules["CANDIDATE"]:
            if previous_ae2 or prior_archive or record["native"].get("jei_hzn") != terminal["jei"]["source"]:
                raise ValueError(f"{key} option requires the current Workshop build")
            if rules is MEKANISM and core != CORE["SHA256"]:
                raise ValueError("Mekanism upgrades require the current Workshop Infinity Core")
            pins["native"][key] = rules["CANDIDATE"]
    for group in ("client", "server", "resources", "native", "world"):
        if record[group] != pins[group]:
            changed = sorted(k for k in record[group].keys() | pins[group].keys()
                             if record[group].get(k) != pins[group].get(k))
            raise ValueError(f"Unexpected {group} inputs: {changed}")


def check(root, *, client=None, previous_ae2=False, prior_archive=False):
    root = Path(os.path.abspath(root))
    client = client or root / "client"
    record = inventory(root, root, client=client) | {"native": native_check(root, previous_ae2=previous_ae2)}
    for world in (root / "server" / WORLD, client / "saves" / WORLD):
        packs = world / "datapacks"
        ordinary(packs)
        found = {}
        for path in packs.iterdir():
            ordinary(path)
            if path.suffix != ".zip" or not path.is_file():
                raise ValueError(f"Unexpected world pack {path}")
            found[path.name] = digest(path)
        if "world" in record and found != record["world"]:
            raise ValueError("Installed Workshop world packs differ across sides")
        record["world"] = found
    verify_lock(record, previous_ae2=previous_ae2, prior_archive=prior_archive)
    if record != json.loads((root / RECEIPT).read_bytes()):
        raise ValueError("Installed files differ from stage receipt")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--apply", action="store_true", help="publish both profiles before first launch")
    mode.add_argument("--check", action="store_true", help="check installed archive and world hashes only")
    parser.add_argument("--reuse-structures", type=Path, help="reuse the two converted ATM10 structure ZIPs in DIR")
    args = parser.parse_args()
    try:
        if args.check:
            check(args.root)
        else:
            complete(args.root, Path(os.getenv("INFINITY_CACHE", ROOT / ".cache")).resolve(),
                     reuse=args.reuse_structures, apply=args.apply)
    except (ValueError, KeyError, OSError, BadZipFile) as exc:
        parser.exit(1, f"Workshop setup refused: {exc}\n")
    label = "Verified" if args.check else "Installed" if args.apply else "Preview only, no profiles changed"
    print(f"{label}. 119 client packages, 104 server packages, 13 world ZIPs on each side.")
