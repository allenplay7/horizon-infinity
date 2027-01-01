"""Audit the four original downloads and the 98 world registrations in Max."""

from copy import copy
from hashlib import sha256, sha512
from io import BytesIO
import json
from pathlib import Path
import re
import runpy
import tomllib
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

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
STRUCTURE_PROVIDER = "dc9dacac9ce61aaf836a2b3b498a4a695629781bfffff48fba411c85d75d9e2f"
GARDEN_PROVIDER = "9ec26261be1bd34cbdb99671f9901819df012ac2d14bd5530aaf42c3ce6ab9ee"
ORCHARD_PROVIDER = "27768d4450f1dcc0e49b9c2cb5633a87ff3063a821c21491c6d97e7f98da0e03"
ORCHARD_VERSION = "0.1.6"
APIARY_VERSION = "0.1.7"
APIARY_PROVIDER = "7b461a7023b0e48bae3f65daffe122567b05f859f45e1a3f1b34ca052325f167"
PATCH_VERSION = "0.1.8"
PATCH_PROVIDER = "cb6860b04a28a0bf460ae2dd06f09e885668fe8beee42d359960a030b722e186"
PATCH_ADDITIONS = "1d123b11c94a8820e69e29908694a3a8024101288fbf1783b08fa3ee3daad7b4"
QUEST_ATLAS = json.loads(
    (Path(__file__).resolve().parents[1] / "registry/max-quest-atlas-trial.json").read_bytes()
)
ATLAS_VERSION = QUEST_ATLAS["world_registrations"]["version"]
ATLAS_PROVIDER = QUEST_ATLAS["world_registrations"]["sha256"]
ATLAS_RESOURCES = json.loads(
    (Path(__file__).resolve().parents[1] / "registry/max-atlas-resources-trial.json").read_bytes()
)
RESOURCE_VERSION = ATLAS_RESOURCES["world_registrations"]["version"]
RESOURCE_PROVIDER = ATLAS_RESOURCES["world_registrations"]["sha256"]
ATLAS_DROPS = json.loads(
    (Path(__file__).resolve().parents[1] / "registry/max-atlas-drops-trial.json").read_bytes()
)
DROPS_VERSION = ATLAS_DROPS["world_registrations"]["version"]
DROPS_PROVIDER = ATLAS_DROPS["world_registrations"]["sha256"]
ATLAS_STORAGE = json.loads(
    (Path(__file__).resolve().parents[1] / "registry/max-atlas-storage-trial.json").read_bytes()
)
STORAGE_VERSION = ATLAS_STORAGE["world_registrations"]["version"]
STORAGE_PROVIDER = ATLAS_STORAGE["world_registrations"]["sha256"]
TRAIL_VERSION = "0.1.13"
TRAIL_LOCK = Path(__file__).resolve().parents[1] / "registry/max-atlas-trail-trial.json"
ATLAS_TRAIL = json.loads(TRAIL_LOCK.read_bytes()) if TRAIL_LOCK.is_file() else None
TRAIL_PROVIDERS = {ATLAS_TRAIL["world_registrations"]["sha256"]: TRAIL_VERSION} if ATLAS_TRAIL else {}
RITUAL_VERSION = "0.1.14"
RITUAL_LOCK = TRAIL_LOCK.with_name("max-atlas-ritual-trial.json")
ATLAS_RITUAL = json.loads(RITUAL_LOCK.read_bytes()) if RITUAL_LOCK.is_file() else None
if ATLAS_RITUAL:
    ritual_provider = ATLAS_RITUAL["world_registrations"]
    if ritual_provider["version"] != RITUAL_VERSION or ritual_provider["sha256"] in TRAIL_PROVIDERS:
        raise ValueError("Expected the distinct Ritual Atlas provider")
    TRAIL_PROVIDERS[ritual_provider["sha256"]] = RITUAL_VERSION
CRUSHER_VERSION = "0.1.15"
CRUSHER_LOCK = TRAIL_LOCK.with_name("max-atlas-crusher-trial.json")
ATLAS_CRUSHER = json.loads(CRUSHER_LOCK.read_bytes()) if CRUSHER_LOCK.is_file() else None
if ATLAS_CRUSHER:
    crusher_provider = ATLAS_CRUSHER["world_registrations"]
    if crusher_provider["version"] != CRUSHER_VERSION or crusher_provider["sha256"] in TRAIL_PROVIDERS:
        raise ValueError("Expected the distinct Crusher Atlas provider")
    TRAIL_PROVIDERS[crusher_provider["sha256"]] = CRUSHER_VERSION
COOP_VERSION = "0.1.16"
COOP_LOCK = TRAIL_LOCK.with_name("max-atlas-coop-trial.json")
ATLAS_COOP = json.loads(COOP_LOCK.read_bytes()) if COOP_LOCK.is_file() else None
if ATLAS_COOP:
    coop_provider = ATLAS_COOP["world_registrations"]
    if coop_provider["version"] != COOP_VERSION or coop_provider["sha256"] in TRAIL_PROVIDERS:
        raise ValueError("Expected the distinct Co-op Atlas provider")
    TRAIL_PROVIDERS[coop_provider["sha256"]] = COOP_VERSION
STORAGE_VERSIONS = (STORAGE_VERSION, TRAIL_VERSION, RITUAL_VERSION, CRUSHER_VERSION, COOP_VERSION)
PATCH_VERSIONS = (PATCH_VERSION, ATLAS_VERSION, RESOURCE_VERSION, DROPS_VERSION, *STORAGE_VERSIONS)
APIARY_VERSIONS = (APIARY_VERSION, *PATCH_VERSIONS)
TOP_POWAH_VERSIONS = (ORCHARD_VERSION, *APIARY_VERSIONS)
ORCHARD_BASE_MEMBERS = "4d175e205e93e91094b709ed9fb91d56dcc948e6500db6fcdab9a6238c8f05aa"
GARDEN_PROVIDERS = (
    GARDEN_PROVIDER, ORCHARD_PROVIDER, APIARY_PROVIDER, PATCH_PROVIDER, ATLAS_PROVIDER,
    RESOURCE_PROVIDER, DROPS_PROVIDER, STORAGE_PROVIDER, *TRAIL_PROVIDERS,
)
STRUCTURE_PROVIDERS = (STRUCTURE_PROVIDER, *GARDEN_PROVIDERS)
GEM_PROVIDERS = {
    GEM_PROVIDER: "0.1.2", STRUCTURE_PROVIDER: "0.1.3", GARDEN_PROVIDER: "0.1.5",
    ORCHARD_PROVIDER: ORCHARD_VERSION, APIARY_PROVIDER: APIARY_VERSION, PATCH_PROVIDER: PATCH_VERSION,
    ATLAS_PROVIDER: ATLAS_VERSION, RESOURCE_PROVIDER: RESOURCE_VERSION, DROPS_PROVIDER: DROPS_VERSION,
    STORAGE_PROVIDER: STORAGE_VERSION, **TRAIL_PROVIDERS,
}
REGIONS = "regions_unexplored"
SIGNED_REGIONS = "880ec70cc301c261ee633ea529c588e7ffaaaf5ad6e2148296cfaba03703a58e"
POWAH = "powah"
STOCK_POWAH = "9ef58f9f38b27c3cfcdd762659a700747e87c49cfbf19b5438a87726b69ab4a0"
STRUCTURES = "repurposed_structures"
SIGNED_STRUCTURES = "3b3819935dbcc8e66c290b725deda7b0db0ff48d633905b6c79a8d80739c9a1b"
STRUCTURE_ADDITIONS = "7cedb1edf4cf493ecf9ffeae6b661f53331da3e46226a5eb16fc6358fb07451b"
GEM_MEMBERS = "ce8e78c004945a91e4336b72dea2ca7ca7426c15cacfb43aeecd43323933476d"
GEM_NOTICE = "6631036b78a061c83487a3009768cb6c8c02dbf23f8d466dccb20741073fe638"
GEM_ROOT = f"data/{PROVIDER}/datapacks/silent_gems_features/"
POWAH_ROOT = f"data/{PROVIDER}/datapacks/powah_ore_loot/"
ORCHARD_POWAH_PACK_ID = f"mod/{PROVIDER}:{POWAH_ROOT.rstrip('/')}"

# The only new Garden members, relative to the existing required data pack.
GARDEN_ADDITIONS = {
    "data/powah/loot_table/blocks/deepslate_uraninite_ore.json":
        "eac916342ffb25fd91e245af11aea687bcd56fe0173bd663cd21707dec221668",
    "data/powah/loot_table/blocks/deepslate_uraninite_ore_dense.json":
        "6642595a8dbfd64ac2cd34472070d0df3cb3f8488c6dcafb562c4ed7dd390632",
    "data/powah/loot_table/blocks/deepslate_uraninite_ore_poor.json":
        "ac88f5317656a8818ba978ea17e7c30d35968cddba0dae06142900b6fa548664",
    "data/powah/loot_table/blocks/uraninite_ore.json":
        "5e1117c60eb89732603743bdd8aeb4ccc41295b3cded56f7feb016bdd88fab84",
    "data/powah/loot_table/blocks/uraninite_ore_dense.json":
        "46c5dd70b48a9c0b61b65a7ee3b7b8e75c73b95912de8de9f09940d41d4e825d",
    "data/powah/loot_table/blocks/uraninite_ore_poor.json":
        "77645c3b64f564c626fedcb9a03a91a4bdf80e40b6d6cfefd5b25a67bf5674c8",
    "data/regions_unexplored/worldgen/feature/hyacinth_flowers.json":
        "f4e0528b796650acb0e8d29497b85d61c774baf4d7761b854592f86646155bcc",
    "data/regions_unexplored/worldgen/feature/patch_tall_flowers.json":
        "aa8856b5aae3a5df845e540f8e10d293b8d0f0654d7f80a1fa22126fc29a344d",
    "data/regions_unexplored/worldgen/noise/shield.json":
        "ee26b69b9f29908817767fb44823f97e9bb5344bb7742a46658701ccd8227847",
    "data/regions_unexplored/worldgen/noise/weighted.json":
        "1e691c29b0723dd80864f94b8d891d61d351033b67709924f7c76a54ac27604e",
    "data/regions_unexplored/worldgen/placed_feature/mineral_pool.json":
        "03cd95e5b819732acbaabfd744134c19a6917e14b412f2d95f032b7c7abb6a3a",
    "data/regions_unexplored/worldgen/placed_feature/moss_patch_with_water.json":
        "15e70c6ab2c6d7a3fb2e4d9fd1140b9576068110b19db935dd2b826fc4ccdde6",
    "data/regions_unexplored/worldgen/placed_feature/moss_patch_with_water_rare.json":
        "b68a5a75866b710bfa1e32dbe71be0622063114b210eab9158fd879f6e681de1",
    "data/regions_unexplored/worldgen/placed_feature/moss_patch_with_water_uncommon.json":
        "766e58905e41548cef267614adddc7f1685c85c1807ef33d6ca3cdf553ebb859",
    "data/repurposed_structures/worldgen/feature/lily_of_the_valley.json":
        "137d6fe99fec5bba39caa2746859b52f57a4680346e9588eef22838533496bf3",
    "data/repurposed_structures/worldgen/feature/patch_large_fern_dense.json":
        "5a2570d692fc8d30bc2ca74c10f484c7f1e62d591e735d5b4a1474d1cf4c70d4",
    "data/repurposed_structures/worldgen/feature/patch_tall_grass_dense.json":
        "bcd8a3f4dd37382a074dbf36b743edb12f458d9da0521fe76824b56b1b55045b",
    "data/repurposed_structures/worldgen/feature/pile_cobblestone.json":
        "6096c7d2504328695e45e2223be8077c8edf416f18c4d2680ff31e8da141e2f4",
    "notices/powah/license":
        "d3aaaba5c9ca58106fa55f47ae1465c0cabfee8ffb7cec9bc7df55320b398359",
    "notices/powah/license-notice.md":
        "032fb3da9a4b3091c697225c3baad90b85e46962a45d08a2d6f60b617fccf68b",
    "notices/regions_unexplored/provenance.txt":
        "8a300a68cf01ea61c0e4e49a6d7df7c57d9e71205f2b3f769104eec57a444610",
}


# Exact external additions from the isolated Apiary trial. No source data is stored here.
APIARY_ADDITIONS = {
    "data/repurposed_structures/worldgen/feature/azalea_bees_05.json":
        "2609079909481224192329fb55d1fddfef6f87c6eee52484e49c96bca5c1e422",
    "data/repurposed_structures/worldgen/feature/cherry_bees_05.json":
        "75dca4c8c824f634905285acaf71256eac10143f68c2ace7fb3023433fdb3a30",
    "data/repurposed_structures/worldgen/placed_feature/azalea_bees_05.json":
        "0c1de52e8c9082c4749f5c5f5b757456204076b2fbcf21a06f10f35e876bee5f",
    "data/repurposed_structures/worldgen/placed_feature/cherry_bees_05.json":
        "e8fa952e00445c5af24e6485bde7ec1915a1e0a684e19ae98b3323803038213a",
    "notices/repurposed_structures/bee-tree-license":
        "e3a994d82e644b03a792a930f574002658412f62407f5fee083f2555c5f23118",
    "notices/repurposed_structures/bee-tree-provenance.md":
        "57c7a4d48e22686c2f6930629df92291701c011fbed91db9fc911f4749e5b69e",
}


def check_apiary_member(path, data):
    if sha256(data).hexdigest() != APIARY_ADDITIONS[path]:
        raise ValueError(f"Changed Apiary input {path}")
    return data


def apiary_additions(package):
    """Validate the six new files at their effective worldgen pack paths."""
    names = package.namelist()
    for path in APIARY_ADDITIONS:
        member = GEM_ROOT + path
        if names.count(member) != 1:
            raise ValueError(f"Missing or duplicate Apiary member {path}")
        check_apiary_member(path, package.read(member))
    return {GEM_ROOT + path for path in APIARY_ADDITIONS}


def apiary_input(directory, name):
    """Read an allowlisted regular file below the given external input directory."""
    if name not in APIARY_ADDITIONS:
        raise ValueError(f"Unexpected Apiary input path: {name}")
    parts = Path(name).parts
    path = directory
    for part in parts:
        if path.is_symlink() or path.is_junction() or not path.is_dir():
            raise ValueError(f"Invalid Apiary input directory for {name}")
        path = path / part
    if path.is_symlink() or path.is_junction() or not path.is_file():
        raise ValueError(f"Missing or invalid Apiary input {name}")
    with path.open("rb") as file:
        data = file.read(65537)
    if len(data) > 65536:
        raise ValueError(f"Apiary input too large: {name}")
    return check_apiary_member(name, data)


def build_apiary(baseline, external_dir):
    """Reproduce the private World Registrations 0.1.7 archive from external inputs."""
    if sha256(baseline).hexdigest() != ORCHARD_PROVIDER:
        raise ValueError("Expected exact Orchard 0.1.6 World Registrations baseline")
    verify_gem_provider(baseline)
    additions = {name: apiary_input(Path(external_dir), name) for name in APIARY_ADDITIONS}
    compressor = runpy.run_path(str(Path(__file__).with_name("locked_compression.py")))["locked_compression"]
    staged = BytesIO()
    with compressor(), ZipFile(BytesIO(baseline)) as original, ZipFile(staged, "w") as package:
        for member in original.infolist():
            data = original.read(member)
            if member.filename == "horizon-mod.toml":
                old = f'version = "{ORCHARD_VERSION}"'.encode()
                if data.count(old) != 1:
                    raise ValueError("Ambiguous Orchard manifest version")
                data = data.replace(old, f'version = "{APIARY_VERSION}"'.encode(), 1)
            package.writestr(copy(member), data)
        for name, data in sorted(additions.items()):
            member = ZipInfo(GEM_ROOT + name, date_time=(2026, 12, 29, 0, 0, 0))
            member.compress_type = ZIP_DEFLATED
            member.external_attr = 0o100644 << 16
            package.writestr(member, data)
    result = staged.getvalue()
    if sha256(result).hexdigest() != APIARY_PROVIDER:
        raise ValueError("Apiary output digest differs. Use matching CPython 3.14 and zlib-ng 2.2.4.")
    verify_gem_provider(result)
    return result


def member_checksum(package, names):
    hashes = {name: sha256(package.read(name)).hexdigest() for name in names}
    return sha256(json.dumps(hashes, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def patch_additions(package):
    """Verify the 15 configured and placed plant records added after Apiary."""
    trial = runpy.run_path(str(Path(__file__).with_name("max_patch_features.py")))
    members = trial["expected_members"]()
    names = package.namelist()
    if (len(members) != 15 or any(names.count(path) != 1 for path in members)
            or member_checksum(package, members) != PATCH_ADDITIONS):
        raise ValueError("Changed World Registrations plant overlay")
    return members


def structure_members(package, *, excluded=()):
    names = set(package.namelist()) - set(excluded)
    structures = {name.removeprefix(GEM_ROOT) for name in names if
                  name.startswith((GEM_ROOT + f"data/{STRUCTURES}/",
                                   GEM_ROOT + f"notices/{STRUCTURES}/"))}
    if (len(structures) != 64
            or member_checksum(package, (GEM_ROOT + name for name in structures)) != STRUCTURE_ADDITIONS):
        raise ValueError("Changed reviewed Repurposed Structures overlay members")
    return structures


def garden_layout(version):
    """Map effective paths to reviewed archive member paths."""
    if version == GEM_PROVIDERS[GARDEN_PROVIDER]:
        return {path: GEM_ROOT + path for path in GARDEN_ADDITIONS}
    if version not in TOP_POWAH_VERSIONS:
        raise ValueError("Unreviewed Garden, Orchard or Apiary layout")
    members = {}
    for path in GARDEN_ADDITIONS:
        powah = path.startswith(("data/powah/", "notices/powah/"))
        members[path] = (POWAH_ROOT if powah else GEM_ROOT) + path
    return members


def garden_additions(package, *, version=None):
    """Read only the exact Garden or selected Orchard set, including required notices."""
    if version is None:
        version = tomllib.loads(package.read("horizon-mod.toml").decode())["version"]
    layout = garden_layout(version)
    names = package.namelist()
    additions = {}
    for path, name in layout.items():
        expected = GARDEN_ADDITIONS[path]
        if names.count(name) != 1 or sha256(package.read(name)).hexdigest() != expected:
            raise ValueError(f"Changed or missing Garden member {path}")
        if path.startswith("data/"):
            additions[path] = json.loads(package.read(name))
    if version in TOP_POWAH_VERSIONS:
        metadata = POWAH_ROOT + "pack.mcmeta"
        if names.count(metadata) != 1 or package.read(metadata) != package.read(GEM_ROOT + "pack.mcmeta"):
            raise ValueError("Changed or missing Orchard Powah pack metadata")
    return additions


def gem_additions(package, version):
    added = apiary_additions(package) if version in APIARY_VERSIONS else set()
    if version in PATCH_VERSIONS:
        added.update(patch_additions(package))
    if version in (GEM_PROVIDERS[GARDEN_PROVIDER], *TOP_POWAH_VERSIONS):
        garden_additions(package, version=version)
        added.update(garden_layout(version).values())
        if version in TOP_POWAH_VERSIONS:
            added.add(POWAH_ROOT + "pack.mcmeta")
    if version in (GEM_PROVIDERS[STRUCTURE_PROVIDER], GEM_PROVIDERS[GARDEN_PROVIDER], *TOP_POWAH_VERSIONS):
        added.update(GEM_ROOT + name for name in structure_members(package, excluded=added))
    return added


def gem_features(package, manifest):
    """Validate the optional reviewed pack finder independently of the JAR downloads."""
    extra = {"horizon-mod.toml", "mod.wasm", "uses.json", "src/lib.rs", "Cargo.lock", "Cargo.toml",
             GEM_ROOT + "pack.mcmeta", GEM_ROOT + "license-silent-gems.txt"}
    with ZipFile(BytesIO(build_references())) as old:
        originals = tomllib.loads(old.read("horizon-mod.toml").decode())["jar"]
    if (manifest["id"] != PROVIDER or manifest["version"] not in GEM_PROVIDERS.values() or manifest.get("dependencies")
            or manifest["jar"] != originals or manifest["capabilities"] != ["registries"]
            or sha512(package.read("mod.wasm")).hexdigest() != manifest["wasm"]["sha512"]
            or sha256(package.read(GEM_ROOT + "license-silent-gems.txt")).hexdigest() != GEM_NOTICE):
        raise ValueError("Changed World Registrations code, references or licensing")
    names = set(package.namelist())
    version = manifest["version"]
    if version in (DROPS_VERSION, *STORAGE_VERSIONS):
        drops = runpy.run_path(str(Path(__file__).with_name("mekanism_drops.py")))
        extra.update(f"{POWAH_ROOT}data/{namespace}/loot_table/blocks/{block}.json"
                     for namespace, blocks in drops["BLOCKS"].items() for block in blocks)
    if version in STORAGE_VERSIONS:
        ae2 = runpy.run_path(str(Path(__file__).with_name("ae2_drops.py")))
        extra.update(f"{POWAH_ROOT}data/ae2/loot_table/blocks/{block}.json"
                     for block in ae2["BLOCKS"])
    if version in (RESOURCE_VERSION, DROPS_VERSION, *STORAGE_VERSIONS):
        prefix = f"assets/{PROVIDER}/resourcepacks/drawers/"
        models = runpy.run_path(str(Path(__file__).with_name("functional_drawer_models.py")))
        extra.add(prefix + "pack.mcmeta")
        extra.update(prefix + f"assets/functionalstorage/items/{item}.json" for item in models["DRAWER_IDS"])
    if version in (ATLAS_VERSION, RESOURCE_VERSION, DROPS_VERSION, *STORAGE_VERSIONS):
        extra.update(("src/quests.rs", "src/world.rs"))
    if version in (RITUAL_VERSION, CRUSHER_VERSION, COOP_VERSION):
        extra.update(("src/trail.rs", "src/ritual.rs"))
    if version == TRAIL_VERSION:
        extra.update(name for name in names if name.startswith("src/") and name.endswith(".rs"))
    added = gem_additions(package, version)
    files = names - extra - added
    prefix = GEM_ROOT + "data/silentgems/worldgen/feature/"
    if (len(files) != 28 or len(package.namelist()) != len(names) or not extra <= names
            or any(not f.startswith(prefix) or not f.endswith(".json") for f in files)):
        raise ValueError("Expected exactly 28 embedded Silent Gems definitions")
    base = ORCHARD_BASE_MEMBERS if version in TOP_POWAH_VERSIONS else GEM_MEMBERS
    if version == ATLAS_VERSION:
        base = QUEST_ATLAS["base_members_sha256"]
    elif version == RESOURCE_VERSION:
        base = ATLAS_RESOURCES["base_members_sha256"]
    elif version == DROPS_VERSION:
        base = ATLAS_DROPS["base_members_sha256"]
    elif version == STORAGE_VERSION:
        base = ATLAS_STORAGE["base_members_sha256"]
    elif version == TRAIL_VERSION:
        base = ATLAS_TRAIL["base_members_sha256"]
    elif version == RITUAL_VERSION:
        base = ATLAS_RITUAL["base_members_sha256"]
    elif version == CRUSHER_VERSION:
        base = ATLAS_CRUSHER["base_members_sha256"]
    elif version == COOP_VERSION:
        base = ATLAS_COOP["base_members_sha256"]
    if member_checksum(package, names - added - {"horizon-mod.toml"}) != base:
        raise ValueError("Changed original World Registrations payload")
    return {name[len(prefix):]: package.read(name) for name in files}


def verify_gem_provider(payload):
    """Check the exact reviewed provider and its unchanged Silent Gems source members."""
    version = GEM_PROVIDERS.get(sha256(payload).hexdigest())
    if version is None:
        raise ValueError("Unreviewed World Registrations module")
    with ZipFile(BytesIO(payload)) as package:
        manifest = tomllib.loads(package.read("horizon-mod.toml").decode())
        if manifest["version"] != version:
            raise ValueError("World Registrations pin disagrees with the manifest")
        return gem_features(package, manifest)


def normalize_placements(original, package, *, garden=False, version="0.1.5"):
    """Compare every overlay record to its source-derived repair."""
    excluded = set(garden_layout(version).values()) if garden else set()
    if version in PATCH_VERSIONS:
        excluded.update(patch_additions(package))
    if version in APIARY_VERSIONS:
        excluded.update(apiary_additions(package))
        verify_apiary_placements(original, package)
    members = structure_members(package, excluded=excluded)
    paths = {name: name for name in original.namelist() if not name.endswith("/")}
    features = runpy.run_path(str(Path(__file__).resolve().parents[1]
                                  / "integrations/features/build-feature-overlay.py"))
    pools = features["fix_pools"](original, paths)
    root = f"data/{STRUCTURES}/worldgen/placed_feature/"
    placements = {}
    for kind in ("crimson", "warped"):
        name = f"huge_{kind}_fungus"
        path = f"{root}{name}.json"
        block = f"minecraft:{kind}_fungus"
        old = {"feature": block, "placement": [{"type": "minecraft:block_predicate_filter",
               "predicate": {"type": "minecraft:would_survive", "state": {"Name": block}}}]}
        if json.loads(original.read(path)) != old:
            raise ValueError(f"Unexpected original placement {name}")
        old["placement"][0]["predicate"]["state"] = block
        pools[path] = old
        placements[f"{STRUCTURES}:{name}"] = old
    notices = {f"notices/{STRUCTURES}/{name}": f"data/{STRUCTURES}/{name}"
               for name in ("license-notice.md", "license.txt")}
    if members != pools.keys() | notices.keys():
        raise ValueError("Unexpected Repurposed Structures overlay selection")
    for path, expected in pools.items():
        if json.loads(package.read(GEM_ROOT + path)) != expected:
            raise ValueError(f"Unexpected normalized worldgen record {path}")
    for path, source in notices.items():
        if package.read(GEM_ROOT + path) != original.read(source):
            raise ValueError(f"Changed Repurposed Structures attribution {path}")
    return placements


def verify_apiary_placements(original, package):
    """Prove the Apiary placed entries repair the same signed survival predicates."""
    base = f"data/{STRUCTURES}/worldgen/"
    for tree, state in {
        "azalea_bees_05": {"Name": "minecraft:flowering_azalea"},
        "cherry_bees_05": {"Name": "minecraft:cherry_sapling", "Properties": {"stage": "0"}},
    }.items():
        path = base + f"placed_feature/{tree}.json"
        original_record = {"feature": f"{STRUCTURES}:{tree}", "placement": [{
            "type": "minecraft:block_predicate_filter",
            "predicate": {"type": "minecraft:would_survive", "state": state},
        }]}
        if (base + f"feature/{tree}.json" in original.namelist()
                or json.loads(original.read(path)) != original_record):
            raise ValueError(f"Changed signed bee-tree inputs for {tree}")
        predicate = original_record["placement"][0]["predicate"]
        predicate["state"] = {"id": state["Name"]}
        if "Properties" in state:
            predicate["state"]["properties"] = state["Properties"]
        if json.loads(package.read(GEM_ROOT + path)) != original_record:
            raise ValueError(f"Changed Apiary survival predicate for {tree}")


def structure_placements(home):
    """Read placed fungi from the reviewed overlay over the exact signed archive."""
    mods = home / "horizon-mods"
    provider = (mods / f"{PROVIDER}.hmod").read_bytes()
    original = (mods / f"{STRUCTURES}.hmod").read_bytes()
    digest = sha256(provider).hexdigest()
    if digest not in STRUCTURE_PROVIDERS:
        raise ValueError("Expected reviewed World Registrations 0.1.3 or 0.1.5–0.1.9")
    if sha256(original).hexdigest() != SIGNED_STRUCTURES:
        raise ValueError("Changed signed Repurposed Structures archive")
    verify_gem_provider(provider)
    with ZipFile(BytesIO(original)) as source, ZipFile(BytesIO(provider)) as package:
        meta = tomllib.loads(source.read("horizon-mod.toml").decode())
        if (meta["id"] != STRUCTURES or meta["version"] != "0.1.11"
                or len(set(source.namelist())) != len(source.namelist())):
            raise ValueError("Unexpected signed Repurposed Structures manifest or members")
        return normalize_placements(source, package, garden=digest in GARDEN_PROVIDERS,
                                    version=GEM_PROVIDERS[digest])


def verify_garden_originals(home, package, records, *, native_home=None, version="0.1.5"):
    """Compare Garden's replacements with the exact installed donor packages."""
    root = Path(__file__).resolve().parents[1]
    loot = runpy.run_path(str(root / "integrations/loot/build-powah-loot.py"))
    archives = (
        (REGIONS, "horizon-mods", "0.5.12", SIGNED_REGIONS),
        (STRUCTURES, "horizon-mods", "0.1.11", SIGNED_STRUCTURES),
        (POWAH, "horizon-native-mods", "0.2.78", STOCK_POWAH),
    )
    for key, directory, original_version, expected in archives:
        # A dedicated server loads native code from its build, not horizon-mods.
        base = native_home if key == POWAH and native_home is not None else home
        payload = (base / directory / f"{key}.hmod").read_bytes()
        if sha256(payload).hexdigest() != expected:
            raise ValueError(f"Changed original Garden archive for {key}")
        with ZipFile(BytesIO(payload)) as original:
            manifest = tomllib.loads(original.read("horizon-mod.toml").decode())
            if (manifest["id"], manifest["version"]) != (key, original_version):
                raise ValueError(f"Unexpected original Garden manifest for {key}")
            if key == REGIONS:
                for path in records:
                    if path.startswith(f"data/{REGIONS}/") and json.loads(original.read(path)) == records[path]:
                        raise ValueError(f"Regions overlay did not change original {path}")
            elif key == STRUCTURES:
                for placed, configured in {
                    "dense_large_fern": "patch_large_fern_dense",
                    "dense_tall_grass": "patch_tall_grass_dense",
                    "lily_of_the_valley": "lily_of_the_valley",
                    "pile_cobblestone": "pile_cobblestone",
                }.items():
                    path = f"data/{key}/worldgen/placed_feature/{placed}.json"
                    record = json.loads(original.read(path))
                    if record != {"feature": f"{key}:{configured}", "placement": []}:
                        raise ValueError(f"Changed original Garden placement {placed}")
            else:
                for ore, count in loot["COUNTS"].items():
                    path = f'{loot["DIRECTORY"]}/{ore}.json'
                    raw = original.read(path)
                    if loot["repair"](json.loads(raw), ore, count) != records[path]:
                        raise ValueError(f"Changed Garden Powah loot behavior for {ore}")
                folder = POWAH_ROOT if version in TOP_POWAH_VERSIONS else GEM_ROOT
                for notice in ("LICENSE", "LICENSE-NOTICE.md"):
                    if package.read(folder + f"notices/{key}/{notice.lower()}") != original.read(notice):
                        raise ValueError(f"Changed Garden Powah notice {notice}")


def garden_records(home, *, native_home=None):
    """Return the validated Garden overlay JSON keyed by its effective data path."""
    raw = (home / "horizon-mods" / f"{PROVIDER}.hmod").read_bytes()
    digest = sha256(raw).hexdigest()
    if digest not in GARDEN_PROVIDERS:
        raise ValueError("Expected reviewed Garden or Orchard World Registrations")
    version = GEM_PROVIDERS[digest]
    verify_gem_provider(raw)
    with ZipFile(BytesIO(raw)) as package:
        records = garden_additions(package, version=version)
        verify_garden_originals(home, package, records, native_home=native_home, version=version)
    return records


def placed_regions(records):
    prefix = f"data/{REGIONS}/worldgen/placed_feature/"
    return {f"{REGIONS}:{path[len(prefix):-5]}": record for path, record in records.items()
            if path.startswith(prefix)}


def regions_placements(home):
    return placed_regions(garden_records(home))


def verify_gems(home, package, manifest):
    features = gem_features(package, manifest)
    prefix = "data/silentgems/worldgen/configured_feature/"
    with ZipFile(home / "horizon-mods/silentgems.hmod") as gems:
        original = {path[len(prefix):]: gems.read(path) for path in gems.namelist()
                    if path.startswith(prefix) and path.endswith(".json")}
    if original != features:
        raise ValueError("Embedded ore definitions differ from the installed Silent Gems release")
    return features


def verify(home, pin, *, store=None, cache=None, log="", server_log=None, native_home=None):
    path = home / "horizon-mods" / (PROVIDER + ".hmod")
    if sha256(path.read_bytes()).hexdigest() != pin["sha256"]:
        raise ValueError("Unreviewed reference provider")
    with ZipFile(path) as package:
        manifest = tomllib.loads(package.read("horizon-mod.toml").decode())
        if pin["sha256"] in GEM_PROVIDERS:
            if manifest["version"] != GEM_PROVIDERS[pin["sha256"]]:
                raise ValueError("World Registrations pin disagrees with the manifest")
            verify_gems(home, package, manifest)
        elif package.namelist() != ["horizon-mod.toml"]:
            raise ValueError("Expected a manifest-only registration provider")
    if pin["sha256"] in STRUCTURE_PROVIDERS:
        structure_placements(home)
    if pin["sha256"] in GARDEN_PROVIDERS:
        garden_records(home, native_home=native_home)
    if manifest["id"] != PROVIDER or manifest["version"] != pin["version"]:
        raise ValueError("Unexpected reference provider ID or version")
    return verify_selection(manifest, Path(store) if store else home / "jars",
                            cache=cache, log=log, server_log=server_log)
