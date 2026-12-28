"""Check safe client pack enablement and Workshop publication without launching."""
from hashlib import sha256
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import patch


TOOLS = Path(__file__).resolve().parents[1] / "tools"
ICONS = runpy.run_path(str(TOOLS / "infinity-icons.py"))
WORKSHOP = runpy.run_path(str(TOOLS / "install-workshop.py"))
PAYLOAD = b"reviewed client archive"


class InfinityIconsInstallTests(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.options = self.home / "options.txt"
        self.target = self.home / "resourcepacks" / ICONS["NAME"]

    def selections(self, path=None):
        return ICONS["read_options"]((path or self.options).read_bytes())[3]

    def test_checks_exact_digest_and_sidecar_filename(self):
        dist = self.home / "dist"
        dist.mkdir()
        archive = dist / ICONS["NAME"]
        archive.write_bytes(PAYLOAD)
        sidecar = archive.with_suffix(".zip.sha256")
        digest = sha256(PAYLOAD).hexdigest()
        sidecar.write_text(f"{digest}  {archive.name}\n", "ascii")
        self.assertEqual(ICONS["load"](self.home), PAYLOAD)
        archive.write_bytes(b"other")
        with self.assertRaisesRegex(ValueError, "differs"):
            ICONS["load"](self.home)
        sidecar.write_text(f"{digest}  other.zip\n", "ascii")
        with self.assertRaisesRegex(ValueError, "Invalid"):
            ICONS["load"](self.home)

    def test_preserves_selection_order_preferences_and_hardlinked_options(self):
        original = b'\xef\xbb\xbfresourcePacks:["vanilla","file/custom.zip"]\r\nsoundCategory_master:0.4\r\n'
        self.options.write_bytes(original)
        previous = self.home / "other-options.txt"
        previous.hardlink_to(self.options)
        self.assertTrue(ICONS["stage"](self.home, PAYLOAD))
        self.assertEqual(self.selections(), ["vanilla", ICONS["ENTRY"], "file/custom.zip"])
        self.assertTrue(self.options.read_bytes().endswith(b"soundCategory_master:0.4\r\n"))
        self.assertEqual(previous.read_bytes(), original)
        self.assertEqual(self.target.read_bytes(), PAYLOAD)
        self.assertFalse(ICONS["stage"](self.home, PAYLOAD))
        self.assertTrue(ICONS["stage"](self.home, PAYLOAD, remove=True))
        self.assertEqual(self.options.read_bytes(), original)
        self.assertFalse(self.target.exists())
        self.assertFalse(ICONS["stage"](self.home, PAYLOAD, remove=True))

    def test_refuses_unreviewed_archive_and_malformed_options(self):
        self.target.parent.mkdir()
        self.target.write_bytes(b"custom bytes under the reserved filename")
        self.options.write_bytes(b'soundCategory_master:0.5\n')
        for remove in (False, True):
            with self.subTest(remove=remove), self.assertRaisesRegex(ValueError, "Unexpected existing"):
                ICONS["stage"](self.home, PAYLOAD, remove=remove)
            self.assertEqual(self.options.read_bytes(), b'soundCategory_master:0.5\n')
        self.target.unlink()
        self.options.write_bytes(b'resourcePacks:[0]\n')
        with self.assertRaisesRegex(ValueError, "Invalid resourcePacks"):
            ICONS["stage"](self.home, PAYLOAD)
        self.assertFalse(self.target.exists())

    def test_rolls_back_new_pack_when_options_cannot_be_published(self):
        publish = ICONS["publish"]

        def fail_options(path, data, *, replace):
            if path == self.options:
                raise OSError("simulated write failure")
            publish(path, data, replace=replace)

        with patch.dict(ICONS["stage"].__globals__, publish=fail_options):
            with self.assertRaisesRegex(OSError, "simulated write failure"):
                ICONS["stage"](self.home, PAYLOAD)
        self.assertFalse(self.target.exists())
        self.assertFalse(self.options.exists())

    def test_workshop_publish_keeps_existing_preferences_and_user_packs(self):
        stage = self.home / "stage"
        client = stage / "client"
        client.mkdir(parents=True)
        home = self.home / "launcher"
        home.mkdir()
        prefs = home / "options.txt"
        prefs.write_bytes(b'soundCategory_master:0.4\nresourcePacks:["vanilla","file/custom.zip"]\n')
        (client / "options.txt").write_bytes(b'resourcePacks:["file/infinity-layers.zip"]\n')
        ICONS["stage"](client, PAYLOAD)
        WORKSHOP["publish"](stage, home, lambda: None)
        self.assertEqual(self.selections(prefs),
                         ["vanilla", ICONS["ENTRY"], "file/infinity-layers.zip", "file/custom.zip"])
        self.assertIn(b"soundCategory_master:0.4\n", prefs.read_bytes())
        self.assertEqual((home / "resourcepacks" / ICONS["NAME"]).read_bytes(), PAYLOAD)
