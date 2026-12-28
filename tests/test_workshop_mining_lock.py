"""Check the read-only Workshop update lock for the three mining trial archives."""
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import Mock, patch
from zipfile import ZipFile


TOOLS = Path(__file__).resolve().parents[1] / "tools"
LOCK = runpy.run_path(str(TOOLS / "workshop-update-lock.py"))
PINS = LOCK["read"]("workshop-mining")


class WorkshopMiningLockTests(unittest.TestCase):
    def test_mining_trial_replaces_the_three_wasm_archives_on_both_profiles(self):
        rows = LOCK["read"]("workshop-update-roles")
        for options in ({}, {"atm_seeds": True, "safe_quarry": True, "mek_upgrades": True}):
            with self.subTest(options=options):
                ordinary = LOCK["runtime"](**options)
                trial = LOCK["runtime"](mining_trial=True, **options)
                for role in ("client", "server"):
                    self.assertEqual({k: ordinary[role][k] for k in PINS},
                                     {k: pin["original"] for k, pin in PINS.items()})
                    self.assertEqual(trial[role], ordinary[role] | {k: pin["sha256"] for k, pin in PINS.items()})
                self.assertEqual(trial["native"], ordinary["native"])
                derived = LOCK["variant_rows"](rows, mining_trial=True, **options)
                known = {k: rows["packages"][k] | {"version": pin["version"]} for k, pin in PINS.items()}
                self.assertEqual(derived["packages"], rows["packages"] | known)
                packages = LOCK["verify"](derived, trial)
                self.assertEqual(packages["autopickup"]["side"], "server")
                self.assertEqual(packages["ae2_horizon"]["side"], "both")
                self.assertEqual(packages["gearbox_veinminer"]["side"], "both")
                with self.assertRaisesRegex(ValueError, "hashes changed"):
                    LOCK["verify"](rows, trial)
        self.assertEqual(rows, LOCK["read"]("workshop-update-roles"))

    def test_mining_trial_rejects_unreviewed_baseline_metadata(self):
        rows = LOCK["read"]("workshop-update-roles")
        for key in PINS:
            bad = rows["packages"][key] | {"version": "0.0.0"}
            edited = rows | {"packages": rows["packages"] | {key: bad}}
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "mining trial manifest baseline"):
                LOCK["variant_rows"](edited, mining_trial=True)

    def test_mining_trial_requires_every_installed_archive_on_each_profile(self):
        expected = LOCK["runtime"](mining_trial=True)
        inventory = Mock()
        collect = LOCK["collect"]
        helpers = {"runtime": Mock(return_value=expected), "tool": Mock(return_value={"inventory": inventory})}
        with patch.dict(collect.__globals__, helpers):
            for role in ("client", "server"):
                for key, pin in PINS.items():
                    with self.subTest(role=role, key=key):
                        inventory.return_value = expected | {role: expected[role] | {key: pin["original"]}}
                        with self.assertRaisesRegex(ValueError, "reviewed Workshop client and server archives"):
                            collect(Path("unused-workshop-profile"), mining_trial=True)

    def test_mining_trial_checks_archive_name_and_manifest_version(self):
        expected = LOCK["runtime"](mining_trial=True)
        helpers = {
            "runtime": Mock(return_value=expected),
            "tool": {"complete-workshop": {"inventory": Mock(return_value=expected)},
                     "workshop-mining": {"PINS": PINS}}.__getitem__,
        }
        key = "autopickup"
        pin = PINS[key]
        collect = LOCK["collect"]
        for filename, version in (("renamed.hmod", pin["version"]), (pin["file"], "1.4.21")):
            with self.subTest(filename=filename, version=version), tempfile.TemporaryDirectory() as temp:
                profile = Path(temp)
                (profile / "horizon-mods").mkdir()
                with ZipFile(profile / "horizon-mods" / filename, "w") as archive:
                    archive.writestr("horizon-mod.toml", f'id = "{key}"\nversion = "{version}"\nside = "server"\n')
                with patch.dict(collect.__globals__, helpers):
                    with self.assertRaisesRegex(ValueError, "mining trial archive manifest or filename"):
                        collect(profile, mining_trial=True)

    def test_mining_trial_cli_only_checks_current_read_only_lock(self):
        options = {"mining_trial": True, "atm_seeds": True, "safe_quarry": True, "job_controls": False}
        rows = LOCK["read"]("workshop-update-roles")
        collect = Mock(return_value=LOCK["variant_rows"](rows, **options))
        main = LOCK["main"]
        with tempfile.TemporaryDirectory() as temp:
            baseline = Path(temp) / "lock.json"
            content = LOCK["LOCK"].read_bytes()
            baseline.write_bytes(content)
            profile = Path(temp) / "profile"
            args = [str(profile), "--mining-trial", "--atm-seeds", "--safe-quarry"]
            with patch.dict(main.__globals__, {"collect": collect, "LOCK": baseline}):
                with redirect_stdout(StringIO()) as output:
                    main(args)
                self.assertIn("Verified 119 Workshop manifests.", output.getvalue())
                collect.assert_called_once_with(profile, legacy_core=False, **options)
                collect.reset_mock()
                for mode in ("--legacy-core", "--write", "--job-controls"):
                    with self.subTest(mode=mode), redirect_stderr(StringIO()):
                        with self.assertRaises(SystemExit) as failure:
                            main([*args, mode])
                        self.assertEqual(failure.exception.code, 2)
                collect.assert_not_called()
            self.assertEqual(baseline.read_bytes(), content)

    def test_mining_trial_programmatic_options_reject_incompatible_profiles(self):
        for option, message in (("legacy_core", "current Workshop build"),
                                ("job_controls", "mutually exclusive")):
            with self.subTest(option=option), self.assertRaisesRegex(ValueError, message):
                LOCK["runtime"](mining_trial=True, **{option: True})
