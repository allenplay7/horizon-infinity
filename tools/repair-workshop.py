"""Apply reviewed fixes to an existing Workshop installation."""

import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import time
import tomllib


TOOLS = Path(__file__).resolve().parent
WORKSHOP = runpy.run_path(str(TOOLS / "install-workshop.py"))
CHECK = WORKSHOP["tool"]("check-trial")
PAIR = WORKSHOP["PAIR"]
CORE = PAIR["CORE"]
MEK = WORKSHOP["MEK"]
MINING = PAIR["MINING"]
FIX = WORKSHOP["tool"]("workshop-dimstorage")
SEED_RUNTIME = Path("native-source/mysticalagriculture/src/runtime.rs")
QUARRY_SUPPORT = Path("native-source/rftoolsbuilder/src/support.rs")
SUPPORT = Path("native-source/dimstorage/src/support.rs")
JEI = Path("native-source/jei_hzn")
JEI_FILES = tuple(JEI / name for name in ("src/render.rs", "horizon-mod.toml", "NOTICE"))
LAYERS = "infinity-layers.zip"


def move_project(source, destination):
    """Tolerate brief Windows sharing conflicts without replacing another project."""
    PAIR["ordinary"](source)
    identity = source.stat()
    delays = (0, 0.05, 0.15, 0.3, 0.5)
    for attempt, delay in enumerate(delays, 1):
        if delay:
            time.sleep(delay)
        PAIR["ordinary"](source)
        PAIR["ordinary"](destination)
        if destination.exists() or not os.path.samestat(identity, source.stat()):
            raise ValueError(f"Workshop project changed during repair: {source}")
        try:
            source.rename(destination)
            return
        except PermissionError as error:
            if getattr(error, "winerror", None) not in (5, 32) or attempt == len(delays):
                raise


def verify_sources(source, expected):
    PAIR["ordinary"](source)
    if {path.name for path in source.iterdir()} != expected.keys():
        raise ValueError("Unexpected Workshop native source directories")
    _, pins = CHECK["native_pins"](foundry_jei=True)
    for ident, project in expected.items():
        path = source / ident
        PAIR["ordinary"](path)
        if not path.is_dir():
            raise ValueError(f"Expected the Workshop source directory for {ident}")
        if ident == MEK["MOD"] and project["sha256"] == MEK["CANDIDATE"]:
            MEK["verify_source"](path)
            continue
        # source_hash checks the local Occultism report against its separate review pin.
        usage = None if ident == "occultism_horizon" else pins[ident]
        checked_pin = None if usage is None else usage | {"source_sha256": project["sha256"]}
        if CHECK["source_hash"](path, checked_pin) != project["sha256"]:
            raise ValueError(f"Changed source for {ident}")


def replace_engine(content, executable):
    settings = tomllib.loads(content.decode("utf-8-sig"))
    previous = json.dumps(settings["engine"]["path"], ensure_ascii=False)
    target = executable.as_posix()
    old = f"\npath = {previous}".encode()
    new = f"\npath = {json.dumps(target, ensure_ascii=False)}".encode()
    if content.count(old) != 1:
        raise ValueError("Unexpected Workshop server engine setting")
    updated = content.replace(old, new)
    settings["engine"]["path"] = target
    if tomllib.loads(updated.decode("utf-8-sig")) != settings:
        raise ValueError("Workshop server engine path failed TOML round trip")
    return updated


def replace_receipt(content, updates):
    data = json.loads(content)
    for keys, old, new in updates:
        section = data
        for key in keys[:-1]:
            section = section[key]
        field = keys[-1]
        if section[field] != old:
            raise ValueError(f"Unexpected Workshop receipt field {'.'.join(keys)}")
        section[field] = new
    return (json.dumps(data, indent=2, sort_keys=True) + "\n").encode()


def stage_sources(root, scratch, old, new, project_names, chest, terminal, terminal_tool, *, mek_archive=None):
    changed_projects = {key for key in old if old[key] != new[key]}
    if not changed_projects or changed_projects - {"jei_hzn", "dimstorage", "rftoolsbuilder", "mysticalagriculture", MEK["MOD"]}:
        raise ValueError("Unexpected Workshop source upgrade")
    stage = scratch / "native-source"
    project_names = project_names or changed_projects
    replace_mek = MEK["MOD"] in changed_projects
    if replace_mek:
        if mek_archive is None or new[MEK["MOD"]]["sha256"] != MEK["CANDIDATE"]:
            raise ValueError("Expected the reviewed Mekanism upgrade archive")
        stage.mkdir()
    for name in project_names:
        if replace_mek and name == MEK["MOD"]:
            continue
        # Only the projects patched below need private source files.
        copier = shutil.copy2 if name in changed_projects else os.link
        shutil.copytree(root / "native-source" / name, stage / name, symlinks=True, copy_function=copier)
    verify_sources(stage, {name: old[name] for name in project_names if not (replace_mek and name == MEK["MOD"])})
    if replace_mek:
        MEK["stage_project"](mek_archive, stage / MEK["MOD"])
    if "dimstorage" in changed_projects:
        FIX["install"](stage / "dimstorage", chest)
    if "jei_hzn" in changed_projects:
        upgrade = old["jei_hzn"]["sha256"] == terminal["jei"]["previous_source"]
        terminal_tool["upgrade_jei" if upgrade else "install_jei"](stage / "jei_hzn", terminal)
    if "mysticalagriculture" in changed_projects:
        WORKSHOP["SEEDS"]["patch_project"](stage / "mysticalagriculture")
    if "rftoolsbuilder" in changed_projects:
        WORKSHOP["QUARRY"]["patch_project"](stage / "rftoolsbuilder")
    verify_sources(stage, {name: new[name] for name in project_names})
    return stage


def stock_ae2(ae2):
    pin = PAIR["read"]("pack/pack.lock.json")["ae2_horizon"]
    if pin["sha256"] != ae2["original"] or not pin["url"].endswith("/" + ae2["original_file"]):
        raise ValueError("Unexpected Workshop AE2 input")
    cache = Path(os.getenv("INFINITY_CACHE", TOOLS.parent / ".cache")).resolve()
    hashed = cache / "combined" / (pin["sha256"] + ".hmod")
    if hashed.is_file() and not hashed.is_symlink() and PAIR["digest"](hashed) == pin["sha256"]:
        return hashed.read_bytes()
    return WORKSHOP["tool"]("build-pack")["registry_file"]("ae2_horizon", pin, cache).read_bytes()


def controls_payload(stock, ae2):
    controls = PAIR["controls_pin"](ae2)
    if sha256(stock).hexdigest() != controls["original"]:
        raise ValueError("Unexpected stock AE2 archive for job controls")
    payload = WORKSHOP["tool"]("outlands-ae2")["_controls_payload"](stock, controls)
    if sha256(payload).hexdigest() != controls["sha256"]:
        raise ValueError("Unexpected AE2 job controls archive")
    return payload


def repair(launcher, versions, *, safe_quarry=False, atm_seeds=False, mek_upgrades=None,
           job_controls=False, restore_controls=False, mining_trial=None, restore_mining=False):
    if job_controls and restore_controls:
        raise ValueError("Choose either job controls or restore controls")
    switch_mining = mining_trial is not None or restore_mining
    if switch_mining and ((mining_trial is not None and restore_mining) or job_controls or restore_controls
                          or safe_quarry or atm_seeds or mek_upgrades is not None):
        raise ValueError("Run the mining trial switch separately from other Workshop options")
    query = launcher.query

    def instances():
        return query("instance", "list")

    rows = instances()
    matches = [row for row in rows if row["name"].casefold() == WORKSHOP["NAME"].casefold()]
    selected = [row["id"] for row in rows if row["selected"]]
    if len(matches) != 1 or len(selected) != 1:
        raise ValueError("Expected one installed Workshop and one selected launcher profile")
    original = matches[0]
    ident, old_version = original["id"], original["version"]
    home = Path(original["home"]).absolute()
    root = home / WORKSHOP["EXTRA"]
    for path in (home, root):
        PAIR["ordinary"](path)

    def current():
        matches = [row for row in instances() if row["id"] == ident]
        if len(matches) != 1 or any(matches[0][key] != original[key] for key in ("home", "name")):
            raise ValueError("Workshop profile changed during repair")
        return matches[0]

    def restore_selection():
        if not any(row["id"] == selected[0] and row["selected"] for row in instances()):
            query("instance", "select", selected[0])
            if not any(row["id"] == selected[0] and row["selected"] for row in instances()):
                raise ValueError("Launcher did not restore the previously selected profile")

    new = WORKSHOP["projects"]()
    chest = PAIR["read"]("pack/workshop-dimstorage.json")
    terminal = PAIR["read"]("pack/workshop-terminal.json")
    cinnamon = PAIR["read"]("pack/workshop-cinnamon.json")
    wear = PAIR["read"]("pack/tool-wear.json")
    silver = PAIR["read"]("pack/workshop-silver.json")
    jei, ae2 = terminal["jei"], terminal["ae2"]
    previous = {revision: WORKSHOP["projects"](legacy=revision) for revision in (True, "menus", "hoppers")}
    if (new["dimstorage"]["sha256"] != chest["source"]
            or new["jei_hzn"] != {"sha256": jei["source"], "version": jei["version"]}):
        raise ValueError("Unexpected Workshop repair pins")
    for revision, digest in ((True, chest["original"]), ("menus", chest["menus"]), ("hoppers", chest["source"])):
        old = previous[revision]
        if (old["dimstorage"]["sha256"] != digest
                or old["jei_hzn"]["sha256"] != jei["original"]
                or new != old | {"dimstorage": new["dimstorage"], "jei_hzn": new["jei_hzn"]}):
            raise ValueError("Unexpected Workshop repair pins")
    previous_jei = {"sha256": jei["previous_source"], "version": jei["previous_version"]}
    previous["terminal"] = WORKSHOP["projects"](legacy="terminal")
    if previous["terminal"] != new | {"jei_hzn": previous_jei}:
        raise ValueError("Unexpected previous Workshop terminal pins")
    archive = ae2["file"]
    if archive != ae2["original_file"] or Path(archive).name != archive or not archive.endswith(".hmod"):
        raise ValueError("Expected a same-name AE2 archive replacement")
    combined_file = root / "combined.json"
    receipt = root / PAIR["RECEIPT"]
    config = root / "server/server.toml"
    layers = home / "resourcepacks" / LAYERS
    wear_path = PAIR["wear_path"](home, wear)
    silver_files = PAIR["silver_paths"](root, home, silver)
    mod_paths = tuple(side / "horizon-mods" / archive for side in (home, root / "server"))
    core_files = PAIR["core_paths"](root, home, CORE)
    for path in (combined_file, receipt, config, *mod_paths, *core_files):
        PAIR["ordinary"](path)
    combined = json.loads(combined_file.read_bytes())["native_sources"]
    # Preserve installed native options on unrelated repairs.
    single_seed = ("mysticalagriculture" in new
                   and combined.get("mysticalagriculture") == WORKSHOP["SEEDS"]["CANDIDATE"])
    protected = ("rftoolsbuilder" in new
                 and combined.get("rftoolsbuilder") == WORKSHOP["QUARRY"]["CANDIDATE"])
    upgraded = combined.get(MEK["MOD"]) == MEK["CANDIDATE"]
    if single_seed or protected or upgraded:
        new = WORKSHOP["projects"](atm_seeds=single_seed, safe_quarry=protected,
                                   mek_upgrades=upgraded)
    new_hashes = {key: value["sha256"] for key, value in new.items()}

    scratch = root / ".repair-dimstorage"
    PAIR["ordinary"](scratch)
    if scratch.exists():
        raise ValueError(f"A repair is in progress or was interrupted. Inspect {scratch} before continuing")
    recorded = json.loads(receipt.read_bytes())
    core_before = PAIR["core_digest"](recorded, CORE)
    update_core = core_before == CORE["ORIGINAL"]
    update_layers = (cinnamon["previous_sha256"] != cinnamon["resource_sha256"]
                     and recorded["resources"].get(LAYERS) == cinnamon["previous_sha256"])
    update_wear = recorded["client"].get(wear["id"]) == wear["source"]["sha256"]
    silver_before = recorded["world"].get(silver["file"])
    update_silver = bool(silver_before and silver_before != silver["sha256"]
                         and silver_before in (silver["original"], silver.get("silver_only"),
                                               silver.get("silver_anchors")))
    update_native = combined != new_hashes
    if not update_native:
        archive_before = PAIR["repair_archive_digest"](recorded, ae2)
        update_archive = archive_before is not None
        if update_archive:
            WORKSHOP["check_home"](original, versions, prior_archive=True)
        else:
            WORKSHOP["check_home"](original, versions)
        old, old_hashes = new, new_hashes
    else:
        for revision, old in previous.items():
            old_hashes = {key: value["sha256"] for key, value in old.items()}
            if combined == old_hashes:
                break
        else:
            raise ValueError("Unrecognized Workshop source receipt")
        archive_before = ae2["previous_sha256"] if revision == "terminal" else ae2["original"]
        WORKSHOP["check_home"](original, versions, legacy=revision)
        update_archive = True
    mining_files, mining_updates = {}, []
    if switch_mining:
        if update_native or update_archive or update_core or update_layers or update_wear or update_silver:
            raise ValueError("Run the standard Workshop repair before switching the mining trial")
        control_hash = PAIR["controls_pin"](ae2)["sha256"]
        mining_files, mining_updates = MINING["plan"](
            root, home, recorded, control_hash, mining_trial, PAIR["ordinary"])
    archive_after = ae2["sha256"]
    if job_controls or restore_controls:
        if MINING["active"](recorded):
            raise ValueError("Use --restore-mining before changing AE2 job controls")
        controls = PAIR["controls_pin"](ae2)
        installed = recorded["client"].get("ae2_horizon")
        if not installed or installed != recorded["server"].get("ae2_horizon"):
            raise ValueError("The client and server AE2 archives differ")
        if restore_controls and update_archive:
            raise ValueError("Restore requires a current Workshop AE2 pair")
        if update_archive:
            if archive_before != installed:
                raise ValueError("Unexpected previous AE2 archive for job controls")
        elif installed not in (ae2["sha256"], controls["sha256"]):
            raise ValueError("Unexpected Workshop AE2 archive for job controls")
        archive_before = installed
        archive_after = controls["sha256"] if job_controls else ae2["sha256"]
        update_archive = archive_before != archive_after
    verify_sources(root / "native-source", old)
    requested = set()
    profiles = ((home, False), (root / "server", True))
    fallbacks = []
    if mek_upgrades is not None:
        MEK["verify_archive"](mek_upgrades)
        if not upgraded:
            requested.add(MEK["MOD"])
        for profile, server in profiles:
            path = MEK["plan_fallback"](profile, server=server)
            if path is not None:
                fallbacks.append((profile, server, path))
    if safe_quarry and not protected:
        requested.add("rftoolsbuilder")
    if atm_seeds and not single_seed:
        requested.add("mysticalagriculture")
    if requested:
        repaired_projects = WORKSHOP["projects"](atm_seeds=atm_seeds or single_seed,
                                                 safe_quarry=safe_quarry or protected,
                                                 mek_upgrades=upgraded or mek_upgrades is not None)
        if (repaired_projects.keys() != new.keys()
                or {key for key in new if repaired_projects[key] != new[key]} != requested):
            raise ValueError("Unexpected change to another Workshop project")
        new = repaired_projects
        new_hashes = {key: value["sha256"] for key, value in new.items()}
        update_native = True
    if not (update_native or update_archive or update_core or update_layers or update_wear or update_silver
            or fallbacks or mining_files):
        return original, False
    scratch.mkdir()
    keep_backups = False
    changed = []
    created = []
    stock_dir = scratch / "original-mekanism"
    project = root / "native-source" / MEK["MOD"]
    replace_mek = MEK["MOD"] in requested
    detached = False
    launcher_changed = False
    try:
        source_files = JEI_FILES if old["jei_hzn"] != new["jei_hzn"] else ()
        if old.get("mysticalagriculture") != new.get("mysticalagriculture"):
            source_files += (SEED_RUNTIME,)
        if old.get("rftoolsbuilder") != new.get("rftoolsbuilder"):
            source_files += (QUARRY_SUPPORT,)
        if old["dimstorage"] != new["dimstorage"]:
            source_files += (SUPPORT, SUPPORT.with_name("lib.rs"))
        paths = (receipt, *mining_files)
        if update_archive:
            paths += mod_paths
        if update_core:
            paths += core_files
        if update_layers:
            paths += (layers,)
        if update_wear:
            paths += (wear_path,)
        if update_silver:
            paths += silver_files
        if update_native:
            paths += (*(root / name for name in source_files), combined_file, config)
        originals = {}
        for path in paths:
            PAIR["ordinary"](path)
            originals[path] = path.read_bytes()
        receipt_updates = [(("native",), old_hashes, new_hashes)]
        receipt_updates.extend(mining_updates)
        updated = {}
        for path, (expected, payload) in mining_files.items():
            if sha256(originals[path]).hexdigest() != expected:
                raise ValueError(f"Mining archive changed during repair: {path}")
            updated[path] = payload
        terminal_tool = None
        if update_archive:
            receipt_updates.extend(
                ((side, "ae2_horizon"), archive_before, archive_after) for side in ("client", "server")
            )
            terminal_tool = WORKSHOP["tool"]("workshop-terminal")
            if originals[mod_paths[0]] != originals[mod_paths[1]]:
                raise ValueError("The client and server AE2 archives differ")
            use_stock_archive = archive_before != ae2["original"]
            if use_stock_archive and sha256(originals[mod_paths[0]]).hexdigest() != archive_before:
                raise ValueError("The installed AE2 archive differs from the previous Workshop pin")
            base_ae2 = stock_ae2(ae2) if use_stock_archive else originals[mod_paths[0]]
            payload = (controls_payload(base_ae2, ae2) if job_controls
                       else terminal_tool["ae2_payload"](base_ae2, terminal))
            updated.update(dict.fromkeys(mod_paths, payload))
        if update_core:
            patched = PAIR["core_payload"](tuple(originals[path] for path in core_files), CORE, expected=core_before)
            updated.update(dict.fromkeys(core_files, patched))
            receipt_updates.extend(
                ((side, CORE["KEY"]), core_before, CORE["SHA256"]) for side in PAIR["SIDES"]
            )
        if update_layers:
            if sha256(originals[layers]).hexdigest() != cinnamon["previous_sha256"]:
                raise ValueError("The installed layer resource pack differs from the previous Workshop pin")
            layer_payload = WORKSHOP["tool"]("workshop-layers")["render"](crystalite=True, cinnamon=True)
            if sha256(layer_payload).hexdigest() != cinnamon["resource_sha256"]:
                raise ValueError("The rendered layer resource pack differs from the Workshop pin")
            receipt_updates.append((("resources", LAYERS), cinnamon["previous_sha256"], cinnamon["resource_sha256"]))
            updated[layers] = layer_payload
        if update_wear:
            updated[wear_path] = PAIR["wear_payload"](originals[wear_path], wear)
            receipt_updates.append((("client", wear["id"]), wear["source"]["sha256"], wear["sha256"]))
        if update_silver:
            material = tuple(originals[path] for path in silver_files)
            patched = PAIR["silver_payload"](material, silver, expected=silver_before)
            updated.update(dict.fromkeys(silver_files, patched))
            receipt_updates.append((("world", silver["file"]), silver_before, silver["sha256"]))
        updated[receipt] = replace_receipt(originals[receipt], receipt_updates)
        if update_native:
            updated[combined_file] = replace_receipt(
                originals[combined_file], [(("native_sources",), old_hashes, new_hashes)])
            build = WORKSHOP["reuse_engine"](versions, new)
            stage = stage_sources(root, scratch, old, new, old.keys() if build is None else (),
                                  chest, terminal, terminal_tool, mek_archive=mek_upgrades)
            updated.update({root / name: (scratch / name).read_bytes() for name in source_files})
            if current()["version"] != old_version:
                raise ValueError("Workshop launcher version changed during repair")
            launcher_changed = True
            if build is None:
                print("Building the reviewed native Workshop sources with the launcher.", flush=True)
                launcher.build(stage, ident)
                build = WORKSHOP["verify_engine"](versions, current()["version"], new)
            else:
                query("instance", "version", ident, build.name)
            if build.name == old_version or current()["version"] != build.name:
                raise ValueError("Launcher did not select the repaired Workshop version")
            updated[config] = replace_engine(originals[config], build / "horizon-client.exe")
        elif current()["version"] != old_version:
            raise ValueError("Workshop launcher version changed during repair")

        if replace_mek:
            PAIR["ordinary"](project)
            CHECK["source_hash"](project, {"source_sha256": MEK["STOCK"]})
            MEK["verify_source"](stage / MEK["MOD"])
            move_project(project, stock_dir)
            detached = True
            move_project(stage / MEK["MOD"], project)
        for profile, server, path in fallbacks:
            installed = MEK["seed_fallback"](profile, server=server)
            if installed is not None:
                created.append(installed)
            if installed != path:
                raise ValueError("Mekanism config changed during repair")
        for index, path in enumerate(paths):
            before, after = originals[path], updated[path]
            PAIR["ordinary"](path)
            if path.read_bytes() != before:
                raise ValueError(f"Workshop file changed during repair: {path}")
            backup, pending = scratch / f"{index}.original", scratch / f"{index}.updated"
            backup.write_bytes(before)
            pending.write_bytes(after)
            pending.replace(path)
            changed.append((path, backup, after))
        repaired = current()
        if not update_native and repaired["version"] != old_version:
            raise ValueError("Workshop launcher version changed during repair")
        WORKSHOP["check_home"](repaired, versions)
        verify_sources(root / "native-source", new)
        if mek_upgrades is not None:
            for profile, server in profiles:
                if MEK["resolve_config"](profile, server=server).multiplier != MEK["ATM10"]:
                    raise ValueError("Mekanism multiplier changed during repair")
        restore_selection()
        result = current()
        if mining_files:
            MINING["finish"](root, scratch, mining_files, originals, control_hash, PAIR["ordinary"],
                             restoring=restore_mining)
        return result, True
    except BaseException as error:
        failures = []
        for path, backup, after in reversed(changed):
            try:
                PAIR["ordinary"](path)
                if path.read_bytes() != after:
                    raise ValueError(f"Concurrent change to {path}")
                backup.replace(path)
            except (OSError, ValueError) as exc:
                failures.append(str(exc))
        for path in reversed(created):
            try:
                PAIR["ordinary"](path)
                if path.read_bytes() != MEK["CONFIG_BYTES"]:
                    raise ValueError(f"Concurrent change to {path}")
                path.unlink()
            except (OSError, ValueError) as exc:
                failures.append(str(exc))
        if detached:
            try:
                PAIR["ordinary"](project)
                if project.exists():
                    MEK["verify_source"](project)
                    move_project(project, scratch / "rejected-mekanism")
                move_project(stock_dir, project)
            except (OSError, ValueError) as exc:
                failures.append(str(exc))
        if launcher_changed:
            try:
                if current()["version"] != old_version:
                    query("instance", "version", ident, old_version)
                    if current()["version"] != old_version:
                        raise ValueError("Launcher did not restore the previous Workshop version")
            except Exception as exc:
                failures.append(str(exc))
            try:
                restore_selection()
            except Exception as exc:
                failures.append(str(exc))
        if failures:
            keep_backups = True
            raise RuntimeError(f"Repair rollback incomplete. Keep Workshop closed and retain {scratch}. "
                               + " / ".join(failures)) from error
        raise
    finally:
        if not keep_backups:
            PAIR["ordinary"](scratch)
            shutil.rmtree(scratch)


def main():
    cli = argparse.ArgumentParser(description=__doc__, epilog="Close Workshop solo and the dedicated server before repair.")
    cli.add_argument("--trust-native-code", action="store_true", required=True,
                     help="Allow the launcher to compile and install the reviewed native sources")
    cli.add_argument("--safe-quarry", action="store_true",
                     help="Also prevent partial RFTools Builder quarry deposits")
    cli.add_argument("--atm-seeds", action="store_true",
                     help="Also disable extra Mystical Agriculture seed drops as in ATM10 8.8")
    cli.add_argument("--mek-upgrades", type=Path, metavar="HMOD",
                     help="Install the reviewed local Mekanism archive and set multiplier 16 when unset")
    controls = cli.add_mutually_exclusive_group()
    controls.add_argument("--job-controls", action="store_true",
                          help="Use AE2 +infinity.7 on both sides for job-specific CPU controls")
    controls.add_argument("--restore-controls", action="store_true",
                          help="Restore the standard AE2 +infinity.4 on a current Workshop pair")
    controls.add_argument("--mining-trial", type=Path, nargs=3, metavar=("AE2", "VEIN_MINER", "AUTOPICKUP"),
                          help="Use the three reviewed local mining trial .hmod files on both sides")
    controls.add_argument("--restore-mining", action="store_true",
                          help="Restore the exact three pre-trial archives on both sides, offline")
    cli.add_argument("--launcher", type=Path, help="Path to horizon-launcher.exe")
    args = cli.parse_args()
    native = WORKSHOP["NATIVE"]
    try:
        executable = args.launcher or Path(os.environ["LOCALAPPDATA"]) / "Programs/Horizon Launcher/horizon-launcher.exe"
        versions = native["launcher_data_folder"]().resolve() / "versions"
        instance, changed = repair(native["Launcher"](executable), versions,
                                   safe_quarry=args.safe_quarry, atm_seeds=args.atm_seeds,
                                   mek_upgrades=args.mek_upgrades,
                                   job_controls=args.job_controls, restore_controls=args.restore_controls,
                                   mining_trial=args.mining_trial, restore_mining=args.restore_mining)
    except (OSError, ValueError, KeyError, RuntimeError, subprocess.SubprocessError) as exc:
        cli.exit(1, f"Workshop repair failed: {exc}\n")
    print("Repaired Workshop" if changed else "Workshop already repaired", instance["version"])


if __name__ == "__main__":
    main()
