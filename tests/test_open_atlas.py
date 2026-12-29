import json
from pathlib import Path
import re
import runpy
import tempfile
import unittest
from unittest.mock import patch

TOOL = runpy.run_path(str(Path(__file__).resolve().parents[1] / "tools/open_atlas.py"))
CAMP = "infinity_expedition:camp_kit"
HARVEST = "infinity_expedition_harvest:pack_the_bench"
CAPSTONE = "infinity_workshop_capstone:beacon_core"


class OpenAtlasTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name).resolve()
        self.home = self.root / "game"
        self.template = self.root / "pack assets" / "atlas.html"
        self.template.parent.mkdir()
        self.template.write_text(
            '<html><head><title>Atlas</title></head><body><!-- LOCAL_SAVES --></body></html>',
            encoding="utf-8",
        )

    def world(self, name):
        world = self.home / "saves" / name
        advancements = world / "players/advancements"
        advancements.mkdir(parents=True)
        (world / "level.dat").touch()
        return advancements

    def test_distinguishes_worlds_and_players(self):
        first = self.world("Dunes")
        second = self.world("Forest")
        player = "12345678-abcd-1234-4321-123456789abc.json"
        contents = json.dumps({
            "DataVersion": 5000,
            CAMP: {"done": True},
            HARVEST: {"done": True},
            CAPSTONE: {"done": False},
            "minecraft:story/smelt_iron": {"done": True},
            "infinity_expedition:root": {"done": True},
        }).encode()
        (first / player).write_bytes(contents)
        (first / "guest.json").write_text('{"DataVersion": 5000}')
        (second / player).write_text(json.dumps({"DataVersion": 5000, CAPSTONE: {"done": True}}))
        (second / "unreadable.json").write_text("not JSON")
        self.assertEqual(list(TOOL["snapshots"](self.home)), [
            {"world": "Dunes", "player": "12345678…9abc", "completed": [CAMP, HARVEST]},
            {"world": "Dunes", "player": "guest", "completed": []},
            {"world": "Forest", "player": "12345678…9abc", "completed": [CAPSTONE]},
        ])
        self.assertEqual((first / player).read_bytes(), contents)

    def test_empty_and_oversized_files(self):
        self.assertEqual(list(TOOL["snapshots"](self.home)), [])
        folder = self.world("Fresh")
        with (folder / "oversized.json").open("wb") as file:
            file.write(b'{"DataVersion": 5000}')
            file.truncate(TOOL["MAX_SAVE_BYTES"] + 1)
        self.assertEqual(list(TOOL["snapshots"](self.home)), [])

    def test_ignores_redirected_save_directory(self):
        folder = self.world("Fresh")
        external = self.root / "external"
        external.mkdir()
        (external / "remote.json").write_text('{"DataVersion": 5000}')
        folder.rmdir()
        try:
            folder.symlink_to(external, target_is_directory=True)
        except OSError as error:
            self.skipTest(str(error))
        self.assertEqual(list(TOOL["snapshots"](self.home)), [])

    def test_safe_json_and_relative_assets(self):
        saved = [{"world": "</script><script>alert(1)</script>", "player": "a", "completed": [CAMP]}]
        page = TOOL["render"](self.template, saved)
        self.assertIn(self.template.parent.as_uri() + "/", page)
        entry = re.search(r'<script type="application/json" id="local-saves">(.*?)</script>', page)[1]
        self.assertEqual(json.loads(entry), saved)
        self.assertNotIn("<", entry)

    def test_no_browser_generates_empty_snapshot_locally(self):
        output = self.root / "local" / "atlas.html"
        main = TOOL["main"]
        with patch.dict(main.__globals__, {"ATLAS": self.template}), patch("webbrowser.open") as browser:
            self.assertEqual(main(["--home", str(self.home), "--output", str(output), "--no-browser"]), 0)
        browser.assert_not_called()
        self.assertIn('id="local-saves">[]</script>', output.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
