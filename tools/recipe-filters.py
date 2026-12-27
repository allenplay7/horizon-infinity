"""Apply the unconditional recipe swaps used by the pinned Vast Unify archive."""
from functools import cache
import re


RESOURCE = re.compile(r"data/([^/]+)/(recipe|recipe_filter)/(.+)\.json")
OUTPUT_KEYS = {"result", "results", "output", "outputs"}
NOT_ITEMS = {"type", "group", "category", "neoforge:conditions"}
SWAPS = {"replace_input": False, "replace_output": True}


def collect_rules(files):
    rules = {False: [], True: []}
    skipped = []
    for identifier, document in sorted(files.items()):
        entries = document.get("filters") if isinstance(document, dict) else None
        if not isinstance(entries, list):
            skipped.append({"file": identifier, "reason": "expected a filters list"})
            continue
        for index, entry in enumerate(entries):
            if isinstance(entry, dict) and len(entry) == 1:
                action, values = next(iter(entry.items()))
                if (action in SWAPS and isinstance(values, dict) and set(values) == {"from", "to"}
                        and all(isinstance(value, str) for value in values.values())):
                    rules[SWAPS[action]].append((values["from"], values["to"]))
                    continue
            skipped.append({"file": identifier, "index": index,
                            "reason": "expected an unconditional replace_input or replace_output"})
    return rules, skipped


def apply(documents, mods):
    """Return updated triples and a summary without mutating the input.

    The caller selects each winning recipe and filter resource and evaluates
    recipe load conditions before passing the documents here. Tags may still
    have multiple additive layers. Report unmodeled filter rules explicitly.
    """
    recipes = set()
    file_ids = set()
    files = {}
    for owner, path, data in documents:
        match = RESOURCE.fullmatch(path)
        if not match:
            continue
        namespace, kind, name = match.groups()
        identifier = f"{namespace}:{name}"
        seen = recipes if kind == "recipe" else file_ids
        if identifier in seen:
            raise ValueError(f"Expected one winning {kind} for {identifier}")
        seen.add(identifier)
        if kind == "recipe_filter" and (owner != "vastunify" or owner in mods):
            files[identifier] = data

    rules, skipped = collect_rules(files)

    @cache
    def swap(value, output, tag):
        for source, target in rules[output]:
            named = f"#{value}" if tag else value
            if source == named:
                value = target.lstrip("#") if tag else target
        return value

    def walk(value, key=None, output=False):
        if isinstance(value, str):
            return swap(value, output, key == "tag")
        if isinstance(value, list):
            return [walk(item, key, output) for item in value]
        if isinstance(value, dict):
            return {name: item if name in NOT_ITEMS else walk(item, name, output or name in OUTPUT_KEYS)
                    for name, item in value.items()}
        return value

    updated = []
    changed = 0
    for owner, path, data in documents:
        match = RESOURCE.fullmatch(path)
        if match and match.group(2) == "recipe" and (rules[False] or rules[True]):
            replacement = walk(data)
            if replacement != data:
                changed += 1
                data = replacement
        updated.append((owner, path, data))

    return updated, {
        "filter_files": len(files),
        "swap_rules": sum(map(len, rules.values())),
        "changed_recipes": changed,
        "deleted_recipes": 0,
        "skipped_rules": skipped,
    }
