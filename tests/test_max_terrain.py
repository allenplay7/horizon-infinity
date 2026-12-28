"""Offline Max terrain validation with synthetic archives and bound registries."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

TOOLS = runpy.run_path(str(Path(__file__).resolve().parents[1] / "tools/max_terrain.py"))


class TerrainTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name)
        mods = self.home / "horizon-mods"
        mods.mkdir()
        self.cache = self.home / "0123456789abcdef"
        (self.cache / "worldgen").mkdir(parents=True)
        self.log = (f"Horizon: content from 105 mod(s) in /tmp/mod-content/{self.cache.name}\n"
                    "Horizon: mod another: test terrain warning\n"
                    "Horizon: unknown feature reference regions_unexplored:a_tree\n")
        self.worldgen = {name: {} for name in ("features", "placed_features", "noises", "biomes", "biome_tags")}
        self.saved = {"modifiers": [], "unmodified": {}}
        self.pins = {}
        silent = {}
        for dimension, (tag, biome, count) in TOOLS["BIOMES"].items():
            ids = []
            for index in range(count):
                path = f"{dimension}/ore_{index}"
                key = f"silentgems:{path}"
                ids.append(key)
                config, placed = {"type": "minecraft:ore"}, {"feature": key}
                self.worldgen["features"][key] = json.dumps(config)
                self.worldgen["placed_features"][key] = placed
                silent[f"worldgen/feature/{path}.json"] = config
                silent[f"worldgen/placed_feature/{path}.json"] = placed
            modifier_path = f"neoforge/biome_modifier/{dimension}_features.json"
            modifier = {"type": "neoforge:add_features", "biomes": "#" + tag,
                        "step": "underground_ores", "features": ids}
            silent[modifier_path] = modifier
            self.saved["modifiers"].append(["silentgems", "data/silentgems/" + modifier_path,
                                            json.dumps(modifier)])
            original = {"features": [[] for _ in range(6)] + [["minecraft:ore_iron"]]}
            bound = deepcopy(original)
            bound["features"][6].extend(ids)
            self.worldgen["biomes"][biome] = json.dumps(bound)
            self.worldgen["biome_tags"][tag] = {"values": [biome]}
            self.saved["unmodified"][biome] = json.dumps(original)
        regions = {}
        for key in TOOLS["NOISES"]:
            self.worldgen["noises"][key] = {"base_octave": -1}
            regions[f"worldgen/noise/{key.split(':', 1)[1]}.json"] = {"base_octave": -1}
        for provider, entries in (("silentgems", silent), ("regions_unexplored", regions)):
            archive = mods / f"{provider}.hmod"
            with ZipFile(archive, "w") as package:
                package.writestr("horizon-mod.toml", f'id = "{provider}"\nversion = "1.0.0"\n')
                for name, data in entries.items():
                    package.writestr(f"data/{provider}/{name}", json.dumps(data))
            self.pins[provider] = {"version": "1.0.0", "sha256": sha256(archive.read_bytes()).hexdigest()}
        self.write()

    def write(self):
        for name, data in self.worldgen.items():
            (self.cache / "worldgen" / f"{name}.json").write_text(json.dumps(data), encoding="utf-8")
        (self.cache / "biome-modifiers.json").write_text(json.dumps(self.saved), encoding="utf-8")

    def verify(self):
        return TOOLS["verify"](self.home, self.cache, self.log, self.pins)

    def test_passes_bound_data_with_unrelated_diagnostics(self):
        result = self.verify()
        self.assertTrue(result["ok"])
        self.assertEqual(result["silent_gems"]["overworld"]["ore_features"], 11)

    def test_rejects_missing_configured_ore_and_wrong_noise(self):
        self.worldgen["noises"]["regions_unexplored:shield"] = {"base_octave": 8}
        self.write()
        with self.assertRaisesRegex(ValueError, "regions_unexplored:shield"):
            self.verify()
        self.worldgen["features"].pop("silentgems:overworld/ore_0")
        self.write()
        with self.assertRaisesRegex(ValueError, "silentgems:overworld/ore_0"):
            self.verify()

    def test_rejects_missing_slot_entry_and_removed_original(self):
        biomes = self.worldgen["biomes"]
        plains = biomes["minecraft:plains"] = json.loads(biomes["minecraft:plains"])
        plains["features"][6].remove("minecraft:ore_iron")
        self.write()
        with self.assertRaisesRegex(ValueError, "original underground features"):
            self.verify()
        plains["features"][6].remove("silentgems:overworld/ore_0")
        self.write()
        with self.assertRaisesRegex(ValueError, "incorrect underground ore entries"):
            self.verify()

    def test_rejects_old_archives_foreign_cache_and_targeted_diagnostics(self):
        original = self.log
        self.log = self.log.replace(self.cache.name, "0123456789abcdea")
        with self.assertRaisesRegex(ValueError, "does not identify"):
            self.verify()
        for warning in (
            "Horizon: mod silentgems: data/silentgems/worldgen/configured_feature/a.json: not read: reason",
            "Horizon: mod regions_unexplored: its noises and density functions are left out: base_octave",
            "Horizon: placed feature silentgems:ore cannot be placed: unknown feature reference silentgems:ore",
        ):
            self.log = original + warning
            with self.subTest(warning=warning), self.assertRaisesRegex(ValueError, "Targeted terrain warnings"):
                self.verify()
        self.log = original
        self.pins["silentgems"]["sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "installed SHA-256 mismatch"):
            self.verify()


if __name__ == "__main__":
    unittest.main()
