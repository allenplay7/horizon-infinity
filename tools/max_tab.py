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
REPAIRED = ("repaired", "terrain", "loot")
CURRENT_SDK = ("registered", "seeded", *REPAIRED)
STOCK_TARGETS = ("registered", *REPAIRED)


def pins(target):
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
    if target in ("terrain", "loot"):
        patch = LOCK["terrain"]["replace"]
        if set(patch) != {"regions_unexplored", "silentgems"}:
            raise ValueError("Unexpected changes in the terrain test")
        content = content | patch
    if target == "loot":
        patch = LOCK["loot"]["replace"]
        frontier = "infinity_expedition_frontier"
        if set(patch) != {"lootr", frontier}:
            raise ValueError("Expected Lootr and Frontier together")
        content = content | {frontier: patch[frontier]}
        native = native | {"lootr": patch["lootr"]}
    result = {}
    for key, pin in sorted((content | native).items()):
        if (set(pin) != {"version", "sha256"} or not pin["version"]
                or not re.fullmatch("[a-z0-9_]{1,64}", key)
                or not re.fullmatch("[0-9a-f]{64}", pin["sha256"])):
            raise ValueError(f"Invalid pin for {key}")
        result[key] = dict(kind="native-mod" if key in native else "mod", **pin)
    return result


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
        else:
            # Horizon filters a pack from search when the catalog's exact
            # dependency rows still point at an earlier version of a mod.
            for dep in versions[0].get("dependencies", []):
                required = dep["version"]
                if not required.startswith("="):
                    continue
                pinned = expected.get(dep["id"])
                # An exact release pin can carry build metadata in the pack.
                wanted = required[1:]
                actual = pinned["version"] if pinned else ""
                if "+" not in wanted:
                    actual = actual.partition("+")[0]
                if (not pinned or wanted != actual
                        or (dep.get("sha256") and dep["sha256"] != pinned["sha256"])):
                    result[key] = "dependency"
                    break
    return result


def overlays(source, worlds):
    row = LOCK["full"]
    for name, expected in row["overrides"].items():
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
        if sha256(raw).hexdigest() != expected:
            raise ValueError(f"Changed Max override {name}")
        yield name, raw


def native_sources(target):
    result = LOCK["native_sources"].copy()
    if target in CURRENT_SDK:
        result.update({k: p["source_sha256"] for k, p in LOCK["registered"]["ports"].items()})
    if target in REPAIRED:
        result["powah"] = LOCK["repaired"]["powah_source"]
    if target == "loot":
        result["lootr"] = LOCK["loot"]["lootr_source"]
    return result


def metadata(target):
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
        files.update(overlays(source, target in ("worlds", "seeded")))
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


def verify_install(home, target, data):
    """Read back the registry receipt, downloaded packages, flags and fresh overrides."""
    expected = pins(target)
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
    with ZipFile(BytesIO(data)) as z:
        for name in z.namelist():
            if name.startswith("overrides/") and (home / name[10:]).read_bytes() != z.read(name):
                raise ValueError(f"Changed fresh override {name}")
    return dict(verified=len(entries), enabled=len(enabled), held_native=held)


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
