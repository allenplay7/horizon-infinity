"""Two detached AE2 units with separate orders in one Shapeless mining action."""

import json
import unittest

from test_workshop_carry import DATA, component
from test_workshop_core_pair import CAPTURES, JOB, TESTS, UNIT, block_data, cell_stock, held_stock, wood_value
from test_workshop_cpu_plain import data, sample as plain
from test_workshop_mining_pair import sample
from test_workshop_ore_baseline import AIR, pickup_enabled, players
from test_workshop_vein_miner import REPORT as VEINS, inventory, stacks


REPORT = json.loads((TESTS / "workshop-mining-jobs.json").read_bytes())
JOBS = REPORT["jobs"]


def trial(key):
    return sample("dual-" + key)


def payload(stack):
    return component(stack)[DATA][JOB]


class TwoJobReport(unittest.TestCase):
    def test_fixtures_and_recovery_totals(self):
        for job, key in zip(JOBS, ("automatic", "manual"), strict=True):
            self.assertEqual(job["held"], VEINS[key]["held"])
            self.assertEqual(job["sequence"], VEINS[key]["sequence"])
            self.assertEqual(wood_value(job["held"]), 64)
        wear = 0
        for key, row in REPORT["runs"].items():
            with self.subTest(run=key):
                auto, gaps, broken, carried, dropped, start, end = row
                self.assertEqual(start, wear)
                self.assertEqual(end - start, broken)
                self.assertEqual(broken, min(gaps, 2) if auto else 2)
                self.assertEqual(carried + dropped, broken)
                if auto:
                    self.assertEqual(dropped, 0)
                wear = end


@unittest.skipUnless(CAPTURES, "requires the paired Workshop CPU captures")
class TwoJobReplay(unittest.TestCase):
    def check_job(self, job, paused=False):
        spec, = [v for v in JOBS if v["sequence"] == job["sequence"]]
        self.assertEqual(held_stock(job["inventory"]), spec["held"])
        self.assertEqual(job["output"], "minecraft:chest|0|0|")
        if paused:
            self.assertEqual((job["remaining"], job["paused"]), (8, 1))
        else:
            self.assertEqual((job["remaining"], job["tasks"], job["work"]), (0, [], []))
        return job["sequence"]

    def check_stacks(self, frame, expected):
        carried = [s for s in stacks(frame) if s["item"] == UNIT]
        west, east = players(frame)
        drops = west["ground"]["entities"]
        self.assertEqual({e["id"]: e["item"] for e in drops},
                         {e["id"]: e["item"] for e in east["ground"]["entities"]})
        seq = []
        for stack in carried + [e["item"] for e in drops]:
            self.assertEqual((stack["item"], stack["count"]), (UNIT, 1))
            seq.append(self.check_job(payload(stack)))
        self.assertCountEqual(seq, [s["sequence"] for s in JOBS[:expected]])
        return len(carried), len(drops)

    def test_break_and_account_for_every_job(self):
        for label, row in REPORT["runs"].items():
            with self.subTest(run=label):
                auto, gaps, broken, carried, dropped, start, end = row
                before, after = trial(label + "-before"), trial(label + "-after")
                self.assertEqual(36 - len(stacks(before)), gaps)
                self.assertEqual([pickup_enabled(v) for v in before["pickup"]], [auto, True])
                self.assertIn("Backquote", before["keys"])
                self.assertEqual(before["target"]["block"]["pos"], REPORT["positions"][0])
                for i, (pos, src) in enumerate(zip(REPORT["positions"], REPORT["sources"], strict=True)):
                    block = block_data(before["data"][i])
                    self.assertEqual([block[k] for k in "xyz"], pos)
                    self.assertEqual(block[JOB], data(plain(src), "plain")[JOB])
                    self.check_job(block[JOB], paused=True)
                self.assertEqual(inventory(after, "east"), inventory(before, "east"))
                for frame, damage in ((before, start), (after, end)):
                    self.assertEqual(inventory(frame)["held"].get("damage", 0), damage)
                    self.assertEqual(cell_stock(block_data(frame["drive"])), REPORT["drive"])
                    for machine in ("main", "top"):
                        self.assertNotIn(JOB, block_data(frame[machine]))
                self.assertIn(f"Shapeless broke {broken} of 2 planned blocks", "".join(after["logs"]))
                self.assertEqual(after["blocks"][:broken], [[AIR, AIR]] * broken)
                self.assertEqual(self.check_stacks(after, broken), (carried, dropped))
                if broken == 1:
                    self.assertEqual(after["data"][1], before["data"][1])
                    notice = "Free an inventory slot before mining a CPU with a crafting job."
                    west, east = players(after)
                    self.assertIn(notice, west["server"]["chat"])
                    self.assertNotIn(notice, east["server"]["chat"])

    def test_visitor_stood_on_each_targeted_drop(self):
        for stage, total in (("off", 1), ("far", 2)):
            observed = set()
            for i in range(total):
                frame = trial(f"{stage}-visitor{i}")
                block = block_data(frame["item"].replace("entity data:", "block data:"))
                owner = json.loads("[" + frame["uuid"].split("[I; ", 1)[1])
                self.assertEqual(block["Owner"], owner)
                self.assertEqual(block["PickupDelay"], 0)
                east = players(frame)[1]
                drop, = [e for e in east["ground"]["entities"] if e["id"] == frame["subject"]]
                self.assertLess(drop["distance"], 0.1)
                self.assertEqual(block["Item"]["components"][DATA][JOB], payload(drop["item"]))
                observed.add(drop["id"])
                self.assertEqual(inventory(frame, "east"), inventory(trial(stage + "-before"), "east"))
                self.assertEqual(self.check_stacks(frame, 2), (2 - total, total))
            self.assertEqual(len(observed), total)
            self.assertEqual(self.check_stacks(trial(stage + "-recovered"), 2), (2, 0))

    def test_replacement_kept_each_inventory_in_its_own_unit(self):
        for label in ("replaced", "auto-replaced", "off-replaced", "far-replaced"):
            frame = trial(label)
            for i, entry in enumerate(frame["data"]):
                job = block_data(entry)[JOB]
                self.assertEqual(self.check_job(job, paused=label == "replaced" and i == 1), JOBS[i]["sequence"])
            self.assertEqual(self.check_stacks(frame, 0), (0, 0))
