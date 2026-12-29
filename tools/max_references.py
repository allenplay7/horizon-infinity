"""Audit the four original downloads and the 98 world registrations in Max."""

from hashlib import sha256, sha512
from io import BytesIO
import json
from pathlib import Path
import re
import tomllib
from zipfile import ZipFile, ZipInfo

PROVIDER = "infinity_local_world_registrations"
COUNTS = {"nullscape": 4, "structory": 15, "structory_towers": 21, "t_and_t": 58}
# Canonical path -> SHA-256 map from the previously mounted, reviewed definitions.
DEFINITIONS = "3da2c22a6cbdea1cf75f4216128c846cbc61ab092e0becbd53789d53b5496a7f"


def build_references():
    """Reproduce the manifest-only provider without downloading or shipping any original data."""
    pack = Path(__file__).resolve().parents[1] / "pack"
    originals = json.loads((pack / "world-originals.json").read_bytes())
    reviewed = json.loads((pack / "world-registrations.json").read_bytes())
    return reference_archive(originals, reviewed["definitions"])


def reference_archive(originals, definitions):
    members = {d["member"]: d["sha256"] for d in definitions}
    digest = sha256(json.dumps(members, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    if (digest != DEFINITIONS or len(members) != len(definitions)
            or {d["zip"] for d in definitions} != originals.keys()):
        raise ValueError("Changed or duplicate reviewed world definitions")
    if len(originals) != len(COUNTS) or {r["id"] for r in originals.values()} != COUNTS.keys():
        raise ValueError("Unexpected original world providers")
    lines = [
        f'id = "{PROVIDER}"', 'name = "Infinity World Registration References"',
        'version = "0.1.0+originals.1"', 'description = "Layer only the reviewed original-world registration paths."',
        'authors = ["Horizon Infinity contributors"]', 'api = "0.2"', 'side = "both"',
        'capabilities = ["registries"]', "",
    ]
    for source, jar in sorted(originals.items(), key=lambda pair: Path(pair[0]).stem):
        take = sorted(d["member"] for d in definitions if d["zip"] == source)
        if (len(take) != COUNTS[jar["id"]] or not re.fullmatch("[a-f0-9]{128}", jar["sha512"])
                or not jar["url"].startswith("https://cdn.modrinth.com/data/")):
            raise ValueError(f"Invalid reference for {source}")
        lines.append("[[jar]]")
        for key in ("id", "version", "sha512", "url"):
            lines.append(f"{key} = {json.dumps(jar[key])}")
        lines.extend([f"take = {json.dumps(take)}", ""])
    stream = BytesIO()
    with ZipFile(stream, "w") as archive:
        info = ZipInfo("horizon-mod.toml")
        info.create_system = 0
        archive.writestr(info, "\n".join(lines).encode())
    return stream.getvalue()


def verify_selection(manifest, store, *, cache=None, log="", server_log=None):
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
        generator = generation_source(log, server_log)
        result["bound"] = check_bindings(cache, jars, definitions)
        if generator == "dedicated":
            result["worldgen_source"] = generator
    return result


def generation_source(log, server_log):
    """A network guest receives the server's biome registry and never starts its own generator."""
    marker = "Horizon: worldgen data loaded in"
    if marker in log:
        return "local"
    guest = re.findall(r"chunkmap: map data folder worlds/mp_127_0_0_1_(\d+)\s*$", log, re.M)
    if server_log and len(guest) == 1 and marker in server_log:
        port = re.findall(r"Starting Minecraft server on 127\.0\.0\.1:(\d+)\s*$", server_log, re.M)
        login = re.search(r"\[/127\.0\.0\.1:\d+\] logged in with entity id ", server_log)
        if guest == port and login and "Horizon: first frame" in log:
            return "dedicated"
    raise ValueError("Missing world generation startup receipt or matching dedicated server log")


def check_bindings(cache, jars, definitions):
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
    tables = {kind: json.loads((cache / "worldgen" / (kind + "s.json")).read_bytes())
              for kind in ("structure", "biome")}
    for path, expected in definitions.items():
        _, namespace, _, kind, name = path.split("/", 4)
        identifier = namespace + ":" + name.removesuffix(".json")
        raw = tables[kind].get(identifier)
        if not isinstance(raw, str) or sha256(raw.encode()).hexdigest() != expected:
            raise ValueError(f"Changed or missing world registration {identifier}")
    return len(definitions)


GEM_PROVIDER = "261fa1db1c655ee1761e49b31ca29774ead5e4bc1cfdbcbee2ff650867b7b901"
GEM_NOTICE = "6631036b78a061c83487a3009768cb6c8c02dbf23f8d466dccb20741073fe638"
GEM_ROOT = f"data/{PROVIDER}/datapacks/silent_gems_features/"


def gem_features(package, manifest):
    """Validate the optional reviewed pack finder independently of the JAR downloads."""
    extra = {"horizon-mod.toml", "mod.wasm", "uses.json", "src/lib.rs", "Cargo.lock", "Cargo.toml",
             GEM_ROOT + "pack.mcmeta", GEM_ROOT + "license-silent-gems.txt"}
    with ZipFile(BytesIO(build_references())) as old:
        originals = tomllib.loads(old.read("horizon-mod.toml").decode())["jar"]
    if (manifest["id"] != PROVIDER or manifest["version"] != "0.1.2" or manifest.get("dependencies")
            or manifest["jar"] != originals or manifest["capabilities"] != ["registries"]
            or sha512(package.read("mod.wasm")).hexdigest() != manifest["wasm"]["sha512"]
            or sha256(package.read(GEM_ROOT + "license-silent-gems.txt")).hexdigest() != GEM_NOTICE):
        raise ValueError("Changed World Registrations code, references or licensing")
    files = set(package.namelist()) - extra
    prefix = GEM_ROOT + "data/silentgems/worldgen/feature/"
    if (len(files) != 28 or len(package.namelist()) != 28 + len(extra)
            or not extra <= set(package.namelist())
            or any(not f.startswith(prefix) or not f.endswith(".json") for f in files)):
        raise ValueError("Expected exactly 28 embedded Silent Gems definitions")
    return {name[len(prefix):]: package.read(name) for name in files}


def verify_gems(home, package, manifest):
    features = gem_features(package, manifest)
    prefix = "data/silentgems/worldgen/configured_feature/"
    with ZipFile(home / "horizon-mods/silentgems.hmod") as gems:
        original = {path[len(prefix):]: gems.read(path) for path in gems.namelist()
                    if path.startswith(prefix) and path.endswith(".json")}
    if original != features:
        raise ValueError("Embedded ore definitions differ from the installed Silent Gems release")
    return features


def verify(home, pin, *, store=None, cache=None, log="", server_log=None):
    path = home / "horizon-mods" / (PROVIDER + ".hmod")
    if sha256(path.read_bytes()).hexdigest() != pin["sha256"]:
        raise ValueError("Unreviewed reference provider")
    with ZipFile(path) as package:
        manifest = tomllib.loads(package.read("horizon-mod.toml").decode())
        if pin["sha256"] == GEM_PROVIDER:
            verify_gems(home, package, manifest)
        elif package.namelist() != ["horizon-mod.toml"]:
            raise ValueError("Expected a manifest-only registration provider")
    if manifest["id"] != PROVIDER or manifest["version"] != pin["version"]:
        raise ValueError("Unexpected reference provider ID or version")
    return verify_selection(manifest, Path(store) if store else home / "jars",
                            cache=cache, log=log, server_log=server_log)
