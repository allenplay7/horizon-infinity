"""Read-only checks of the pinned Horizon PvP saved rule."""

import gzip
from io import StringIO
import json
import os
from pathlib import Path
import re
import runpy
import struct
import tempfile
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
TOOL = runpy.run_path(str(ROOT / "tools/check-pvp.py"))
NBT = runpy.run_path(str(ROOT / "integrations/materials/test_horizon_chunks.py"))
compound, text = NBT["compound"], NBT["text"]
COOP = json.loads((ROOT / "tests/outlands-coop.json").read_bytes())
QA = os.getenv("INFINITY_OUTLANDS_CPU_DIR")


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


@unittest.skipUnless(QA, "requires the private Workshop PvP captures")
class WorkshopPvpTests(unittest.TestCase):
    def console_health(self, response):
        _, separator, value = response.rpartition(" has the following entity data: ")
        self.assertTrue(separator and re.fullmatch(r"\d+(?:\.\d+)?f", value), "Expected server health as an NBT float")
        return float(value[:-1])

    def compare_offset(self, position, origin, expected):
        for coordinate, start, offset in zip(position, origin, expected, strict=True):
            self.assertAlmostEqual(coordinate - start, offset, places=3)

    def test_seven_iron_axe_cases_match_the_outlands_receipt(self):
        captures = sorted((Path(QA) / "workshop-core-pair").glob("coop-*.json"))
        expected = [
            {key: value for key, value in row.items() if key != "same_team_friendly_fire_disabled"}
            | {"test_team_members": 2 if row["same_team_friendly_fire_disabled"] else 0}
            for row in COOP["cases"]
        ]
        self.assertEqual(len(captures), len(expected))
        positions = COOP["positions_relative_to_attacker"]
        observed = []
        for path in captures:
            with self.subTest(case=path.stem.removeprefix("coop-")):
                case = json.loads(path.read_bytes())
                pvp = re.fullmatch(r"Game rule (?:minecraft:)?pvp is currently set to (true|false)", case["rule"])
                self.assertIsNotNone(pvp, "Expected the server's PvP query reply")
                self.assertEqual(case["regen"], "Game rule natural_health_regeneration is currently set to false")

                # The team list shows membership. The flag itself is not in these captures.
                membership = case["members"]
                team_members = 0
                if not membership.startswith("Unknown team "):
                    members = re.fullmatch(r"Team \[.+\] has (\d+) member\(s\): (.+)", membership)
                    self.assertIsNotNone(members, "Expected a team membership reply")
                    team_members = int(members[1])
                    self.assertEqual(len(set(members[2].split(", "))), team_members)

                self.assertEqual(case["target"]["kind"], "entity")
                target, attack = case["target"]["entity"], case["attack"]
                self.assertTrue(attack["ok"] and attack["hit"] and attack["alive"])
                self.assertEqual(attack["target"], target["id"])
                kind = {"minecraft:zombie": "zombie", "minecraft:player": "guest"}.get(target["type"])
                self.assertIsNotNone(kind, "Expected a zombie or guest as the chosen target")
                attacker, guest = case["positions"]
                self.compare_offset(target["pos"], attacker, positions["target"])
                self.compare_offset(guest, attacker, positions["adjacent_guest" if kind == "zombie" else "target"])

                enemy_health = None
                if kind == "zombie":
                    enemy_health = self.console_health(case["enemy"])
                    self.assertEqual(target["health"], 20.0)
                    self.assertEqual(attack["health_before"], target["health"])
                    self.assertAlmostEqual(attack["health"], enemy_health, places=5)
                else:
                    self.assertIsNone(case["enemy"])
                # The controller's player health can lag the server between teleport and attack.
                before = self.console_health(case["before"])
                after = self.console_health(case["other"])

                axe, held = case["axe"], case["held"]
                self.assertEqual((axe["item"], axe["count"], axe["max_damage"]), ("minecraft:iron_axe", 1, 250))
                self.assertEqual((axe.get("damage", 0), axe["durability_left"]), (0, axe["max_damage"]))
                self.assertEqual((held["item"], held["count"], held["max_damage"]),
                                 (axe["item"], axe["count"], axe["max_damage"]))
                wear = axe["durability_left"] - held["durability_left"]
                self.assertEqual(held.get("damage", 0), wear)
                observed.append({
                    "target": kind, "pvp": pvp[1] == "true", "test_team_members": team_members,
                    "guest_before": before, "guest_after": after, "zombie_after": enemy_health,
                    "durability_used": wear,
                })
        self.assertCountEqual(observed, expected)


if __name__ == "__main__":
    unittest.main()
