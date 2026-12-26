"""Exercise the opt-in Automation batch and Harvest baseline gate."""
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import Mock, patch


STAGE = runpy.run_path(str(Path(__file__).resolve().parents[1] / "tools/stage-automation.py"))
CHECK = STAGE["CHECK"]


class AutomationTests(unittest.TestCase):
    def test_checker_extends_harvest_only_on_opt_in(self):
        target, harvest = CHECK["native_pins"](harvest=True)
        automation_target, automation = CHECK["native_pins"](automation=True)
        self.assertEqual(target, automation_target)
        self.assertEqual(len(harvest), 23)
        self.assertEqual(set(automation) - set(harvest), {"rftoolsbase", "rftoolsbuilder"})
        self.assertEqual({mod: automation[mod] for mod in harvest}, harvest)

    def test_workshop_requires_all_automation_sources(self):
        target, base = CHECK["native_pins"](automation=True)
        other, pins = CHECK["native_pins"](workshop=True)
        lock = STAGE["HARVEST"]["read_json"]("pack/workshop.json")
        self.assertEqual(other, target)
        self.assertEqual(set(pins) - set(base), set(lock["packages"]))
        self.assertEqual({key: pins[key] for key in base}, base)
        self.assertEqual(32, len(pins))
        self.assertEqual(lock["recipe_dependencies"]["mekanismtools"], ["mekanism"])
        self.assertNotIn("mekanismgenerators", pins)
        for pin in lock["packages"].values():
            self.assertEqual((pin["fit"], pin["kind"], pin["side"]), ("surface-match", "native", "both"))
            self.assertRegex(pin["source_sha256"], r"^[0-9a-f]{64}$")

    def test_recipe_dependencies_are_explicit(self):
        lock = STAGE["HARVEST"]["read_json"]("pack/automation.json")
        self.assertEqual(lock["recipe_dependencies"], {
            "rftoolsbuilder": ["rftoolsbase"], "xnet": ["rftoolsbase"],
        })
        for pin in lock["packages"].values():
            self.assertEqual((pin["fit"], pin["side"], pin["kind"]), ("surface-match", "both", "native"))

    def test_source_plan_requires_harvest_and_refuses_unexpected_projects(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            args = ({"baseline": {}}, {"topup": {}}, {})
            with self.assertRaisesRegex(ValueError, "missing Harvest sources.*baseline"):
                STAGE["source_plan"](root, *args)
            (root / "surprise").mkdir()
            with self.assertRaisesRegex(ValueError, "unexpected native sources.*surprise"):
                STAGE["source_plan"](root, *args)

    def test_source_plan_checks_resumed_sources_and_adds_only_missing_projects(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            baseline = root / "base"
            baseline.mkdir()
            (baseline / "horizon-mod.toml").write_text(
                'id = "base"\nversion = "1"\n[native]\nhorizon = "rev"\n', encoding="utf-8"
            )
            existing = root / "present"
            existing.mkdir()
            archive = root / "present.hmod"
            source_hash = Mock()
            verify_source = Mock()
            with patch.dict(CHECK, {"source_hash": source_hash}), patch.dict(
                    STAGE["HARVEST"], {"verify_existing_source": verify_source}):
                manifests, additions = STAGE["source_plan"](
                    root, {"base": {"native": {"made_for": "rev"}, "version": "1"}},
                    {"present": {}, "pending": {}}, {"present": archive}
                )
            source_hash.assert_called_once()
            verify_source.assert_called_once_with(existing, archive)
            self.assertEqual(set(manifests), {"base"})
            self.assertEqual(additions, ["pending"])


if __name__ == "__main__":
    unittest.main()
