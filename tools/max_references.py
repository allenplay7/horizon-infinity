"""Audit the four original downloads and the 98 world registrations in Max."""

from hashlib import sha256, sha512
import json
from pathlib import Path
import tomllib
from zipfile import ZipFile

PROVIDER = "infinity_local_world_registrations"
COUNTS = {"nullscape": 4, "structory": 15, "structory_towers": 21, "t_and_t": 58}
# Canonical path -> SHA-256 map from the previously mounted, reviewed definitions.
DEFINITIONS = "3da2c22a6cbdea1cf75f4216128c846cbc61ab092e0becbd53789d53b5496a7f"


def verify_selection(manifest, store, *, cache=None, log=""):
    """Read exact data members only. Never execute, fetch or unpack a JAR."""
    jars = manifest["jar"]
    if len(jars) != 4 or {j["id"]: len(j["take"]) for j in jars} != COUNTS:
        raise ValueError("Unexpected original world inputs")
    definitions = {}
    for row in jars:
        digest = row["sha512"]
        if len(digest) != 128 or not all(c in "0123456789abcdef" for c in digest):
            raise ValueError("Invalid original world file hash")
        file = store / (digest + ".jar")
        if file.is_symlink() or sha512(file.read_bytes()).hexdigest() != digest:
            raise ValueError(f"Changed original world file for {row['id']}")
        with ZipFile(file) as archive:
            names = archive.namelist()
            selected = {name for name in names if any(
                name == path or name.startswith(path + "/") for path in row["take"])}
            if (len(names) != len(set(names)) or selected != set(row["take"])
                    or len(selected) != len(row["take"]) or selected & definitions.keys()):
                raise ValueError(f"Ambiguous or missing registration in {row['id']}")
            for path in selected:
                definitions[path] = sha256(archive.read(path)).hexdigest()

    digest = sha256(json.dumps(definitions, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    if digest != DEFINITIONS:
        raise ValueError("Original definitions differ from the previously reviewed 98 entries")
    result = {"originals": len(jars), "definitions": len(definitions), "sha256": digest}
    if cache is not None:
        result["bound"] = check_bindings(cache, jars, definitions, log)
    return result


def check_bindings(cache, jars, definitions, log):
    """Confirm the engine mounted these originals and used each byte-exact definition."""
    used = json.loads((cache / "horizon-mod-jar-inputs.json").read_bytes())
    rows = [entry for entry in used if PROVIDER in entry.get("owners", [])]
    accepted = {entry["jar"]["id"]: entry for entry in rows}
    if len(rows) != 4 or accepted.keys() != COUNTS.keys():
        raise ValueError("World provider is missing original inputs at runtime")
    for jar in jars:
        row = accepted[jar["id"]]
        if (row["owners"] != [PROVIDER] or row["side"] != "both" or row["url"] != jar["url"]
                or any(row["jar"][field] != jar[field] for field in ("version", "sha512"))):
            raise ValueError(f"Engine used unexpected original metadata for {jar['id']}")
    if "Horizon: worldgen data loaded in" not in log:
        raise ValueError("Missing world generation startup receipt")
    tables = {kind: json.loads((cache / "worldgen" / (kind + "s.json")).read_bytes())
              for kind in ("structure", "biome")}
    for path, expected in definitions.items():
        _, namespace, _, kind, name = path.split("/", 4)
        identifier = namespace + ":" + name.removesuffix(".json")
        raw = tables[kind].get(identifier)
        if not isinstance(raw, str) or sha256(raw.encode()).hexdigest() != expected:
            raise ValueError(f"Changed or missing world registration {identifier}")
    return len(definitions)


def verify(home, pin, *, store=None, cache=None, log=""):
    path = home / "horizon-mods" / (PROVIDER + ".hmod")
    if sha256(path.read_bytes()).hexdigest() != pin["sha256"]:
        raise ValueError("Unreviewed reference provider")
    with ZipFile(path) as package:
        if package.namelist() != ["horizon-mod.toml"]:
            raise ValueError("Expected a manifest-only registration provider")
        manifest = tomllib.loads(package.read("horizon-mod.toml").decode())
    if manifest["id"] != PROVIDER or manifest["version"] != pin["version"]:
        raise ValueError("Unexpected reference provider ID or version")
    return verify_selection(manifest, Path(store) if store else home / "jars", cache=cache, log=log)
