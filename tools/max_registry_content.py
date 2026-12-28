"""Build the three original, data-only components of the next Max edition."""

from argparse import ArgumentParser
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
import tomllib
from zipfile import ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
QUESTS = runpy.run_path(str(ROOT / "tools/quests.py"))
ART = runpy.run_path(str(ROOT / "integrations/textures/build-infinity-items.py"))
EDITION = runpy.run_path(str(ROOT / "tools/build-editions.py"))
VERSIONS = {
    "infinity_core": "0.1.1",
    "infinity_expedition": "0.1.0",
    "infinity_expedition_core": "0.1.1",
}
CORE = "infinity_core"
BASE = "infinity_expedition"
CHAPTER = "infinity_expedition_core"


def archive(entries):
    output = BytesIO()
    with ZipFile(output, "w") as z:
        for name, data in sorted(entries.items()):
            info = ZipInfo(name)
            info.create_system = 0
            z.writestr(info, data)
    return output.getvalue()


def build():
    """Preserve existing item, advancement and reward IDs across the three modules."""
    core = ROOT / "mods/infinity-core"
    entries = {p.relative_to(core).as_posix(): p.read_bytes().replace(b"\r\n", b"\n")
               for p in sorted(core.rglob("*")) if p.is_file() and p.suffix in (".json", ".toml")}
    entries["horizon-mod.toml"] = entries["horizon-mod.toml"].replace(
        b'version = "0.1.0"', b'version = "0.1.1"')
    with ZipFile(BytesIO(ART["prepare"]())) as sprites:
        for name in sprites.namelist():
            if name.startswith("assets/infinity_core/"):
                entries[name] = sprites.read(name)
    result = {CORE: archive(entries)}
    with TemporaryDirectory() as temp:
        chapters = QUESTS["load_catalog"]()
        QUESTS["build_addons"](chapters, Path(temp))
        result[BASE] = (Path(temp) / f"{BASE}-0.1.0.hmod").read_bytes()
        with ZipFile(Path(temp) / f"{CHAPTER}-0.1.0.hmod") as z:
            entries = {name: z.read(name) for name in z.namelist()}
        entries["horizon-mod.toml"] = entries["horizon-mod.toml"].replace(
            b'version = "0.1.0"', b'version = "0.1.1"').replace(
                b'infinity_core = "=0.1.0"', b'infinity_core = "=0.1.1"')
        result[CHAPTER] = archive(entries)
    return result


def candidate(modules):
    original, data = next((p, data) for p, data in EDITION["editions"]() if p["id"] == "horizon_infinity_max")
    with ZipFile(BytesIO(data)) as package:
        entries = {name: package.read(name) for name in package.namelist()}
    source = entries["horizon-modpack.toml"].decode()
    if original["version"] != "0.1.0-rc.1" or len(original["mods"]) != 56:
        raise ValueError("Recheck the Max baseline before carrying over the custom content")
    source = source.replace('version = "0.1.0-rc.1"', 'version = "0.1.0-rc.2"', 1)
    pins = {m["id"]: m["version"] for m in original["mods"]}
    if set(modules) != set(VERSIONS) or pins.keys() & modules.keys():
        raise ValueError("Expected three distinct new module IDs")
    pins.update(VERSIONS)
    for key, payload in sorted(modules.items()):
        with ZipFile(BytesIO(payload)) as z:
            manifest = tomllib.loads(z.read("horizon-mod.toml").decode())
        if manifest["id"] != key or manifest["version"] != VERSIONS[key]:
            raise ValueError(f"Unexpected module identity for {key}")
        for dep, requirement in manifest["dependencies"].items():
            found = pins.get(dep)
            if not (found and (requirement == "=" + found or
                               (requirement == "^1" and found.startswith("1.")))):
                raise ValueError(f"{key} needs {dep} {requirement}, found {found}")
        source += (f'\n[[mods]]\nid = "{key}"\nversion = "{VERSIONS[key]}"\n'
                   f'sha256 = "{sha256(payload).hexdigest()}"\n')
    entries["horizon-modpack.toml"] = source.encode()
    return tomllib.loads(source), archive(entries)


DESCRIPTIONS = {
    CORE: (
        "Craft a Resonance Relay and turn it into the Infinity Core.",
        "Put copper ingots above and below an Advanced Component with redstone on either side. "
        "For the Infinity Core, place four echo shards at the corners, two Engineering Processors "
        "above and below a Nether Star and a Resonance Relay on each side. "
        "Both items have original sprites. Requires AE2 and Infinity Nexus Core.",
        "technology",
    ),
    BASE: (
        "A Survival advancement tree with 13 milestones from a camp kit to an ME network.",
        "Start with a crafting table, a stone pickaxe and a torch in your inventory. "
        "Follow the Infinity Expedition tab through farming, mining, exploration and AE2 storage. "
        "Each kit awards experience once per player. Requires AE2.",
        "adventure",
    ),
    CHAPTER: (
        "Two crafting milestones for the Infinity Expedition advancement tab.",
        "Collect a Resonance Relay for 15 experience and an Infinity Core for 50. "
        "These inventory goals join the existing Expedition tab. Requires Infinity Expedition "
        "and Infinity Core on the client and server.",
        "adventure",
    ),
}
MAX = "horizon_infinity_max"
SOURCE = "https://github.com/allenplay7/horizon-infinity/tree/main/registry/max-content"
PENDING = "LicenseRef-Pending"
RELEASES = "https://github.com/horizon-rust/horizon-mods/releases/download"


def file_url(name, folder):
    if folder is not None:
        return (folder / name).resolve().as_uri()
    return f"{RELEASES}/{Path(name).stem}/{name}"


def project(key, data, folder, license_id):
    with ZipFile(BytesIO(data)) as z:
        m = tomllib.loads(z.read("horizon-mod.toml").decode())
    summary, description, category = DESCRIPTIONS[key]
    name = f"{key}-{VERSIONS[key]}.hmod"
    version = dict(version=VERSIONS[key], published="2026-12-28", game="26.4.1",
                   file=name, sha256=sha256(data).hexdigest(), changelog=summary)
    entry = dict(id=key, kind="mod", name=m["name"], summary=summary, description=description,
                 authors=m["authors"], owners=["allenplay7"], owner_ids=[94701352],
                 license=license_id, source=SOURCE, icon=f"icons/{key}.png",
                 categories=[category], tags=["survival", "progression", "infinity"])

    def fields(values):
        return "".join(f"{k} = {json.dumps(v, ensure_ascii=False)}\n" for k, v in values.items())

    draft = fields(entry) + "\n[[versions]]\n" + fields(version)
    record = dict(version, api=m["api"], side=m["side"], capabilities=m["capabilities"],
                  dependencies=[dict(id=dep, version=req, sha256="")
                                for dep, req in sorted(m["dependencies"].items())])
    record["file"] = dict(name=name, size=len(data), sha256=record.pop("sha256"),
                          url=file_url(name, folder))
    entry.pop("owner_ids")
    entry.pop("icon")
    return dict(entry, versions=[record]), draft


def verify_max_index(pack, index, *, files=None):
    """Check the 59 pins and return whether the candidate pack itself is listed.

    A private index must point the four candidate files at the explicit local
    folder. Public checks always require the Horizon release URLs.
    """
    if index.get("schema") != 1:
        raise ValueError("Unsupported registry schema")
    modules = build()
    expected, payload = candidate(modules)
    if pack != expected:
        raise ValueError("Max manifest differs from the reviewed 59 pins")
    projects = []
    for entry in index["projects"]:
        key = entry["id"]
        if key in VERSIONS:
            matches = [v for v in entry["versions"] if v["version"] == VERSIONS[key]]
            if len(matches) != 1:
                raise ValueError(f"Expected one matching version for {key}")
            actual, = matches
            reference, _ = project(key, modules[key], files, PENDING)
            wanted, = reference["versions"]
            deps = actual.get("dependencies")
            if (not isinstance(deps, list) or
                    not all(isinstance(d, dict) and isinstance(d.get("id"), str) for d in deps) or
                    sorted(deps, key=lambda d: d["id"]) != wanted["dependencies"]):
                raise ValueError(f"Unexpected dependencies for {key}")
            if (any(actual.get(k) != wanted[k] for k in ("game", "api", "side", "capabilities")) or
                    any(k in actual for k in ("native", "wasm", "requires"))):
                raise ValueError(f"Expected a data-only module for {key}")
            if any(actual.get("file", {}).get(k) != v for k, v in wanted["file"].items()):
                raise ValueError(f"Unexpected archive metadata for {key}")
            # Leave all other projects untouched. The shared validator still
            # rejects new dependencies in every one of the inherited 56 mods.
            entry = dict(entry, versions=[dict(actual, dependencies=[])])
        elif key == MAX and files is not None:
            name = f"{MAX}-{pack['version']}.hpack"
            records = entry["versions"]
            if len(records) != 1 or records[0]["file"].get("url") != file_url(name, files):
                raise ValueError("Unexpected private Max pack location")
            # Use the shared listing checks after checking the private URL.
            record = records[0]
            public_file = dict(record["file"], url=file_url(name, None))
            entry = dict(entry, versions=[dict(record, file=public_file)])
        projects.append(entry)
    checked = dict(index, projects=projects)
    EDITION["BUILD"]["verify_index"](pack, checked)
    listed = EDITION["BUILD"]["listed_version"](pack, payload, checked)
    if files is not None and not listed:
        raise ValueError("Missing private Max pack")
    return listed is not None


def preview_index(index, pack, payload, projects, files):
    """Scope the test index to the exact reviewed pins plus the local candidates."""
    if index.get("schema") != 1:
        raise ValueError("Unsupported registry schema")
    original = dict(pack, mods=[pin for pin in pack["mods"] if pin["id"] not in VERSIONS])
    EDITION["BUILD"]["verify_index"](original, index)
    published = {r["id"]: r for r in index["projects"]}
    if any(r["id"] in {*projects, MAX} for r in index["revoked"]):
        raise ValueError("Review the registry's revocation before testing")
    selected = []
    for pin in pack["mods"]:
        key = pin["id"]
        entry = projects.get(key, published.get(key))
        match, = [v for v in entry["versions"] if v["version"] == pin["version"]]
        if match["file"]["sha256"] != pin["sha256"]:
            raise ValueError(f"Pin mismatch for {key}")
        selected.append(dict(entry, versions=[match]))
    name = f"{MAX}-{pack['version']}.hpack"
    file = dict(name=name, size=len(payload), sha256=sha256(payload).hexdigest(),
                url=(files / name).resolve().as_uri())
    version = dict(version=pack["version"], published="2026-12-28", api="1",
                   game=pack["game"], requires=pack["mods"], file=file)
    selected.append(dict(id=MAX, kind="modpack", name=pack["name"], summary=pack["description"],
                         description=pack["description"], authors=pack["authors"], owners=pack["authors"],
                         license="MIT", source=SOURCE, categories=["adventure"], versions=[version]))
    preview = dict(index, projects=selected)
    verify_max_index(pack, preview, files=files)
    return preview


def stage(destination, *, index=None, drafts=False, approved_mit=False):
    """Never change installed profiles, a launcher's settings or existing build folders."""
    modules = build()
    pack, payload = candidate(modules)
    files = destination / "files"
    proposals = {}
    output = {}
    for key, data in modules.items():
        proposals[key], draft = project(key, data, files, "MIT" if approved_mit else PENDING)
        if drafts:
            output[f"registry/mods/{key}.toml"] = draft.encode()
            output[f"registry/icons/{key}.png"] = (ROOT / "registry/horizon_infinity.png").read_bytes()
        output[f"files/{key}-{VERSIONS[key]}.hmod"] = data
    output[f"files/{MAX}-{pack['version']}.hpack"] = payload
    if index is not None:
        preview = preview_index(index, pack, payload, proposals, files)
        output["index.json"] = json.dumps(preview, ensure_ascii=False).encode()
    sums = "".join(f"{sha256(raw).hexdigest()}  {name}\n" for name, raw in sorted(output.items())
                   if name.startswith("files/"))
    output["SHA256SUMS.txt"] = sums.encode()
    destination.mkdir(parents=True, exist_ok=False)
    for name, data in output.items():
        target = destination / name
        target.parent.mkdir(exist_ok=True, parents=True)
        target.write_bytes(data)
    return sums


def check(destination, *, index=None):
    """Compare staged files with a fresh build. Never fetch or rewrite anything."""
    modules = build()
    pack, payload = candidate(modules)
    files = destination / "files"
    archives = {f"{key}-{VERSIONS[key]}.hmod": data for key, data in modules.items()}
    archives[f"{MAX}-{pack['version']}.hpack"] = payload
    for name, data in archives.items():
        if (files / name).read_bytes() != data:
            raise ValueError(f"Staged file differs from the build: {name}")
    if index is None:
        local = json.loads((destination / "index.json").read_bytes())
        verify_max_index(pack, local, files=files)
        return "Verified four staged archives and 59 private index pins."
    listed = verify_max_index(pack, index)
    status = "Max RC2 is listed." if listed else "Max RC2 is not yet listed."
    return f"Verified four staged archives and 59 public index pins. {status}"


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path, help="Private output folder")
    parser.add_argument("--index", type=Path, help="Downloaded public Horizon index")
    parser.add_argument("--check", action="store_true",
                        help="Check staged archives and the private index, or public records with --index")
    parser.add_argument("--drafts", action="store_true", help="Write the three project pages and icons")
    parser.add_argument("--approved-mit", action="store_true",
                        help="Use only after the owner grants MIT for the three modules and their art")
    args = parser.parse_args()
    if args.check and (args.drafts or args.approved_mit):
        parser.error("--check is read-only and cannot generate drafts")
    index = json.loads(args.index.read_bytes()) if args.index else None
    if args.check:
        print(check(args.destination, index=index))
        return
    print(stage(args.destination, index=index, drafts=args.drafts, approved_mit=args.approved_mit), end="")
    if args.drafts and not args.approved_mit:
        print("Local drafts only. Content licence is pending.")


if __name__ == "__main__":
    main()
