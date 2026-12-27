"""Audit static item economy rules in a deduplicated Horizon server catalog."""

import argparse
from collections import Counter, defaultdict
from dataclasses import dataclass
from fractions import Fraction
from functools import cache
import hashlib
import json
from pathlib import Path
import re
import runpy
import tomllib
from zipfile import ZipFile

TOOLS = Path(__file__).resolve().parent
ARCHIVE = runpy.run_path(str(TOOLS / "audit-native.py"))
ROUTES = runpy.run_path(str(TOOLS / "check-routes.py"))
RECIPE = re.compile(r"data/([^/]+)/recipe/(.+)[.]json")
TAG = re.compile(r"data/([^/]+)/tags/(item|block)/(.+)[.]json")
MATERIAL = re.compile(r"c:(ingots|nuggets|dusts|gems|ores|raw_materials|storage_blocks)/([a-z0-9_]+)")
MATERIAL_ID = re.compile(r"(?:[a-z0-9_.-]+:)?[a-z0-9_./-]+")
CRAFTING = {"crafting_shaped", "crafting_shapeless"}
COOKING = {"smelting", "blasting", "smoking", "campfire_cooking"}
TYPES = CRAFTING | COOKING | {"stonecutting"}
CONDITIONS = {"conditions", "fabric:load_conditions", "forge:conditions", "neoforge:conditions"}
MAX_CYCLE = 4


@dataclass(frozen=True)
class Recipe:
    id: str
    package: str
    kind: str
    slots: tuple
    signature: tuple
    output: str
    count: int
    components: str

    def result(self):
        value = {"item": self.output, "count": self.count}
        if self.components:
            value["components"] = json.loads(self.components)
        return value


FILTER = re.compile(r"data/([^/]+)/recipe_filter/(.+)[.]json")


def relevant(name):
    return RECIPE.fullmatch(name) or TAG.fullmatch(name) or FILTER.fullmatch(name)


def local_data(archive_paths, source_root, vanilla):
    packages = {}
    documents = []

    def add(manifest, files, digest):
        mod = manifest["id"]
        info = {"version": manifest["version"], "side": manifest.get("side", "both"), "archive_sha256": digest}
        if mod in packages:
            if digest is None or packages[mod] != info:
                raise ValueError(f"Conflicting inputs for package {mod}")
            return
        packages[mod] = info
        if info["side"] != "client":
            documents.extend((mod, name, json.loads(body)) for name, body in files)

    for package in archive_paths:
        with ZipFile(package) as archive:
            names = sorted(ARCHIVE["archive_members"](archive))
            manifest = tomllib.loads(archive.read("horizon-mod.toml").decode())
            add(manifest, ((name, archive.read(name)) for name in names if relevant(name)), ARCHIVE["file_digest"](package))
    if source_root:
        for directory in sorted(source_root.iterdir()):
            manifest = directory / "horizon-mod.toml"
            if not directory.is_dir() or not manifest.is_file():
                continue
            mod = tomllib.loads(manifest.read_text(encoding="utf-8"))
            names = sorted(path for path in (directory / "data").rglob("*.json")
                           if relevant(path.relative_to(directory).as_posix()))
            add(mod, ((path.relative_to(directory).as_posix(), path.read_bytes()) for path in names), None)
    if vanilla:
        with ZipFile(vanilla) as game:
            if json.loads(game.read("version.json")).get("id") != "26.4.1":
                raise ValueError("Expected a local Minecraft 26.4.1 data archive")
            documents.extend(("minecraft", name, json.loads(game.read(name)))
                             for name in sorted(game.namelist()) if relevant(name))
    return packages, documents


def static_convention_tags(path):
    tags = {}
    if path is None:
        return tags
    text = path.read_text(encoding="utf-8")
    pattern = re.compile(r'^\s*\w+:\s*"(c:[^"]+)"\s*=>\s*\[([^\]]*)\],', re.M)
    for group in ("block_items", "item"):
        module = re.search(rf"pub mod {group}\s*\{{\s*group!\s*\{{(.*?)\n\s*\}};?\s*\}}", text, re.S)
        if not module:
            raise ValueError(f"Missing expected {group} convention group")
        for name, raw in pattern.findall(module[1]):
            values = tuple(ROUTES["identifier"](entry) for entry in re.findall(r'"([^"]+)"', raw))
            tags["item", name] = values
            if group == "block_items":
                tags["block", name] = values
    return tags


def outcome(row, mods):
    if any(row.get(key) for key in CONDITIONS - {"neoforge:conditions"}):
        return "unknown-condition"
    predicates = row.get("neoforge:conditions", [])
    if not isinstance(predicates, list):
        return "unknown-condition"
    for predicate in predicates:
        if not isinstance(predicate, dict) or predicate.get("type") != "neoforge:mod_loaded":
            return "unknown-condition"
        if predicate.get("modid") != "minecraft" and predicate.get("modid") not in mods:
            return "inactive-dependency"
    return "active"


def ingredient(value):
    if isinstance(value, str):
        if not MATERIAL_ID.fullmatch(value.removeprefix("#")):
            raise ValueError("unsupported ingredient")
        return (ROUTES["identifier"](value),)
    if isinstance(value, list) and value:
        return tuple(sorted({term for option in value for term in ingredient(option)}))
    if isinstance(value, dict) and set(value) in ({"item"}, {"tag"}):
        return ingredient(value.get("item") or "#" + value["tag"])
    raise ValueError("unsupported ingredient")


def parse_recipe(name, owner, row, mods):
    kind = str(row.get("type", "")).removeprefix("minecraft:")
    if kind not in TYPES:
        return None, "unsupported-type"
    context = outcome(row, mods)
    if context != "active":
        return None, context
    try:
        raw = row["result"]
        item = raw if isinstance(raw, str) else raw.get("id", raw.get("item"))
        count = 1 if isinstance(raw, str) else raw.get("count", 1)
        components = "" if isinstance(raw, str) or not raw.get("components") else json.dumps(raw["components"], sort_keys=True)
        if not item or not MATERIAL_ID.fullmatch(item) or type(count) is not int or count <= 0:
            raise ValueError("unsupported output")
        if kind == "crafting_shaped":
            pattern = row["pattern"]
            if not isinstance(pattern, list) or not 1 <= len(pattern) <= 3:
                raise ValueError("invalid pattern")
            if not 1 <= len(pattern[0]) <= 3 or any(len(line) != len(pattern[0]) for line in pattern):
                raise ValueError("invalid grid")
            cells = [(y, x) for y, line in enumerate(pattern) for x, ch in enumerate(line) if not ch.isspace()]
            left, right = min(x for _, x in cells), max(x for _, x in cells)
            top, bottom = min(y for y, _ in cells), max(y for y, _ in cells)
            key = row["key"]
            grid = tuple(
                tuple(() if ch.isspace() else ingredient(key[ch]) for ch in line[left:right + 1])
                for line in pattern[top:bottom + 1]
            )
            slots = tuple(signature for line in grid for signature in line if signature)
            signature = min(grid, tuple(tuple(reversed(line)) for line in grid))
        else:
            values = row["ingredients"] if kind == "crafting_shapeless" else [row["ingredient"]]
            if not isinstance(values, list) or not 1 <= len(values) <= 9:
                raise ValueError("invalid ingredient list")
            slots = signature = tuple(sorted(ingredient(value) for value in values))
    except (ValueError, KeyError, TypeError, AttributeError):
        return None, "unsupported-shape"
    return Recipe(name, owner, kind, slots, signature, ROUTES["identifier"](item), count, components), "active"


def tagged_data(documents, defaults, mods):
    layers = defaultdict(list)
    optional = defaultdict(set)
    uncertain = defaultdict(set)
    for (registry, tag), values in defaults.items():
        layers[registry, tag].append(("horizon:built-in", False, values))
    for package, member, row in documents:
        match = TAG.fullmatch(member)
        if match:
            namespace, registry, name = match.groups()
            tag = f"{namespace}:{name}"
            condition = outcome(row, mods)
            if condition == "unknown-condition":
                uncertain[registry].add(tag)
            if condition != "active":
                continue
            values = []
            for entry in row["values"]:
                item = ROUTES["identifier"](entry if isinstance(entry, str) else entry["id"])
                if isinstance(entry, dict) and entry.get("required") is False:
                    optional[registry, tag].add(item)
                else:
                    values.append(item)
            layers[registry, tag].append((package, row.get("replace") is True, tuple(values)))
    # Content load order may differ from the inputs here. Mark all replacement
    # tags as unresolved for inference rather than choosing a winning layer.
    additive = defaultdict(dict)
    for (registry, name), entries in layers.items():
        if not any(replacement for _, replacement, _ in entries):
            members = {item for _, _, items in entries for item in items}
            additive[registry][name] = tuple(sorted(members))
            if optional[registry, name] - members:
                uncertain[registry].add(name)
    return layers, additive, uncertain


def collect_recipes(documents, mods):
    names = defaultdict(list)
    for owner, member, row in documents:
        match = RECIPE.fullmatch(member)
        if match:
            namespace, path = match.groups()
            names[f"{namespace}:{path}"].append((owner, row))
    recipes = []
    skipped = Counter()
    resource_conflicts = []
    for name, entries in sorted(names.items()):
        if len(entries) > 1:
            active = [(owner, row) for owner, row in entries if outcome(row, mods) == "active"]
            if len({json.dumps(row, sort_keys=True) for _, row in active}) > 1:
                resource_conflicts.append({"recipe": name, "packages": [owner for owner, _ in active]})
                skipped["overridden-id"] += len(entries)
                continue
            if any(outcome(row, mods) == "unknown-condition" for _, row in entries):
                skipped["condition-dependent-resource"] += len(entries)
                continue
            if active:
                entries = active
        owner, row = entries[0]
        recipe, status = parse_recipe(name, owner, row, mods)
        if recipe is None:
            skipped[status] += 1
        else:
            recipes.append(recipe)
    return recipes, resource_conflicts, dict(sorted(skipped.items()))


def normalized_slot(slot, resolve):
    # Keep unknown/non-additive tags in the signature. A known single material
    # can then match an equivalent literal recipe without guessing load order.
    return tuple(sorted({
        resolved[0] if len(resolved := resolve(term)) == 1 else term for term in slot
    }))


def complete_resolver(tags, uncertain):
    @cache
    def resolve(term, trail=frozenset()):
        if not term.startswith("#"):
            return (term,)
        tag = term[1:]
        if tag in uncertain or tag in trail or tag not in tags:
            return ()
        resolved = [resolve(member, trail | {tag}) for member in tags[tag]]
        return tuple(sorted({item for group in resolved for item in group})) if all(resolved) else ()
    return resolve


def input_conflicts(recipes, item_tags, uncertain=()):
    groups = defaultdict(list)
    resolve = complete_resolver(item_tags, uncertain)
    witnessed = ROUTES["tag_resolver"](item_tags)
    for recipe in recipes:
        if recipe.kind == "stonecutting":
            continue   # Multiple entries are intentional choices in the cutter UI.
        if any(not any(witnessed(term) for term in slot) for slot in recipe.slots):
            continue
        if recipe.kind == "crafting_shaped":
            grid = tuple(tuple(normalized_slot(slot, resolve) for slot in line) for line in recipe.signature)
            signature = min(grid, tuple(tuple(reversed(line)) for line in grid))
        else:
            signature = tuple(sorted(normalized_slot(slot, resolve) for slot in recipe.signature))
        groups[recipe.kind, signature].append(recipe)
    return [
        {"station": kind, "recipes": [
            {"recipe": recipe.id, "package": recipe.package, "output": recipe.result()} for recipe in entries
        ]}
        for (kind, _), entries in sorted(groups.items())
        if len({(r.output, r.count, r.components) for r in entries}) > 1
    ]


def conversion_cycles(recipes, item_tags, uncertain=()):
    """Find positive-gain simple circuits with exact single-material inputs."""
    resolve = complete_resolver(item_tags, uncertain)
    edges = defaultdict(dict)
    for recipe in recipes:
        if recipe.kind not in CRAFTING | {"stonecutting"} or recipe.components:
            continue
        slots = [normalized_slot(slot, resolve) for slot in recipe.slots]
        if len(set(slots)) != 1 or len(slots[0]) != 1 or slots[0][0].startswith("#"):
            continue
        material = slots[0][0]
        ratio = Fraction(recipe.count, len(slots))
        old = edges[material].get(recipe.output)
        if old is None or ratio > old[0]:
            edges[material][recipe.output] = ratio, recipe.id
    findings = []

    def walk(start, current, seen, steps, gain):
        for target, (factor, recipe) in sorted(edges.get(current, {}).items()):
            if target == start:
                if gain * factor > 1:
                    findings.append({"items": list(seen), "ratio": str(gain * factor),
                                     "recipes": [*steps, recipe]})
            elif target > start and target not in seen and len(seen) < MAX_CYCLE:
                walk(start, target, (*seen, target), (*steps, recipe), gain * factor)

    for material in sorted(edges):
        walk(material, material, (material,), (), Fraction(1))
    return findings


def material_review(layers, additive, recipes):
    uses = defaultdict(set)
    produces = defaultdict(set)
    for recipe in recipes:
        for slot in recipe.slots:
            for term in slot:
                uses[term].add(recipe.id)
        produces[recipe.output].add(recipe.id)

    aliases = []
    replacements = []
    coherent = 0
    material_count = 0
    membership = defaultdict(set)
    resolve = {key: ROUTES["tag_resolver"](additive.get(key, {})) for key in ("item", "block")}
    for (registry, name), entries in sorted(layers.items()):
        match = MATERIAL.fullmatch(name)
        if not match:
            continue
        material_count += 1
        owners = [package for package, _, _ in entries]
        replaced = [package for package, replacement, _ in entries if replacement]
        if replaced:
            replacements.append({"registry": registry, "tag": name, "packages": owners, "replacing": replaced})
            continue
        members = sorted(set(resolve[registry]("#" + name)))
        if registry == "item":
            for member in members:
                membership[match[1], member].add(name)
        namespaces = {item.split(":")[0] for item in members}
        if len(owners) > 1 and len(members) == 1:
            coherent += 1
        if registry == "item" and len(namespaces) > 1:
            aliases.append({
                "tag": name, "packages": owners, "items": members, "tag_consumers": sorted(uses["#" + name]),
                "literal_members": {
                    item: {"producers": sorted(produces[item]), "literal_consumers": sorted(uses[item])}
                    for item in members
                },
            })

    return {
        "material_tag_count": material_count,
        "coherent_shared_tags": coherent,
        "replacement_tags": replacements,
        "multiple_material_claims": [
            {"group": group, "item": item, "tags": sorted(names)}
            for (group, item), names in sorted(membership.items()) if len(names) > 1
        ],
        "cross_namespace_aliases": aliases,
    }


def audit(archive_paths, source_root, vanilla, convention_path, regions=False):
    packages, documents = local_data(archive_paths, source_root, vanilla)
    if regions:
        patch = runpy.run_path(str(Path(__file__).resolve().parents[1] / "integrations/recipes/resolve-regions.py"))
        pin = json.loads((patch["ROOT"] / "database/content-catalog.json").read_bytes())["packages"]["regions_unexplored"]
        if packages.get("regions_unexplored", {}).get("archive_sha256") != pin["sha256"]:
            raise ValueError("Missing verified Regions source")
        documents = [(mod, name, patch["CHANGES"].get(name, row) if mod == "regions_unexplored" else row)
                     for mod, name, row in documents]
    server_mods = {mod for mod, manifest in packages.items() if manifest["side"] != "client"}
    recipes, resource_conflicts, skipped = collect_recipes(documents, server_mods)
    layers, additive, uncertain = tagged_data(documents, static_convention_tags(convention_path), server_mods)
    item_tags = additive.get("item", {})
    uncertain_items = uncertain.get("item", ())
    return {
        "packages": packages,
        "profile_package_count": len(packages),
        "server_package_count": len(server_mods),
        "vanilla_included": vanilla is not None,
        "static_convention_defaults_included": convention_path is not None,
        "supported_active_recipes": len(recipes),
        "skipped_recipes": skipped,
        "recipe_resource_conflicts": resource_conflicts,
        "recipe_input_conflicts": input_conflicts(recipes, item_tags, uncertain_items),
        "positive_conversion_cycles": conversion_cycles(recipes, item_tags, uncertain_items),
        "materials": material_review(layers, additive, recipes),
        "scope": [
            "The audit reads server-side declarative data. Loot, inventory automation and machine transactions require gameplay tests.",
            "Input conflicts compare exact normalized shapes or shapeless slots within one recipe type. Multi-member tags stay symbolic.",
            "Quantity cycles cover up to four single-material crafting or stonecutting conversions. Fueled recipes, custom types, mixed ingredients and component-changing outputs are outside the cycle model.",
            "Material aliases and replacements are review prompts. A shared additive tag may intentionally accept several variants. Supplied static tag layers provide the membership view.",
            "Results describe input conflicts and item-flow candidates for manual verification, without a gameplay exploit verdict.",
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mods", type=Path, action="append", required=True, help="Folder containing active .hmod files; repeat for client and server")
    parser.add_argument("--native-source", type=Path, help="Parent directory containing active native source projects")
    parser.add_argument("--vanilla", type=Path, help="Local Minecraft 26.4.1 Java archive")
    parser.add_argument("--horizon-tags", type=Path, help="Pinned Horizon source file crates/horizon-core/src/convention_tags.rs")
    parser.add_argument("--regions-recipes", action="store_true", help="Model the two proposed Regions recipe overrides")
    args = parser.parse_args()
    if any(not directory.is_dir() for directory in args.mods) or args.native_source and not args.native_source.is_dir():
        parser.error("Each selected package directory must exist")
    archives = [path for directory in args.mods for path in sorted(directory.glob("*.hmod"))]
    if not archives:
        parser.error("At least one .hmod is required")
    print(json.dumps(audit(archives, args.native_source, args.vanilla, args.horizon_tags, args.regions_recipes), indent=2))


if __name__ == "__main__":
    main()
