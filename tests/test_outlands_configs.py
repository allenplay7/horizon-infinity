"""Check the ATM10 Enchantment Descriptions setting in fresh Outlands profiles."""
import json
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "tools/generate-configs.py"
GENERATOR = runpy.run_path(str(SCRIPT))


class OutlandsConfigTests(unittest.TestCase):
    def test_seed_changes_only_the_book_setting(self):
        with tempfile.TemporaryDirectory() as temporary:
            profile = Path(temporary)
            GENERATOR["seed_outlands"](profile)
            seeded = json.loads((profile / "config/ench_desc.json").read_bytes())
            default = json.loads((ROOT / "configs/defaults/ench_desc.json").read_bytes())
            self.assertIs(default["only_on_books"]["value"], False)
            default["only_on_books"]["value"] = True
            self.assertEqual(seeded, default)

    def test_outlands_preserves_existing_preference(self):
        with tempfile.TemporaryDirectory() as temporary:
            profile = Path(temporary)
            GENERATOR["apply"](profile)
            config = profile / "config/ench_desc.json"
            before = config.read_bytes()
            GENERATOR["seed_outlands"](profile)
            self.assertEqual(config.read_bytes(), before)

    def test_cli_applies_outlands_before_standard_defaults(self):
        with tempfile.TemporaryDirectory() as temporary:
            profile = Path(temporary)
            subprocess.run([sys.executable, str(SCRIPT), str(profile), "--outlands"], check=True)
            config = json.loads((profile / "config/ench_desc.json").read_bytes())
            self.assertIs(config["only_on_books"]["value"], True)


if __name__ == "__main__":
    unittest.main()
