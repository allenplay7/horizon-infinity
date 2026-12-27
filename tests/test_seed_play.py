"""Verify the optional Workshop build against two-player harvests."""
from collections import Counter
from pathlib import Path
import runpy
import unittest

from test_outlands_travel import EVIDENCE, TESTS, read

ROOT = TESTS.parent
LOCK = runpy.run_path(str(ROOT / "tools/workshop-update-lock.py"))
TRIAL = runpy.run_path(str(ROOT / "tools/check-trial.py"))
SEEDS = runpy.run_path(str(ROOT / "tools/workshop-seeds.py"))
MOD = SEEDS["MOD"]
PREFIX = MOD + ":"
REPORT = read(TESTS / "workshop-seeds.json")


class SeedProfileTests(unittest.TestCase):
    def test_seed_rules_bind_version_source_and_usage(self):
        _, pins = TRIAL["native_pins"](foundry_jei=True)
        select = TRIAL["seed_pins"]
        stock = {"native_sources": {MOD: SEEDS["STOCK"]}}
        new = {"native_sources": {MOD: SEEDS["CANDIDATE"]}}
        self.assertEqual(select(pins, stock, SEEDS), pins)
        expected = pins | {MOD: pins[MOD] | {"source_sha256": SEEDS["CANDIDATE"]}}
        self.assertEqual(select(pins, new, SEEDS), expected)
        with self.assertRaises(ValueError):
            select(pins, {"native_sources": {MOD: "0" * 64}}, SEEDS)
        with self.assertRaises(ValueError):
            select(expected, new, SEEDS)

    def test_update_lock_rejects_mixed_hashes(self):
        rows = LOCK["read"]("workshop-update-roles")
        baseline = LOCK["runtime"]()
        trial = LOCK["runtime"](atm_seeds=True)
        alternate = LOCK["seed_rows"](rows)
        self.assertEqual(alternate["packages"], rows["packages"])
        self.assertEqual(LOCK["verify"](alternate, trial)[MOD]["sha256"], SEEDS["CANDIDATE"])
        for bad, sources in ((rows, trial), (alternate, baseline)):
            with self.assertRaises(ValueError):
                LOCK["verify"](bad, sources)
        with self.assertRaises(ValueError):
            LOCK["seed_rows"](alternate)

    def test_bonus_essence_and_no_extra_seeds(self):
        self.assertEqual(REPORT["source_sha256"], SEEDS["CANDIDATE"])
        for crop in ("inferium", "stone"):
            sample = REPORT[crop]
            self.assertEqual(sample["plants"], sample["seeds"])
            self.assertGreaterEqual(sample["essence"], sample["plants"])
        self.assertGreater(REPORT["stone"]["essence"], REPORT["stone"]["plants"])


@unittest.skipUnless(EVIDENCE, "requires the Workshop seed plot captures")
class HarvestEvidenceTests(unittest.TestCase):
    def shot(self, label):
        return read(Path(EVIDENCE) / "workshop-core-pair" / f"seed-{label}.json")

    def test_growth_and_harvest_batch(self):
        growth = self.shot("accelerate")
        self.assertEqual(growth["initial"], growth["final"])
        for views, stage in [(growth["before"], 0), (growth["after"], 7)]:
            self.assertEqual(views, [[PREFIX + f"inferium_crop[age={stage}]"] * 25] * 2)
        for crop, labels in (("inferium", ["natural-1", "inferium-1", "inferium-2", "inferium-3", "east", "race"]),
                             ("stone", [f"stone-{n}" for n in range(1, 5)])):
            total = Counter()
            for label in labels:
                shot = self.shot(label)
                self.assertFalse(shot["ground"] or shot["drops"])
                self.assertEqual(shot["post"], [["minecraft:air"] * 25] * 2)
                self.assertEqual(shot.get("pre", shot.get("view")), [[PREFIX + crop + "_crop[age=7]"] * 25] * 2)
                if label == "race":
                    a, b = shot["clicks"]
                    self.assertLess(max(a[0], b[0]), min(a[1], b[1]))
                    before, after = [sum((Counter(x["counts"]) for x in shot[side]), Counter())
                                     for side in ("before", "after")]
                else:
                    before, after = [Counter(shot[side]["counts"]) for side in ("before", "after")]
                self.assertFalse(before - after)
                gain = after - before
                self.assertEqual(gain[PREFIX + crop + "_seeds"], 25)
                self.assertGreaterEqual(gain[PREFIX + crop + "_essence"], 25)
                total.update(gain)
            self.assertEqual(total, {PREFIX + crop + "_" + key: REPORT[crop][key] for key in ("seeds", "essence")})

    def test_guest_replant_and_host_restart(self):
        young = self.shot("young")
        planted = self.shot("replanted")
        self.assertEqual(planted, self.shot("reload"))
        for row in young["field"]:
            self.assertEqual(row.count("minecraft:air"), 1)
        self.assertTrue(all(i.startswith(PREFIX + "inferium_crop[") for row in planted["field"] for i in row))
        self.assertEqual(planted["soil"], [PREFIX + "inferium_farmland[moisture=7]"] * 2)
        self.assertEqual(Counter(young["players"][1]["counts"]),
                         Counter(planted["players"][1]["counts"]) + Counter({PREFIX + "inferium_seeds": 1}))
        clean = self.shot("clean")
        self.assertIn("random_tick_speed is currently set to 3", str(clean["rules"]))
        self.assertIn("20.0 per second", str(clean["rules"]))
