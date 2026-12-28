"""Read Workshop manifest metadata from the exact reviewed installation, offline."""
import argparse
from hashlib import file_digest, sha256
from io import BytesIO
import json
from pathlib import Path
import runpy
import tomllib
from zipfile import ZipFile


TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parent
LOCK = ROOT / "pack/workshop-update-roles.json"
AE2 = "ae2_horizon"


def tool(name):
    return runpy.run_path(str(TOOLS / f"{name}.py"))


CORE = tool("ae2-harvest")


def read(name):
    return json.loads((ROOT / "pack" / f"{name}.json").read_bytes())


def core_metadata(root=ROOT):
    """Read both the published Core and the exact locally rebuilt edition."""
    content = json.loads((root / "pack/content.lock.json").read_bytes())
    original = content[CORE["KEY"]]
    if (original["file"], original["sha256"]) != (CORE["FILE"], CORE["ORIGINAL"]):
        raise ValueError("Infinity Core pickaxe repair source pin changed")
    old = (root / "dist" / original["file"]).read_bytes()
    if sha256(old).hexdigest() != original["sha256"]:
        raise ValueError("Infinity Core stock archive differs from its pin")
    new = CORE["payload"](old)
    rows = []
    for payload, expected in ((old, original["version"]), (new, original["version"] + "+infinity.1")):
        with ZipFile(BytesIO(payload)) as archive:
            manifest = tomllib.loads(archive.read("horizon-mod.toml").decode("utf8"))
        if (manifest["id"], manifest["version"], manifest["side"]) != (CORE["KEY"], expected, "both"):
            raise ValueError("Unexpected Infinity Core update manifest")
        rows.append(original | rule_fields(manifest) | {"sha256": sha256(payload).hexdigest()})
    if rows[1]["sha256"] != CORE["SHA256"]:
        raise ValueError("Rebuilt Infinity Core differs from the pickaxe repair pin")
    return tuple(rows)


def runtime(*, legacy_core=False, atm_seeds=False, safe_quarry=False, job_controls=False,
            mek_upgrades=False, mining_trial=False, legacy_mining_trial=False):
    """Use source digests for compiled mods and archive digests for data and WASM."""
    if mining_trial and legacy_mining_trial:
        raise ValueError("Choose either the current or the legacy Workshop mining trial")
    mining_trial = mining_trial or legacy_mining_trial
    if legacy_core and (atm_seeds or safe_quarry or job_controls or mek_upgrades or mining_trial):
        raise ValueError("Optional profiles require the current Workshop build")
    if job_controls and mining_trial:
        raise ValueError("Workshop job controls and mining trial checks are mutually exclusive")
    record = read("workshop-outlands")
    ae2 = read("workshop-terminal")["ae2"]
    if job_controls:
        ae2 = tool("complete-workshop")["controls_pin"](ae2)
    original_core, repaired_core = core_metadata()
    core_key = CORE["KEY"]
    for role in ("client", "server"):
        if record[role][core_key] != original_core["sha256"]:
            raise ValueError("Legacy Workshop Infinity Core pin changed")
        record[role][core_key] = (original_core if legacy_core else repaired_core)["sha256"]
        record[role][AE2] = ae2["sha256"]
        record[role]["vaststar"] = read("workshop-layers")["vaststar_sha256"]
    record["client"]["durabilityviewer"] = read("tool-wear")["sha256"]
    if mining_trial:
        mining = tool("workshop-mining")
        mining["apply_pins"](record, ae2, edition=mining["trial_pins"](legacy=legacy_mining_trial))
    native = tool("install-workshop")["projects"](atm_seeds=atm_seeds, safe_quarry=safe_quarry,
                                                   mek_upgrades=mek_upgrades)
    return {role: record[role] for role in ("client", "server")} | {
        "native": {key: pin["sha256"] for key, pin in native.items()}
    }


def fingerprint(artifacts):
    return sha256(json.dumps(artifacts, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def native_inputs(artifacts, caches=()):
    """Bind release inputs to the reviewed sources before local Workshop patches."""
    target, pins = tool("check-trial")["native_pins"](foundry_jei=True)
    original = read("workshop-outlands")["native"]
    if original.keys() != pins.keys() or pins.keys() != artifacts["native"].keys():
        raise ValueError("Incomplete Workshop native source pins")
    route = read("foundry-jei")["local_integrations"]["dimstorage"]
    if route["source_sha256"] != original["dimstorage"]:
        raise ValueError("Workshop DimStorage routing source differs from the reviewed baseline")
    for key, pin in pins.items():
        if pin.get("source_sha256", original[key]) != original[key]:
            raise ValueError(f"Workshop native source pin differs from its baseline: {key}")
    original["dimstorage"] = route["original_source_sha256"]

    verified = set()
    if caches:
        archive_tools = tool("trial-sources")
        for key, pin in pins.items():
            name = archive_tools["released_filename"](pin["url"])
            for folder in caches:
                path = folder / name
                if (not path.is_symlink() and path.is_file()
                        and verify_native_archive(path, key, pin, original[key], target, archive_tools["check_paths"])):
                    verified.add(key)
                    break
    return pins, verified


def verify_native_archive(path, key, pin, source_sha256, target, check_paths):
    """Verify the archive digest, native manifest and unmodified compilation tree."""
    with path.open("rb") as stream:
        if file_digest(stream, "sha256").hexdigest() != pin["sha256"]:
            return False
        with ZipFile(stream) as archive:
            check_paths(archive)
            manifest = tomllib.loads(archive.read("horizon-mod.toml").decode("utf8"))
            identity = {"id": key, "version": pin["version"], "api": target["api"],
                        "side": pin.get("side", "both")}
            if (any(manifest.get(field) != value for field, value in identity.items())
                    or "native" not in manifest or "wasm" in manifest):
                raise ValueError(f"Unexpected Workshop native archive manifest: {key}")
            digest = sha256()
            members = sorted(item.filename for item in archive.infolist()
                             if not item.is_dir() and item.filename != "uses.json")
            for filename in members:
                digest.update(filename.encode())
                digest.update(archive.getinfo(filename).file_size.to_bytes(8, "little"))
                with archive.open(filename) as member:
                    for block in iter(lambda: member.read(128 * 1024), b""):
                        digest.update(block)
            if digest.hexdigest() != source_sha256:
                raise ValueError(f"Workshop native archive differs from its original source tree: {key}")
    return True


def rule_fields(manifest):
    entry = {key: manifest[key] for key in ("version", "side")}
    for field in ("dependencies", "incompatible"):
        if not manifest.get(field):
            continue
        entries = {}
        for key, rule in manifest[field].items():
            if isinstance(rule, dict):
                rule = ({"version": rule["version"], "optional": True}
                        if rule.get("optional") else rule["version"])
            entries[key] = rule
        entry[field] = dict(sorted(entries.items()))
    return entry


def verify(rows, artifacts):
    if rows["runtime_sha256"] != fingerprint(artifacts):
        raise ValueError("Workshop package hashes changed. Regenerate the Workshop update lock.")
    mods = rows["packages"]
    client, server, native = (artifacts[key] for key in ("client", "server", "native"))
    if set(client) & set(native) or mods.keys() != client.keys() | native.keys():
        raise ValueError("Wrong Workshop runtime package set")
    core_key = CORE["KEY"]
    core = next((pin for pin in core_metadata() if pin["sha256"] == client[core_key]), None)
    if core is None or mods[core_key] != rule_fields(core):
        raise ValueError("Workshop Infinity Core manifest differs from its archive")
    if {k: h for k, h in client.items() if mods[k]["side"] != "client"} != server:
        raise ValueError("Workshop server archive selection changed")
    pins = {}
    for key, digest in (client | native).items():
        row = mods[key]
        if key in native and row["side"] != "both":
            raise ValueError(f"Unexpected native role for {key}")
        pins[key] = row | {"sha256": digest}
    return pins


def collect(profile, *, legacy_core=False, atm_seeds=False, safe_quarry=False, job_controls=False,
            mek_upgrades=False, mining_trial=False, legacy_mining_trial=False):
    workshop = profile / "Workshop"
    expected = runtime(legacy_core=legacy_core, atm_seeds=atm_seeds, safe_quarry=safe_quarry,
                       job_controls=job_controls, mek_upgrades=mek_upgrades, mining_trial=mining_trial,
                       legacy_mining_trial=legacy_mining_trial)
    observed = tool("complete-workshop")["inventory"](workshop, workshop, client=profile)
    if any(observed[role] != expected[role] for role in ("client", "server")):
        raise ValueError("Expected reviewed Workshop client and server archives")
    packages = {}
    mining = {}
    if mining_trial or legacy_mining_trial:
        rules = tool("workshop-mining")
        mining = rules["trial_pins"](legacy=True) if legacy_mining_trial else rules["PINS"]
    for path in (profile / "horizon-mods").glob("*.hmod"):
        with ZipFile(path) as archive:
            data = tomllib.loads(archive.read("horizon-mod.toml").decode())
        pin = mining.get(data["id"])
        if pin and (path.name, data["version"]) != (pin["file"], pin["version"]):
            raise ValueError(f"Unexpected Workshop mining trial archive manifest or filename: {data['id']}")
        packages[data["id"]] = rule_fields(data)
    check = tool("check-trial")
    mek = tool("workshop-mekanism") if mek_upgrades else None
    projects = tool("install-workshop")["projects"](atm_seeds=atm_seeds, safe_quarry=safe_quarry,
                                                    mek_upgrades=mek_upgrades)
    for key, pin in projects.items():
        folder = workshop / "native-source" / key
        verify_source = mek["verify_source"] if mek and key == mek["MOD"] else check["source_hash"]
        if verify_source(folder) != expected["native"][key]:
            raise ValueError(f"Changed Workshop project {key}")
        data = tomllib.loads((folder / "horizon-mod.toml").read_text("utf8"))
        if (data["id"], data["version"]) != (key, pin["version"]):
            raise ValueError(f"Wrong native manifest for {key}")
        packages[key] = rule_fields(data)
    result = {"runtime_sha256": fingerprint(expected), "packages": dict(sorted(packages.items()))}
    verify(result, expected)
    return result


def legacy_core_rows(rows):
    """Compare a stopped legacy fixture with the original Core without replacing the live lock."""
    original, _ = core_metadata()
    key = CORE["KEY"]
    return {"runtime_sha256": fingerprint(runtime(legacy_core=True)),
            "packages": rows["packages"] | {key: rule_fields(original)}}


def variant_rows(rows, *, atm_seeds=False, safe_quarry=False, job_controls=False, mek_upgrades=False,
                 mining_trial=False, legacy_mining_trial=False):
    """Derive optional Workshop hashes and roles from the verified standard lock."""
    stock = runtime()
    verify(rows, stock)
    variant = runtime(atm_seeds=atm_seeds, safe_quarry=safe_quarry, job_controls=job_controls,
                      mek_upgrades=mek_upgrades, mining_trial=mining_trial,
                      legacy_mining_trial=legacy_mining_trial)
    source = stock["native"].copy()
    for enabled, name in ((atm_seeds, "workshop-seeds"), (safe_quarry, "workshop-quarry"),
                          (mek_upgrades, "workshop-mekanism")):
        if enabled:
            rules = tool(name)
            key = rules["MOD"]
            if source[key] != rules["STOCK"]:
                raise ValueError(f"Unexpected Workshop source baseline: {key}")
            if name == "workshop-mekanism" and rows["packages"][key] != {"version": rules["VERSION"], "side": "both"}:
                raise ValueError("Unexpected Workshop Mekanism manifest baseline")
            source[key] = rules["CANDIDATE"]
    expected = stock | {"native": source}
    packages = rows["packages"]
    if job_controls:
        ae2 = read("workshop-terminal")["ae2"]
        controls = tool("complete-workshop")["controls_pin"](ae2)
        baseline = packages[AE2]
        if (baseline["version"], baseline["side"]) != (ae2["version"], "both"):
            raise ValueError("Unexpected Workshop AE2 manifest baseline")
        packages = packages | {AE2: baseline | {"version": controls["version"]}}
        for role in ("client", "server"):
            expected[role] = stock[role] | {AE2: controls["sha256"]}
    if mining_trial or legacy_mining_trial:
        ae2 = read("workshop-terminal")["ae2"]
        mining = tool("workshop-mining")
        edition = mining["trial_pins"](legacy=legacy_mining_trial)
        baseline = {
            AE2: {"version": ae2["version"], "side": "both"},
            "gearbox_veinminer": {"version": read("pack.lock")["gearbox_veinminer"]["version"], "side": "both"},
            "autopickup": rule_fields(read("expansion.lock")["mods"]["autopickup"]),
        }
        for key, row in baseline.items():
            if packages[key] != row:
                raise ValueError(f"Unexpected Workshop mining trial manifest baseline: {key}")
        packages = packages | {
            key: baseline[key] | {"version": pin["version"]} for key, pin in edition.items()
        }
        expected.update({role: stock[role].copy() for role in ("client", "server")})
        mining["apply_pins"](expected, ae2, edition=edition)
    if variant != expected:
        raise ValueError("Unexpected Workshop optional inputs")
    return rows | {"runtime_sha256": fingerprint(variant), "packages": packages}


def seed_rows(rows):
    return variant_rows(rows, atm_seeds=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile", type=Path, help="Stopped Workshop profile with its Workshop folder")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--write", action="store_true", help="Regenerate the tracked metadata after verification")
    mode.add_argument("--legacy-core", action="store_true", help="Compare with the reviewed legacy Infinity Core archive")
    parser.add_argument("--atm-seeds", action="store_true", help="Check the one-seed build against the standard lock")
    parser.add_argument("--safe-quarry", action="store_true", help="Check the fixed Builder against the standard lock")
    archive_variant = parser.add_mutually_exclusive_group()
    archive_variant.add_argument("--job-controls", action="store_true",
                                 help="Check the AE2 job controls build against the standard lock")
    archive_variant.add_argument("--mining-trial", action="store_true",
                                 help="Check the reviewed AE2, Vein Miner and AutoPickup trial archives")
    archive_variant.add_argument("--legacy-mining-trial", action="store_true",
                                 help="Check a reviewed older mining trial with AutoPickup .2")
    parser.add_argument("--mek-upgrades", action="store_true",
                        help="Check the configurable Mekanism source and SDK usage against the standard lock")
    options = parser.parse_args(argv)
    variants = {"atm_seeds": options.atm_seeds, "safe_quarry": options.safe_quarry,
                "job_controls": options.job_controls}
    if options.mek_upgrades:
        variants["mek_upgrades"] = True
    if options.mining_trial:
        variants["mining_trial"] = True
    if options.legacy_mining_trial:
        variants["legacy_mining_trial"] = True
    optional = any(variants.values())
    if optional and (options.write or options.legacy_core):
        parser.error("Optional profiles are read-only checks against the current standard lock")
    actual = collect(options.profile, legacy_core=options.legacy_core, **variants)
    if options.write:
        LOCK.write_bytes((json.dumps(actual, indent=2) + "\n").encode())
    else:
        expected = json.loads(LOCK.read_bytes())
        if options.legacy_core:
            expected = legacy_core_rows(expected)
        elif optional:
            expected = variant_rows(expected, **variants)
        if actual != expected:
            parser.error("Installed Workshop manifest metadata differs from the update lock")
    print(f"Verified {len(actual['packages'])} Workshop manifests.")


if __name__ == "__main__":
    main()
