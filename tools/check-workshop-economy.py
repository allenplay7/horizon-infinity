"""Check the recipes of a stopped full Workshop installation and its enabled world packs."""
import argparse
from collections import Counter, defaultdict
from contextlib import redirect_stdout
from functools import cache
from hashlib import sha256
import json
from pathlib import Path
import runpy
import sys
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]


def load(name):
    return runpy.run_path(str(ROOT / name))


E = load("tools/check-economy.py")
FILTERS = load("tools/recipe-filters.py")
CONVERSIONS = load("tools/check-conversions.py")
WORLD = load("integrations/materials/horizon_chunks.py")
OVERLAY = load("integrations/worldgen/build-desert-overlay.py")


def ordered_zips(world, pins):
    """Require every pinned file and the actual enabled order of this saved world."""
    saved = WORLD["world_packs"](world)
    expected = ["vanilla"] + ["file/" + name for name in pins]
    if not saved or saved[0] != "vanilla" or sorted(saved) != sorted(expected):
        raise ValueError("Expected the vanilla base and every Workshop world ZIP enabled exactly once")
    paths = []
    for entry in saved[1:]:
        name = entry.removeprefix("file/")
        path = world / "datapacks" / name
        if path.is_symlink() or E["ARCHIVE"]["file_digest"](path) != pins[name]:
            raise ValueError(f"World pack differs from receipt: {name}")
        paths.append(path)
    return paths


def layer_world(documents, paths):
    """World recipe resources replace lower paths before load conditions run. Tags add."""
    layers = defaultdict(list)
    replacements = Counter()
    for record in documents:
        layers[record[1]].append(record)
    for path in paths:
        with ZipFile(path) as pack:
            if json.loads(pack.read("pack.mcmeta")).get("filter"):
                raise ValueError(f"Unsupported pack filter in {path.name}")
            for key, physical in sorted(OVERLAY["effective_paths"](pack).items()):
                if not E["relevant"](key):
                    continue
                if not E["TAG"].fullmatch(key) and layers[key]:
                    replacements[path.name] += 1
                    layers[key].clear()
                layers[key].append((path.name, key, json.loads(pack.read(physical))))
    rows = []
    for key, group in sorted(layers.items()):
        if E["TAG"].fullmatch(key):
            for owner, _, doc in group:
                if doc.get("replace") or doc.get("remove") or any(
                        isinstance(v, dict) and v.get("remove") for v in doc["values"]):
                    raise ValueError(f"Unmodeled tag replacement or removal in {owner}: {key}")
        elif len(group) > 1:
            if len({json.dumps(doc, sort_keys=True) for _, _, doc in group}) != 1:
                raise ValueError(f"Ambiguous base recipe or filter resource: {key}")
            group = group[:1]
        rows.extend(group)
    return rows, dict(sorted(replacements.items()))


def infusion_recipes(recipes, tags):
    """Check usable inputs in the filtered grids. Reusable items still need a live test."""
    def accepts(slot, item):
        return any(item in tags.get(term[1:], ()) if term.startswith("#") else term == item
                   for term in slot)

    def matches(output, grid):
        return sorted(recipe.id for recipe in outputs[output]
                      if recipe.kind == "crafting_shaped" and recipe.count == 1
                      and not recipe.components and tuple(map(len, recipe.signature)) == (3, 3, 3)
                      and all(accepts(slot, item) if item else not slot
                              for row, expected in zip(recipe.signature, grid)
                              for slot, item in zip(row, expected)))

    outputs = defaultdict(list)
    for recipe in recipes:
        outputs[recipe.output].append(recipe)
    ns = "mysticalagriculture:"
    tiers = [ns + tier + "_essence" for tier in
             ("inferium", "prudentium", "tertium", "imperium", "supremium")]
    crystals = [ns + "infusion_crystal", ns + "master_infusion_crystal"]
    shard = ns + "prosperity_shard"
    crafting = {}
    for crystal, corner, center in zip(crystals, (tiers[0], tiers[-1]),
                                       ("minecraft:diamond", ns + "supremium_gemstone")):
        edge = (corner, shard, corner)
        crafting[crystal] = matches(crystal, (edge, (shard, center, shard), edge))

    upgrades = {}
    for lower, higher in zip(tiers, tiers[1:]):
        edge = (None, lower, None)
        upgrades[higher] = {
            "from": lower,
            "with_crystal": {item: matches(higher, (edge, (lower, item, lower), edge))
                             for item in crystals},
            "all_output_recipes": sorted(r.id for r in outputs[higher]),
            "reverse": sorted(r.id for r in outputs[lower]
                              if r.kind == "crafting_shapeless" and r.count == 4
                              and not r.components and len(r.slots) == 1 and accepts(r.slots[0], higher)),
        }
    return {"crystals": crafting, "tiers": upgrades}


def shared_inputs(recipes, tags):
    """Report a concrete shopping list when two recipes accept the same grid or cooking input."""
    @cache
    def options(slot):
        return frozenset(item for term in slot for item in
                         (tags.get(term[1:], ()) if term.startswith("#") else [term]))

    def witness(left, right):
        if left.kind == right.kind == "crafting_shaped":
            if tuple(map(len, left.signature)) != tuple(map(len, right.signature)):
                return None
            for reverse in (False, True):
                common = [options(a) & options(b)
                          for row, other in zip(left.signature, right.signature)
                          for a, b in zip(row, reversed(other) if reverse else other)
                          if a or b]
                if all(common):
                    return [min(items) for items in common]
            return None

        # A shapeless recipe can match a shaped one, but each input must occupy a distinct slot.
        wanted = sorted(map(options, left.slots), key=len)
        available = list(map(options, right.slots))

        @cache
        def match(i, used):
            if i == len(wanted):
                return []
            for j, slot in enumerate(available):
                if used & (1 << j):
                    continue
                common = wanted[i] & slot
                if common:
                    suffix = match(i + 1, used | (1 << j))
                    if suffix is not None:
                        return [min(common)] + suffix
            return None
        return match(0, 0)

    index = defaultdict(set)
    pairs = []
    for i, recipe in enumerate(recipes):
        if recipe.kind == "stonecutting":
            continue  # Players explicitly select among these outputs.
        station = "crafting" if recipe.kind in E["CRAFTING"] else recipe.kind
        key = station, len(recipe.slots)
        slots = [options(slot) for slot in recipe.slots]
        if not all(slots):
            continue
        candidates = set()
        for item in min(slots, key=len):
            candidates.update(index[key, item])
        for j in sorted(candidates):
            previous = recipes[j]
            if previous.result() == recipe.result():
                continue
            items = witness(recipe, previous)
            if items:
                pairs.append({"station": station, "items": dict(sorted(Counter(items).items())),
                              "recipes": {r.id: r.result() for r in (previous, recipe)}})
        for item in set().union(*slots):
            index[key, item].add(i)
    return pairs


def probe_plan(rows, layers, recipes):
    """Get candidates, including optional entries. Membership still needs a server test."""
    possible = defaultdict(set)
    for (registry, name), groups in layers.items():
        if registry == "item":
            for _, _, values in groups:
                possible[name].update(values)
    for _, key, row in rows:
        match = E["TAG"].fullmatch(key)
        if match and match[2] == "item":
            for value in row["values"]:
                if isinstance(value, dict) and value.get("required") is False:
                    possible[match[1] + ":" + match[3]].add(E["ROUTES"]["identifier"](value["id"]))
    expanded = CONVERSIONS["witnessed_items"](possible, ())
    terms = {term for recipe in recipes for slot in recipe.slots for term in slot}
    ids = {r.output for r in recipes} | {t for t in terms if not t.startswith("#")}
    tags = {t[1:]: sorted(expanded.get(t[1:], ())) for t in sorted(terms) if t.startswith("#")}
    return {"items": sorted(ids), "tags": tags}


def digest(data):
    return sha256(json.dumps(data, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def probe_record(plan, context, observations=None):
    items, tags = plan["items"], plan["tags"]
    if not all(tags.values()):
        raise ValueError("Missing tag candidates")
    if observations is not None:
        ids, matches = observations
        expected = set(items) | {"#" + name for name in tags}
        if set(ids) != expected or not all(v is True for v in ids.values()):
            raise ValueError("Missing or unrecognized item or tag ID")
        expected_pairs = {(item, name) for name, values in tags.items() for item in values}
        actual = {(item, name) for item, group in matches.items() if group for name in group}
        if (expected_pairs != actual or not all(matches.values()) or
                not all(matches[item][name] is True for item, name in expected_pairs)):
            raise ValueError("Missing or failed ingredient tag test")
    return {"profile_sha256": digest(context), "plan_sha256": digest(plan),
            "item_ids": len(items), "tag_ids": len(tags),
            "tagged_items": len({i for v in tags.values() for i in v}),
            "memberships": sum(map(len, tags.values()))}


def original_xnet_context(context):
    """The five client model filters cannot change server ingredient membership."""
    profile = context.get("profile")
    if not isinstance(profile, dict):
        return None
    models = json.loads((ROOT / "pack/workshop-xnet-models.json").read_bytes())
    resources = profile.get("resources", {})
    name = models["file"]
    if (resources.get(name) not in (models["sha256"], models["tested_deflate"])
            or profile.get("native", {}).get("xnet") != models["xnet"]):
        return None
    previous = profile | {"resources": resources | {name: models["original"]}}
    return context | {"profile": previous}


def analyze(documents, server_mods, defaults, *, evidence=None, plan_out=None):
    active, inactive = [], Counter()
    for record in documents:
        _, path, row = record
        status = E["outcome"](row, server_mods)
        if status == "unknown-condition":
            raise ValueError(f"Unmodeled condition on {path}")
        if status == "active":
            active.append(record)
        else:
            inactive[status] += 1
    filtered, summary = FILTERS["apply"](active, server_mods)
    if summary["skipped_rules"]:
        raise ValueError("This pack has unsupported recipe filters")
    recipes, id_conflicts, skipped = E["collect_recipes"](filtered, server_mods)
    if id_conflicts:
        raise ValueError("Unresolved recipe ID conflict")
    layers, additive, uncertain = E["tagged_data"](filtered, defaults, server_mods)
    items = additive.get("item", {})
    unresolved = uncertain.get("item", set())
    known = CONVERSIONS["witnessed_items"](items, unresolved)
    report = E["material_review"](layers, additive, recipes)
    proof = None
    if evidence is not None:
        context, record = evidence
        plan = probe_plan(filtered, layers, recipes)
        if plan_out is not None:
            plan_out.update(plan)
        matched = record and record == probe_record(plan, context)
        previous = original_xnet_context(context) if record and not matched else None
        if matched or (previous and record == probe_record(plan, previous)):
            verified = {key: set(values) for key, values in plan["tags"].items()}
            proof = {
                **record,
                "shared_inputs": shared_inputs(recipes, verified),
                "conversion_check": CONVERSIONS["check"](recipes, verified),
            }
            if previous:
                proof["client_resource_difference"] = "XNet blockstate filters only"
    return {
        "recorded_server_checks": proof,
        "filters": summary,
        "inactive_resources": dict(inactive),
        "recipes_checked": len(recipes),
        "infusion_recipes": infusion_recipes(recipes, known),
        "skipped_recipes": skipped,
        "exact_input_conflicts": E["input_conflicts"](recipes, items, unresolved),
        "shared_inputs": shared_inputs(recipes, known),
        "conversion_check": CONVERSIONS["check"](recipes, items, unresolved),
        "materials": {
            "tags": report["material_tag_count"],
            "multiple_material_claims": report["multiple_material_claims"],
            "aliases": {group["tag"]: group["items"] for group in report["cross_namespace_aliases"]},
        },
        "unresolved_ingredient_slots": sum(
            all(term.startswith("#") and not known.get(term[1:]) for term in slot)
            for recipe in recipes for slot in recipe.slots
        ),
    }


def audit(client, vanilla, horizon_tags, *, plan_out=None):
    root = client / "Workshop"
    pair = load("tools/complete-workshop.py")
    with redirect_stdout(sys.stderr):
        pair["check"](root, client=client)
    repair = load("tools/repair-workshop.py")
    native = root / "native-source"
    receipt = json.loads((root / pair["RECEIPT"]).read_bytes())
    repair["verify_sources"](native, repair["WORKSHOP"]["installed_projects"](receipt["native"]))
    world = client / "saves" / pair["WORLD"]
    paths = ordered_zips(world, receipt["world"])
    server = root / "server" / pair["WORLD"]
    if (server / "level.dat").is_file():
        if [p.name for p in ordered_zips(server, receipt["world"])] != [p.name for p in paths]:
            raise ValueError("Client and server world pack order differs")
    packages, docs = E["local_data"](sorted((client / "horizon-mods").glob("*.hmod")), native, vanilla)
    server_mods = {mod for mod, info in packages.items() if info["side"] != "client"}
    if server_mods != set(receipt["server"]) | set(receipt["native"]):
        raise ValueError("Server package set differs from the client data selection")
    rows, overrides = layer_world(docs, paths)
    context = {"profile": receipt, "world_order": [p.name for p in paths],
               "horizon_tags": E["ARCHIVE"]["file_digest"](horizon_tags), "version": "26.4.1"}
    record = ROOT / "tests/workshop-ingredients.json"
    evidence = context, json.loads(record.read_bytes()) if record.is_file() else None
    result = analyze(rows, server_mods, E["static_convention_tags"](horizon_tags),
                     evidence=evidence, plan_out=plan_out)
    return {
        "client_packages": len(packages),
        "server_packages": len(server_mods),
        "vanilla": "26.4.1",
        "convention_tags_sha256": E["ARCHIVE"]["file_digest"](horizon_tags),
        "world_packs": {p.name: receipt["world"][p.name] for p in paths},
        "world_replacements": overrides,
        **result,
        "scope": [
            "Saved client pack order and matching files on the server. An unstarted server has no saved order.",
            "Static crafting and cooking candidates use concrete members of known additive tags. Optional references and incomplete tags can hide overlaps.",
            ("Recorded checks match the original profile except for the five XNet client blockstate filters."
             if (result["recorded_server_checks"] or {}).get("client_resource_difference")
             else "Recorded checks reuse dedicated server observations only for the exact profile, pack order and ingredient plan."),
            "A shared input is a review candidate. Only live tests establish which result players receive.",
            "Infusion results check filtered recipe shapes and known tag members. They cannot prove crystal reuse.",
            "The conversion model also includes stonecutting. It excludes runtime registrations and custom processing.",
        ],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("client", type=Path, help="Workshop profile with a saved InfinityHarvest world")
    parser.add_argument("--vanilla", required=True, type=Path, help="Local Minecraft 26.4.1 JAR")
    parser.add_argument("--horizon-tags", required=True, type=Path, help="Horizon 0342a42 convention_tags.rs")
    parser.add_argument("--ingredient-plan", action="store_true", help="Print all item and tag candidates instead")
    args = parser.parse_args()
    try:
        plan = {}
        result = audit(args.client, args.vanilla, args.horizon_tags, plan_out=plan)
        print(json.dumps(plan if args.ingredient_plan else result, indent=2))
    except (OSError, KeyError, ValueError) as error:
        parser.exit(1, f"{error}\n")
