import json
from pathlib import Path
import runpy
import tempfile
import unittest

TOOL = runpy.run_path(str(Path(__file__).resolve().parents[1] / "tools/open_atlas.py"))
FIRST = "12345678-abcd-1234-4321-123456789abc"
SECOND = "abcdef12-1234-4321-abcd-123456789def"


class AtlasLootrTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.home = Path(directory.name)
        self.world = self.home / "saves/Trail"
        players = self.world / "players"
        self.stats = players / "stats"
        self.stats.mkdir(parents=True)
        advancements = players / "advancements"
        advancements.mkdir()
        (self.world / "level.dat").touch()
        for player in (FIRST, SECOND):
            (advancements / f"{player}.json").write_text('{"DataVersion": 5000}')
        self.first_stats = self.stats / f"{FIRST}.json"

    def test_matching_counts_for_both_import_modes(self):
        self.first_stats.write_text('{"stats":{"minecraft:custom":{"lootr:looted":17}}}')
        (self.stats / f"{SECOND}.json").write_text('{"stats":{"minecraft:custom":{}}}')
        solo = list(TOOL["snapshots"](self.home))
        dedicated = TOOL["dedicated_snapshots"](self.world)
        for snapshots in (solo, dedicated):
            self.assertEqual([entry["claims"] for entry in snapshots], [17, 0])
            for player in (FIRST, SECOND):
                self.assertNotIn(player, json.dumps(snapshots))
        selected = TOOL["dedicated_snapshots"](self.world, SECOND)
        self.assertEqual([entry["claims"] for entry in selected], [0])

    def test_missing_invalid_and_oversized_stats_are_omitted(self):
        def assert_omitted():
            solo = list(TOOL["snapshots"](self.home))
            dedicated = TOOL["dedicated_snapshots"](self.world)
            for entry in solo + dedicated:
                self.assertNotIn("claims", entry)

        assert_omitted()
        for invalid in ('[]', '{}', '{"stats":{', '{"stats":{"minecraft:custom":[]}}'):
            with self.subTest(invalid=invalid):
                self.first_stats.write_text(invalid)
                assert_omitted()
        for invalid in (True, None, -1, 1.5, "10", 2_147_483_648):
            with self.subTest(count=invalid):
                self.first_stats.write_text(
                    json.dumps({"stats": {"minecraft:custom": {"lootr:looted": invalid}}})
                )
                assert_omitted()
        self.first_stats.write_text('{"stats":{}}')
        with self.first_stats.open("r+b") as file:
            file.truncate(TOOL["MAX_SAVE_BYTES"] + 1)
        assert_omitted()

    def test_redirected_stats_are_ignored(self):
        outside = self.home / "external"
        outside.mkdir()
        other_stats = outside / self.first_stats.name
        other_stats.write_text('{"stats":{"minecraft:custom":{"lootr:looted":103}}}')
        try:
            self.first_stats.symlink_to(other_stats)
        except OSError as error:
            self.skipTest(str(error))
        self.assertNotIn("claims", TOOL["dedicated_snapshots"](self.world, FIRST)[0])
        self.first_stats.unlink()
        self.stats.rmdir()
        self.stats.symlink_to(outside, target_is_directory=True)
        self.assertNotIn("claims", TOOL["dedicated_snapshots"](self.world, FIRST)[0])


if __name__ == "__main__":
    unittest.main()
