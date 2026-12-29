"""A plain JEI release number and a local catalog do not establish public availability."""
import json
from pathlib import Path
import runpy
import unittest


ROOT = Path(__file__).resolve().parents[1]
WATCH = runpy.run_path(str(ROOT / "tools/watch-max.py"))
TAB = WATCH["TAB"]
BASE = TAB["pins"]("intake")
CANDIDATE = TAB["pins"]("plain-jei")
JEI = "jei_hzn"


class PlainJei(unittest.TestCase):
    def test_only_viewer_changes_and_public_jade_is_kept(self):
        self.assertEqual(len(CANDIDATE), 119)
        self.assertEqual(BASE.keys(), CANDIDATE.keys())
        self.assertEqual({k for k in BASE if BASE[k] != CANDIDATE[k]}, {JEI})
        self.assertEqual(CANDIDATE[JEI]["version"], "0.10.13")
        self.assertEqual(CANDIDATE["jade_horizon"]["version"], "0.1.4")
        sources = TAB["native_sources"]("plain-jei")
        previous = TAB["native_sources"]("intake")
        self.assertEqual(len(sources), 33)
        self.assertEqual(sources.keys(), previous.keys())
        self.assertEqual({k for k in previous if previous[k] != sources[k]}, {JEI})
        self.assertTrue(TAB["dependency_fits"](dict(id=JEI, version=">=0.10.12, <0.11", sha256=""), CANDIDATE))
        catalog = json.loads((ROOT / "database/max-registry.json").read_bytes())
        old, new = [catalog[t]["invalid_registry_versions"] for t in ("intake", "plain-jei")]
        self.assertEqual(new, {k: v for k, v in old.items() if k != JEI})

    def test_missing_and_invalid_releases_remain_visible_by_owner(self):
        projects = [
            dict(id=JEI, kind="native-mod", versions=[dict(version="0.10.12")], owners=["Example"]),
            dict(id="chunkmap", kind="mod", versions=[], key="fixture", owners=["Example"]),
        ]
        catalog = dict(schema=1, projects=projects, revoked=[])
        report = WATCH["compare"](catalog, "plain-jei")
        plan = WATCH["package_plan"](catalog, "plain-jei", report)
        self.assertFalse(plan["packages_ready"])
        by_owner = {tuple(group["owners"]): {r["id"]: r for r in group["projects"]}
                    for group in plan["groups"]}
        self.assertEqual(len(by_owner[()]), 117)
        owner = by_owner[("Example",)]
        self.assertEqual(set(owner), {"chunkmap", JEI})
        self.assertFalse(owner[JEI]["needs_plain_version"])
        self.assertEqual(owner[JEI]["sha256"], CANDIDATE[JEI]["sha256"])
        self.assertEqual(owner[JEI]["reason"], "version")
        self.assertTrue(owner["chunkmap"]["signing_key_registered"])
        self.assertTrue(owner["chunkmap"]["needs_plain_version"])
        self.assertNotIn("fixture", json.dumps(plan))

    def test_package_check_is_independent_of_listing_and_rejects_private_only_names(self):
        ready = WATCH["packages_ready"]
        self.assertTrue(ready(dict(gaps={}, invalid_registry_versions={}, listed=False)))
        self.assertFalse(ready(dict(gaps={JEI: {}}, invalid_registry_versions={}, listed=True)))
        blocked = dict(gaps={}, invalid_registry_versions={JEI: BASE[JEI]["version"]},
                       listed=True, candidate="fixture", expected=119, matched=119)
        self.assertFalse(ready(blocked))
        plan = WATCH["package_plan"]({"projects": []}, "intake", blocked)
        self.assertEqual(len(plan["groups"]), 1)
        row, = plan["groups"][0]["projects"]
        self.assertEqual(row["id"], JEI)
        self.assertTrue(row["needs_plain_version"])
        self.assertIsNone(row["reason"])

    def test_grid_candidate_keeps_the_other_118_archives_and_source_locks(self):
        grid = TAB["pins"]("grid")
        trial = TAB["native_sources"]("grid")
        previous = TAB["native_sources"]("plain-jei")
        self.assertEqual(grid.keys(), BASE.keys())
        self.assertEqual({k for k in grid if grid[k] != CANDIDATE[k]}, {JEI})
        self.assertEqual({k for k in trial if trial[k] != previous[k]}, {JEI})
        self.assertEqual(grid[JEI]["version"], "0.10.14")
        self.assertEqual(trial.keys(), previous.keys())
        self.assertNotIn(trial[JEI], {previous[JEI], TAB["native_sources"]("intake")[JEI]})
        self.assertTrue(TAB["dependency_fits"](dict(id=JEI, version=">=0.10.12, <0.11", sha256=""), grid))
        catalog = json.loads((ROOT / "database/max-registry.json").read_bytes())
        self.assertEqual(catalog["plain-jei"]["invalid_registry_versions"],
                         catalog["grid"]["invalid_registry_versions"])
        self.assertTrue(TAB["registry_version"](TAB["metadata"]("grid")["version"]))
        self.assertEqual(TAB["pins"]("intake"), BASE)

    def test_all_twelve_modules_rebuild_for_both_viewers(self):
        modules = runpy.run_path(str(ROOT / "tools/max_modules.py"))
        expected = modules["verify"](target="intake")
        self.assertEqual(len(expected), 12)
        for target in TAB["JEI_TRIALS"]:
            self.assertEqual(modules["verify"](target=target), expected)

    def test_owner_plan_rejects_a_matching_version_with_the_wrong_file(self):
        release = {"version": CANDIDATE[JEI]["version"], "file": {"sha256": "a" * 64}}
        row = dict(id=JEI, kind="native-mod", owners=["Example"], versions=[release])
        catalog = dict(schema=1, projects=[row], revoked=[])
        report = WATCH["compare"](catalog, "plain-jei")
        plan = WATCH["package_plan"](catalog, "plain-jei", report)
        group, = [g for g in plan["groups"] if g["owners"]]
        wrong, = group["projects"]
        self.assertEqual(wrong["reason"], "sha256")
        self.assertEqual(wrong["version"], wrong["current"])
        self.assertEqual(wrong["sha256"], CANDIDATE[JEI]["sha256"])
        self.assertFalse(plan["packages_ready"])
        catalog["revoked"].append(dict(id=JEI, sha256=wrong["sha256"]))
        with self.assertRaisesRegex(ValueError, "Revoked"):
            WATCH["compare"](catalog, "plain-jei")

    def test_placement_and_rendered_grid_checks_use_the_approved_files(self):
        receipt = json.loads(Path(__file__).with_name("max-jei-grid.json").read_bytes())
        for target in TAB["JEI_TRIALS"]:
            data = receipt[target]
            packages = TAB["pins"](target)
            self.assertEqual(data["sha256"], TAB["metadata"](target)["sha256"])
            self.assertEqual(data["version"], data["window_tests"]["target"])
            self.assertEqual(data["sha256"], data["window_tests"]["sha256"])
            self.assertEqual(data["owner_fixture"]["archive_sha256"], packages[JEI]["sha256"])
            self.assertEqual(data["owner_fixture"]["native_source_sha256"], TAB["native_sources"](target)[JEI])
            self.assertFalse(data["owner_fixture"]["public_release"])
            for mode in ("glass", "blocky"):
                check = data["window_tests"]["theme_flags"][mode]
                self.assertEqual(check["enabled"] + check["held_native"], 119)
                self.assertTrue(check["record_at_100"] and check["selected_in_stock_cli"])
            client = data["approved_build"]
            self.assertEqual((client["enabled"], client["compiled"], client["excluded"]), (119, 33, []))
            self.assertEqual(client["runtime"]["registrations"]["bound"], 98)
            solo = data["solo"]
            self.assertEqual(solo["recipes"]["2x2"]["slots"], 4)
            self.assertEqual(solo["recipes"]["3x3"]["slots"], 9)
            self.assertEqual(solo["jade"]["reopen"]["block"], "ironfurnaces:iron_furnace")
            self.assertEqual(solo["xp"], 6)
            self.assertTrue(solo["original_unchanged"])
        self.assertTrue(receipt["plain-jei"]["solo"]["inventory_iron_recipe"]["transfer_button"])
        fixed = receipt["grid"]["solo"]["inventory_iron_recipe"]
        self.assertFalse(fixed["transfer_button"])
        self.assertTrue(fixed["clicked_previous_location"] and fixed["unchanged"])
        upgrade = receipt["upgrade"]
        self.assertTrue(all(upgrade["preserved"].values()) and upgrade["jade_disabled"] and upgrade["selected"])
        self.assertEqual(upgrade["after"]["jei_sha256"], TAB["pins"]("grid")[JEI]["sha256"])
