"""Check Workshop Core repair, two-guest mining and CPU topology captures."""

from collections import Counter
import json
import os
from pathlib import Path
import re
import runpy
import unittest

from test_outlands_break import cell_contents
from test_outlands_overflow import total
from test_workshop_return_pause import held_stock, short_key


TESTS = Path(__file__).resolve().parent
ROOT = TESTS.parent
REPORT = json.loads((TESTS / "workshop-core-pair.json").read_bytes())
FIXTURE = os.getenv("INFINITY_OUTLANDS_CPU_DIR")
CAPTURES = Path(FIXTURE) / "workshop-core-pair" if FIXTURE else None
REPAIR = REPORT["repair"]
CHARGER = REPORT["charger"]
CPU = REPORT["cpu"]
INVALID = CPU["invalid_shape"]
RECOVERY = CPU["recovery"]
JOB = "ae2_crafting_job"
BASE = "ae2:1k_crafting_storage"
UNIT = "ae2:crafting_unit"
RECIPES = {"minecraft:oak_planks", "minecraft:chest"}
WOOD_VALUE = {"oak_log": 4, "oak_planks": 1, "chest": 8}
SNBT = runpy.run_path(str(ROOT / "tools/test-waila-reconnect.py"))
NBT = runpy.run_path(str(ROOT / "integrations/materials/horizon_chunks.py"))["_NBT"]


def wood_value(stock):
    return sum(n * WOOD_VALUE[item] for item, n in stock.items())


def capture(name):
    return json.loads((CAPTURES / f"{name}.json").read_bytes())


def snbt_token(match):
    if match["array"] is not None:
        return json.dumps([int(value) for value in re.findall(r"[-+]?\d+", match["values"])])
    if match["number"] is not None:
        return match[0][:-1]
    return SNBT["check_snbt_token"](match)


def block_data(text):
    payload = text.split(" has the following block data: ", 1)[1]
    return json.loads(SNBT["SNBT_TOKENS"].sub(snbt_token, payload), object_pairs_hook=SNBT["unique_keys"])


def cell_stock(drive):
    cell, = cell_contents({"drive": drive}).values()
    return {short_key(key): count for key, count in cell.items()}


def pattern_recipe(encoded_key):
    item, _, _, components = encoded_key.split("|", 3)
    if item != "ae2:crafting_pattern":
        raise ValueError("Expected a crafting pattern in the job")
    raw = bytes.fromhex(components)
    # The item-key codec stores unnamed NBT. Insert the empty root name for the reader.
    data = NBT(raw[:1] + b"\0\0" + raw[1:]).root()
    return short_key(data["minecraft:custom_data"]["ae2_pattern"]["recipe"])


def inventory(snapshot):
    return [Counter(guest["inventory"]["counts"]) for guest in snapshot["players"]]


def screen_title(guest):
    return "".join(part["text"] for part in guest["screen"].get("title", []))


class WorkshopCorePairReceiptTests(unittest.TestCase):
    def test_reviewed_repair_and_drop_conservation(self):
        tool = runpy.run_path(str(ROOT / "tools/ae2-harvest.py"))
        pin = json.loads((ROOT / "pack/workshop-terminal.json").read_bytes())
        target = json.loads((ROOT / "pack/workshop.json").read_bytes())["target"]
        self.assertEqual((REPORT["game"], REPORT["nightly"]), (target["game"], target["horizon"][:7]))
        self.assertEqual((REPORT["ae2"], REPORT["jei"]), (pin["ae2"]["version"], pin["jei"]["version"]))
        self.assertEqual(REPAIR["core_sha256"], tool["SHA256"])
        self.assertEqual(REPAIR["changed_on_each_run"], [True, False])
        self.assertGreater(REPAIR["unchanged_source_files"], 0)
        self.assertEqual((REPAIR["client_packages"], REPAIR["server_packages"], REPAIR["world_zips"]), (119, 104, 13))
        self.assertEqual(Counter(CHARGER["returned"]), Counter({"ae2:charger": 1}) + Counter(CHARGER["loaded"]))
        self.assertCountEqual(CHARGER["wear_by_guest"], [0, 1])
        self.assertEqual((CHARGER["air_views"], CHARGER["ground_stacks"]), (2, 0))

    def test_cancellation_and_interruption_conserve_the_job_materials(self):
        start = CPU["storage_before"]
        self.assertEqual(start["oak_log"] * 4, CPU["order_chests"] * 8)
        self.assertEqual(CPU["storage_after_cancel"],
                         Counter({"chest": start["chest"]}) + Counter(CPU["retained_after_top_removed"]))
        self.assertEqual(wood_value(CPU["storage_after_cancel"]), wood_value(start))
        self.assertEqual(wood_value(INVALID["held"]), CPU["order_chests"] * 8)
        self.assertEqual(INVALID["remaining_chests"], CPU["order_chests"])
        self.assertEqual(INVALID["queued_crafts"], {"oak_planks": INVALID["held"]["oak_log"], "chest": CPU["order_chests"]})
        self.assertEqual((INVALID["in_flight"], INVALID["paused"], INVALID["formed"]), (1, False, False))
        self.assertEqual(wood_value(RECOVERY["held_after_side_removed"]), wood_value(INVALID["held"]))
        self.assertEqual(RECOVERY["storage_after_finish"], {"chest": start["chest"] + CPU["order_chests"]})
        self.assertEqual(wood_value(RECOVERY["storage_after_finish"]), wood_value(start))
        before, after = RECOVERY["mining_pick_damage_before_after"]
        self.assertEqual(after - before, 1)
        self.assertTrue(RECOVERY["automatic_resume"])
        self.assertEqual((RECOVERY["target_tps_until_done"], RECOVERY["target_tps_after_done"]), (60, 20))


@unittest.skipUnless(CAPTURES, "requires the private Workshop Core trial snapshots")
class WorkshopCorePairFixtureTests(unittest.TestCase):
    def assert_clear(self, sample):
        self.assertEqual(len(sample["players"]), 2)
        for guest in sample["players"]:
            self.assertEqual(guest["state"]["gamemode"], "survival")
            self.assertEqual(guest["items"]["entities"], [])

    def assert_overlapping(self, calls):
        self.assertEqual(len(calls), 2)
        self.assertLess(max(call[0] for call in calls), min(call[1] for call in calls))
        self.assertTrue(all(call[2]["ok"] for call in calls))

    def assert_job(self, cpu, expected, *, paused):
        self.assertEqual(cpu["id"], BASE)
        job = cpu[JOB]
        self.assertEqual(job["sequence"], cpu["ae2_sequence"])
        self.assertEqual(short_key(job["output"]), "chest")
        self.assertEqual(job["remaining"], CPU["order_chests"])
        self.assertEqual(bool(job.get("paused", 0)), paused)
        self.assertEqual(held_stock(job["inventory"]), expected)
        return job

    def assert_unformed(self, views):
        for role, block in (("base", BASE), ("top", UNIT), ("side", UNIT)):
            self.assertEqual(len(views[role]), 2)
            for view in views[role]:
                self.assertEqual(view.partition("[")[0], block)
                self.assertIn("formed=false", view)

    def test_repair_and_two_guest_charger_race(self):
        staged = capture("verified")
        for key in ("core_sha256", "client_packages", "server_packages", "world_zips"):
            self.assertEqual(staged[key], REPAIR[key])
        self.assertEqual(staged["repair_changed"], REPAIR["changed_on_each_run"])
        self.assertEqual(staged["source_files_unchanged"], REPAIR["unchanged_source_files"])
        loaded, broken = (capture(name) for name in ("loaded", "charger"))
        charger = block_data(loaded["extra"])
        self.assertEqual(charger["id"], "ae2:charger")
        self.assertEqual(charger["Items"], [{"Slot": 0, "id": next(iter(CHARGER["loaded"])), "count": 1}])
        self.assertEqual(charger["ae2:charger_item"], next(iter(CHARGER["loaded"])))
        self.assert_clear(broken)
        self.assertEqual(broken["extra"]["views"], ["minecraft:air"] * CHARGER["air_views"])
        calls = broken["extra"]["race"]
        self.assert_overlapping(calls)
        self.assertEqual(total(call[2]["picked_up"] for call in calls), CHARGER["returned"])
        for index, (original, winner, call, wear) in enumerate(zip(
                loaded["players"], broken["players"], calls, CHARGER["wear_by_guest"], strict=True)):
            with self.subTest(guest=index + 1):
                reply = call[2]
                self.assertEqual(reply["pos"], [charger[axis] for axis in "xyz"])
                self.assertEqual((reply["block_before"].partition("[")[0], reply["block"]),
                                 ("ae2:charger", "minecraft:air"))
                self.assertEqual((reply["drops"], reply["on_ground"], reply["items_left_on_ground"]), ({}, [], 0))
                self.assertEqual(original["inventory"]["held"]["item"], CHARGER["tool"])
                self.assertEqual(original["inventory"]["held"].get("damage", 0), 0)
                self.assertEqual(reply["held"], winner["inventory"]["held"])
                self.assertEqual(reply["held"]["item"], CHARGER["tool"])
                self.assertEqual(reply["held"].get("damage", 0), wear)
                self.assertEqual(inventory(broken)[index], inventory(loaded)[index] + Counter(reply["picked_up"]))

    def test_top_removed_while_paused_then_cancelled_once(self):
        initial, paused, removed, reopened, cancelled, settled = (capture(name) for name in
            ("initial", "paused", "removed", "reopened", "cancel", "settled"))
        self.assertEqual(cell_stock(block_data(initial["drive"])), CPU["storage_before"])
        before = block_data(paused["cpu"])
        self.assert_job(before, CPU["retained_after_top_removed"], paused=True)
        for sample in (removed, reopened):
            self.assertEqual(block_data(sample["cpu"]), before)
            self.assertEqual(cell_stock(block_data(sample["drive"])), {"chest": CPU["storage_before"]["chest"]})
        self.assertEqual(removed["extra"]["top"], ["minecraft:air"] * 2)
        self.assertTrue(all("formed=true" in view for view in removed["extra"]["base"]))
        self.assertEqual(removed["extra"]["result"]["picked_up"], {UNIT: 1})
        self.assertEqual(screen_title(removed["players"][1]), "1k Crafting Storage")
        self.assertEqual([screen_title(guest) for guest in reopened["players"]], ["1k Crafting Storage"] * 2)
        self.assert_overlapping(cancelled["extra"])
        for sample in (cancelled, settled):
            self.assert_clear(sample)
            after = block_data(sample["cpu"])
            self.assertNotIn(JOB, after)
            self.assertEqual(after["ae2_sequence"], before["ae2_sequence"])
            self.assertEqual(cell_stock(block_data(sample["drive"])), CPU["storage_after_cancel"])
            self.assertEqual(inventory(sample), inventory(removed))

    def test_unformed_cpu_freezes_the_new_order_and_exact_in_flight_work(self):
        ready, running, invalid, stalled = (capture(name) for name in ("reattached", "running", "invalid", "stalled"))
        self.assertEqual(inventory(ready)[0][UNIT], 0)
        self.assertEqual(cell_stock(block_data(ready["drive"])), CPU["storage_after_cancel"])
        self.assertEqual([state.partition("[")[0] for state in running["extra"]["top"]], [UNIT] * 2)
        self.assertTrue(all("formed=true" in state for part in ("base", "top") for state in running["extra"][part]))
        cpu, drive, provider, assembler = (block_data(invalid[key]) for key in ("cpu", "drive", "provider", "assembler"))
        job = self.assert_job(cpu, INVALID["held"], paused=INVALID["paused"])
        self.assertGreater(cpu["ae2_sequence"], block_data(ready["cpu"])["ae2_sequence"])
        self.assertEqual({pattern_recipe(row["key"]): row["count"] for row in job["tasks"]}, INVALID["queued_crafts"])
        self.assertEqual(len(job["work"]), INVALID["in_flight"])
        work, = job["work"]
        self.assertEqual(work["machine"], [assembler[axis] for axis in "xyz"])
        self.assertEqual(work["until"], assembler["ae2_crafting_until"])
        self.assertEqual(pattern_recipe(work["pattern"]), "oak_planks")
        self.assertEqual(cell_stock(drive), {"chest": CPU["storage_before"]["chest"]})
        self.assertEqual({slot["components"]["minecraft:custom_data"]["ae2_pattern"]["recipe"]
                          for slot in provider["Items"]}, RECIPES)
        for sample in (invalid, stalled):
            self.assert_clear(sample)
            self.assertEqual([block_data(sample[key]) for key in ("cpu", "drive", "provider", "assembler")],
                             [cpu, drive, provider, assembler])
            self.assert_unformed(sample["extra"])
            self.assertEqual(inventory(sample), inventory(running))
        disk = capture("disk-interrupted")
        for expected in (cpu, drive, provider, assembler):
            found, = [block for block in disk.values() if block["id"] == expected["id"]]
            self.assertEqual(found, expected)
        offsets = [[unit[axis] - cpu[axis] for axis in "xyz"] for unit in disk.values() if unit["id"] == UNIT]
        self.assertCountEqual(offsets, [[0, 1, 0], [1, 1, 0]])

        rejoined = capture("rejoined")
        self.assert_clear(rejoined)
        self.assert_unformed(rejoined["extra"])
        self.assertEqual(rejoined["extra"], capture("before")["extra"])
        self.assertEqual([block_data(rejoined[key]) for key in ("cpu", "drive", "provider", "assembler")],
                         [cpu, drive, provider, assembler])
        self.assertEqual([p["inventory"] for p in stalled["players"]], [p["inventory"] for p in rejoined["players"]])

    def test_mining_the_side_reforms_the_cpu_and_finishes_the_existing_order(self):
        reopened, repaired, done = (capture(name) for name in ("rejoined", "repaired", "done"))
        cpu = block_data(reopened["cpu"])
        restored = block_data(repaired["cpu"])
        self.assert_job(restored, RECOVERY["held_after_side_removed"], paused=False)
        self.assertEqual(restored["ae2_sequence"], cpu["ae2_sequence"])
        self.assertEqual(cell_stock(block_data(repaired["drive"])), {"chest": CPU["storage_before"]["chest"]})
        result = repaired["extra"]["result"]
        views = repaired["extra"]["views"]
        self.assertTrue(result["ok"])
        self.assertEqual((result["block_before"].partition("[")[0], result["block"]), (UNIT, "minecraft:air"))
        self.assertEqual((result["drops"], result["on_ground"], result["items_left_on_ground"]), ({}, [], 0))
        self.assertEqual(result["picked_up"], RECOVERY["side_pickup"])
        self.assertEqual(result["held"], repaired["players"][1]["inventory"]["held"])
        self.assertEqual(result["held"]["item"], CHARGER["tool"])
        self.assertEqual([sample["players"][1]["inventory"]["held"]["damage"] for sample in (reopened, repaired)],
                         RECOVERY["mining_pick_damage_before_after"])
        self.assertEqual(inventory(repaired), [inventory(reopened)[0],
                                               inventory(reopened)[1] + Counter(RECOVERY["side_pickup"])])
        self.assertEqual(views["side"], ["minecraft:air"] * 2)
        self.assertTrue(all("formed=true" in view for part in ("base", "top") for view in views[part]))
        disk = capture("disk-done")
        self.assert_clear(repaired)
        self.assert_clear(done)
        self.assertEqual([p["inventory"] for p in repaired["players"]], [p["inventory"] for p in done["players"]])
        self.assertEqual([p["state"]["player"]["xp"] for p in reopened["players"]],
                         [p["state"]["player"]["xp"] for p in done["players"]])
        final = block_data(done["cpu"])
        self.assertNotIn(JOB, final)
        self.assertEqual(final["ae2_sequence"], cpu["ae2_sequence"])
        self.assertEqual(cell_stock(block_data(done["drive"])), RECOVERY["storage_after_finish"])
        for key in ("cpu", "drive", "provider", "assembler"):
            expected = block_data(done[key])
            found, = [block for block in disk.values() if block["id"] == expected["id"]]
            self.assertEqual(found, expected)
        top, = [block for block in disk.values() if block["id"] == UNIT]
        self.assertEqual([top[axis] - final[axis] for axis in "xyz"], [0, 1, 0])


if __name__ == "__main__":
    unittest.main()
