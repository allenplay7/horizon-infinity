"""Verify the two ATM JEI limits on the stock client without replacing preferences."""
import json
from pathlib import Path
import runpy
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
CONFIG = runpy.run_path(str(ROOT / "tools/generate-configs.py"))
COMPARE = runpy.run_path(str(ROOT / "tools/check-atm-defaults.py"))["compare"]
SETTINGS = Path("horizon-mods/.horizon-mod-data/jei_horizon")


class StockJeiSettingsTests(unittest.TestCase):
    def test_regular_client_seed_uses_engine_per_key_format(self):
        with tempfile.TemporaryDirectory() as temporary:
            profile = Path(temporary)
            (profile / "horizon-mods.txt").write_text("mod.jei_horizon:true\n", encoding="utf-8")
            CONFIG["apply"](profile)
            files = {file.name: file.read_bytes() for file in (profile / SETTINGS).iterdir()}
            self.assertEqual(files, {"max_rows": b"99", "max_columns": b"18"})
            self.assertFalse((profile / "horizon-mod-data").exists())
            self.assertEqual([status for path, _, _, status in COMPARE(profile)
                              if path.startswith("horizon-mods/")], ["match", "match"])

    def test_preserves_existing_key_when_only_its_neighbor_is_missing(self):
        with tempfile.TemporaryDirectory() as temporary:
            profile = Path(temporary)
            data = profile / SETTINGS
            data.mkdir(parents=True)
            (data / "max_rows").write_bytes(b"27")
            CONFIG["seed_stock_client_mod_data"](profile)
            self.assertEqual((data / "max_rows").read_bytes(), b"27")
            self.assertEqual((data / "max_columns").read_bytes(), b"18")

    def test_alternate_native_viewer_never_receives_stock_seed(self):
        with tempfile.TemporaryDirectory() as temporary:
            profile = Path(temporary)
            (profile / "horizon-mods.txt").write_text(
                "mod.jei_horizon:false\nmod.jei_hzn:true\n", encoding="utf-8"
            )
            CONFIG["apply"](profile)
            self.assertFalse((profile / SETTINGS).exists())
            self.assertFalse(any(path.startswith("horizon-mods/") for path, _, _, _ in COMPARE(profile, True)))

    def test_seed_matches_checked_atm_release_mapping(self):
        snapshot = json.loads((ROOT / "database/atm-settings.json").read_bytes())
        self.assertEqual({
            row["horizon_key"]: row["value"]
            for row in snapshot["supported_mappings"] if row["mod"] == "jei_horizon"
        }, {"max_rows": 99, "max_columns": 18})


if __name__ == "__main__":
    unittest.main()
