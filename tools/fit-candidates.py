"""Compare native candidate manifests and uses tables with one local Horizon SDK."""
import argparse
from functools import cache
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import re
import tomllib
from urllib.parse import quote
from urllib.request import Request, urlopen
from zipfile import BadZipFile, ZipFile

MAX_JSON = 32 * 1024**2
MAX_USES = 4 * 1024**2
MAX_ARCHIVE = 64 * 1024**2
REGISTRY = "https://github.com/horizon-rust/horizon-mods/releases/download"
NATIVE_ROWS = ("mixin", "module", "bridge", "state", "loop")
PREVIOUS_GAMES = {("26.4", "26.4.1"), ("26.3", "26.4.1")}
SDK_PACKAGES = {"horizon-mod-api", "horizon-mod-points", "horizon-internals"}
DEFAULT_CANDIDATES = (
    "farmersdelight@0.5.6", "functionalstorage@0.2.31", "enderstorage@0.2.26",
    "create_rs@0.1.10", "enderio@0.2.42", "laserio@0.2.37",
    "craftingpad@0.4.1", "radiantgear@0.4.2", "expandeddelight@0.6.2",
    "botanypots@0.2.43", "mysticalagriculture@0.2.46", "bigreactors@0.2.38",
    "mekanism_horizon@0.6.0",
)


def read_limited(stream, limit):
    contents = stream.read(limit + 1)
    if len(contents) > limit:
        raise ValueError(f"input exceeds {limit} bytes")
    return contents


def file_bytes(path):
    with path.open("rb") as stream:
        return read_limited(stream, MAX_JSON)


def member(archive, name, limit=MAX_JSON):
    with archive.open(name) as stream:
        return read_limited(stream, limit)


def unique_rows(rows, key):
    index = {}
    for row in rows:
        value = row[key]
        if not isinstance(value, str) or not value or value in index:
            raise ValueError(f"invalid or duplicate {key}: {value!r}")
        index[value] = row
    return index


def string_list(row, key):
    value = row.get(key, [])
    if not isinstance(value, list) or any(not isinstance(item, str) for item in value):
        raise ValueError(f"invalid list {key}")
    return value


class Surface:
    def __init__(self, data):
        if data["schema"] != 2:
            raise ValueError("unsupported surface schema")
        self.types = unique_rows(data.get("types", []), "id")
        self.hooks = unique_rows(data.get("hooks", []), "id")
        public_kinds = ("traits", "types", "functions", "macros")
        self.paths = {
            row["id"]: set(string_list(row, "paths"))
            for key in public_kinds for row in data.get(key, [])
        }
        rows = []
        self.refs = {}
        for key in (*public_kinds, "handles", "hooks", "parts", "capabilities", "behaviours"):
            members = {"traits": ("associated", "methods"), "types": ("fields", "variants"),
                       "hooks": ("fields",)}.get(key, ())
            for row in data.get(key, []):
                rows.append(row)
                children = [child for kind in members for child in row.get(kind, [])]
                rows.extend(children)
                own_refs = set(string_list(row, "refs"))
                for child in children:
                    child_refs = set(string_list(child, "refs"))
                    self.refs[child["id"]] = child_refs
                    if key == "types":
                        own_refs.update(child_refs)
                self.refs[row["id"]] = own_refs
        self.hashes = {key: row["hash"] for key, row in unique_rows(rows, "id").items()}
        manifest_records = "".join(f"{key} {self.hashes[key]}\n" for key in sorted(self.hashes))
        if hashlib.sha256(manifest_records.encode()).hexdigest()[:32] != data["hash"]:
            raise ValueError("surface document hash mismatch")
        self.reachable = cache(self._reachable)

    def _reachable(self, root):
        seen = set()
        remaining = [root]
        while remaining:
            item = remaining.pop()
            if item not in seen:
                seen.add(item)
                remaining.extend(self.refs.get(item, ()))
        return seen

    def compare(self, entries, game):
        changes = []
        for entry in entries:
            item = entry["id"]
            target_hashes = game if item.startswith("game:") else self.hashes
            if item not in target_hashes:
                changes.append([item, "removed"])
                continue
            if entry["hash"] != target_hashes[item]:
                changes.append([item, "changed"])
            if item.startswith("game:"):
                continue
            for path in set(entry.get("paths", [])) - self.paths.get(item, set()):
                changes.append([item, "public-path-removed", path])
            if item in self.types:
                record = self.types[item]
                for trait in set(entry.get("impls", [])) - set(record.get("impls", [])):
                    changes.append([item, "trait-implementation-removed", trait])
                if entry.get("built") in ("full", "base") and not record.get("constructible", False):
                    changes.append([item, "no-longer-constructible", entry.get("built_at") or ""])
                if entry.get("built") == "full" and entry.get("fields_hash") != record.get("fields_hash"):
                    fields = {field["id"].rsplit(".", 1)[-1] for field in record.get("fields", [])}
                    changes.append([item, "full-struct-fields-changed",
                                    *sorted(fields - set(entry.get("fields", [])))])
            owner = self.owner(item)
            if owner:
                for origin in entry.get("reached_from", []):
                    if owner not in self.reachable(origin):
                        changes.append([item, "trait-route-removed", origin, owner])
            named = entry.get("version")
            target = self.hooks.get(item, {}).get("version")
            if named is not None and target is not None and named != target:
                changes.append([item, "hook-version-changed", str(named), str(target)])
        return [list(change) for change in sorted({tuple(change) for change in changes})]

    def owner(self, item):
        kind, _, name = item.partition(":")
        if kind in ("method", "assoc", "handle") and "::" in name:
            owner = name.rsplit("::", 1)[0]
            as_type = f"type:{owner}"
            return as_type if kind == "handle" and as_type in self.hashes else f"trait:{owner}"
        if kind in ("type", "hook") and "." in name:
            return f"{kind}:{name.rsplit('.', 1)[0]}"
        return None


def load_sdk(folder):
    index = json.loads(file_bytes(folder / "sdk.json"))
    if index["schema"] != 1:
        raise ValueError("unsupported SDK index schema")
    raw = file_bytes(folder / "surface.json")
    asset = index["assets"]["surface.json"]
    if hashlib.sha256(raw).hexdigest() != asset["sha256"] or len(raw) != asset["size"]:
        raise ValueError("surface.json differs from the local SDK index")
    data = json.loads(raw)
    if data["hash"] != index["surface"]["hash"]:
        raise ValueError("surface identity differs from the local SDK index")
    return index, Surface(data)


def uses_table(archive):
    if "uses.json" not in archive.namelist():
        return None, "missing"
    try:
        data = json.loads(member(archive, "uses.json", MAX_USES))
        if set(data) != {"schema", "made_for", "entries"} or data["schema"] != 1:
            raise ValueError("unsupported uses schema or fields")
        if not isinstance(data["made_for"], str) or not isinstance(data["entries"], list):
            raise ValueError("invalid uses table")
        unique_rows(data["entries"], "id")
        for entry in data["entries"]:
            fields = {"id", "hash", "impls", "built", "fields_hash", "fields",
                      "built_at", "paths", "reached_from", "version"}
            if entry.keys() - fields or not isinstance(entry["hash"], str):
                raise ValueError("invalid uses entry")
            for key in ("impls", "fields", "paths", "reached_from"):
                string_list(entry, key)
            if entry.get("built") not in (None, "full", "base", "none"):
                raise ValueError("invalid struct construction mode")
            if any(entry.get(key) is not None and not isinstance(entry[key], str)
                   for key in ("fields_hash", "built_at")):
                raise ValueError("invalid struct metadata")
            if entry.get("version") is not None and (
                type(entry["version"]) is not int or not 0 <= entry["version"] < 2**64
            ):
                raise ValueError("invalid hook version")
    except (TypeError, ValueError, KeyError):
        return None, "invalid"
    return data, "present"


def cargo_requirements(archive):
    sdk = []
    crates = []
    for filename in sorted(name for name in archive.namelist()
                           if PurePosixPath(name).name == "Cargo.toml"):
        cargo = tomllib.loads(member(archive, filename).decode())
        relative = PurePosixPath(filename).parent
        crate = cargo.get("package", {})
        if crate.get("rust-version"):
            crates.append({"manifest": filename, "rust_version": crate["rust-version"]})
        for selector, config in [(None, cargo), *sorted(cargo.get("target", {}).items())]:
            for table in ("dependencies", "build-dependencies", "dev-dependencies",
                          "build_dependencies", "dev_dependencies"):
                for alias, source in sorted(config.get(table, {}).items()):
                    dependency = source if isinstance(source, dict) else {}
                    package = dependency.get("package", alias)
                    if package in SDK_PACKAGES:
                        path = "../" * len(relative.parts) + f".horizon/sdk/api/crates/{package}"
                        valid = dependency.get("path") == path and not dependency.keys() & {
                            "git", "registry", "registry-index", "branch", "tag", "rev", "workspace"
                        }
                        sdk.append({"manifest": filename, "dependency": package, "alias": alias,
                                    "table": table, "target": selector, "expected_path": path,
                                    "path": dependency.get("path"), "supported_source": valid})
    return sdk, crates


def declared_game(manifest):
    native = manifest["native"]
    return (
        {f"game:fn:{row['target']}" for row in native.get("mixin", [])}
        | {f"game:loop:{row['name']}" for row in native.get("loop", [])}
        | {f"game:internal:{row.get('kind', 'any')}:{row['path']}" for row in manifest.get("internals", [])}
    )


def analyze(archive, index, surface, game):
    if len(archive.namelist()) != len(set(archive.namelist())):
        raise ValueError("duplicate archive members")
    manifest = tomllib.loads(member(archive, "horizon-mod.toml").decode())
    native = manifest.get("native")
    if native is not None and "wasm" in manifest:
        raise ValueError("manifest declares both native and WASM")
    report = {k: manifest.get(k) for k in ("id", "version", "api", "side", "license")}
    report.update(dependencies=manifest.get("dependencies", {}),
                  incompatible=manifest.get("incompatible", {}),
                  external_jars=manifest.get("jar", []))
    if native is None:
        return report | {"result": "not-native", "kind": "wasm" if "wasm" in manifest else "content"}
    sdk, crates = cargo_requirements(archive)
    table, uses_status = uses_table(archive)
    build = index["build"]
    made_for = native["horizon"]
    cross_game = native["game"] != build["game"]
    rows = {key: len(native[key]) for key in NATIVE_ROWS if native.get(key)}
    raw = any(dep["dependency"] == "horizon-internals" and dep["table"] == "dependencies"
              for dep in sdk) and not manifest.get("internals")
    required = declared_game(manifest)
    anchored = bool(rows or raw or required)
    entries = table["entries"] if table else []
    listed = {entry["id"] for entry in entries}
    game_ids = {item for item in listed if item.startswith("game:")}
    changes = []
    if table and table["made_for"] != made_for:
        uses_status = "wrong-pin"
    root_api = any(dep["manifest"] == "Cargo.toml" and dep["table"] == "dependencies"
                   and dep["target"] is None and dep["dependency"] == "horizon-mod-api" for dep in sdk)
    if report["api"] != index["content_api"] or not root_api or any(not d["supported_source"] for d in sdk):
        result = "loader-metadata-mismatch"
    elif native["mixins"] != index["mixins"]["rev"]:
        result = "mixins-pin-differs"
    elif made_for == build["commit"] and not cross_game:
        result = "exact-pin"
    elif cross_game and ((native["game"], build["game"]) not in PREVIOUS_GAMES or
                         made_for == build["commit"] or anchored or game_ids):
        result = "game-exact-only"
    elif raw or {"module", "bridge", "state"}.intersection(rows):
        result = "game-exact-only"
    elif uses_status != "present" or required - listed:
        result = "game-fingerprints-unknown" if anchored else "api-untested"
    elif game_ids and game is None:
        result = "game-fingerprints-unknown"
    else:
        changes = surface.compare(entries, game or {})
        if not changes:
            result = "surface-match"
        elif anchored or game_ids:
            result = "game-fingerprints-differ"
        else:
            result = "api-untested"
    report.update(kind="native", result=result, made_for=made_for, game=native["game"],
                  mixins=native["mixins"], native_rows=rows, raw_internals=raw,
                  sdk_dependencies=sdk, crate_rust_requirements=crates, uses=uses_status,
                  uses_made_for=table["made_for"] if table else None, uses_entries=len(entries),
                  missing_declared_game_ids=sorted(required - listed), differences=changes)
    return report


def registry_pin(registry, selector):
    mod_id, marker, version = selector.partition("@")
    if not marker or not re.fullmatch(r"[a-z0-9_]+", mod_id) or not re.fullmatch(r"[A-Za-z0-9.+-]+", version):
        raise ValueError(f"expected package ID and exact version: {selector}")
    metadata = tomllib.loads(file_bytes(registry / f"{mod_id}.toml").decode())
    if metadata["id"] != mod_id:
        raise ValueError(f"registry ID differs for {selector}")
    pin = next((row for row in metadata["versions"] if row["version"] == version), None)
    if pin is None:
        raise ValueError(f"no registry version {selector}")
    if not re.fullmatch(r"[A-Za-z0-9_.+-]+\.hmod", pin["file"]) or not re.fullmatch(
        r"[0-9a-f]{64}", pin["sha256"]
    ):
        raise ValueError(f"invalid release asset or hash for {selector}")
    url = f"{REGISTRY}/{quote(mod_id + '-' + version)}/{quote(pin['file'])}"
    return mod_id, pin, url


def local_archive(path, index, surface, game, expected=None):
    if path.stat().st_size > MAX_ARCHIVE:
        raise ValueError("archive exceeds input size limit")
    with path.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
        if expected is not None and digest != expected:
            raise ValueError("archive differs from the pinned SHA-256")
        stream.seek(0)
        with ZipFile(stream) as archive:
            return analyze(archive, index, surface, game) | {"sha256": digest}


def release_archive(url, expected, index, surface, game):
    request = Request(url, headers={"User-Agent": "Horizon-Infinity-Fit-Report/1"})
    with urlopen(request, timeout=20) as stream:
        if not stream.geturl().startswith("https://"):
            raise ValueError("release download left HTTPS")
        data = read_limited(stream, MAX_ARCHIVE)
    digest = hashlib.sha256(data).hexdigest()
    if digest != expected:
        raise ValueError("release differs from the pinned SHA-256")
    with ZipFile(io.BytesIO(data)) as archive:
        return analyze(archive, index, surface, game) | {"sha256": digest}


def target_report(index):
    assets = []
    for name, asset in sorted(index["assets"].items()):
        if asset["kind"] in ("engine", "api", "runtime"):
            assets.append({key: asset[key] for key in ("kind", "target", "side") if key in asset}
                          | {"file": name})
    return {key: index[key] for key in ("build", "package_format", "toolchain", "content_api", "mixins")} | {
        "surface_hash": index["surface"]["hash"], "sdk_slices": assets,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archives", nargs="*", type=Path, help="explicit local .hmod packages")
    parser.add_argument("--sdk", required=True, type=Path, help="local SDK folder with sdk.json and surface.json")
    parser.add_argument("--registry", type=Path, help="local registry mods/ directory containing ID.toml files")
    parser.add_argument("--candidate", action="append", help="exact registry ID@version (repeatable)")
    parser.add_argument("--cache", type=Path, help="read named archives from this existing directory")
    parser.add_argument("--fetch", action="store_true", help="fetch missing registry releases into memory")
    parser.add_argument("--game-fingerprints", type=Path, help="trusted target JSON map of game:* IDs to hashes")
    args = parser.parse_args()
    if (args.candidate or args.fetch or args.cache) and not args.registry:
        parser.error("registry options require --registry")
    if not (args.archives or args.registry):
        parser.error("supply explicit .hmod files or --registry")
    try:
        index, surface = load_sdk(args.sdk)
        game = json.loads(file_bytes(args.game_fingerprints)) if args.game_fingerprints else None
        if game is not None and (
            not isinstance(game, dict) or
            any(not name.startswith("game:") or not isinstance(value, str) for name, value in game.items())
        ):
            raise ValueError("invalid target game fingerprints")
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.error(str(exc))

    @cache
    def analyze_local(path, digest=None):
        return local_archive(path, index, surface, game, expected=digest)

    @cache
    def analyze_release(url, digest):
        return release_archive(url, digest, index, surface, game)

    results = []
    for path in sorted({arg.resolve() for arg in args.archives}):
        try:
            report = analyze_local(path)
        except (OSError, ValueError, KeyError, TypeError, AttributeError, BadZipFile) as exc:
            report = {"result": "input-unavailable", "error": str(exc)}
        results.append(report | {"artifact": path.name, "input": "local"})
    if args.registry:
        for selector in sorted(set(args.candidate or DEFAULT_CANDIDATES)):
            try:
                mod_id, pin, url = registry_pin(args.registry, selector)
                path = args.cache / pin["file"] if args.cache else None
                if path is not None and path.is_file():
                    report = analyze_local(path.resolve(), pin["sha256"])
                elif args.fetch:
                    report = analyze_release(url, pin["sha256"])
                else:
                    raise ValueError("archive unavailable locally; provide --cache or opt into --fetch")
                if (report["id"], report["version"]) != (mod_id, pin["version"]):
                    raise ValueError("package manifest differs from selected registry identity")
                report = report | {"artifact": pin["file"], "release_asset": url,
                                   "registry_game": pin.get("game")}
            except (OSError, ValueError, KeyError, TypeError, AttributeError, BadZipFile) as exc:
                report = {"result": "input-unavailable", "error": str(exc)}
            results.append(report | {"selection": selector, "input": "registry"})
    print(json.dumps({"schema": 1, "target": target_report(index), "candidates": sorted(
        results, key=lambda row: (row.get("selection", row.get("id", "")), row.get("artifact", ""))
    )}, indent=2, sort_keys=True))
    return int(any(row["result"] == "input-unavailable" for row in results))


if __name__ == "__main__":
    raise SystemExit(main())
