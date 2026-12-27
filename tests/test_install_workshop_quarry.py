"""Exercise the reviewed Builder option without a native build or launcher."""

from contextlib import redirect_stderr
from copy import deepcopy
from io import StringIO
import json
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch


ROOT = Path(__file__).resolve().parents[1]
INSTALL = runpy.run_path(str(ROOT / "tools/install-workshop.py"))
LOCK = runpy.run_path(str(ROOT / "tools/workshop-update-lock.py"))
TRIAL = runpy.run_path(str(ROOT / "tools/check-trial.py"))
PARSE = runpy.run_path(str(ROOT / "tools/install.py"))["parse_args"]
PAIR = INSTALL["PAIR"]
QUARRY = INSTALL["QUARRY"]
SEEDS = INSTALL["SEEDS"]


def current_receipt():
    read = PAIR["read"]
    record = read("pack/workshop-outlands.json")
    record["resources"]["infinity-layers.zip"] = read("pack/workshop-cinnamon.json")["resource_sha256"]
    for side in PAIR["SIDES"]:
        record[side]["vaststar"] = read("pack/workshop-layers.json")["vaststar_sha256"]
        record[side]["ae2_horizon"] = read("pack/workshop-terminal.json")["ae2"]["sha256"]
    return record


class QuarryInstallTests(unittest.TestCase):
    def test_flag_requires_fresh_workshop_and_native_trust(self):
        args = PARSE(["--workshop", "--trust-native-code", "--safe-quarry", "--atm-seeds"])
        self.assertTrue(args.safe_quarry and args.atm_seeds)
        self.assertFalse(PARSE(["--workshop", "--trust-native-code"]).safe_quarry)
        for flags in ([], ["--outlands"], ["--check-workshop"], ["--workshop"]):
            with self.subTest(flags=flags), redirect_stderr(StringIO()), self.assertRaises(SystemExit):
                PARSE([*flags, "--safe-quarry"])

    def test_four_exact_source_and_update_lock_combinations(self):
        baseline = INSTALL["projects"]()
        stock_hashes = {key: pin["sha256"] for key, pin in baseline.items()}
        lock = LOCK["read"]("workshop-update-roles")
        initial = current_receipt()
        _, pins = TRIAL["native_pins"](foundry_jei=True)
        fingerprints = set()
        for atm_seeds in (False, True):
            for safe_quarry in (False, True):
                with self.subTest(atm_seeds=atm_seeds, safe_quarry=safe_quarry):
                    options = {"atm_seeds": atm_seeds, "safe_quarry": safe_quarry}
                    expected = stock_hashes.copy()
                    if atm_seeds:
                        expected[SEEDS["MOD"]] = SEEDS["CANDIDATE"]
                    if safe_quarry:
                        expected[QUARRY["MOD"]] = QUARRY["CANDIDATE"]
                    actual = INSTALL["projects"](**options)
                    self.assertEqual({key: pin["sha256"] for key, pin in actual.items()}, expected)
                    self.assertEqual({key: pin["version"] for key, pin in actual.items()},
                                     {key: pin["version"] for key, pin in baseline.items()})
                    PAIR["verify_lock"](initial | {"native": expected})
                    receipt = {"native_sources": expected}
                    selected = TRIAL["variant_pins"](TRIAL["seed_pins"](pins, receipt, SEEDS), receipt, QUARRY)
                    for rules in (SEEDS, QUARRY):
                        self.assertEqual(selected[rules["MOD"]]["source_sha256"], expected[rules["MOD"]])
                    rows = LOCK["variant_rows"](lock, **options)
                    fingerprints.add(rows["runtime_sha256"])
                    LOCK["verify"](rows, LOCK["runtime"](**options))
        self.assertEqual(len(fingerprints), 4)
        self.assertEqual(INSTALL["projects"](), baseline)

    def test_unrecognized_and_legacy_quarry_profiles_are_refused(self):
        baseline = INSTALL["projects"]()
        record = current_receipt()
        record["native"] = {key: pin["sha256"] for key, pin in baseline.items()}
        record["native"][QUARRY["MOD"]] = "0" * 64
        with self.assertRaisesRegex(ValueError, QUARRY["MOD"]):
            PAIR["verify_lock"](record)
        legacy = PAIR["read"]("pack/workshop-outlands.json")
        legacy["native"][QUARRY["MOD"]] = QUARRY["CANDIDATE"]
        with self.assertRaisesRegex(ValueError, "current Workshop build"):
            PAIR["verify_lock"](legacy)
        with self.assertRaisesRegex(ValueError, "current Workshop source set"):
            INSTALL["projects"](legacy="terminal", safe_quarry=True)
        with self.assertRaisesRegex(ValueError, "current Workshop build"):
            LOCK["runtime"](legacy_core=True, safe_quarry=True)
        _, pins = TRIAL["native_pins"](foundry_jei=True)
        with self.assertRaisesRegex(ValueError, QUARRY["MOD"]):
            TRIAL["variant_pins"](pins, {"native_sources": record["native"]}, QUARRY)
        with self.assertRaisesRegex(ValueError, QUARRY["MOD"]):
            TRIAL["variant_pins"](pins, {"native_sources": {}}, QUARRY)

    def test_installed_check_requires_the_builder_hash_before_engine_verification(self):
        check = INSTALL["check_home"]
        verify = Mock(return_value=Path("engine"))
        check_pair = Mock()
        with TemporaryDirectory() as folder:
            home = Path(folder).resolve()
            workshop = home / "Workshop"
            (workshop / "server").mkdir(parents=True)
            (workshop / "server/server.toml").write_text(
                '[server]\nonline_mode = true\n[engine]\npath = "engine/horizon-client.exe"\n'
                'resources = "resources"\n', encoding="utf-8",
            )
            path = workshop / "combined.json"
            instance = {"home": str(home), "version": "reviewed"}
            with patch.dict(check.__globals__, {
                "consent": lambda _: True, "prepared_resources": lambda _: Path("resources"),
                "verify_engine": verify, "PAIR": PAIR | {"check": check_pair},
            }):
                for atm_seeds in (False, True):
                    for safe_quarry in (False, True):
                        expected = INSTALL["projects"](atm_seeds=atm_seeds, safe_quarry=safe_quarry)
                        hashes = {key: pin["sha256"] for key, pin in expected.items()}
                        path.write_text(json.dumps({"native_sources": hashes}), encoding="utf-8")
                        check(instance, home)
                        verify.assert_called_with(home, "reviewed", expected)
                del hashes[QUARRY["MOD"]]
                path.write_text(json.dumps({"native_sources": hashes}), encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "Unexpected RFTools Builder source"):
                    check(instance, home)
                self.assertEqual(verify.call_count, 4)
                self.assertEqual(check_pair.call_count, 4)


class QuarryPatchTests(unittest.TestCase):
    def setUp(self):
        folder = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.stage = folder / "stage"
        project = self.stage / "native-source" / QUARRY["MOD"]
        self.support = project / QUARRY["SUPPORT"]
        self.support.parent.mkdir(parents=True)
        self.original = folder / "stock.rs"
        self.original.write_bytes(b"\n".join(before.encode("utf-8") for before, _ in QUARRY["REPLACEMENTS"]))
        self.support.hardlink_to(self.original)
        after = folder / "candidate" / QUARRY["SUPPORT"]
        after.parent.mkdir(parents=True)
        self.new_text = b"\n".join(after.encode("utf-8") for _, after in QUARRY["REPLACEMENTS"])
        after.write_bytes(self.new_text)
        self.stock, self.candidate = (QUARRY["SOURCE_HASH"](p) for p in (project, folder / "candidate"))
        self.receipt = {"native_sources": {QUARRY["MOD"]: self.stock, SEEDS["MOD"]: SEEDS["CANDIDATE"]}}
        self.path = self.stage / "combined.json"
        self.path.write_text(json.dumps(self.receipt), encoding="utf-8")

    def apply(self, candidate):
        digests = {"STOCK": self.stock, "CANDIDATE": candidate}
        with patch.dict(QUARRY["patch_project"].__globals__, digests):
            return INSTALL["stage_native_variant"](self.stage, self.receipt, QUARRY | digests)

    def test_staging_detaches_builder_and_preserves_seed_variant(self):
        old_source, old_receipt = self.original.read_bytes(), deepcopy(self.receipt)
        updated = self.apply(self.candidate)
        self.assertEqual(updated["native_sources"], old_receipt["native_sources"] | {QUARRY["MOD"]: self.candidate})
        self.assertEqual(json.loads(self.path.read_bytes()), updated)
        self.assertEqual(self.receipt, old_receipt)
        self.assertEqual(self.support.read_bytes(), self.new_text)
        self.assertFalse(self.support.samefile(self.original))
        self.assertEqual(self.original.read_bytes(), old_source)

    def test_unexpected_patch_hash_restores_original_link_and_receipt(self):
        before = self.path.read_bytes()
        with self.assertRaisesRegex(ValueError, "reviewed digest"):
            self.apply("0" * 64)
        self.assertTrue(self.support.samefile(self.original))
        self.assertEqual(self.path.read_bytes(), before)
