"""Check the scope of the Better End Island observation, including missing chunks."""
import json
import os
from pathlib import Path
import unittest
from unittest.mock import patch

import end_island


ROOT = Path(__file__).resolve().parents[2]
RECORD = json.loads((ROOT / "tests/workshop-end-island.json").read_bytes())


class EndIsland(unittest.TestCase):
    def test_marker_present_in_all_pinned_templates(self):
        pins = json.loads((ROOT / "pack/workshop-outlands.json").read_bytes())
        self.assertEqual(RECORD["sha256"], pins["server"]["betterendisland"])
        self.assertEqual(RECORD["sha256"], pins["client"]["betterendisland"])
        self.assertEqual(len(RECORD["template_bricks"]), 41)
        self.assertGreaterEqual(min(RECORD["template_bricks"].values()), 1)
        self.assertEqual(RECORD["solo"], RECORD["server"])
        self.assertEqual(RECORD["solo"], {"seed": 4242, "chunks": 81, "end_stone_bricks": 0})

    def test_incomplete_sample_cannot_prove_absence(self):
        with patch.object(end_island, "chunks", return_value=[]):
            with self.assertRaisesRegex(ValueError, "Missing 81"):
                end_island.central_end(Path("."))

    @unittest.skipUnless(os.environ.get("INFINITY_REACTOR_WORLD"), "local Workshop End samples")
    def test_actual_templates_and_both_saves(self):
        solo = Path(os.environ["INFINITY_REACTOR_WORLD"])
        stage = solo.parents[2]
        result = end_island.survey(stage / "client/horizon-mods/betterendisland.hmod",
                                   solo, stage / "server/InfinityTerrain")
        self.assertEqual(result, RECORD)
