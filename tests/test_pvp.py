"""Read-only checks of the pinned Horizon PvP saved rule."""

import gzip
from io import StringIO
from pathlib import Path
import runpy
import struct
import tempfile
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
TOOL = runpy.run_path(str(ROOT / "tools/check-pvp.py"))
NBT = runpy.run_path(str(ROOT / "integrations/materials/test_horizon_chunks.py"))
compound, text = NBT["compound"], NBT["text"]


class PvpTests(unittest.TestCase):
    def setUp(self):
        self.world = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.path = self.world / TOOL["RULES_FILE"]
        self.path.parent.mkdir(parents=True)

    def save(self, *rules, data_version=5141):
        data = b"\x0a\0\0" + compound(
            (10, "data", compound(*rules)), (3, "DataVersion", struct.pack(">i", data_version)),
        )
        self.path.write_bytes(gzip.compress(data))

    def run_check(self, expected_status, message):
        with patch("sys.stdout", new_callable=StringIO) as output:
            self.assertEqual(TOOL["main"]([str(self.world)]), expected_status)
        self.assertIn(message, output.getvalue())
        self.assertNotIn(str(self.world), output.getvalue())

    def test_explicit_byte_values_and_legacy_key(self):
        for key in ("minecraft:pvp", "pvp"):
            for value, status, state in ((0, 0, "disabled"), (1, 1, "enabled"), (-1, 1, "enabled")):
                with self.subTest(key=key, value=value):
                    self.save((1, key, struct.pack(">b", value)))
                    original = self.path.read_bytes(), self.path.stat().st_mtime_ns
                    self.run_check(status, f"Saved global PvP is {state}.")
                    self.assertEqual((self.path.read_bytes(), self.path.stat().st_mtime_ns), original)

    def test_missing_file_or_rule_never_certifies_disabled(self):
        self.run_check(2, "game_rules.dat is absent. Horizon 0342a42 defaults to PvP enabled.")
        self.save((1, "other:private", b"\x00"))
        self.run_check(2, "The saved PvP rule is absent. Horizon 0342a42 defaults to PvP enabled.")

    def test_ambiguous_and_wrong_tag_types_fail_closed(self):
        for rules in (
            ((1, "minecraft:pvp", b"\x00"), (1, "pvp", b"\x01")),
            ((3, "minecraft:pvp", struct.pack(">i", 0)),),
            ((8, "minecraft:pvp", text("false")),),
        ):
            self.save(*rules)
            self.run_check(2, "Expected one saved PvP rule with an NBT byte value.")

    def test_unsupported_format_and_corrupt_files(self):
        self.save((1, "minecraft:pvp", b"\x00"), data_version=4000)
        self.run_check(2, "The saved gamerule format is unrecognized.")
        for contents in (b"bad gzip", gzip.compress(b"bad NBT")):
            self.path.write_bytes(contents)
            self.run_check(2, "game_rules.dat is unreadable or invalid.")


if __name__ == "__main__":
    unittest.main()
