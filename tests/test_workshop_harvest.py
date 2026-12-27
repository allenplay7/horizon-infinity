"""Replay the Workshop Inferium plots and simultaneous Survival harvests."""
from collections import Counter
from pathlib import Path
import unittest

from test_outlands_travel import EVIDENCE, TESTS, read

RUN = read(TESTS / "workshop-harvest.json")
CROP = "mysticalagriculture:inferium_crop"
RIPE = CROP + "[age=7]"
ESSENCE = "mysticalagriculture:inferium_essence"
SEEDS = "mysticalagriculture:inferium_seeds"


def snapshot(label):
    return read(Path(EVIDENCE) / "workshop-core-pair" / f"inferium-{label}.json")


class PlotTests(unittest.TestCase):
    def test_plain_and_essence_farmland(self):
        plots = RUN["harvest"]
        base = read(TESTS.parent / "pack/pack.lock.json")
        harvest = read(TESTS.parent / "pack/harvest.json")["packages"]
        self.assertEqual(RUN["mods"]["gearbox_veinminer"], base["gearbox_veinminer"]["version"])
        self.assertEqual(RUN["mods"]["mysticalagriculture"], harvest["mysticalagriculture"]["version"])
        for soil, plot in plots.items():
            self.assertEqual(plot["ripe"] + plot["young"], 25)
            self.assertEqual(plot["essence"], plot["ripe"])
            if soil == "inferium":
                self.assertGreater(plot["seeds"], 25)
            else:
                self.assertEqual(plot["seeds"], 25)


@unittest.skipUnless(EVIDENCE, "requires both Workshop guests' private field captures")
class HarvestTests(unittest.TestCase):
    def plot(self, views):
        a, b = views
        self.assertEqual(a, b)
        self.assertEqual(len(a), 25)
        return Counter(a)

    def test_sprints_and_recovered_dry_seeds(self):
        growth = RUN["growth"]
        for number, (soil, step) in enumerate([("dry", 0), ("inferium", 0), ("inferium", 1), ("ordinary", 0)], 1):
            shot = snapshot(number)
            self.assertEqual(shot["initial"], shot["final"])
            self.assertTrue(shot["initial"].endswith("to 3"))
            for key in ("speed", "post"):
                self.assertIn("running normally", shot[key])
                self.assertIn("20.0 per second", shot[key])
            ticks = int(shot["end"].split()[-2]) - int(shot["start"].split()[-2])
            self.assertGreaterEqual(ticks, growth[soil]["sprint_ticks"][step])
            before, after = self.plot(shot["before"]), self.plot(shot["after"])
            if soil == "dry":
                self.assertEqual(25 - before["minecraft:air"], growth[soil]["standing_before_sprint"])
                self.assertEqual(25 - after["minecraft:air"], growth[soil]["standing_after_sprint"])
            else:
                self.assertEqual(after[RIPE], growth[soil]["ripe"][step])
                self.assertTrue(all(s.startswith(CROP + "[age=") for s in before | after))
        dry = snapshot("dry")
        self.assertFalse(dry["after"])
        prior = sum(i["counts"].get(SEEDS, 0) for i in dry["pre"])
        total = sum(i["counts"].get(SEEDS, 0) for i in dry["post"])
        self.assertEqual(prior + dry["ground"][SEEDS], total)
        self.assertEqual(total, growth["dry"]["seeds_recovered"])

    def test_single_break_reaches_immature_neighbors_too(self):
        for label, soil in (("mine", "inferium"), ("plain", "ordinary"), ("mixed", "mixed"), ("east", "ordinary")):
            shot, recipe = snapshot(label), RUN["harvest"][soil]
            self.assertEqual(self.plot(shot["view"]), Counter({RIPE: recipe["ripe"], CROP + "[age=0]": recipe["young"]}))
            self.assertEqual(self.plot(shot["post"]), {"minecraft:air": 25})
            self.assertFalse(shot["ground"] or shot["drops"])
            gained = {ESSENCE: recipe["essence"], SEEDS: recipe["seeds"]}
            self.assertTrue(shot["reply"]["ok"])
            self.assertEqual(shot["reply"]["picked_up"], gained)
            self.assertEqual(Counter(shot["before"]["counts"]) + Counter(gained), shot["after"]["counts"])

    def test_four_pairs_of_overlapping_break_requests(self):
        record = RUN["simultaneous"]
        self.assertEqual(record["attempts"], 4)
        gained = Counter({ESSENCE: record["essence_per_attempt"], SEEDS: record["seeds_per_attempt"]})
        for i in range(1, record["attempts"] + 1):
            shot = snapshot(f"race{i}")
            self.assertEqual(self.plot(shot["pre"]), {RIPE: 25})
            self.assertEqual(self.plot(shot["post"]), {"minecraft:air": 25})
            self.assertFalse(shot["ground"] or shot["drops"])
            west, east = shot["clicks"]
            self.assertLess(max(west[0], east[0]), min(west[1], east[1]))
            self.assertEqual([c[2]["pos"] for c in (west, east)], [[412, 230, 306], [412, 230, 310]])
            for j, click in enumerate((west, east)):
                self.assertTrue(click[2]["ok"])
                delta = gained if j == 0 else Counter()
                self.assertEqual(click[2]["picked_up"], delta)
                self.assertEqual(Counter(shot["before"][j]["counts"]) + delta, shot["after"][j]["counts"])
