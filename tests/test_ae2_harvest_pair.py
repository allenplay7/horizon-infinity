"""Check two-guest AE2 harvesting against a sanitized receipt and offline captures."""

from collections import Counter
import json
import os
from pathlib import Path
import re
import runpy
import unittest

from test_outlands_overflow import client_slots, total


TESTS = Path(__file__).resolve().parent
REPORT = json.loads((TESTS / "ae2-harvest-pair.json").read_bytes())
FIXTURE = os.getenv("INFINITY_OUTLANDS_CPU_DIR")
SIDES = ("west", "east")
TRIALS = REPORT["trials"]
INSERTED = Counter(REPORT["inserted_each_charger"])
PAIR = Counter({"ae2:charger": 1}) + INSERTED
OVERFLOW = REPORT["overflow"]
CONTAINERS = OVERFLOW["containers_saved_and_reopened"]


def drops_for(block):
    return PAIR if block == "ae2:charger" else Counter({block: 1})


def capture(name):
    return json.loads((Path(FIXTURE) / f"toolrace-{name}.json").read_bytes())


def stacks(payload):
    rows = list(re.finditer(r'\{count: (\d+), Slot: (\d+)b, id: "([a-z0-9_:/.-]+)"\}', payload))
    if payload != "[" + ", ".join(row[0] for row in rows) + "]" or len({row[2] for row in rows}) != len(rows):
        raise ValueError("Unexpected item list in AE2 harvest capture")
    return total({row[3]: int(row[1])} for row in rows)


class Ae2HarvestPairReceiptTests(unittest.TestCase):
    def test_versions_and_exact_assignments(self):
        core = runpy.run_path(str(TESTS.parent / "tools/ae2-harvest.py"))
        cpu = json.loads((TESTS / "outlands-cpu.json").read_bytes())
        solo = json.loads((TESTS / "ae2-harvest.json").read_bytes())
        self.assertEqual(REPORT["infinity_core"], solo["infinity_core"])
        self.assertEqual(REPORT["infinity_core"]["sha256"], core["SHA256"])
        self.assertEqual(REPORT["nightly"], cpu["horizon"][:7])
        self.assertEqual(tuple(REPORT[key] for key in ("ae2", "jei")),
                         tuple(cpu["repeat"][key] for key in ("ae2", "jei")))
        self.assertEqual(REPORT["guests"], len(SIDES))
        self.assertCountEqual([trial["block"] for trial in TRIALS.values()], [*core["BLOCKS"], "ae2:charger"])
        self.assertEqual(Counter(trial["wear"] for trial in TRIALS.values()), REPORT["reopened_damage"])

    def test_one_physical_drop_per_target_and_exact_container_recovery(self):
        expected = total(drops_for(trial["block"]) for trial in TRIALS.values())
        picked_up = total(drops_for(trial["block"]) for trial in TRIALS.values() if trial["pickup"])
        self.assertEqual(picked_up + Counter(CONTAINERS["hopper"]), expected)
        self.assertEqual(CONTAINERS["hopper"], OVERFLOW["drop_report_each"])
        self.assertEqual(CONTAINERS["barrel"], PAIR)
        self.assertEqual(total(CONTAINERS.values()), total(REPORT["retrieved_each"] for _ in SIDES))
        self.assertEqual((REPORT["resulting_block"], REPORT["nearby_ground_entities_after_breaks"]),
                         ("minecraft:air", 0))


@unittest.skipUnless(FIXTURE, "requires the offline two-guest AE2 harvest captures")
class Ae2HarvestPairFixtureTests(unittest.TestCase):
    def assert_players_and_floor(self, sample):
        match = re.search(r"There are (\d+) of a max of \d+ players online", sample["players"])
        self.assertIsNotNone(match)
        self.assertEqual(int(match[1]), REPORT["guests"])
        for side in SIDES:
            self.assertEqual(sample["floor"][side]["radius"], REPORT["ground_scan_radius"])
            self.assertEqual(len(sample["floor"][side]["entities"]), REPORT["nearby_ground_entities_after_breaks"])

    def damage(self, held):
        tool = REPORT["tool"]
        self.assertEqual((held["item"], held["count"], held["max_damage"]), (tool["item"], 1, tool["max_damage"]))
        damage = held.get("damage", 0)
        self.assertEqual(held["durability_left"], tool["max_damage"] - damage)
        self.assertEqual(json.loads(held.get("components", "{}")), {"minecraft:damage": damage} if damage else {})
        return damage

    def assert_pickups(self, sample, side, expected):
        before, after = (Counter(sample[key][side]["counts"]) for key in ("before", "after"))
        self.assertEqual(after, before + expected)
        self.assertEqual(sample["breaks"][side]["picked_up"], expected)

    def test_simultaneous_breaks_and_full_inventory_drop_reports(self):
        previous = None
        for name, trial in TRIALS.items():
            sample = capture(name)
            full = name == "full"
            with self.subTest(trial=name):
                self.assert_players_and_floor(sample)
                if previous and not full:
                    self.assertEqual(sample["before"], previous)
                self.assertEqual(sample["block"]["west"]["pos"], sample["block"]["east"]["pos"])
                for side in SIDES:
                    block, reply, result = (sample[key][side] for key in ("block", "breaks", "result"))
                    self.assertTrue(reply["ok"] and block["loaded"] and result["loaded"])
                    self.assertEqual(reply["pos"], block["pos"])
                    self.assertEqual(result["pos"], block["pos"])
                    self.assertEqual((reply["block"], result["block"]), (REPORT["resulting_block"],) * 2)
                    self.assertEqual((block["block"], reply["block_before"]), (trial["block"], block["state"]))
                    if name == "accelerator":
                        self.assertIn("powered=true", block["state"])
                    before, after = (sample[key][side] for key in ("before", "after"))
                    self.assertEqual(self.damage(after["held"]),
                                     self.damage(before["held"]) + (side == trial["wear"]))
                    self.assertEqual(self.damage(reply["held"]), self.damage(after["held"]))
                    pickup = drops_for(trial["block"]) if side == trial["pickup"] else Counter()
                    self.assert_pickups(sample, side, pickup)
                    self.assertEqual((reply["on_ground"], reply["items_left_on_ground"]), ([], 0))
                    self.assertEqual(reply["drops"], OVERFLOW["drop_report_each"] if full else {})
                    if full:
                        for inv in (before, after):
                            slots = client_slots({"inventory": inv})
                            self.assertEqual(sum(slot.get("item") is not None for slot in slots.values()),
                                             OVERFLOW["occupied_slots_each"])
                        trimmed = Counter(before["counts"])
                        del trimmed["minecraft:stone"]
                        stored = PAIR if side == TRIALS["charger"]["pickup"] else Counter()
                        self.assertEqual(trimmed, Counter(previous[side]["counts"]) - stored)
                previous = sample["after"]

    def test_loaded_charger_and_restart_then_retrieval(self):
        loaded = (Path(FIXTURE) / "toolrace-loaded.txt").read_text()
        payload = loaded.split(" has the following block data: ", 1)[1]
        self.assertIn('id: "ae2:charger"', payload)
        self.assertIn('"ae2:charger_item": "ae2:certus_quartz_crystal"', payload)
        item_list = re.search(r"Items: (\[.*?\])", payload)
        self.assertIsNotNone(item_list)
        self.assertEqual(stacks(item_list[1]), INSERTED)
        saved, reopened, retrieved = (capture(name) for name in ("saved", "reopen", "retrieved"))
        self.assertEqual(capture("full")["after"], saved["inventory"])
        self.assertEqual(saved["inventory"], reopened["inventory"])
        for sample in (saved, reopened, retrieved):
            self.assert_players_and_floor(sample)
            for box, expected in CONTAINERS.items():
                contents = sample[box].split(" has the following block data: ", 1)[1]
                self.assertEqual(stacks(contents), {} if sample is retrieved else expected)
            for side in SIDES:
                state = sample["state"][side]
                self.assertEqual(state["gamemode"], "survival")
                self.assertEqual(state["player"]["xp"], saved["state"][side]["player"]["xp"])
                self.assertEqual(state["player"]["xp"]["total"], REPORT["xp_each"])
                self.assertEqual(self.damage(sample["inventory"][side]["held"]), REPORT["reopened_damage"][side])
        for side in SIDES:
            original = Counter(reopened["inventory"][side]["counts"])
            removed = Counter(REPORT["filler_removed_each"])
            self.assertLessEqual(removed, original)
            self.assertEqual(retrieved["inventory"][side]["counts"],
                             original - removed + Counter(REPORT["retrieved_each"]))


if __name__ == "__main__":
    unittest.main()
