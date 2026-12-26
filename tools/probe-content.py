"""Read-only, two-client registry probes for the disposable InfinityHarvest world."""

import argparse
from collections import Counter
import json
from pathlib import Path
import re
import runpy
import subprocess
import tomllib
from zipfile import BadZipFile, ZipFile

TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parent
NATIVE = runpy.run_path(str(TOOLS / "probe-native.py"))
AUDIT = runpy.run_path(str(TOOLS / "audit-native.py"))
ProbeError = NATIVE["ProbeError"]
MARKER = ".infinity-harvest-probe"
WORLD = "InfinityHarvest"
HOST = "127.0.0.1"
PORT = 29479
ID = re.compile(r"[a-z0-9_.-]+:[a-z0-9_./-]+", re.ASCII)
MOD = re.compile(r"[a-z0-9_]+", re.ASCII)
MISSING = "infinity_probe_missing:no_such_registration"
CONDITION = re.compile(r"\bTest (?:passed|failed)\b|commands\.execute\.conditional\.(?:pass|fail)", re.I)
UNKNOWN = re.compile(
    r"arguments?\.(?:item|block)\.id\.invalid|arguments?\.(?:item|block)\.tag\.(?:unknown|invalid)"
    r"|unknown (?:item|block|tag)|(?:item|block) (?:type )?.{0,140}(?:does not exist|was not found)"
    r"|commands\.locate\.structure\.invalid|there is no structure|unknown structure"
    r"|can.t find (?:element|tag) .{0,140}(?:registry|type)",
    re.I,
)
FOUND = re.compile(r"commands\.locate\.structure\.success|nearest .{1,160} is at", re.I)
NOT_FOUND = re.compile(
    r"commands\.locate\.structure\.not_found|could not find (?:a |any )?structure|"
    r"no (?:matching )?structure .{0,140}(?:nearby|within)",
    re.I,
)
PATTERNS = {
    "block": re.compile(r"data/([^/]+)/horizon/block/(.+)\.json"),
    "item": re.compile(r"data/([^/]+)/horizon/item/(.+)\.json"),
    "structure": re.compile(r"data/([^/]+)/worldgen/structure/(.+)\.json"),
    "block_tag": re.compile(r"data/([^/]+)/tags/block/(.+)\.json"),
    "item_tag": re.compile(r"data/([^/]+)/tags/item/(.+)\.json"),
    "native_item_asset": re.compile(r"assets/([^/]+)/items/(.+)\.json"),
}
OVERRIDES = {
    "betterfortresses": ("structure", "betterfortresses:fortress"),
    "cratedelight": ("block", "cratedelight:apple_crate"),
    "day_counter": ("objective", "daycounter"),
    "deepbore_quarry": ("item", "deepbore_quarry:quarry"),
    "ironfurnaces_foundry": ("block", "ironfurnaces:iron_furnace"),
    "lootr": ("block", "lootr:lootr_chest"),
    "mekanism": ("block", "mekanism:energized_smelter"),
    "mostructures": ("structure", "mostructures:air_balloon"),
    "silk_spawners": ("objective", "ss_mined"),
    "wayfarer_stones": ("item", "wayfarer_stones:wayfarer_stone"),
}


def marker_text(directory):
    return f"Disposable Horizon Harvest registry probe v1 | {directory.resolve()} | {WORLD} | {HOST}:{PORT}"


def guard(directory):
    directory = directory.resolve(strict=True)
    marker = directory / MARKER
    if marker.is_symlink() or not marker.is_file() or marker.read_text("utf-8-sig").strip() != marker_text(directory):
        raise ProbeError(f"Missing or mismatched disposable marker {marker}")
    config = directory / "server.toml"
    if config.is_symlink():
        raise ProbeError("The local server configuration is a symlink")
    settings = tomllib.loads(config.read_text("utf-8-sig"))
    server = settings.get("server", {})
    if (server.get("bind"), server.get("port"), settings.get("world", {}).get("name")) != (HOST, PORT, WORLD):
        raise ProbeError(f"server.toml must select {WORLD} at {HOST}:{PORT}")
    world = directory / WORLD
    level = world / "level.dat"
    if world.resolve() != world or level.resolve() != level or not level.is_file():
        raise ProbeError("Expected a local disposable world with level.dat")
    properties = directory / "server.properties"
    if properties.is_file():
        values = dict(
            line.strip().split("=", 1)
            for line in properties.read_text("utf-8-sig").splitlines()
            if "=" in line and not line.lstrip().startswith("#")
        )
        if (
            values.get("level-name") != WORLD or values.get("server-ip") != HOST
            or values.get("server-port") != str(PORT)
        ):
            raise ProbeError("server.properties disagrees with the disposable scope")
    return directory


class Console(NATIVE["Console"]):
    def query(self, command):
        result = subprocess.run(
            [str(self.executable), "--dir", str(self.directory), "cmd", command],
            capture_output=True, encoding="utf-8", errors="replace", timeout=30, check=False,
        )
        return "\n".join(part.strip() for part in (result.stdout, result.stderr) if part.strip())


def query_kind(kind, identifier):
    if not ID.fullmatch(identifier) or any(part in ("", ".", "..") for part in identifier.split(":")[1].split("/")):
        raise ProbeError(f"Unsafe registry ID {identifier!r}")
    if kind in {"item", "item_tag", "native_item_asset"}:
        tag = "#" if kind == "item_tag" else ""
        return f"execute if items entity TestOne inventory.* {tag}{identifier}"
    if kind in {"block", "block_tag"}:
        tag = "#" if kind == "block_tag" else ""
        return f"execute if block -2 64 -7 {tag}{identifier}"
    if kind == "structure":
        dimension = {"betterfortresses:fortress": "the_nether", "nullscape:rift": "the_end"}.get(identifier)
        if dimension:
            return f"execute in minecraft:{dimension} run locate structure {identifier}"
        return f"execute at TestOne run locate structure {identifier}"
    raise ProbeError(f"Unsupported registry selector {kind}")


def classify(kind, output):
    if UNKNOWN.search(output):
        return "unregistered"
    if kind == "structure":
        if FOUND.search(output):
            return "located"
        if NOT_FOUND.search(output):
            return "registered_not_found_nearby"
    elif CONDITION.search(output):
        return "registered"
    return "unverified_response"


def choose_probe(mod_id, names, native=False):
    if mod_id in OVERRIDES:
        return OVERRIDES[mod_id]
    for kind, pattern in PATTERNS.items():
        if kind == "native_item_asset" and not native:
            continue
        candidates = []
        for name in names:
            match = pattern.fullmatch(name)
            if not match:
                continue
            namespace, path = match.groups()
            identifier = f"{namespace}:{path}"
            if not ID.fullmatch(identifier) or namespace == "minecraft":
                continue
            if kind.endswith("_tag") and namespace != mod_id:
                continue
            if (
                kind == "native_item_asset"
                and (namespace == "c" or "/" in path or path.startswith(("slot_", "debug_")))
            ):
                continue
            candidates.append(identifier)
        if candidates:
            return kind, sorted(candidates, key=lambda identifier: (identifier.count("/"), identifier))[0]
    return None


def load_json(path):
    return json.loads((ROOT / path).read_bytes())


def archive_scope(directory):
    catalog = load_json("database/content-catalog.json")["packages"]
    # Include retained pins from older worlds even if they are now excluded from new installs.
    pins = dict(catalog)
    pins |= load_json("pack/field-trial.json")
    pins |= {key: pin for key, pin in load_json("pack/harvest.json")["packages"].items()
             if pin["kind"] == "content"}
    pins |= {key: pin for key, pin in load_json("pack/frontier.json")["packages"].items()
             if pin["kind"] == "data"}
    flags_file = directory / "horizon-mods.txt"
    mods = directory / "horizon-mods"
    if flags_file.is_symlink() or mods.resolve() != mods:
        raise ProbeError("The profile flags or mod directory escapes the disposable scope")
    enabled = set(re.findall(r"^\s*mod\.([a-z0-9_]+)\s*:\s*true\s*$",
                             flags_file.read_text("utf-8-sig"), re.M))
    rows = {}
    for path in sorted(mods.glob("*.hmod")):
        if path.is_symlink():
            raise ProbeError(f"Refusing symlink mod archive: {path}")
        with ZipFile(path) as archive:
            names = sorted(AUDIT["archive_members"](archive))
            manifest = tomllib.loads(archive.read("horizon-mod.toml").decode())
        mod_id = manifest["id"]
        if mod_id not in pins or mod_id not in enabled:
            continue
        if mod_id in rows:
            raise ProbeError(f"Duplicate staged package {mod_id}")
        pin = pins[mod_id]
        if manifest["version"] != pin["version"] or AUDIT["file_digest"](path) != pin["sha256"]:
            raise ProbeError(f"Staged archive differs from the reviewed pin: {mod_id}")
        rows[mod_id] = {"version": manifest["version"], "origin": "installed archive",
                        "probe": choose_probe(mod_id, names)}
    return rows, catalog


def native_scope(source):
    if source is None:
        return {}
    source = source.resolve(strict=True)
    native = load_json("pack/native.lock.json") | {
        k: p for k, p in load_json("pack/next-trials.json")["candidates"].items() if p["kind"] == "native"
    } | {k: p for k, p in load_json("pack/harvest.json")["packages"].items() if p["kind"] == "native"}
    native.update(load_json("pack/automation.json")["packages"])
    native.update(load_json("pack/workshop.json")["packages"])
    native.update(load_json("pack/foundry-jei.json")["packages"])
    rows = {}
    for mod_id, pin in sorted(native.items()):
        if not MOD.fullmatch(mod_id):
            raise ProbeError(f"Invalid native package ID {mod_id!r}")
        folder = source / mod_id
        if not folder.exists():
            continue
        if folder.resolve() != folder:
            raise ProbeError(f"Native folder escapes source scope: {folder}")
        path = folder / "horizon-mod.toml"
        if path.is_symlink():
            raise ProbeError(f"Refusing symlink manifest: {path}")
        manifest = tomllib.loads(path.read_text("utf8"))
        if (manifest["id"], manifest["version"]) != (mod_id, pin["version"]):
            raise ProbeError(f"Unexpected native source pin: {mod_id}")
        names = [
            path.relative_to(folder).as_posix()
            for top in ("data", "assets")
            for path in (folder / top).rglob("*.json")
            if path.is_file() and not path.is_symlink()
        ]
        rows[mod_id] = {"version": manifest["version"], "origin": "locked native source",
                        "probe": choose_probe(mod_id, names, native=True)}
    return rows


def verified_modes(console, kinds):
    vanilla = {
        "item": "minecraft:stick", "block": "minecraft:stone", "structure": None,
        "item_tag": "minecraft:logs", "block_tag": "minecraft:logs",
    }
    kinds = {"item" if kind == "native_item_asset" else kind for kind in kinds}
    failures = {}
    for kind in sorted(kinds - {"objective"}):
        negative = console.query(query_kind(kind, MISSING))
        if classify(kind, negative) != "unregistered":
            failures[kind] = f"Unknown-ID control was inconclusive: {negative[:200]}"
            continue
        if vanilla[kind]:
            positive = console.query(query_kind(kind, vanilla[kind]))
            if classify(kind, positive) != "registered":
                failures[kind] = f"Vanilla control was inconclusive: {positive[:200]}"
    return failures


def run_batch(console, rows, *, skip_locate=False):
    uuids = NATIVE["player_uuids"](console)
    desired = {
        row["probe"][0] for row in rows.values() if row["probe"]
        and not (skip_locate and row["probe"][0] == "structure")
    }
    control_failures = verified_modes(console, desired)
    objectives = console.query("scoreboard objectives list") if "objective" in desired else ""
    report = {}
    for mod_id, row in sorted(rows.items()):
        result = dict(row)
        probe = row["probe"]
        if probe is None or (skip_locate and probe[0] == "structure"):
            result["status"] = "manual_gameplay_check"
        else:
            kind, identifier = probe
            control = "item" if kind == "native_item_asset" else kind
            if control in control_failures:
                result["status"] = "unverified_control"
                result["response"] = control_failures[control]
            elif kind == "objective":
                found = re.search(rf"(?<![a-z0-9_]){re.escape(identifier)}(?![a-z0-9_])", objectives)
                result["status"] = "objective_observed" if found else "objective_not_observed"
            else:
                output = console.query(query_kind(kind, identifier))
                result["status"] = classify(kind, output)
                if kind == "native_item_asset" and result["status"] == "unregistered":
                    result["status"] = "candidate_asset_not_registered"
                result["response"] = output[:320]
        report[mod_id] = result
    if NATIVE["player_uuids"](console) != uuids:
        raise ProbeError("Fixture clients changed during the read-only batch")
    return report


def compare_reports(prior, current):
    """Check post-restart re-resolution without mistaking location changes for registry loss."""
    positive = {"registered", "registered_not_found_nearby", "located", "objective_observed"}
    return sorted(key for key, row in prior["results"].items() if row["status"] in positive and (
        key not in current["results"]
        or current["results"][key]["status"] not in positive
        or row["version"] != current["results"][key]["version"]
        or tuple(row["probe"] or ()) != tuple(current["results"][key]["probe"] or ())
    ))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("marker-text", "plan", "verify"))
    parser.add_argument("--dir", required=True, type=Path, help="Disposable dedicated server profile")
    parser.add_argument("--server", type=Path, help="Pinned horizon-server executable, required for verify")
    parser.add_argument("--source", type=Path, help="Shared locked native source tree for additional probe IDs")
    parser.add_argument("--skip-locate", action="store_true", help="Defer structure searches during a busy server window")
    parser.add_argument("--output", type=Path, help="Write a new JSON report file")
    parser.add_argument("--compare", type=Path, help="Verify successful registrations still resolve after restart")
    args = parser.parse_args()
    if args.phase == "marker-text":
        print(marker_text(args.dir))
        return
    if args.phase == "verify" and not args.server:
        parser.error("verify requires --server")
    if args.phase != "verify" and args.compare:
        parser.error("--compare requires verify")
    try:
        directory = guard(args.dir)
        archived, catalog = archive_scope(directory)
        native = native_scope(args.source)
        if archived.keys() & native.keys():
            raise ProbeError("A module ID appears in both the archive and native probe scope")
        rows = archived | native
        packs = json.loads((ROOT / "pack/world-packs.json").read_bytes())
        for slug, identifier in {
            "structory":"structory:northern_ruin", "structory-towers":"structory_towers:ancient_temple",
            "towns-and-towers":"towns_and_towers:village_forest", "explorify":"explorify:badlands_pyramid",
            "nullscape":"nullscape:rift"
        }.items():
            archive = directory / WORLD / "datapacks" / (slug + ".zip")
            if archive.is_file() and AUDIT["file_digest"](archive) == packs[slug]["sha256"]:
                rows["world:" + slug] = {"origin":"world pack", "version":packs[slug]["version"],
                                         "probe":("structure",identifier)}
        result = {
            "world": WORLD, "bind": HOST, "port": PORT, "directory": str(directory), "phase": args.phase,
            "results": rows,
            "catalog_not_enabled_on_server": sorted(
                key for key, pin in catalog.items() if pin["status"] == "feasible" and key not in rows
            ),
        }
        if args.phase == "verify":
            if args.server.name.lower() not in {"horizon-server", "horizon-server.exe"}:
                raise ProbeError("--server must be the Horizon dedicated server executable")
            if not rows:
                raise ProbeError("No reviewed and enabled packages were found to probe")
            result["results"] = run_batch(Console(args.server, directory), rows, skip_locate=args.skip_locate)
            result["summary"] = dict(Counter(row["status"] for row in result["results"].values()))
        if args.compare:
            previous = json.loads(args.compare.read_bytes())
            if any(previous.get(key) != result[key] for key in ("world", "bind", "port", "directory", "phase")):
                raise ProbeError("Previous report does not describe this probe scope")
            result["lost_on_restart"] = compare_reports(previous, result)
        payload = json.dumps(result, indent=2, sort_keys=True) + "\n"
        if args.output:
            with args.output.open("x", encoding="utf8") as file:
                file.write(payload)
            print(json.dumps({"report": str(args.output), **result.get("summary", {})}, sort_keys=True))
        else:
            print(payload, end="")
        if result.get("lost_on_restart"):
            return 1
    except (OSError, ValueError, KeyError, ProbeError, BadZipFile, subprocess.TimeoutExpired) as exc:
        parser.exit(1, f"Harvest probe refused or interrupted: {exc}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
