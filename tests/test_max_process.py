"""The fresh-only Process candidate must have exactly one Mekanism provider."""
from hashlib import sha256
from pathlib import Path
import json
import runpy
from tempfile import TemporaryDirectory
import tomllib
import unittest
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
TAB = runpy.run_path(str(ROOT / "tools/max_tab.py"))
MODULES = runpy.run_path(str(ROOT / "tools/max_modules.py"))
BASE = TAB["pins"]("intake")
TRIAL = TAB["pins"]("process")


class ProcessEdition(unittest.TestCase):
    def test_replacement_preserves_count_and_all_unrelated_pins(self):
        self.assertEqual(len(TRIAL), 119)
        self.assertEqual(BASE.keys() - TRIAL.keys(), {"mekanism"})
        self.assertEqual(TRIAL.keys() - BASE.keys(), {"mekanism_process"})
        self.assertEqual(TRIAL["mekanism_process"]["version"], "0.4.1")
        self.assertEqual({k for k in BASE.keys() & TRIAL.keys() if BASE[k] != TRIAL[k]},
                         TAB["PROCESS_MODULES"])
        sources = TAB["native_sources"]("process")
        self.assertEqual(len(sources), 33)
        self.assertEqual(sources.keys(), {k for k in TRIAL if TRIAL[k]["kind"] == "native-mod"})
        self.assertNotIn("mekanism", sources)
        self.assertIn("mekanism_process", sources)
        self.assertEqual(BASE, TAB["pins"]("intake"))
        report = json.loads((ROOT / "database/max-registry.json").read_bytes())["process"]
        invalid = {k for k, row in TRIAL.items() if not TAB["registry_version"](row["version"])}
        self.assertEqual(set(report["invalid_registry_versions"]), invalid)
        self.assertNotIn("mekanism_process", invalid)

    def test_all_dependent_manifests_relocked_without_rewriting_block_namespaces(self):
        with TemporaryDirectory() as tmp:
            old, new = Path(tmp) / "base", Path(tmp) / "new"
            base = MODULES["verify"](target="intake", output=old)
            trial = MODULES["verify"](target="process", output=new)
            self.assertEqual(trial.keys(), base.keys())
            changed = {k for k in base if base[k] != trial[k]}
            self.assertEqual(changed, TAB["PROCESS_MODULES"])
            direct = set()
            for key in changed:
                name = key + ".hmod"
                with ZipFile(old / name) as before, ZipFile(new / name) as after:
                    self.assertEqual(before.namelist(), after.namelist())
                    for file in before.namelist():
                        if file != "horizon-mod.toml":
                            self.assertEqual(before.read(file), after.read(file))
                    manifest = tomllib.loads(after.read("horizon-mod.toml").decode())
                    deps = manifest["dependencies"]
                    self.assertNotIn("mekanism", deps)
                    if "mekanism_process" in deps:
                        direct.add(key)
                        self.assertEqual(deps["mekanism_process"], "=0.4.1")
                    for provider, rule in deps.items():
                        self.assertTrue(TAB["dependency_fits"](dict(id=provider, version=rule, sha256=""), TRIAL))
            self.assertEqual(direct, changed - {"infinity_workshop_capstone"})

    def test_short_name_is_limited_to_the_exact_pilot_and_does_not_hide_damage(self):
        registered = runpy.run_path(str(ROOT / "tools/max_registered.py"))
        lock = registered["TAB"]["LOCK"]["process"]
        with TemporaryDirectory() as tmp:
            home = Path(tmp) / "home"
            home.mkdir()
            short = home.parent / "max-process.hpack"
            standard = home.parent / f"horizon_infinity_max-{lock['version']}.hpack"
            with ZipFile(short, "w") as z:
                z.writestr("horizon-modpack.toml", "test fixture")
            # Use this isolated module instance only. The archive must have the
            # same digest as the pilot lock as well as the same version.
            lock["sha256"] = sha256(short.read_bytes()).hexdigest()
            verify = registered["check_overrides"]
            self.assertTrue(verify(home, lock)["resource_packs_match"])
            for row in [dict(lock, version="0.1.0"), dict(lock, sha256="a" * 64)]:
                with self.assertRaises(ValueError):
                    verify(home, row)
            standard.write_bytes(b"unknown edits")
            with self.assertRaisesRegex(ValueError, "differs"):
                verify(home, lock)
            standard.unlink()
            short.write_bytes(b"unknown edits")
            with self.assertRaisesRegex(ValueError, "differs"):
                verify(home, lock)

    def test_old_project_can_survive_an_apparently_successful_import(self):
        upgrade = runpy.run_path(str(ROOT / "tools/max_upgrade.py"))
        rows = [dict(project=k) for k in TRIAL] + [dict(project="mekanism")]
        with self.assertRaisesRegex(ValueError, "both Mekanism"):
            upgrade["check_files"](Path("unused"), rows, TRIAL)

    def test_pilot_receipts_distinguish_profile_checks_and_a_real_upgrade(self):
        trial = json.loads(Path(__file__).with_name("max-process.json").read_bytes())
        expected = TAB["metadata"]("process")
        self.assertEqual((trial["version"], trial["sha256"]), (expected["version"], expected["sha256"]))
        owner = trial["owner_candidate"]
        self.assertEqual(owner["archive_sha256"], TRIAL["mekanism_process"]["sha256"])
        self.assertEqual(owner["native_source_sha256"], TAB["native_sources"]("process")["mekanism_process"])
        self.assertEqual(owner["config_file"], "mekanism_process/heat-generator.json")
        self.assertEqual(set(trial["offline_build"]["changed_modules"]), TAB["PROCESS_MODULES"])
        self.assertEqual(len(trial["offline_build"]["modules"]), 12)
        self.assertTrue(trial["private"])
        self.assertFalse(trial["publicly_listed"])
        profile = trial["approved_client"]
        self.assertEqual((profile["enabled"], profile["compiled"], profile["excluded"]), (119, 33, []))
        self.assertEqual(profile["registrations"]["definitions"], 98)
        self.assertEqual(profile["embedded_assets_verified"], 15)
        upgrade = trial["prior_id_upgrade"]
        self.assertTrue(upgrade["save_marker_retained"])
        self.assertEqual(upgrade["after"]["record"], 119)
        self.assertEqual(upgrade["after"]["archives"], 120)
        self.assertEqual(upgrade["after"]["browser_entries"], 120)
        self.assertFalse(upgrade["audit"]["passed"])
        self.assertEqual(upgrade["after_explicit_removal"], 119)
        windows = trial["window_tests"]
        self.assertEqual((windows["target"], windows["sha256"]), (trial["version"], trial["sha256"]))
        self.assertEqual(set(windows["theme_flags"]), {"glass", "blocky"})
        for theme in windows["theme_flags"].values():
            self.assertTrue(theme["single_installable_result"] and theme["record_at_100"])
            self.assertTrue(theme["home_selected"] and theme["selected_in_stock_cli"])
            self.assertEqual((theme["verified"], theme["enabled"], theme["held_native"]), (119, 86, 33))
        sample = trial["config_test"]
        self.assertEqual(sample["version"], owner["version"])
        self.assertTrue(sample["copy"] and sample["original_unchanged"] and sample["backup_before_open"])
        self.assertEqual(sample["exit_codes"], [0, 0])
        self.assertEqual(sample["ticks_per_sample"], 120)
        control, override = sample["defaults"], sample["world_override"]
        for field in ("inventory", "chamber", "position", "default", "default_sha256"):
            self.assertEqual(control[field], override[field])
        self.assertEqual(control["chamber"][1], {"item": "mekanism:dust_iron", "count": 2})
        self.assertIsNone(control["override"])
        self.assertGreater(control["end"], control["start"])
        self.assertEqual(override["override"], trial["prior_config"]["server_config"])
        self.assertEqual(override["start"], override["end"])
