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


def card_trial(name):
    return read(Path(EVIDENCE) / "workshop-core-pair" / ("silk-" + name + ".json"))


HOPPER = RUN["repair"]["hopper"]


class HopperReport(unittest.TestCase):
    def test_only_complete_shelves_add_three_books(self):
        totals = [sum(HOPPER[k]) for k in ("locked", "pull1", "pull2", "retry2", "retry3")]
        self.assertEqual(totals, [127, 127, 130, 130, 133])
        for key in ("pull1", "retry2"):
            self.assertEqual(128 - sum(HOPPER[key][:2]), 2)
        self.assertEqual(HOPPER["spent_per_shelf"], 2 * RUN["repair"]["bookshelf"]["spent"])


@unittest.skipUnless(EVIDENCE, "requires private Workshop card and hopper trials")
class WorkshopCards(unittest.TestCase):
    def check_scan(self, data, spent):
        self.assertIn(f"energy {10000 - spent}/", data["buffer"])
        self.assertIn(f"spent {spent} FE", data["buffer"])
        self.assertIn("1 quarried" if spent else "no room for the drops", data["status"])
        self.assertEqual(data["target"], "Test failed" if spent else "Test passed")
        self.assertEqual(data["air"], "Test passed" if spent else "Test failed")

    def test_silk_and_fortune(self):
        for mode in ("silk", "fortune"):
            result = RUN["repair"]["card_trials"][mode]
            before = card_trial(mode + "-full")
            after = card_trial(mode + "-free")
            self.check_scan(before, 0)
            self.check_scan(after, result["spent"])
            for data in (before, after):
                self.assertIn("quarry_clear_" + mode, data["raw"])
                self.assertEqual(items(data, "minecraft:" + result["drop"], "top"), 64)
                for field in ("top", "bottom"):
                    self.assertEqual(data[field].count("Slot:"), 27)
            # Freeing one stack space must yield the same full inventories again.
            for field in ("top", "bottom"):
                self.assertEqual(before[field], after[field])

    def test_hopper_and_chunk_unload(self):
        self.assertEqual(card_trial("unloaded")["loaded"], "Test failed")
        for label, stage, complete in (
            ("locked", "locked", False), ("pull1", "pull1", False),
            ("pull2", "pull2", True), ("settle", "pull2", True),
            ("relocked", "pull2", True), ("guest", "pull2", True),
            ("unload-before", "pull2", False), ("unload-after", "pull2", False),
            ("retry2", "retry2", False), ("retry3", "retry3", True), ("end", "retry3", True)
        ):
            data = card_trial(label)
            self.assertIn("quarry_clear_fortune", data["raw"])
            self.check_scan(data, HOPPER["spent_per_shelf"] if complete else 0)
            self.assertEqual([items(data, field=field) for field in HOPPER["order"]], HOPPER[stage], label)

    def test_guest_menus_and_saved_stock(self):
        disk = card_trial("disk")
        self.assertEqual(disk["target"]["block"], "minecraft:air")
        self.assertEqual(disk["lock"]["block"], "minecraft:redstone_block")
        self.assertEqual(disk["builder"]["entity"]["energy"], 7000)
        self.assertEqual(card_trial("guest-start")["inventory"], card_trial("guest-end")["inventory"])
        for i, field in enumerate(HOPPER["order"]):
            slots = card_trial("view-" + field)["slots"]
            self.assertEqual(sum(s["count"] for s in slots if s["slot"] >= 300
                                 and s.get("item") == "minecraft:book"), HOPPER["pull2"][i])
            self.assertEqual(sum(s["count"] for s in disk[field]["entity"]["Items"]
                                 if s["id"] == "minecraft:book"), HOPPER["retry3"][i])
        self.assertEqual(sum(s["count"] for s in card_trial("view-again")["slots"]
                             if s["slot"] >= 300 and s.get("item") == "minecraft:book"), 4)
