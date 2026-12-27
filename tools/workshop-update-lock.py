"""Read Workshop manifest metadata from the exact reviewed installation, offline."""
import argparse
from hashlib import file_digest, sha256
import json
from pathlib import Path
import runpy
import tomllib
from zipfile import ZipFile


TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parent
LOCK = ROOT / "pack/workshop-update-roles.json"


def tool(name):
    return runpy.run_path(str(TOOLS / f"{name}.py"))


def read(name):
    return json.loads((ROOT / "pack" / f"{name}.json").read_bytes())


def runtime():
    """Use source digests for compiled mods and archive digests for data and WASM."""
    record = read("workshop-outlands")
    ae2 = read("workshop-terminal")["ae2"]
    for role in ("client", "server"):
        record[role]["ae2_horizon"] = ae2["sha256"]
        record[role]["vaststar"] = read("workshop-layers")["vaststar_sha256"]
    record["client"]["durabilityviewer"] = read("tool-wear")["sha256"]
    native = tool("install-workshop")["projects"]()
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
    if {k: h for k, h in client.items() if mods[k]["side"] != "client"} != server:
        raise ValueError("Workshop server archive selection changed")
    pins = {}
    for key, digest in (client | native).items():
        row = mods[key]
        if key in native and row["side"] != "both":
            raise ValueError(f"Unexpected native role for {key}")
        pins[key] = row | {"sha256": digest}
    return pins


def collect(profile):
    workshop = profile / "Workshop"
    expected = runtime()
    observed = tool("complete-workshop")["inventory"](workshop, workshop, client=profile)
    if any(observed[role] != expected[role] for role in ("client", "server")):
        raise ValueError("Expected reviewed Workshop client and server archives")
    packages = {}
    for path in (profile / "horizon-mods").glob("*.hmod"):
        with ZipFile(path) as archive:
            data = tomllib.loads(archive.read("horizon-mod.toml").decode())
        packages[data["id"]] = rule_fields(data)
    check = tool("check-trial")
    for key, pin in tool("install-workshop")["projects"]().items():
        folder = workshop / "native-source" / key
        if check["source_hash"](folder) != expected["native"][key]:
            raise ValueError(f"Changed Workshop project {key}")
        data = tomllib.loads((folder / "horizon-mod.toml").read_text("utf8"))
        if (data["id"], data["version"]) != (key, pin["version"]):
            raise ValueError(f"Wrong native manifest for {key}")
        packages[key] = rule_fields(data)
    result = {"runtime_sha256": fingerprint(expected), "packages": dict(sorted(packages.items()))}
    verify(result, expected)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile", type=Path, help="Stopped Workshop profile with its Workshop folder")
    parser.add_argument("--write", action="store_true", help="Regenerate the tracked metadata after verification")
    options = parser.parse_args()
    actual = collect(options.profile)
    if options.write:
        LOCK.write_bytes((json.dumps(actual, indent=2) + "\n").encode())
    elif actual != json.loads(LOCK.read_bytes()):
        parser.error("Installed Workshop manifest metadata differs from the update lock")
    print(f"Verified {len(actual['packages'])} Workshop manifests.")
