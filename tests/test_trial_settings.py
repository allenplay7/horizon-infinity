"""Coverage and schema checks for the trial configuration inventory."""
import json
from pathlib import Path, PurePosixPath
import unittest

ROOT = Path(__file__).resolve().parents[1]


def read(relative):
    def unique(pairs):
        result = dict(pairs)
        if len(result) != len(pairs):
            raise ValueError(f"duplicate JSON key in {relative}")
        return result

    return json.loads((ROOT / relative).read_bytes(), object_pairs_hook=unique)


def pinned_packages():
    packages = {}
    sections = (
        ("pack/pack.lock.json", None),
        ("pack/expansion.lock.json", "mods"),
        ("pack/native.lock.json", None),
        ("pack/content.lock.json", None),
        ("pack/next-trials.json", "candidates"),
        ("pack/field-trial.json", None),
    )
    for path, section in sections:
        entries = read(path)
        if section:
            entries = entries[section]
        for mod_id, entry in entries.items():
            identity = (entry["version"], entry["sha256"])
            if packages.setdefault(mod_id, identity) != identity:
                raise ValueError(f"conflicting version or hash for {mod_id}")
    return packages


class WorkshopATMSettingsTests(unittest.TestCase):
    def test_report_covers_workshop_without_adding_config_seeds(self):
        workshop = read("pack/workshop.json")["packages"]
        comparison = read("database/atm-settings.json")
        rows = comparison["packages"]
        self.assertEqual(
            {key: row["versions"]["workshop"] for key, row in rows.items() if "workshop" in row["versions"]},
            {key: pin["version"] for key, pin in workshop.items()},
        )
        self.assertTrue(set(workshop).isdisjoint(row["mod"] for row in comparison["supported_mappings"]))
        self.assertEqual(rows["elevatorid"]["horizon_compiled_sample"]["config_file"], "elevatorid-server.toml")
        self.assertEqual(rows["elevatorid"]["atm_values"], {})
        self.assertEqual(rows["mininggadgets"]["atm_scripted_recipe"]["required_atm_ingredient"],
                         "#c:nuggets/allthemodium")


class TrialSettingsTests(unittest.TestCase):
    def setUp(self):
        self.trial = read("configs/trial-settings.json")

    def test_each_pinned_package_is_covered_once(self):
        normal = read("configs/settings.json")
        expansion = read("configs/expansion.json")
        all_pins = pinned_packages()
        self.assertFalse(normal.keys() & expansion.keys())
        self.assertFalse(self.trial.keys() & (normal.keys() | expansion.keys()))
        self.assertEqual(normal.keys() | expansion.keys() | self.trial.keys(), all_pins.keys())
        self.assertEqual(len(all_pins), 39)
        for mod_id, record in self.trial.items():
            with self.subTest(mod=mod_id):
                self.assertEqual(record["version"], all_pins[mod_id][0])

    def test_trial_records_have_explicit_settings_surfaces_and_migration(self):
        allowed = {"config file", "environment", "Horizon mod settings", "item controls", "keybinding"}
        for mod_id, record in self.trial.items():
            with self.subTest(mod=mod_id):
                self.assertEqual(record["schema"], 1)
                for key in ("scope", "limitations", "migration"):
                    self.assertIsInstance(record[key], str)
                    self.assertTrue(record[key].strip())
                self.assertIsInstance(record["evidence"], list)
                self.assertTrue(record["evidence"])
                self.assertIsInstance(record["settings"], list)
                for entry in record["settings"]:
                    self.assertIn(entry["kind"], allowed)
                    self.assertTrue(entry["scope"])
                    self.assertIsInstance(entry["defaults"], dict)
                    self.assertTrue(entry["defaults"])
                    if entry["kind"] == "config file":
                        path = PurePosixPath(entry["file"])
                        self.assertFalse(path.is_absolute())
                        self.assertNotIn("..", path.parts)
                    else:
                        self.assertIsNone(entry["file"])

    def test_server_and_client_settings_are_distinct(self):
        lootr = {entry["scope"]: entry for entry in self.trial["lootr"]["settings"]}
        self.assertEqual(lootr["server"]["file"], "lootr-server.conf")
        self.assertEqual(lootr["client"]["file"], "lootr-client.conf")
        self.assertEqual(lootr["server"]["defaults"]["refresh_ticks"], 0)
        self.assertFalse(lootr["server"]["defaults"]["ambient_unopened_particles"])
        self.assertTrue(lootr["client"]["defaults"]["unopened_particles"])
        heat, = self.trial["mekanism"]["settings"]
        self.assertEqual(heat["file"], "mekanism/heat-generator.json")
        self.assertEqual(heat["defaults"], {
            "heatGeneration": 200, "heatGenerationLava": 30, "heatGenerationNether": 100,
            "heatGenerationFluidRate": 10,
        })
        furnace, = self.trial["ironfurnaces_foundry"]["settings"]
        self.assertEqual(furnace["file"], "ironfurnaces_foundry.json")
        self.assertEqual(furnace["defaults"]["furnaces"]["energy"], {
            "tier_0": 80000, "tier_1": 200000, "tier_2": 1000000,
        })

    def test_nonfile_settings_are_not_config_seeds(self):
        crops, = self.trial["right_click_crops"]["settings"]
        self.assertEqual(crops["kind"], "Horizon mod settings")
        self.assertEqual(set(crops["defaults"]), {
            "bamboo", "beetroot", "cactus", "carrots", "cocoa", "kelp", "melon", "nether_wart",
            "pitcher_crop", "potatoes", "pumpkin", "sugar_cane", "torchflower", "twisting_vines",
            "weeping_vines", "wheat",
        })
        self.assertTrue(all(value is True for value in crops["defaults"].values()))
        bridges, = self.trial["yungsbridges"]["settings"]
        self.assertEqual(bridges["kind"], "environment")
        self.assertEqual(bridges["defaults"], {"YUNGSBRIDGES_LOG": None, "YUNGSBRIDGES_FORCE": None})
        for mod_id in read("pack/content.lock.json"):
            self.assertEqual(self.trial[mod_id]["settings"], [], mod_id)


if __name__ == "__main__":
    unittest.main()
