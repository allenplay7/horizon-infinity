"""Check the Outlands Core content pair without building or launching Horizon."""
from dataclasses import dataclass, field
from hashlib import sha256
import json
import os
from pathlib import Path
import runpy
import tomllib
import unittest
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
AUDIT = runpy.run_path(str(ROOT / "tools/audit-native.py"))
CHECK = runpy.run_path(str(ROOT / "tools/check-outlands.py"))
WORLD = runpy.run_path(str(ROOT / "integrations/worldgen/build-desert-overlay.py"))


@dataclass
class Content:
    items: set = field(default_factory=set)
    recipes: dict = field(default_factory=dict)
    advancements: dict = field(default_factory=dict)

    def add(self, other):
        self.items.update(other.items)
        self.recipes.update(other.recipes)
        self.advancements.update(other.advancements)


def index(path, datapack=False):
    result = Content()
    with ZipFile(path) as archive:
        paths = (WORLD["effective_paths"](archive) if datapack else
                 {name: name for name in AUDIT["archive_members"](archive)})
        for name, member in paths.items():
            if not name.endswith(".json"):
                continue
            parts = name[:-5].split("/")
            if len(parts) < 4:
                continue
            side, namespace, *rest = parts
            if side == "assets" and rest[0] == "items":
                result.items.add(f"{namespace}:{'/'.join(rest[1:])}")
            elif side == "data" and rest[:2] == ["horizon", "item"]:
                result.items.add(f"{namespace}:{'/'.join(rest[2:])}")
            elif side == "data" and rest[0] in ("recipe", "advancement"):
                entries = result.recipes if rest[0] == "recipe" else result.advancements
                entries[f"{namespace}:{'/'.join(rest[1:])}"] = json.loads(archive.read(member))
    return result


def clashes(addon, baseline):
    result = set()
    for kind in ("items", "recipes", "advancements"):
        result.update((kind, identifier) for identifier in set(getattr(addon, kind)) & set(getattr(baseline, kind)))
    addon_signatures = {
        pair[0]: identifier for identifier, recipe in addon.recipes.items()
        if (pair := AUDIT["recipe_signature"](recipe)) is not None
    }
    for identifier, recipe in baseline.recipes.items():
        pair = AUDIT["recipe_signature"](recipe)
        if pair and pair[0] in addon_signatures:
            result.add(("recipe inputs", f"{addon_signatures[pair[0]]} vs {identifier}"))
    return result


class OutlandsCoreCompatibility(unittest.TestCase):
    def setUp(self):
        self.content = CHECK["read"]("pack/content.lock.json")
        self.registry = CHECK["expected"]()
        self.patches = (
            CHECK["read"]("pack/miner-inventory.json")
            | {"gearbox_waila": CHECK["read"]("pack/waila-replies.json"),
               "chunkmap": CHECK["read"]("pack/map-scan.json"),
               "jei_horizon": CHECK["read"]("pack/jei-batches.json"),
               "refined_storage_horizon": CHECK["read"]("pack/miner-power.json")}
        )
        self.core = self.local_archive("infinity_core", "dist")
        self.quest = self.local_archive("infinity_expedition_core", "progression/build")
        self.base = self.local_archive("infinity_expedition", "progression/build")

    def local_archive(self, key, folder):
        pin = self.content[key]
        path = ROOT / folder / pin["file"]
        self.assertEqual(sha256(path.read_bytes()).hexdigest(), pin["sha256"], path.name)
        return path

    def addon_content(self):
        core, quest = index(self.core), index(self.quest)
        self.assertFalse(clashes(core, quest))
        core.add(quest)
        return core

    def assert_compatible(self, baseline):
        addon = self.addon_content()
        self.assertEqual(clashes(addon, baseline), set())
        self.assertEqual(addon.items, {"infinity_core:relay", "infinity_core:infinity_core"})
        self.assertEqual({data["result"]["id"] for data in addon.recipes.values()}, addon.items)
        reachable_items = baseline.items | addon.items
        for recipe in addon.recipes.values():
            for ingredient in recipe["key"].values():
                if not ingredient.startswith("minecraft:"):
                    self.assertIn(ingredient, reachable_items)
        for advancement in addon.advancements.values():
            self.assertIn(advancement["parent"], baseline.advancements)
            criterion = advancement["criteria"]["collected_kit"]
            self.assertEqual(criterion["trigger"], "minecraft:inventory_changed")
            self.assertIn(criterion["conditions"]["items"][0]["items"], addon.items)

    def test_reviewed_addons_have_satisfied_dependencies_and_disjoint_ids(self):
        versions = {key: record["version"] for key, record in (self.registry | self.patches).items()}
        keys = ("infinity_core", "infinity_expedition_core", "infinity_expedition")
        for key in keys:
            versions[key] = self.content[key]["version"]
        for key, path in zip(keys, (self.core, self.quest, self.base), strict=True):
            with ZipFile(path) as package:
                manifest = tomllib.loads(package.read("horizon-mod.toml").decode())
            self.assertEqual((manifest["id"], manifest["version"], manifest["side"]), (key, versions[key], "both"))
            self.assertTrue({"native", "wasm", "jar"}.isdisjoint(manifest))
            for dependency, requirement in manifest["dependencies"].items():
                self.assertIn(dependency, versions)
                self.assertTrue(AUDIT["version_matches"](requirement, versions[dependency]),
                                f"{key} requires {dependency} {requirement}")
        baseline = index(self.base)
        # CI without a populated registry cache still checks the original content contract.
        baseline.items.update(("ae2:engineering_processor", "infinity_nexus_core:advanced_component"))
        self.assert_compatible(baseline)
        self.assertEqual({key: entry["rewards"]["experience"] for key, entry in index(self.quest).advancements.items()},
                         {"infinity_expedition_core:resonance_relay": 15,
                          "infinity_expedition_core:infinity_core": 50})

    def test_detects_occupied_ids_and_matching_crafting_inputs(self):
        addon = self.addon_content()
        recipe = addon.recipes["infinity_core:relay"]
        occupied = Content(set(addon.items), {"test:another_relay": recipe}, dict(addon.advancements))
        conflicts = clashes(addon, occupied)
        self.assertIn(("recipe inputs", "infinity_core:relay vs test:another_relay"), conflicts)
        self.assertIn(("items", "infinity_core:relay"), conflicts)
        self.assertIn(("advancements", "infinity_expedition_core:resonance_relay"), conflicts)

    def test_cached_full_outlands_archives(self):
        cache = Path(os.environ.get("INFINITY_CACHE", ROOT / ".cache"))
        pins = {key: (entry["url"].rsplit("/", 1)[-1], entry["sha256"])
                for key, entry in self.registry.items()}
        extras = CHECK["read"]("pack/client-extras.json")["packages"]
        compact = CHECK["read"]("database/content-catalog.json")["packages"]["compact_blocks"]
        for key, entry in (self.patches | extras | {"compact_blocks": compact}).items():
            name = entry["file"] if "file" in entry else entry["url"].rsplit("/", 1)[-1]
            pins[key] = name, entry["sha256"]
        missing = [name for name, _ in pins.values() if not (cache / name).is_file()]
        if missing:
            self.skipTest(f"Outlands archive cache incomplete ({len(missing)} missing, first: {missing[0]})")
        baseline = index(self.base)
        for name, digest in pins.values():
            path = cache / name
            self.assertEqual(sha256(path.read_bytes()).hexdigest(), digest, name)
            baseline.add(index(path))
        self.assert_compatible(baseline)

        # Optional generated/local world files stay local and are never staged by this test.
        world = os.environ.get("OUTLANDS_CORE_DATAPACKS")
        if world:
            folder = Path(world)
            wanted = CHECK["world_pins"]()
            CHECK["select_feature_pin"](folder, wanted, True)
            wanted["supplement-small-structures.zip"] = CHECK["read"]("pack/supplements.json")["packs"]["small-structures"]["sha256"]
            overlay = CHECK["read"]("pack/compression.json")["overlay"]
            wanted[overlay["file"]] = overlay["sha256"]
            for name, digest in wanted.items():
                path = folder / name
                self.assertEqual(sha256(path.read_bytes()).hexdigest(), digest, name)
                baseline.add(index(path, datapack=True))
            companion = folder.parent.parent / "horizon-mods/infinity_local_world_registrations.hmod"
            metadata = CHECK["read"]("pack/world-registrations.json")
            self.assertEqual(sha256(companion.read_bytes()).hexdigest(), metadata["sha256"], companion.name)
            baseline.add(index(companion))
            self.assert_compatible(baseline)


if __name__ == "__main__":
    unittest.main()
