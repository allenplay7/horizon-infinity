"""Public registry version checks and Max 119.8.10 archive lock tests."""
from hashlib import sha256
import json
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
import tomllib
import unittest
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
WATCH = runpy.run_path(str(ROOT / "tools/watch-max.py"))
TAB = WATCH["TAB"]
MODULES = runpy.run_path(str(ROOT / "tools/max_modules.py"))
BEFORE = TAB["pins"]("feedback")
AFTER = TAB["pins"]("intake")


class RegistryVersions(unittest.TestCase):
    def test_version_alphabet_is_stricter_than_a_private_index(self):
        allows = TAB["registry_version"]
        for value in ["0.3.5-dev.18", "v1_a-1.1", "1" * 64]:
            self.assertTrue(allows(value), value)
        for value in ["", "0.4.8+hz.0ee5716", "-1", ".1", "_1", "0/1", "1 ", "1\n",
                      "1" * 65, "０.４.８"]:
            self.assertFalse(allows(value), value)

    def test_the_ten_corrected_pins_and_seventeen_outstanding_release_names(self):
        self.assertEqual(len(AFTER), 119)
        self.assertEqual(AFTER.keys(), BEFORE.keys())
        content = TAB["INTAKE_MODULES"]
        ports = {"lootr", "ironfurnaces_foundry"}
        self.assertEqual({k for k in AFTER if BEFORE[k] != AFTER[k]}, content | ports)
        self.assertEqual(AFTER["ironfurnaces_foundry"]["version"], "0.3.5-dev.18")
        self.assertEqual(AFTER["lootr"]["version"], "0.4.8")
        self.assertEqual(AFTER["jade_horizon"], BEFORE["jade_horizon"])
        self.assertEqual(AFTER["jei_hzn"], BEFORE["jei_hzn"])
        a, b = (TAB["native_sources"](t) for t in ("feedback", "intake"))
        self.assertEqual(a.keys(), b.keys())
        self.assertEqual(len(a), 33)
        self.assertEqual({k for k in a if a[k] != b[k]}, ports)
        index = dict(schema=1, projects=[], revoked=[])
        report = json.loads((ROOT / "database/max-registry.json").read_bytes())
        for target, count in (("feedback", 27), ("intake", 17)):
            invalid = WATCH["compare"](index, target)["invalid_registry_versions"]
            self.assertEqual(invalid, report[target]["invalid_registry_versions"])
            self.assertEqual(len(invalid), count)
            self.assertIn("jei_hzn", invalid)
        self.assertTrue(invalid.keys().isdisjoint(content | ports))

    def test_rebuild_retains_original_download_metadata_and_gameplay(self):
        with TemporaryDirectory() as tmp:
            before = Path(tmp) / "before"
            after = Path(tmp) / "after"
            old = MODULES["verify"](target="feedback", output=before)
            new = MODULES["verify"](target="intake", output=after)
            self.assertEqual(len(new), 12)
            self.assertEqual({k for k in new if new[k] != old[k]}, TAB["INTAKE_MODULES"])
            for key in new:
                name = key + ".hmod"
                self.assertEqual(sha256((after / name).read_bytes()).hexdigest(), AFTER[key]["sha256"])
                with ZipFile(before / name) as x, ZipFile(after / name) as y:
                    self.assertEqual(x.namelist(), y.namelist())
                    for path in x.namelist():
                        if path != "horizon-mod.toml":
                            self.assertEqual(x.read(path), y.read(path), path)
                    expected, actual = (tomllib.loads(z.read("horizon-mod.toml").decode()) for z in (x, y))
                    expected["version"] = AFTER[key]["version"]
                    for dep in expected.get("dependencies", {}):
                        if BEFORE[dep] != AFTER[dep]:
                            expected["dependencies"][dep] = "=" + AFTER[dep]["version"]
                    self.assertEqual(expected, actual)
                    self.assertTrue(TAB["registry_version"](actual["version"]))
                    if key == MODULES["WORLD_REGISTRATIONS"]:
                        self.assertEqual(len(actual["jar"]), 4)

    def test_private_launcher_receipts_and_public_fallback_use_the_right_files(self):
        trial = json.loads(Path(__file__).with_name("max-intake.json").read_bytes())
        meta = TAB["metadata"]("intake")
        self.assertEqual(trial["version"], meta["version"])
        self.assertEqual(trial["sha256"], meta["sha256"])
        self.assertEqual(trial["changed"], sorted(k for k in AFTER if BEFORE[k] != AFTER[k]))
        self.assertEqual(trial["catalog"], "private")
        self.assertEqual(trial["stock_cli"]["verified"], 119)
        self.assertEqual(trial["stock_cli"]["native_held_for_approval"], 33)
        self.assertEqual(trial["stock_cli"]["public_signatures_verified"], 8)
        self.assertEqual(trial["stock_cli"]["registrations"]["definitions"], 98)
        scan = trial["window_tests"]
        self.assertEqual(scan["sha256"], meta["sha256"])
        self.assertEqual(set(scan["theme_flags"]), {"glass", "blocky"})
        for row in scan["theme_flags"].values():
            self.assertTrue(row["home_selected"] and row["record_at_100"] and row["selected_in_stock_cli"])
            self.assertEqual((row["verified"], row["enabled"], row["held_native"]), (119, 86, 33))
        actual = trial["windows_client"]
        self.assertEqual((actual["compiled"], actual["enabled"], actual["excluded"]), (33, 119, []))
        self.assertEqual(actual["foundry"]["package_sha256"], AFTER["ironfurnaces_foundry"]["sha256"])
        self.assertEqual(actual["lootr"]["archive_sha256"], AFTER["lootr"]["sha256"])
        self.assertEqual(actual["jei_archive"], AFTER["jei_hzn"]["sha256"])
        self.assertFalse(trial["search"]["except-signed"]["max_visible"])
        self.assertTrue(trial["search"]["private-control"]["max_visible"])
        fallback = trial["fallback_with_owner_candidates"]
        self.assertEqual(fallback["versions_in_order"], [meta["version"], "0.1.0-rc.1"])
        self.assertEqual((fallback["installed"], fallback["verified"]), ("0.1.0-rc.1", 56))
        registry = trial["registry"]
        self.assertEqual(registry["staged"], 12)
        self.assertFalse(registry["published"])
        self.assertEqual(set(registry["built"]) | set(registry["blocked"]),
                         MODULES["MODULES"] | {MODULES["WORLD_REGISTRATIONS"]})
        self.assertEqual(len(registry["built"]), 7)
        self.assertEqual(set(registry["missing_in_full_build"]), {"mekanism", "occultism_horizon"})
        solo = trial["solo"]
        self.assertEqual(solo["recipe_grids"]["inventory-2x2"]["materials"], {"minecraft:oak_planks": 4})
        self.assertEqual(solo["recipe_grids"]["table-3x3"]["materials"], {"minecraft:iron_ingot": 9})
        self.assertEqual(solo["foundry"]["payout"]["delta"], solo["reopened"]["xp"])
        self.assertEqual(solo["reopened"]["xp"], 6)
        self.assertTrue(solo["foundry"]["empty_after_restart"])
        self.assertEqual(solo["jade"]["initial"]["enabled_mods"], 119)
        self.assertEqual(solo["jade"]["initial"]["recipe_viewer"], "jei_hzn")
        self.assertEqual(solo["jade"]["initial"]["tooltip"], "jade_horizon")
