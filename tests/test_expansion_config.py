import json
from pathlib import Path
import runpy
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
APPLY = runpy.run_path(str(ROOT / 'tools' / 'generate-configs.py'))['apply']
SETTINGS = json.loads((ROOT / 'configs' / 'expansion.json').read_bytes())


class ExpansionConfigTests(unittest.TestCase):
    def test_expansion_settings_cover_all_locked_packages(self):
        locked = json.loads((ROOT / 'pack' / 'expansion.lock.json').read_bytes())['mods']
        self.assertEqual(SETTINGS.keys(), locked.keys())

    def test_expansion_is_opt_in_and_keeps_existing_preferences(self):
        with tempfile.TemporaryDirectory() as directory:
            profile = Path(directory)
            APPLY(profile)
            config = profile / 'config'
            files_before = {path.relative_to(config).as_posix() for path in config.rglob('*') if path.is_file()}
            filename = SETTINGS['autopickup']['file']
            path = config / filename
            self.assertFalse(path.exists())

            APPLY(profile, expanded=True)
            files_after = {path.relative_to(config).as_posix() for path in config.rglob('*') if path.is_file()}
            self.assertEqual(files_after - files_before, {filename})
            self.assertEqual(json.loads(path.read_bytes()), SETTINGS['autopickup']['defaults'])

            edited = b'{"autoPickup": false}\n'
            path.write_bytes(edited)
            APPLY(profile, expanded=True)
            self.assertEqual(path.read_bytes(), edited)


if __name__ == '__main__':
    unittest.main()
