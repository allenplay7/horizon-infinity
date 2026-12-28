"""Concurrent ore ownership, Clumps, AutoPickup and saved Workshop state."""

from hashlib import sha256
import json
import re
import tomllib
import unittest
from zipfile import ZipFile

from test_workshop_core_pair import CAPTURES, ROOT, TESTS, block_data, capture, cell_stock
from test_workshop_mining_pair import (
    EMERALD, ORE_XP, PAIR, assert_pair_run, barrier_intervals, debug_awards, sample,
)
from test_workshop_ore_baseline import (
    AIR, DEEPSLATE, DIAMOND, ORE, ground_items, inventory_counts, ore_views, pickup_enabled, players, xp_totals,
)

REPORT = json.loads((TESTS / "workshop-mining-owners.json").read_bytes())
PATCH = ROOT / "integrations/autopickup/mining-pair.patch"
SILK = {ORE: 3, DEEPSLATE: 3}


def orb_state(line):
    """Identify a stationary tagged orb by UUID and the XP it can pay."""
    def field(pattern):
        return re.search(pattern, line)[1]

    if 'Tags: ["duo_fixture"]' not in line:
        raise ValueError("Missing tagged fixture orb")
    return field(r"UUID: (\[I;[^\]]+\])"), int(field(r"Value: (\d+)s")), int(field(r"Count: (\d+)"))


class MiningOwnerReport(unittest.TestCase):
    def test_build_and_settings(self):
        self.assertEqual(sha256(PATCH.read_bytes()).hexdigest(), REPORT["patch"])
        self.assertIn(f'+version = "{REPORT["autopickup"]["version"]}"', PATCH.read_text(encoding="utf8"))
        self.assertEqual(ORE_XP["veinminer"]["sha256"], REPORT["vein_miner"])
        lock = json.loads((ROOT / "pack/workshop-outlands.json").read_bytes())
        for side in ("client", "server"):
            self.assertEqual(lock[side]["clumps"], REPORT["clumps"])
            self.assertNotEqual(lock[side]["autopickup"], REPORT["autopickup"]["sha256"])

    def test_each_miner_gets_the_correct_item_and_xp(self):
        self.assertEqual(set(REPORT["runs"]), {
            "new-first", "new-second", "new-third", "new-fourth", "new-shared", "new-disabled", "new-silk",
        })
        self.assertEqual(set(REPORT["orbs"]), {"clumps", "protected", "manual"})
        totals = REPORT["start"]
        for name, row in REPORT["runs"].items():
            totals = [x + y for x, y in zip(totals, row["xp_gain"], strict=True)]
            with self.subTest(name=name):
                self.assertGreater(row["timing_ns"][1], 0)
                self.assertEqual(row["xp_gain"], [v[3] if v else 0 for v in row["debug"]])
                self.assertEqual(sum(row["wear"]), 12)
                if row["fixture"] == "shared":
                    self.assertEqual(sorted(row["wear"]), [0, 12])
                    expected = [{DIAMOND: 12} if n else {} for n in row["wear"]]
                else:
                    self.assertEqual(row["wear"], [6, 6])
                    expected = [SILK if row.get("enchantments") else {DIAMOND: 6}, {EMERALD: 6}]
                if not row.get("block_drops", True):
                    expected = [{}, {}]
                    self.assertEqual(row["xp_gain"], [0, 0])
                self.assertEqual(row["inventory_gain"], expected)

        for stage in ("protected", "manual"):
            totals = [x + y for x, y in zip(totals, REPORT["orbs"][stage]["xp_gain"], strict=True)]
        self.assertEqual(totals, REPORT["finish"])

    def test_ambient_xp_is_separate_only_with_the_fix_and_pickup_on(self):
        for name, row in REPORT["orbs"].items():
            with self.subTest(name=name):
                self.assertEqual(row["ore_xp"][0], 0)
                self.assertIn(row["ore_xp"][1], range(18, 43))
                mining = row["ore_xp"][1]
                paid = mining if row["auto_xp"] and name != "clumps" else 0
                self.assertEqual(row["ambient"], [62, 62 + mining - paid])
                self.assertEqual(row["xp_gain"], [62 + mining - paid, paid])


@unittest.skipUnless(CAPTURES, "requires the private two-miner Workshop captures")
class MiningOwnerCaptures(unittest.TestCase):
    def test_archives(self):
        path = CAPTURES.parent / "pickup2.hmod"
        self.assertEqual(sha256(path.read_bytes()).hexdigest(), REPORT["autopickup"]["sha256"])
        with ZipFile(path) as z:
            self.assertEqual(tomllib.loads(z.read("horizon-mod.toml").decode())["version"], REPORT["autopickup"]["version"])
        clumps = CAPTURES / "west/Workshop/server/horizon-mods/clumps.hmod"
        self.assertEqual(sha256(clumps.read_bytes()).hexdigest(), REPORT["clumps"])

    def test_item_ownership_and_debug_awards(self):
        for name, row in REPORT["runs"].items():
            with self.subTest(run=name):
                before, after = sample(name + "-before"), sample(name + "-after")
                assert_pair_run(self, before, after, row, ore_input=PAIR["fixtures"][row["fixture"]], drive=PAIR["drive"])

    def test_orb_identity_and_credits(self):
        for name, row in REPORT["orbs"].items():
            with self.subTest(run=name):
                before, after, settled = (sample(name + "-" + s) for s in ("before", "after", "settled"))
                self.assertGreater(barrier_intervals(after["outcomes"])[1], 0)
                self.assertEqual(before["xp"], settled["start"])
                old, new = (orb_state(settled[key]) for key in ("original", "recheck"))
                self.assertEqual(old[0], new[0])
                self.assertEqual(old[1:], (31, 2))
                self.assertEqual([v * count for _, v, count in (old, new)], row["ambient"])
                self.assertEqual(settled["remaining"], "No entity was found")
                self.assertEqual([view["entities"] for view in settled["orbs"]], [[], []])
                awards = debug_awards(before, after)
                self.assertEqual([guest[0].xp for guest in awards], row["ore_xp"])
                self.assertEqual([b - a for a, b in zip(xp_totals(before), xp_totals(settled))], row["xp_gain"])
                self.assertEqual([dict(a - b) for a, b in zip(inventory_counts(settled), inventory_counts(before))],
                                 [SILK, {EMERALD: 6}])
                if name != "clumps":
                    prefs = [next(v for v in lines if v.startswith("Block XP ")) for lines in settled["messages"]]
                    self.assertEqual([pickup_enabled(v) for v in prefs], [True, row["auto_xp"]])

    def test_restart_and_saved_world(self):
        original, first, start, end = (sample(key) for key in ("initial", "first-save", "new", "final"))
        self.assertEqual(xp_totals(first), xp_totals(start))
        self.assertEqual(list(xp_totals(start)), REPORT["start"])
        self.assertEqual(list(xp_totals(end)), REPORT["finish"])
        for frame in (first, start, end):
            self.assertEqual(cell_stock(block_data(frame["drive"])), PAIR["drive"])
            self.assertEqual(ore_views(frame), ((AIR,) * 12,) * 2)
            self.assertTrue(all("ON  (server default)" in line for line in frame["settings"]))
            for old, new in zip(players(original), players(frame), strict=True):
                self.assertEqual(old["inventory"], new["inventory"])
                self.assertEqual(old["state"]["player"]["position"], new["state"]["player"]["position"])
                self.assertEqual(new["server"]["decode_errors"], 0)
                self.assertFalse(ground_items(new))
        self.assertEqual(sample("disk"), capture("ore-final-disk"))
