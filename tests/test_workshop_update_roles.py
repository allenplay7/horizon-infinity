"""Verify the workshop manifest lock and client/server update candidates."""
from hashlib import sha256
from io import StringIO
import json
import os
from pathlib import Path
import runpy
import tempfile
import tomllib
import unittest
from unittest.mock import Mock, patch
from zipfile import ZipFile


TOOLS = Path(__file__).resolve().parents[1] / "tools"
lock = runpy.run_path(str(TOOLS / "workshop-update-lock.py"))
updates = runpy.run_path(str(TOOLS / "check-updates.py"))
WORKSHOP = os.getenv("INFINITY_WORKSHOP_INSTANCE")
OUTLANDS = os.getenv("INFINITY_OUTLANDS_CPU_DIR")
CURRENT_OUTLANDS = os.getenv("INFINITY_OUTLANDS_CURRENT_INSTANCE")
CURRENT_REGISTRY = os.getenv("INFINITY_REGISTRY_CURRENT_INSTANCE")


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

    def test_job_controls_reuse_only_the_stock_ae2_roles_and_compose_with_native_options(self):
        rows = lock["read"]("workshop-update-roles")
        key = lock["AE2"]
        ae2 = lock["read"]("workshop-terminal")["ae2"]
        controls = lock["read"]("outlands-controls")
        self.assertTrue(ae2["version"].endswith("+infinity.4"))
        self.assertTrue(controls["version"].endswith("+infinity.7"))
        for seed, quarry in ((False, False), (True, False), (False, True), (True, True)):
            with self.subTest(atm_seeds=seed, safe_quarry=quarry):
                options = {"atm_seeds": seed, "safe_quarry": quarry}
                base = lock["runtime"](**options)
                runtime = lock["runtime"](job_controls=True, **options)
                for side in ("client", "server"):
                    self.assertEqual(base[side][key], ae2["sha256"])
                    self.assertEqual(runtime[side], base[side] | {key: controls["sha256"]})
                self.assertEqual(runtime["native"], base["native"])
                derived = lock["variant_rows"](rows, job_controls=True, **options)
                expected = rows["packages"][key] | {"version": controls["version"]}
                self.assertEqual(derived["packages"], rows["packages"] | {key: expected})
                verified = lock["verify"](derived, runtime)
                self.assertEqual(verified[key], expected | {"sha256": controls["sha256"]})
                self.assertNotEqual(derived["runtime_sha256"], rows["runtime_sha256"])
                with self.assertRaisesRegex(ValueError, "hashes changed"):
                    lock["verify"](rows, runtime)
        self.assertEqual(rows, lock["read"]("workshop-update-roles"))

    def test_job_controls_reject_legacy_and_unreviewed_stock_manifest_rows(self):
        with self.assertRaisesRegex(ValueError, "current Workshop build"):
            lock["runtime"](legacy_core=True, job_controls=True)
        rows = lock["read"]("workshop-update-roles")
        key = lock["AE2"]
        for change in ({"version": "0.8.7-preview.12.1+infinity.6"}, {"side": "server"}):
            baseline = rows["packages"][key] | change
            edited = rows | {"packages": rows["packages"] | {key: baseline}}
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, "AE2 manifest baseline"):
                lock["variant_rows"](edited, job_controls=True)

    def test_job_controls_compare_both_installed_wasm_hashes(self):
        key = lock["AE2"]
        expected = lock["runtime"](job_controls=True)
        stock = lock["read"]("workshop-terminal")["ae2"]["sha256"]
        legacy = lock["read"]("outlands-controls-v6")["sha256"]
        inventory = Mock()
        collect = lock["collect"]
        with patch.dict(collect.__globals__, {"runtime": Mock(return_value=expected),
                                              "tool": Mock(return_value={"inventory": inventory})}):
            for side in ("client", "server"):
                for digest in (stock, legacy, "0" * 64):
                    with self.subTest(side=side, digest=digest):
                        inventory.return_value = expected | {side: expected[side] | {key: digest}}
                        with self.assertRaisesRegex(ValueError, "reviewed Workshop client and server archives"):
                            collect(Path("unused-workshop-profile"), job_controls=True)
            inventory.return_value = expected | {
                side: expected[side] | {key: legacy} for side in ("client", "server")
            }
            with self.assertRaisesRegex(ValueError, "reviewed Workshop client and server archives"):
                collect(Path("unused-workshop-profile"), job_controls=True)

    def test_job_controls_command_is_read_only_and_passes_all_options(self):
        rows = lock["read"]("workshop-update-roles")
        options = {"atm_seeds": True, "safe_quarry": True, "job_controls": True}
        collect = Mock(return_value=lock["variant_rows"](rows, **options))
        main = lock["main"]
        content = lock["LOCK"].read_bytes()
        with tempfile.TemporaryDirectory() as temp:
            baseline = Path(temp) / "lock.json"
            baseline.write_bytes(content)
            profile = Path(temp) / "profile"
            args = [str(profile), "--atm-seeds", "--safe-quarry", "--job-controls"]
            with patch.dict(main.__globals__, {"collect": collect, "LOCK": baseline}):
                with patch("sys.stdout", new_callable=StringIO) as output:
                    main(args)
                self.assertIn("Verified 119 Workshop manifests.", output.getvalue())
                collect.assert_called_once_with(profile, legacy_core=False, **options)
                collect.reset_mock()
                for mode in ("--write", "--legacy-core"):
                    with self.subTest(mode=mode), patch("sys.stderr", new_callable=StringIO) as error:
                        with self.assertRaises(SystemExit) as exit_code:
                            main([*args, mode])
                        self.assertEqual(exit_code.exception.code, 2)
                        self.assertIn("read-only checks", error.getvalue())
                collect.assert_not_called()
            self.assertEqual(baseline.read_bytes(), content)

    def test_core_lock_tracks_the_exact_rebuilt_archive_and_preserves_legacy_comparison(self):
        rows = lock["read"]("workshop-update-roles")
        original, repaired = lock["core_metadata"]()
        key = lock["CORE"]["KEY"]
        content = lock["read"]("content.lock")[key]
        self.assertEqual((original["version"], original["sha256"], original["file"]),
                         (content["version"], content["sha256"], content["file"]))
        self.assertEqual((repaired["version"], repaired["sha256"], repaired["file"]),
                         ("0.1.0+infinity.1", lock["CORE"]["SHA256"], original["file"]))
        installer = lock["tool"]("outlands-options")
        _, filename, payload = next(row for row in installer["read_outlands_quests"](TOOLS.parent) if row[0] == key)
        self.assertEqual((filename, sha256(payload).hexdigest()), (repaired["file"], repaired["sha256"]))
        self.assertEqual(lock["rule_fields"](repaired) | {"version": original["version"]},
                         lock["rule_fields"](original))
        self.assertEqual(rows["packages"][key], lock["rule_fields"](repaired))
        current = lock["runtime"]()
        legacy = lock["runtime"](legacy_core=True)
        published = lock["read"]("workshop-outlands")
        for role in ("client", "server"):
            self.assertEqual(legacy[role], current[role] | {key: published[role][key]})
            for edition in ("Full Outlands", "Workshop"):
                staged = self.editions[edition][role][key]
                self.assertEqual((staged["version"], staged["sha256"]), (repaired["version"], repaired["sha256"]))
            self.assertNotIn(key, self.editions["Outlands RC4"][role])
        self.assertEqual(lock["verify"](lock["legacy_core_rows"](rows), legacy)[key]["sha256"], original["sha256"])
        with self.assertRaisesRegex(ValueError, "hashes changed"):
            lock["verify"](rows, legacy)
        with self.assertRaisesRegex(ValueError, "Core manifest differs"):
            lock["verify"](rows | {"packages": rows["packages"] | {key: lock["rule_fields"](original)}}, current)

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

    def test_same_version_and_side_cannot_replace_a_compiled_project_with_wasm_or_data(self):
        key = "carryon"
        installed = self.roles["client"][key]
        version, digest = installed["source_pin"]
        contexts = list(updates["staged_contexts"](self.editions, key, {"version": version, "sha256": digest}))
        releases = {key: {"version": version}}
        manifest = {"side": "both", "dependencies": {}, "incompatible": {}}
        for kind in ("wasm", "content"):
            with self.subTest(kind=kind), self.assertRaisesRegex(ValueError, "must supply a native source project"):
                updates["check_roles"](manifest | {"kind": kind}, key, contexts, releases)
        self.assertEqual(updates["check_roles"](manifest | {"kind": "native"}, key, contexts, releases),
                         ["Workshop client", "Workshop server"])

    def test_native_archive_must_match_the_pre_patch_source_and_archive_digests(self):
        key = "test_mod"
        project = {"horizon-mod.toml": b'id = "test_mod"\nversion = "1.0.0"\napi = "0.2"\nside = "both"\n[native]\n',
                   "src/lib.rs": b"pub fn initial() {}", "uses.json": b"different from tree metadata"}
        check_paths = lock["tool"]("trial-sources")["check_paths"]
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for name, data in project.items():
                path = root / name
                path.parent.mkdir(exist_ok=True, parents=True)
                path.write_bytes(data)
            digest = lock["tool"]("check-trial")["source_hash"](root)
            archive = root / "test_mod.hmod"

            def write(entries):
                with ZipFile(archive, "w") as package:
                    for name, data in entries.items():
                        package.writestr(name, data)
                return {"version": "1.0.0", "sha256": sha256(archive.read_bytes()).hexdigest()}

            pin = write(project)
            verify = lock["verify_native_archive"]
            target = {"api": "0.2"}
            self.assertTrue(verify(archive, key, pin, digest, target, check_paths))
            self.assertFalse(verify(archive, key, pin | {"sha256": "0" * 64}, digest, target, check_paths))
            changed = write(project | {"src/lib.rs": b"pub fn unrelated() {}"})
            with self.assertRaisesRegex(ValueError, "differs from its original source tree"):
                verify(archive, key, changed, digest, target, check_paths)
            changed = write(project | {"horizon-mod.toml": project["horizon-mod.toml"].replace(b"[native]", b"[wasm]")})
            with self.assertRaisesRegex(ValueError, "Unexpected Workshop native archive manifest"):
                verify(archive, key, changed, digest, target, check_paths)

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
                self.assertNotIn("Outlands RC4", str(failure.exception))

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
        home = Path(WORKSHOP)
        core = lock["CORE"]
        digest = sha256((home / "horizon-mods" / core["FILE"]).read_bytes()).hexdigest()
        self.assertIn(digest, (core["ORIGINAL"], core["SHA256"]))
        legacy = digest == core["ORIGINAL"]
        expected = lock["read"]("workshop-update-roles")
        if legacy:
            expected = lock["legacy_core_rows"](expected)
        self.assertEqual(lock["collect"](home, legacy_core=legacy), expected)

    def assert_installed_rules(self, edition, home, *, legacy_core=False):
        sides = self.editions[edition]
        pins = sides["client"] | sides["server"]
        if legacy_core:
            pins[lock["CORE"]["KEY"]], _ = lock["core_metadata"]()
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
                self.assertEqual(actual.get(field, {}), expected.get(field, {}), (edition, key, field))
        self.assertEqual(seen, set(pins))

    @unittest.skipUnless(OUTLANDS, "Set INFINITY_OUTLANDS_CPU_DIR for the historical stopped profiles")
    def test_installed_rc2_matches_its_published_archive_pins(self):
        report = json.loads((TOOLS.parent / "tests/registry-listed.json").read_bytes())
        archive_path = TOOLS.parent / "dist/horizon_infinity-0.1.0-rc.2.hpack"
        self.assertEqual(sha256(archive_path.read_bytes()).hexdigest(), report["sha256"])
        with ZipFile(archive_path) as archive:
            manifest = tomllib.loads(archive.read("horizon-modpack.toml").decode())
        self.assertEqual(manifest["version"], report["version"])
        expected = {pin["id"]: (pin["version"], pin["sha256"]) for pin in manifest["mods"]}
        home = Path(OUTLANDS) / "prepared/horizon-packs/horizon_infinity/home"
        actual, server_count = {}, 0
        for file in (home / "horizon-mods").glob("*.hmod"):
            with ZipFile(file) as archive:
                mod = tomllib.loads(archive.read("horizon-mod.toml").decode())
            self.assertNotIn(mod["id"], actual)
            self.assertIn(mod["side"], ("both", "client", "server"))
            actual[mod["id"]] = (mod["version"], sha256(file.read_bytes()).hexdigest())
            server_count += mod["side"] != "client"
        self.assertEqual(actual, expected)
        self.assertEqual((len(actual), server_count), (report["client_packages"], report["server_packages"]))

    @unittest.skipUnless(CURRENT_REGISTRY, "Set INFINITY_REGISTRY_CURRENT_INSTANCE for a stopped RC4 install")
    def test_installed_rc4_matches_the_active_registry_rules(self):
        self.assert_installed_rules("Outlands RC4", Path(CURRENT_REGISTRY))

    @unittest.skipUnless(OUTLANDS, "Set INFINITY_OUTLANDS_CPU_DIR for the historical stopped profiles")
    def test_every_full_outlands_reused_rule_matches_the_installed_archive(self):
        self.assert_installed_rules("Full Outlands", Path(OUTLANDS) / "jei-04/client", legacy_core=True)

    @unittest.skipUnless(CURRENT_OUTLANDS, "Set INFINITY_OUTLANDS_CURRENT_INSTANCE for a stopped Core-patched install")
    def test_installed_outlands_core_matches_the_current_archive_rules(self):
        key, filename = (lock["CORE"][field] for field in ("KEY", "FILE"))
        path = Path(CURRENT_OUTLANDS) / "horizon-mods" / filename
        expected = self.editions["Full Outlands"]["client"][key]
        self.assertEqual(sha256(path.read_bytes()).hexdigest(), expected["sha256"])
        with ZipFile(path) as archive:
            manifest = tomllib.loads(archive.read("horizon-mod.toml").decode())
        self.assertEqual(manifest["id"], key)
        self.assertEqual(lock["rule_fields"](manifest), lock["rule_fields"](expected))
