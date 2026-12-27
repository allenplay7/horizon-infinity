"""Conservation checks for a single-cell clearing quarry in Workshop."""
from pathlib import Path
import re
import unittest

from test_outlands_travel import EVIDENCE, TESTS, read

RUN = read(TESTS / "workshop-quarry.json")
STOCK = RUN["stock"]


def shot(name):
    return read(Path(EVIDENCE) / "workshop-core-pair" / ("quarry-" + name + ".json"))


def items(data, name="minecraft:book", field="barrel"):
    return sum(int(n) for n, item in re.findall(r'count: (\d+), Slot: \d+b, id: "([^"]+)"', data[field])
               if item == name)


class QuarryReport(unittest.TestCase):
    def test_builder_and_overflow(self):
        pin = read(TESTS.parent / "pack/automation.json")["packages"]["rftoolsbuilder"]
        self.assertEqual((pin["version"], pin["source_sha256"]), ("0.2.39", RUN["source_sha256"]))
        book = STOCK["bookshelf"]
        self.assertEqual(book["blocked"], book["reopened"])
        self.assertEqual(book["completed"], book["reopened"] + book["drops"])
        self.assertEqual(book["completed"] - book["before"] - book["drops"], 1)
        full, split = STOCK["exact_fit"], STOCK["split"]
        self.assertEqual(full["before"] + book["drops"], full["completed"])
        self.assertEqual(split["before"] + book["drops"], split["above"] + split["below"])


@unittest.skipUnless(EVIDENCE, "requires the private Workshop quarry fixtures")
class WorkshopQuarry(unittest.TestCase):
    def blocked(self, data):
        self.assertIn("0 quarried", data["builder"])
        self.assertIn("no room for the drops", data["builder"])
        self.assertIn("spent 0 FE", data["buffer"])
        self.assertIn("energy 10000/", data["buffer"])
        self.assertEqual(data["air"], "Test failed")

    def complete(self, data, spent):
        self.assertIn("1 quarried, scan complete", data["builder"])
        self.assertIn(f"spent {spent} FE", data["buffer"])
        self.assertIn(f"energy {10000 - spent}/", data["buffer"])
        self.assertEqual(data["air"], "Test passed")

    def test_blocked_output_and_reopen(self):
        book = STOCK["bookshelf"]
        for label in ("charged", "partial", "pre", "post"):
            data = shot(label)
            self.blocked(data)
            self.assertEqual(data["shelf"], "Test passed")
            self.assertEqual(items(data), book["reopened"])
        slot, = [v for v in shot("observed")["slots"] if v["slot"] == 300]
        self.assertEqual((slot["item"], slot["count"]), ("minecraft:book", book["blocked"]))
        result = shot("released")
        self.complete(result, book["spent_when_complete"])
        self.assertEqual(items(result), book["completed"])

    def test_exact_fit_and_two_barrels(self):
        one, two = shot("fits"), shot("split")
        for data in one, two:
            self.complete(data, STOCK["bookshelf"]["spent_when_complete"])
        self.assertEqual(items(one), STOCK["exact_fit"]["completed"])
        self.assertEqual(items(two), STOCK["split"]["above"])
        self.assertEqual(items(shot("extra-split"), field="lower"), STOCK["split"]["below"])

    def test_two_crop_outputs(self):
        crop = STOCK["crop"]
        for label, key in (("crop", "essence_first_observed"), ("cropfull", "essence_slot_full")):
            data = shot(label)
            self.blocked(data)
            self.assertEqual(shot("extra-" + label)["target"], "Test passed")
            self.assertEqual(items(data, "mysticalagriculture:diamond_essence"), crop[key])
            self.assertEqual(items(data, "mysticalagriculture:diamond_seeds"), 0)
        data = shot("open4")
        harvest = crop["unblocked_after_emptying"]
        self.complete(data, harvest["spent"])
        for item in ("diamond_seeds", "diamond_essence"):
            self.assertEqual(items(data, "mysticalagriculture:" + item), harvest[item])

    def test_repaired_quarry_preserves_every_partial_output(self):
        expected = RUN["repair"]["bookshelf"]
        for label in ("before", "15", "pre", "post"):
            data = shot("fixed-" + label)
            self.blocked(data)
            self.assertEqual(data["shelf"], "Test passed")
            self.assertEqual(items(data), expected["before"])
        data = shot("fixed-released")
        self.complete(data, expected["spent"])
        self.assertEqual(items(data), expected["completed"])
        for label, key, state in (("both-short", "two_short", "after_12_ticks"),
                                  ("both-filled", "two_fit", "completed")):
            above = shot("fixed-" + label)
            below = shot("extra-fixed-" + label)
            if key == "two_short":
                self.blocked(above)
                self.assertEqual(above["shelf"], "Test passed")
            else:
                self.complete(above, RUN["repair"][key]["spent"])
            self.assertEqual([items(above), items(below, field="lower")], RUN["repair"][key][state])
        for label in ("fits", "split"):
            data = shot("fixed-" + label)
            self.complete(data, expected["spent"])
            self.assertEqual(items(data), 64)
        self.assertEqual(items(shot("extra-fixed-split"), field="lower"), 2)

    def test_repaired_quarry_waits_for_both_crop_drops(self):
        for label in ("crop", "crop-160", "crop-done"):
            data = shot("fixed-" + label)
            if label == "crop-done":
                result = RUN["repair"]["crop"]["completed"]
                self.complete(data, result["spent"])
            else:
                result = RUN["repair"]["crop"]["after_160_ticks"]
                self.blocked(data)
                self.assertEqual(shot("extra-fixed-" + label)["target"], "Test passed")
            for item in ("diamond_essence", "diamond_seeds"):
                self.assertEqual(items(data, "mysticalagriculture:" + item), result[item])

    def test_guest_release_and_final_save(self):
        before = shot("guest-partial")
        after = shot("guest-live")
        for event, total, target in ((before, 63, "bookshelf"), (after, 66, "air")):
            self.assertEqual(event["target"]["block"], "minecraft:" + target)
            slots = event["screen"]["slots"]
            self.assertEqual(sum(v.get("count", 0) for v in slots
                                 if v["slot"] >= 300 and v.get("item") == "minecraft:book"), total)
        self.assertEqual(shot("initial")["inventory"], shot("home")["inventory"])
        disk = shot("disk")
        self.assertEqual(disk["target"], "minecraft:air")
        builder = disk["blocks"]["220"]
        self.assertEqual((builder["placed"], builder["done"], builder["energy"]), (1, 1, 8500))
        for y, total in (("221", 66), ("219", 64)):
            self.assertEqual(sum(item["count"] for item in disk["blocks"][y]["Items"]
                                 if item["id"] == "minecraft:book"), total)
