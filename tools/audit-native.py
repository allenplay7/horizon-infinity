"""Read-only, offline preflight for a mixed native and wasm Horizon profile."""
import argparse
from collections import Counter, defaultdict
from graphlib import CycleError, TopologicalSorter
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import stat
import tomllib
from zipfile import BadZipFile, ZipFile

NAME = re.compile(r"[a-z0-9_.-]+")
VERSION = re.compile(
    r"(0|[1-9][0-9]*)(?:\.(0|[1-9][0-9]*))?(?:\.(0|[1-9][0-9]*))?"
    r"(?:-([0-9A-Za-z.-]+))?(?:\+([0-9A-Za-z.-]+))?"
)
IDENTIFIER = re.compile(r"(?:#)?[a-z0-9_.-]+:[a-z0-9_./-]+")
TARGET = {
    "game": "26.4.1",
    "api": "0.2",
    "horizon": "0342a42bd8279d6d5ba4b06ef6f3271b797f5667",
    "mixins": "4b21053b491513f3991272cca1898e39889de06c",
}
MAX_MEMBER = 64 * 1024**2
MAX_ARCHIVE_CONTENT = 512 * 1024**2


def semver(value):
    match = VERSION.fullmatch(value)
    if not match:
        raise ValueError(f"unsupported version {value!r}")
    parts = match.groups()
    core = tuple(int(part or 0) for part in parts[:3])
    pre = tuple((0, int(p)) if p.isdigit() else (1, p) for p in (parts[3] or "").split("."))
    return core, (0, pre) if parts[3] else (1, ()), sum(p is not None for p in parts[:3])


def version_matches(requirement, version):
    """Match the comma-separated Cargo-style comparators used by Horizon."""
    current, current_pre, length = semver(version)
    if length != 3:
        raise ValueError(f"installed version must have three components: {version!r}")
    result = True
    permits_pre = False
    for term in requirement.split(","):
        term = term.strip()
        if term == "*":
            continue
        match = re.fullmatch(r"(\^|~|>=|<=|>|<|=)?\s*(.+)", term)
        if not match:
            raise ValueError(f"unsupported requirement {requirement!r}")
        op, text = match.groups()
        wildcard = re.fullmatch(r"(\d+(?:\.\d+)?)\.[xX*]", text)
        base, pre, length = semver(wildcard[1] if wildcard else text)
        permits_pre |= current == base and pre[0] == 0
        if wildcard or op == "=":
            matches = current[:length] == base[:length] and current_pre == pre
        elif op in (">=", "<=", ">", "<"):
            actual = (current[:length], current_pre)
            expected = (base[:length], pre)
            matches = {">=": actual >= expected, "<=": actual <= expected,
                       ">": actual > expected, "<": actual < expected}[op]
        else:
            if op == "~" and length > 1:
                pivot = 1
            else:
                pivot = 0 if op == "~" else next(
                    (i for i, part in enumerate(base[:length]) if part), length - 1
                )
            upper = (*base[:pivot], base[pivot] + 1, *(0,) * (2 - pivot))
            matches = (current, current_pre) >= (base, pre) and current < upper
        result &= matches
    return result and (current_pre[0] == 1 or permits_pre)


STOCK_COMPARATOR = re.compile(
    r"(\^|~|>=|<=|>|<|=)? *(0|[1-9][0-9]*)"
    r"(?:\.([xX*]|0|[1-9][0-9]*)(?:\.([xX*]|0|[1-9][0-9]*))?)?"
    r"(?:-([0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?"
    r"(?:\+([0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?"
)


def _stock_numbers(parts):
    numbers = tuple(int(part) for part in parts)
    if any(number >= 2**64 for number in numbers):
        raise ValueError("SemVer numeric component exceeds u64")
    return numbers


def _stock_prerelease(value):
    if not value:
        return (1, ())
    parts = value.split(".")
    if any(not part or (part.isdigit() and len(part) > 1 and part.startswith("0"))
           for part in parts):
        raise ValueError("invalid SemVer prerelease")
    # Numeric identifiers sort by magnitude, even beyond u64.
    return (0, tuple((0, len(part), part) if part.isdigit() else (1, 0, part)
                     for part in parts))


def stock_version_matches(requirement, version):
    """Match a registry range as Horizon does. A file pin must be checked separately."""
    if requirement == "" or requirement.strip(" ") in {"*", "x", "X"}:
        return True  # Horizon treats STAR as unrestricted, including prereleases.
    match = VERSION.fullmatch(version)
    if not match:
        raise ValueError(f"invalid provider version {version!r}")
    major, minor, patch, prerelease, build = match.groups()
    if build is not None and any(not part for part in build.split(".")):
        raise ValueError("invalid SemVer build metadata")
    current = _stock_numbers((major, minor or "0", patch or "0"))
    current_pre = _stock_prerelease(prerelease)

    terms = requirement.split(",")
    if len(terms) > 32:
        raise ValueError("too many SemVer comparators")
    matches = True
    permits_pre = False
    for term in terms:
        comparator = STOCK_COMPARATOR.fullmatch(term.strip(" "))
        if not comparator:
            raise ValueError(f"invalid SemVer comparator {term!r}")
        op, major, minor, patch, prerelease, build = comparator.groups()
        wildcard = {"*", "x", "X"}
        if minor in wildcard:
            if patch is not None and patch not in wildcard:
                raise ValueError("numeric patch after minor wildcard")
            minor = patch = None
            op = op or "="
        elif patch in wildcard:
            patch = None
            op = op or "="
        if patch is None and (prerelease is not None or build is not None):
            raise ValueError("SemVer suffix needs a complete comparator version")
        base = _stock_numbers(part for part in (major, minor, patch) if part is not None)
        pre = _stock_prerelease(prerelease)
        permits_pre |= current == base and prerelease is not None
        matches &= _stock_compare(op or "^", current, current_pre, base, pre)
    return matches and (current_pre[0] == 1 or permits_pre)


def _stock_compare(op, current, current_pre, base, pre):
    length = len(base)
    prefix = current[:length]
    if op == "=":
        return prefix == base and current_pre == pre
    if op in (">", ">=", "<", "<="):
        if prefix != base:
            return prefix > base if op.startswith(">") else prefix < base
        if current_pre == pre:
            return op.endswith("=")
        return length == 3 and (current_pre > pre if op.startswith(">") else current_pre < pre)
    if op == "~":
        if prefix[:2] != base[:2]:
            return False
        return current_pre >= pre if prefix == base else prefix > base

    # Cargo caret requirements keep components through the first nonzero component.
    if length < 3:
        if current[0] != base[0]:
            return False
        return length == 1 or (current[1] >= base[1] if base[0] else current[1] == base[1])
    pivot = next((i for i, number in enumerate(base) if number), 2)
    return current[:pivot + 1] == base[:pivot + 1] and (current, current_pre) >= (base, pre)


def file_digest(path):
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def archive_members(archive):
    names = set()
    total = 0
    for entry in archive.infolist():
        name = entry.orig_filename
        if (
            not name.rstrip("/")
            or any(part in ("", ".", "..") for part in name.rstrip("/").split("/"))
            or any(c in name for c in ("\\", ":", "\x00"))
            or stat.S_ISLNK(entry.external_attr >> 16)
        ):
            raise ValueError(f"unsafe archive member {name!r}")
        if entry.is_dir():
            continue
        total += entry.file_size
        if entry.file_size > MAX_MEMBER or total > MAX_ARCHIVE_CONTENT:
            raise ValueError("archive exceeds preflight size limits")
        if name.casefold() in names:
            raise ValueError(f"duplicate archive member {name!r}")
        names.add(name.casefold())
        yield name


def identifiers(node):
    if isinstance(node, str) and IDENTIFIER.fullmatch(node):
        yield node
    elif isinstance(node, list):
        for value in node:
            yield from identifiers(value)
    elif isinstance(node, dict):
        for value in node.values():
            yield from identifiers(value)


def machine_recipe_ids(node):
    if isinstance(node, list):
        for value in node:
            yield from machine_recipe_ids(value)
    elif isinstance(node, dict):
        for key, value in node.items():
            if key in ("id", "recipe") and isinstance(value, str) and IDENTIFIER.fullmatch(value):
                yield value
            elif isinstance(value, (dict, list)):
                yield from machine_recipe_ids(value)


def rule_table(manifest, field):
    rules = manifest.get(field, {})
    if not isinstance(rules, dict):
        raise ValueError(f"invalid {field} table")
    for rule in rules.values():
        if isinstance(rule, str):
            continue
        if not isinstance(rule, dict) or not isinstance(rule.get("version"), str):
            raise ValueError(f"invalid {field} rule")
    return rules


def recipe_signature(recipe):
    kind = recipe.get("type", "")
    result = recipe.get("result")
    if isinstance(result, dict):
        output = result.get("id") or result.get("item")
        result_key = json.dumps([output, result.get("count", 1), result.get("components")], sort_keys=True)
    elif isinstance(result, str):
        output = result
        result_key = json.dumps([output, 1, None])
    else:
        return None
    if not isinstance(kind, str) or not output:
        return None
    kind = kind.removeprefix("minecraft:")
    if kind == "crafting_shaped":
        key = recipe.get("key", {})
        pattern = recipe.get("pattern", [])
        if not isinstance(key, dict) or not pattern or not all(isinstance(row, str) for row in pattern):
            return None
        inputs = [[key.get(symbol) for symbol in row] for row in pattern]
        mirrored = [row[::-1] for row in inputs]
        inputs = min((inputs, mirrored), key=lambda row: json.dumps(row, sort_keys=True))
    elif kind == "crafting_shapeless":
        inputs = sorted(json.dumps(item, sort_keys=True) for item in recipe.get("ingredients", []))
    elif kind in ("smelting", "blasting", "smoking", "campfire_cooking", "stonecutting"):
        inputs = recipe.get("ingredient")
    else:
        return None
    if not inputs:
        return None
    conditions = recipe.get("neoforge:conditions", recipe.get("conditions"))
    return json.dumps([kind, inputs, conditions], sort_keys=True), result_key


def inspect(path, source_root, target):
    with ZipFile(path) as archive:
        members = sorted(archive_members(archive))
        manifest = tomllib.loads(archive.read("horizon-mod.toml").decode("utf-8"))
        mod_id = manifest["id"]
        if not isinstance(mod_id, str) or not NAME.fullmatch(mod_id) or mod_id in (".", ".."):
            raise ValueError("invalid module ID")
        version = manifest["version"]
        if semver(version)[2] != 3:
            raise ValueError("invalid module version")
        supplied_namespaces = manifest.get("namespaces", [])
        if not isinstance(supplied_namespaces, list) or not all(
            isinstance(value, str) and NAME.fullmatch(value) for value in supplied_namespaces
        ):
            raise ValueError("invalid namespaces")
        if "native" in manifest and "wasm" in manifest:
            raise ValueError("mixed native and WASM manifest")
        runtime = "native" if "native" in manifest else "wasm" if "wasm" in manifest else "content"
        pins = manifest.get(runtime, {})
        namespaces = sorted({mod_id, *supplied_namespaces})
        cargo = {}
        if "Cargo.toml" in members:
            cargo = tomllib.loads(archive.read("Cargo.toml").decode("utf-8"))
        report = {
            "artifact": path.name, "id": mod_id, "version": version,
            "sha256": file_digest(path), "kind": runtime,
            "api": manifest.get("api"), "side": manifest.get("side"),
            "namespaces": namespaces, "capabilities": sorted(manifest.get("capabilities", [])),
            "license_declared": manifest.get("license"),
            "cargo_license": cargo.get("package", {}).get("license"),
            "dependencies": rule_table(manifest, "dependencies"),
            "incompatible": rule_table(manifest, "incompatible"),
        }
        findings = []
        resources = {}
        recipes = {}
        machine_recipes = set()
        material_tags = {}
        recipe_materials = set()
        conditional_recipes = {}
        replaces_tags = set()
        ore_blocks = []
        observed_data_namespaces = set()
        if report["api"] != target["api"]:
            findings.append(("error", "api-mismatch", f"expected API {target['api']}"))
        if report["side"] not in ("client", "server", "both"):
            findings.append(("error", "invalid-side", "expected client, server, or both"))
        if runtime == "native":
            report["sdk"] = {key: pins.get(key) for key in ("game", "horizon", "mixins")}
            report["native_mixin_count"] = len(pins.get("mixin", []))
            report["native_module_count"] = len(pins.get("module", []))
            if any(value != target[key] for key, value in report["sdk"].items()):
                findings.append(("error", "native-sdk-mismatch", "native SDK pins differ from target"))
            if "Cargo.toml" not in members or not any(name.endswith(".rs") for name in members):
                findings.append(("error", "missing-native-source", "Cargo.toml and Rust sources required"))
            if cargo.get("package", {}).get("version") != version:
                findings.append(("error", "cargo-version-mismatch", "Cargo package and manifest differ"))
            for component, field in (("mixin", "helper"), ("module", "source")):
                for entry in pins.get(component, []):
                    if entry.get(field) not in members:
                        findings.append(("error", "missing-native-hook-source", str(entry.get("id"))))
            if source_root is not None:
                root = source_root / mod_id
                changed = [
                    name for name in members
                    if not (root / name).is_file() or (root / name).read_bytes() != archive.read(name)
                ]
                report["extracted_source_verified"] = not changed
                if changed:
                    findings.append(("error", "source-mismatch", f"{len(changed)} archive members differ"))
        elif runtime == "wasm":
            binary = archive.read("mod.wasm")
            report["wasm"] = {
                "sha512": hashlib.sha512(binary).hexdigest(),
                "toolchain": pins.get("toolchain"),
                "linked": pins.get("linked", {}),
            }
            if not isinstance(report["wasm"]["linked"], dict):
                raise ValueError("invalid wasm linked dependency table")
            if report["wasm"]["sha512"] != pins.get("sha512"):
                findings.append(("error", "wasm-digest-mismatch", "embedded WASM hash differs"))
            if not binary.startswith(b"\x00asm\x01\x00\x00\x00"):
                findings.append(("error", "wasm-header", "invalid WASM v1 header"))
        elif ("jar" in manifest or "mod.wasm" in members or "Cargo.toml" in members
              or not any(name.startswith(("data/", "assets/")) for name in members)):
            raise ValueError("invalid content-only package")
        counts = Counter()
        for name in members:
            parts = PurePosixPath(name).parts
            if len(parts) < 4 or parts[0] not in ("data", "assets"):
                continue
            tree, namespace, kind = parts[:3]
            if tree == "data":
                observed_data_namespaces.add(namespace)
            kind_length = 2 if tree == "data" and kind in ("horizon", "tags", "worldgen") else 1
            category = "/".join(parts[2:2 + kind_length])
            counts[f"{tree}/{category}"] += 1
            content = archive.read(name)
            resources[name] = hashlib.sha256(content).hexdigest()
            if tree != "data" or not name.endswith(".json"):
                continue
            document = json.loads(content)
            if kind == "machine":
                machine_recipes.update(machine_recipe_ids(document))
                continue
            if kind in ("recipe", "tags", "horizon", "worldgen") and not isinstance(document, dict):
                findings.append(("error", "data-json-type", name))
                continue
            if kind == "tags" and not isinstance(document.get("values"), list):
                findings.append(("error", "tag-values-type", name))
                continue
            resource_id = f"{namespace}:" + "/".join(parts[2 + kind_length:]).removesuffix(".json")
            if kind == "recipe":
                recipes[resource_id] = recipe_signature(document)
                conditions = document.get("neoforge:conditions", document.get("conditions", []))
                if isinstance(conditions, list):
                    condition_mods = sorted({
                        condition["modid"]
                        for condition in conditions
                        if isinstance(condition, dict) and isinstance(condition.get("modid"), str)
                    })
                    if condition_mods:
                        conditional_recipes[resource_id] = condition_mods
                materials = ("ingots/", "ores/", "raw_materials/", "dusts/", "storage_blocks/", "gems/")
                recipe_materials.update(ref for ref in identifiers(document)
                                        if ref.startswith("#c:") and ref[3:].startswith(materials))
            if category in ("tags/block", "tags/item"):
                if document.get("replace") is True:
                    replaces_tags.add(name)
                end = resource_id.partition(":")[2]
                if end.startswith(("ingots/", "ores/", "raw_materials/", "dusts/", "storage_blocks/", "gems/")):
                    material_tags[f"{category} {resource_id}"] = sorted(set(identifiers(document.get("values", []))))
            if category == "horizon/block" and resource_id.endswith("_ore"):
                ore_blocks.append(resource_id)
        report["resource_counts"] = dict(sorted(counts.items()))
        report["data_namespaces"] = sorted(observed_data_namespaces)
        report["ore_block_ids"] = sorted(ore_blocks)
        report["recipe_ids"] = sorted(recipes)
        report["machine_recipe_ids"] = sorted(machine_recipes)
        report["mod_conditional_recipe_requirements"] = conditional_recipes
        report["material_tags"] = material_tags
        report["replace_tag_paths"] = sorted(replaces_tags)
        report["recipe_material_tag_references"] = sorted(recipe_materials)
        report["ore_worldgen_resource_count"] = sum(
            "/worldgen/" in name and "ore" in name for name in resources
        )
        report["license_file_names"] = [
            name for name in members if "/" not in name and name.upper().startswith(("LICENSE", "NOTICE"))
        ]
    return report, findings, resources, recipes


def audit(paths, pin_files, source_root, target):
    findings = []

    def note(level, code, subject, detail):
        findings.append({"level": level, "code": code, "subject": subject, "detail": detail})

    expected = {}
    for pin_file in pin_files:
        data = json.loads(pin_file.read_bytes())
        overlap = expected.keys() & data.keys()
        if overlap:
            raise ValueError(f"duplicate package pins: {', '.join(sorted(overlap))}")
        expected.update(data)

    mods = {}
    namespaces = defaultdict(list)
    resources = defaultdict(dict)
    recipe_signatures = defaultdict(list)
    ore_materials = defaultdict(set)
    for path in sorted(paths, key=lambda path: path.name):
        try:
            package, local_findings, files, recipes = inspect(path, source_root, target)
        except (OSError, ValueError, TypeError, AttributeError, KeyError, BadZipFile, RuntimeError) as exc:
            detail = str(exc) if not isinstance(exc, OSError) else type(exc).__name__
            note("error", "invalid-archive", path.name, detail)
            continue
        mod_id = package["id"]
        if mod_id in mods:
            note("error", "duplicate-mod-id", mod_id, path.name)
            continue
        mods[mod_id] = package
        for level, code, detail in local_findings:
            note(level, code, mod_id, detail)
        if mod_id in expected:
            pin = expected[mod_id]
            for field in ("version", "sha256"):
                if package[field] != pin[field]:
                    note("error", "pin-mismatch", mod_id, field)
            if pin.get("native") and package.get("sdk", {}).get("horizon") != pin["native"]:
                note("error", "pin-mismatch", mod_id, "native Horizon commit")
            if pin.get("game") and pin["game"] != target["game"]:
                note("error", "pin-mismatch", mod_id, "target game")
            if pin.get("license") and pin["license"] not in (
                package["cargo_license"], package["license_declared"]
            ):
                note("error", "pin-mismatch", mod_id, "license metadata")
            package["release"] = pin.get("release")
            package["url"] = pin.get("url")
        elif expected:
            note("error", "unpinned-package", mod_id, path.name)
        for namespace in package["namespaces"]:
            namespaces[namespace].append(mod_id)
        for path, digest in files.items():
            resources[path][mod_id] = digest
        for recipe_id, signature in recipes.items():
            if signature:
                inputs, output = signature
                recipe_signatures[inputs].append((mod_id, recipe_id, output))
        for ore_id in package["ore_block_ids"]:
            material = ore_id.partition(":")[2].removeprefix("deepslate_").removesuffix("_ore")
            ore_materials[material].add(mod_id)
    for mod_id in expected.keys() - mods.keys():
        note("error", "missing-pinned-package", mod_id, "missing artifact")
    graph = {}
    for mod_id, package in mods.items():
        graph[mod_id] = set()
        for field in ("dependencies", "incompatible"):
            for other_id, rule in package[field].items():
                optional = isinstance(rule, dict) and rule.get("optional", False)
                requirement = rule.get("version", "*") if isinstance(rule, dict) else rule
                if other_id not in mods:
                    if field == "dependencies":
                        severity = "info" if optional else "error"
                        code = "optional-dependency-absent" if optional else "missing-dependency"
                        note(severity, code, mod_id, f"{other_id} {requirement}")
                    continue
                present = mods[other_id]["version"]
                try:
                    # Wildcard incompatibilities include prerelease versions.
                    matches = field == "incompatible" and requirement == "*"
                    matches = matches or version_matches(requirement, present)
                except (TypeError, ValueError) as exc:
                    note("error", "unsupported-version-rule", mod_id, str(exc))
                    continue
                if field == "dependencies":
                    graph[mod_id].add(other_id)
                    if not matches:
                        note("error", "dependency-version", mod_id, f"{other_id} {present} fails {requirement}")
                    elif not optional and package["side"] == "both" and mods[other_id]["side"] != "both":
                        note("error", "dependency-side", mod_id, f"{other_id} does not run on both sides")
                elif matches:
                    note("error", "incompatible-package", mod_id, f"{other_id} {present} matches {requirement}")
        for other_id, digest in package.get("wasm", {}).get("linked", {}).items():
            actual = mods.get(other_id, {}).get("wasm", {}).get("sha512")
            if digest != actual:
                note("error", "wasm-link-mismatch", mod_id, other_id)
    try:
        list(TopologicalSorter(graph).static_order())
    except CycleError as exc:
        note("error", "dependency-cycle", "profile", " -> ".join(exc.args[1]))
    for namespace, owners in namespaces.items():
        if len(owners) > 1:
            note("error", "namespace-collision", namespace, ", ".join(sorted(owners)))
    collisions = {}
    for path, owners in sorted(resources.items()):
        if len(owners) <= 1:
            continue
        same = len(set(owners.values())) == 1
        tag = re.match(r"data/[^/]+/tags/", path) is not None
        category = "shared-tag" if tag else "identical-resource" if same else "resource-collision"
        collisions[path] = {"category": category, "packages": sorted(owners), "identical": same}
        if tag:
            replacements = sorted(owner for owner in owners if path in mods[owner]["replace_tag_paths"])
            collisions[path]["replacement_packages"] = replacements
            if replacements:
                note("warning", "shared-tag-replacement", path, ", ".join(replacements))
        if not same and not tag:
            note("error", category, path, ", ".join(sorted(owners)))
    recipe_conflicts = []
    for entries in recipe_signatures.values():
        if len({mod_id for mod_id, _, _ in entries}) > 1 and len({output for _, _, output in entries}) > 1:
            recipe_conflicts.append([
                {"mod": mod_id, "id": recipe_id, "result": json.loads(output)}
                for mod_id, recipe_id, output in sorted(entries)
            ])
            note("warning", "recipe-input-conflict", "profile", ", ".join(r[1] for r in sorted(entries)))
    for mod_id, package in mods.items():
        if package["ore_block_ids"] and not package["ore_worldgen_resource_count"]:
            note("warning", "ore-worldgen-unverified", mod_id,
                 "Ore blocks exist without bundled ore worldgen resources")
    material_presence = {
        "#" + tag.split(" ", 1)[1]
        for package in mods.values() for tag in package["material_tags"] if tag.startswith("tags/item ")
    }
    for package in mods.values():
        package["recipe_material_tags_without_packaged_item_tag"] = sorted(
            set(package["recipe_material_tag_references"]) - material_presence
        )
    if "ironfurnaces_foundry" in mods and "jei_horizon" in mods and "jei_hzn" not in mods:
        note("info", "different-jei-port", "ironfurnaces_foundry",
             "jei_horizon does not satisfy the optional jei_hzn integration")
    return {
        "schema_version": 1,
        "target": target,
        "packages": mods,
        "resource_collisions": collisions,
        "unique_resource_paths": len(resources),
        "recipe_input_conflicts": recipe_conflicts,
        "cross_mod_ore_materials": {
            material: sorted(owners) for material, owners in sorted(ore_materials.items())
            if len(owners) > 1
        },
        "findings": sorted(findings, key=lambda f: (f["level"], f["code"], f["subject"], f["detail"])),
        "scope": [
            "Offline archive and manifest inspection. Runtime registration, tag loading and gameplay require smoke tests.",
            "Recipe conflicts cover common declarative recipe types with equivalent serialized inputs and conditions.",
            "Ore worldgen check recognizes packaged JSON and does not infer reachability or dynamically registered generation.",
            "Shared tags may merge or replace at runtime. Review load order before changing material definitions.",
            "Unmatched material tag references may be optional or provided by game data or runtime code.",
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("packages", nargs="+", type=Path, help="hmod files or flat directories of hmod files")
    parser.add_argument("--pins", action="append", default=[], type=Path, help="JSON lockfile, repeatable")
    parser.add_argument("--source-dir", type=Path, help="verify extracted native directories named by manifest ID")
    parser.add_argument("--target", type=Path, help="JSON object with game, api, horizon and mixins values")
    parser.add_argument("--output", type=Path, help="write the report to this file instead of stdout")
    args = parser.parse_args()
    files = set()
    for entry in args.packages:
        if entry.is_dir():
            files.update(path.resolve() for path in entry.glob("*.hmod") if path.is_file())
        elif entry.is_file():
            files.add(entry.resolve())
        else:
            parser.error(f"missing input {entry}")
    if not files:
        parser.error("no hmod archives found")
    try:
        target = json.loads(args.target.read_bytes()) if args.target else TARGET
        if set(target) != set(TARGET) or not all(isinstance(value, str) for value in target.values()):
            raise ValueError("target must contain string values for game, api, horizon and mixins")
        report = audit(files, args.pins, args.source_dir, target)
        payload = json.dumps(report, indent=2, sort_keys=True) + "\n"
        if args.output:
            args.output.write_text(payload, encoding="utf-8", newline="\n")
        else:
            print(payload, end="")
    except (OSError, ValueError, TypeError, KeyError) as exc:
        parser.error(str(exc))
    return int(any(item["level"] == "error" for item in report["findings"]))


if __name__ == "__main__":
    raise SystemExit(main())
