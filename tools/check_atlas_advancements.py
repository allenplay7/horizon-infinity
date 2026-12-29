"""Check the Atlas advancement catalog against the pinned Max 119.8.25 through 119.8.27 and 119.8.29 through 119.8.35 files."""
import argparse
import hashlib
import json
from pathlib import Path
import tomllib
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "progression" / "atlas-advancements.json"
MAX_VERSION = "0.1.0-experimental.119.8.25"
MAX_SHA256 = "16caefc930399e7dfed8628209a62290321327f9ebaf03d5f2afcb9e6d7b3caa"
MOD_IDS = {
    "infinity_expedition",
    "infinity_expedition_core",
    "infinity_expedition_frontier",
    "infinity_expedition_harvest",
    "infinity_expedition_mechanical",
    "infinity_workshop_capstone",
}


def sha256(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def catalog_entry(document):
    display = document["display"]
    criteria = document["criteria"]
    requirements = document.get("requirements", [[name] for name in criteria])
    rewards = document.get("rewards", {})
    item_ids = []
    item_counts = {}
    for criterion in criteria.values():
        if criterion["trigger"] != "minecraft:inventory_changed":
            continue
        for predicate in criterion.get("conditions", {}).get("items", []):
            if not isinstance(predicate, dict):
                raise ValueError(f"Unsupported inventory predicate: {predicate!r}")
            # The 119.8.25 Infinity inventory predicates each name one item.
            item_id = predicate["items"]
            if not isinstance(item_id, str) or item_id.startswith("#"):
                raise ValueError(f"Unsupported item selector: {item_id!r}")
            if item_id not in item_ids:
                item_ids.append(item_id)
            item_counts[item_id] = predicate.get("count", {"min": 1})
    return {
        "title": display["title"]["text"],
        "description": display["description"]["text"],
        "icon": display["icon"]["id"],
        "xp": rewards.get("experience", 0),
        "items": item_ids,
        "item_counts": item_counts,
        "parent": document.get("parent"),
        "criteria": criteria,
        "requirements": requirements,
        "rewards": rewards,
    }


def extract_catalog(pack_path, archive_dir):
    atlas = json.loads((ROOT / "registry/max-quest-atlas-trial.json").read_bytes())
    drawers = json.loads((ROOT / "registry/max-drawer-trial.json").read_bytes())
    resources = json.loads((ROOT / "registry/max-atlas-resources-trial.json").read_bytes())
    drops = json.loads((ROOT / "registry/max-atlas-drops-trial.json").read_bytes())
    storage = json.loads((ROOT / "registry/max-atlas-storage-trial.json").read_bytes())
    terminal = json.loads((ROOT / "registry/max-atlas-terminal-trial.json").read_bytes())
    trail = json.loads((ROOT / "registry/max-atlas-trail-trial.json").read_bytes())
    fuel = json.loads((ROOT / "registry/max-ae2-fuel-trial.json").read_bytes())
    xnet = json.loads((ROOT / "registry/max-xnet-items-trial.json").read_bytes())
    versions = {lock["sha256"]: lock["version"]
                for lock in (atlas, drawers, resources, drops, storage, terminal, trail, fuel, xnet)}
    expected = (versions | {MAX_SHA256: MAX_VERSION}).get(sha256(pack_path))
    if expected is None:
        raise ValueError(f"Expected the exact Max 119.8.25, 119.8.26, 119.8.27, 119.8.29, 119.8.30, 119.8.31, 119.8.32, 119.8.33, 119.8.34 or 119.8.35 archive: {pack_path}")
    with ZipFile(pack_path) as pack:
        manifest = tomllib.loads(pack.read("horizon-modpack.toml").decode("utf-8"))
    if manifest["id"] != "horizon_infinity_max" or manifest["version"] != expected:
        raise ValueError(f"Expected Max {expected}")

    pins = {mod["id"]: mod["sha256"] for mod in manifest["mods"]}
    wanted = {pins[mod_id]: mod_id for mod_id in MOD_IDS}
    found = set()
    catalog = {}
    for path in sorted(archive_dir.glob("*.hmod")):
        mod_id = wanted.get(sha256(path))
        if mod_id is None or mod_id in found:
            continue
        prefix = f"data/{mod_id}/advancement/"
        with ZipFile(path) as archive:
            for member in archive.namelist():
                if member.startswith(prefix) and member.endswith(".json"):
                    key = member.removeprefix(prefix).removesuffix(".json")
                    identifier = f"{mod_id}:{key}"
                    if identifier in catalog:
                        raise ValueError(f"Duplicate advancement: {identifier}")
                    catalog[identifier] = catalog_entry(json.loads(archive.read(member)))
        found.add(mod_id)
        if found == MOD_IDS:
            break
    missing_archives = MOD_IDS - found
    if missing_archives:
        raise ValueError(f"Missing pinned archives: {', '.join(sorted(missing_archives))}")

    for identifier, entry in catalog.items():
        if entry["parent"] is not None and entry["parent"] not in catalog:
            raise ValueError(f"{identifier} has unknown parent {entry['parent']}")
    return dict(sorted(catalog.items()))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pack", type=Path, help="Max 119.8.25, 119.8.26, 119.8.27, 119.8.29, 119.8.30, 119.8.31, 119.8.32, 119.8.33, 119.8.34 or 119.8.35 .hpack archive")
    parser.add_argument("--archives", type=Path, help="Directory of .hmod files (defaults to the pack directory)")
    parser.add_argument("--write", action="store_true", help="Regenerate progression/atlas-advancements.json")
    options = parser.parse_args()

    try:
        expected = extract_catalog(options.pack, options.archives or options.pack.parent)
        if options.write:
            CATALOG.write_bytes((json.dumps(expected, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
        elif json.loads(CATALOG.read_bytes()) != expected:
            parser.exit(1, "The Atlas advancement catalog differs from the pinned archives. Run with --write to regenerate.\n")
    except (OSError, KeyError, ValueError) as error:
        parser.exit(1, f"{error}\n")

    print(f"{'Wrote' if options.write else 'Verified'} {len(expected)} Atlas advancement definitions.")


if __name__ == "__main__":
    main()
