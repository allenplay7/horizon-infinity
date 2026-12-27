"""Verify the workshop manifest lock and client/server update candidates."""
from hashlib import sha256
import os
from pathlib import Path
import runpy
import tomllib
import unittest
from zipfile import ZipFile


TOOLS = Path(__file__).resolve().parents[1] / "tools"
lock = runpy.run_path(str(TOOLS / "workshop-update-lock.py"))
updates = runpy.run_path(str(TOOLS / "check-updates.py"))
WORKSHOP = os.getenv("INFINITY_WORKSHOP_INSTANCE")
OUTLANDS = os.getenv("INFINITY_OUTLANDS_CPU_DIR")


class WorkshopUpdateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.editions = updates["staged_profiles"]()
        cls.roles = cls.editions["Workshop"]

    def test_runtime_is_bound_to_active_workshop_pins(self):
        rows = lock["read"]("workshop-update-roles")
        packages = lock["runtime"]()
        self.assertEqual(len(lock["verify"](rows, packages)), 119)
        self.assertEqual([len(self.roles[k]) for k in ("client", "server")], [117, 104])
        self.assertEqual(set(self.roles["server"]) - self.roles["client"].keys(),
                         {"autopickup", "librarian_filter"})
        self.assertEqual(self.roles["client"]["jei_hzn"]["version"], "0.10.12+foundry.17.2")
        self.assertTrue(self.roles["server"]["ae2_horizon"]["version"].endswith("+infinity.4"))
        for role in ("client", "server", "native"):
            with self.subTest(role=role), self.assertRaisesRegex(ValueError, "hashes changed"):
                changed = dict(packages[role])
                changed[min(changed)] = "0" * 64
                lock["verify"](rows, packages | {role: changed})

    def test_every_native_source_traces_to_the_archive_that_supplied_it(self):
        _, inputs = lock["tool"]("check-trial")["native_pins"](foundry_jei=True)
        installed = lock["tool"]("install-workshop")["projects"]()
        self.assertEqual(len(inputs), 33)
        for key, upstream in inputs.items():
            with self.subTest(key=key):
                contexts = dict(updates["staged_contexts"](self.editions, key, upstream))
                self.assertEqual(set(contexts), {"Workshop client", "Workshop server"})
                for pins in contexts.values():
                    self.assertEqual(pins[key]["sha256"], installed[key]["sha256"])
                    self.assertEqual(pins[key]["version"], installed[key]["version"])
                    self.assertNotEqual(pins[key]["sha256"], upstream["sha256"])

    def test_an_update_cannot_break_an_existing_quest_dependency(self):
        for key, consumer in (("ae2_horizon", "infinity_expedition"), ("lootr", "infinity_expedition_frontier"),
                              ("mekanism", "infinity_materials"), ("powah", "infinity_power")):
            version, digest = self.roles["server"][key]["source_pin"]
            old = {"version": version, "sha256": digest}
            contexts = list(updates["staged_contexts"](self.editions, key, old))
            proposed = {key: {"version": "90.0.0"}}
            with self.subTest(key=key), self.assertRaises(ValueError) as failure:
                updates["check_roles"]({"side": "both"}, key, contexts, proposed)
            for role in ("Workshop client", "Workshop server"):
                self.assertIn(role, str(failure.exception))
            self.assertIn(f"{consumer} reports incompatible {key}", str(failure.exception))
            if key == "ae2_horizon":
                self.assertIn("Full Outlands server", str(failure.exception))
                self.assertNotIn("Outlands RC2", str(failure.exception))

    def test_unchanged_consumers_get_conflict_checks_but_replaced_ones_use_new_rules(self):
        key = "provider"
        rows = {key: {"version": "1.0.0", "side": "both", "sha256": "a" * 64},
                "consumer": {"version": "1.0.0", "side": "both", "sha256": "b" * 64,
                             "incompatible": {key: ">=2.0.0"}}}
        proposed = {key: {"version": "2.0.0"}}
        staged = [("Workshop server", rows)]
        check = updates["check_roles"]
        with self.assertRaisesRegex(ValueError, "consumer reports conflict provider"):
            check({"side": "both"}, key, staged, proposed, rows)
        proposed["consumer"] = {"version": "2.0.0"}
        self.assertEqual(check({"side": "both"}, key, staged, proposed, rows), ["Workshop server"])

    @unittest.skipUnless(WORKSHOP, "Set INFINITY_WORKSHOP_INSTANCE for local manifest comparison")
    def test_lock_matches_the_stopped_workshop_profile(self):
        self.assertEqual(lock["collect"](Path(WORKSHOP)), lock["read"]("workshop-update-roles"))

    @unittest.skipUnless(OUTLANDS, "Set INFINITY_OUTLANDS_CPU_DIR for the other stopped profiles")
    def test_every_reused_rule_matches_the_installed_archive(self):
        root = Path(OUTLANDS)
        for name, home in (("Outlands RC2", root / "prepared/horizon-packs/horizon_infinity/home"),
                           ("Full Outlands", root / "jei-04/client")):
            sides = self.editions[name]
            pins = sides["client"] | sides["server"]
            seen = set()
            for file in (home / "horizon-mods").glob("*.hmod"):
                with ZipFile(file) as archive:
                    manifest = tomllib.loads(archive.read("horizon-mod.toml").decode())
                key = manifest["id"]
                self.assertNotIn(key, seen)
                seen.add(key)
                actual = lock["rule_fields"](manifest)
                expected = pins[key]
                if "sha256" in expected:
                    self.assertEqual(sha256(file.read_bytes()).hexdigest(), expected["sha256"], key)
                for field in ("side", "version", "dependencies", "incompatible"):
                    self.assertEqual(actual.get(field, {}), expected.get(field, {}), (name, key, field))
            self.assertEqual(seen, set(pins))
