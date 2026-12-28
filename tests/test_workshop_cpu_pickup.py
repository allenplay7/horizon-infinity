"""Compare duplicate-free Workshop CPU recovery in two dedicated-server trials."""
from collections import Counter
from zipfile import ZipFile
import json
import unittest
from hashlib import sha256

from test_workshop_carry import DATA, component
from test_workshop_core_pair import (
    BASE, CAPTURES, JOB, ROOT, TESTS, block_data, capture, cell_stock, held_stock, wood_value,
)


REPORT = json.loads((TESTS / "workshop-cpu-pickup.json").read_bytes())
GUARD = json.loads((TESTS / "workshop-cpu-guard.json").read_bytes())
PATCH = ROOT / "integrations/terminal/ae2-controls-owner.patch"


class PickupReceipt(unittest.TestCase):
    def test_continuity(self):
        self.assertEqual(GUARD["finish"], REPORT["start"])
        self.assertEqual(GUARD["version"], REPORT["source"])
        self.assertEqual(sha256(PATCH.read_bytes()).hexdigest(), REPORT["patch_sha256"])
        for sign, name in (("-", "source"), ("+", "version")):
            self.assertIn(sign + 'version = "' + REPORT[name] + '"', PATCH.read_text())
        self.assertEqual(wood_value(REPORT["supplied"]), wood_value(REPORT["crafted"]))
        self.assertEqual(Counter(REPORT["start"]) + Counter(REPORT["crafted"]), REPORT["finish"])


def carried(inv):
    return [s for s in inv["main"] + inv["hotbar"] if s.get("item") == BASE]


def used(inv):
    return sum(bool(s.get("item")) for s in inv["main"] + inv["hotbar"])


def loose(record):
    # Each guest has its own view of the same entity.
    first, second = record["ground"]
    one, = first
    two, = second
    return one, two


@unittest.skipUnless(CAPTURES, "requires local two-guest Workshop captures")
class PickupTests(unittest.TestCase):
    def check_job(self, stack, before):
        self.assertEqual((stack["item"], stack["count"]), (BASE, 1))
        job = component(stack)[DATA][JOB]
        self.assertEqual(job["sequence"], before["sequence"])
        self.assertEqual((job["remaining"], job["tasks"], job["work"]), (0, [], []))
        self.assertEqual(held_stock(job["inventory"]), held_stock(before["inventory"]))
        self.assertEqual(wood_value(held_stock(job["inventory"])), wood_value({"oak_log": 16}))

    def check_drop(self, prefix):
        prior, blocked, dropped = [capture(prefix + "-" + stage)
                                   for stage in ("pair-start", "pair-denied", "loose")]
        settings = capture(prefix + "-pair-settings")
        self.assertIn("OFF (your setting)", settings["west"])
        self.assertIn("ON  (server default)", settings["east"])
        self.assertEqual((used(prior["west"]), used(blocked["west"]), used(dropped["west"])), (36, 36, 35))
        self.assertEqual(blocked["cpu"], prior["cpu"])
        self.assertEqual(blocked["west"]["counts"], prior["west"]["counts"])
        self.assertEqual(blocked["west"]["hotbar"][0]["damage"], prior["west"]["hotbar"][0]["damage"])
        self.assertEqual(blocked["result"]["drops"], {})
        self.assertGreater(blocked["result"]["ticks"], 0)
        self.assertEqual(blocked["ground"], [[], []])
        self.assertTrue(all("busy=true" in state for state in blocked["blocks"]["base"]))
        before = block_data(prior["cpu"])[JOB]
        self.assertEqual(before["paused"], 1)
        self.assertEqual(dropped["blocks"]["base"], ["minecraft:air"] * 2)
        self.assertEqual(dropped["result"]["drops"], {BASE: 1})
        self.assertEqual(dropped["result"]["picked_up"], {})
        for name in ("west", "east"):
            self.assertFalse(carried(dropped[name]))
        first, second = loose(dropped)
        self.assertEqual(first["id"], second["id"])
        self.assertEqual(first["item"], second["item"])
        self.check_job(first["item"], before)
        self.assertEqual(before["sequence"], REPORT["trials"][int(prefix == "owner")]["sequence"])
        return before

    def test_capacity_alone_allows_the_other_player_to_collect(self):
        job = self.check_drop("combo")
        picked = capture("combo-second-picked")
        self.assertFalse(carried(picked["west"]))
        self.assertEqual(picked["ground"], [[], []])
        stack, = carried(picked["east"])
        self.check_job(stack, job)
        returned = capture("combo-returned")
        self.assertEqual(cell_stock(block_data(returned["drive"])), {"oak_log": 16})
        self.assertNotIn(JOB, block_data(returned["cpu"]))
        self.assertFalse(carried(returned["west"]) or carried(returned["east"]))
        self.assertEqual(cell_stock(capture("combo-disk")["405,220,299"]), {"chest": 77, "oak_log": 16})

    def test_only_miner_can_pick_up_after_leaving_and_restart(self):
        job = self.check_drop("owner")
        matched = {"valid": True, "has_target": True, "match": True}
        saved = capture("owner-saved-target")
        self.assertEqual(saved["target_matches"], ["west"])
        self.assertTrue(saved["target_present"])
        self.assertEqual(saved["sequence"], job["sequence"])
        self.assertGreater(saved["age"], 0)
        self.assertEqual(saved["remaining"], 0)
        for stage in ("visitor", "waiting"):
            record = capture("owner-" + stage)
            first, second = loose(record)
            self.assertEqual(first["id"], second["id"])
            self.check_job(first["item"], job)
            self.assertFalse(carried(record["west"]) or carried(record["east"]))
            self.assertLess(used(record["east"]), 36)
            self.assertLess(abs(record["position"][1][0] - first["pos"][0]), 0.3)
            self.assertLess(abs(record["position"][1][2] - first["pos"][2]), 0.3)
        self.assertEqual(capture("owner-waiting")["result"], matched)
        for stage in ("absent", "restart"):
            record = capture("owner-" + stage)
            entity, = record["ground"]
            self.check_job(entity["item"], job)
            self.assertFalse(carried(record["inv"]))
            self.assertLess(used(record["inv"]), 36)
        self.assertIn("1 of a max of 2", capture("owner-restart")["online"])
        self.assertTrue(capture("owner-restart")["target"]["has_target"])
        self.assertEqual(capture("owner-rejoined")["result"], matched)
        miner = capture("owner-miner-picked")
        self.assertFalse(carried(miner["east"]))
        self.assertEqual(miner["ground"], [[], []])
        stack, = carried(miner["west"])
        self.check_job(stack, job)
        after = capture("owner-returned")
        self.assertEqual(cell_stock(block_data(after["drive"])), held_stock(job["inventory"]))
        self.assertNotIn(JOB, block_data(after["cpu"]))
        self.assertFalse(carried(after["west"]) or carried(after["east"]))


    def test_trial_archives_and_guest_sessions(self):
        versions = (CAPTURES.parent / "ae2-v8.hmod", CAPTURES.parent / "ae2-v9.hmod")
        for path, receipt in zip(versions, (GUARD, REPORT)):
            self.assertEqual(sha256(path.read_bytes()).hexdigest(), receipt["sha256"])
        with ZipFile(versions[0]) as old, ZipFile(versions[1]) as new:
            self.assertEqual(set(old.namelist()), set(new.namelist()))
            changed = {k for k in old.namelist() if old.read(k) != new.read(k)}
        self.assertEqual(changed, {"Cargo.lock", "Cargo.toml", "horizon-mod.toml", "uses.json",
                                   "mod.wasm", "src/autocrafting.rs", "src/lib.rs"})
        for trial, runs in (("combo", 1), ("owner", 2)):
            log = (CAPTURES / (trial + ".log")).read_bytes()
            self.assertNotIn(b"base_octave", log)
            self.assertEqual(log.count(b"joined the game"), 2 * runs)
            self.assertEqual(log.count(b"left the game"), 2 * runs)
            self.assertEqual(log.count(b"Saving worlds"), runs)
        for role, times in (("west", ["104121-961", "105323-751", "105933-718"]),
                            ("east", ["104439-428", "105523-778", "105844-540"])):
            for stamp in times:
                log = (CAPTURES / "logs" / f"{role}-20261228-{stamp}.err").read_bytes()
                self.assertIn(b"waila: the server answers", log)
                self.assertIn(b"Horizon: wasm mods loaded", log)
                self.assertNotIn(b"base_octave", log)

    def test_automatic_pickup_preserves_one_copy(self):
        before, mined, after = [capture("owner-auto-" + s) for s in ("before", "mined", "returned")]
        self.assertIn("ON  (server default)", before["result"]["setting"])
        job = block_data(before["cpu"])[JOB]
        self.assertEqual(job["sequence"], REPORT["trials"][2]["sequence"])
        self.assertEqual(job["paused"], 1)
        self.assertEqual(used(before["west"]), 35)
        self.assertEqual(mined["blocks"]["base"], ["minecraft:air"] * 2)
        self.assertEqual(mined["result"]["picked_up"], {BASE: 1})
        self.assertEqual(mined["result"]["drops"], {})
        self.assertEqual(mined["ground"], [[], []])
        self.assertFalse(carried(mined["east"]))
        stack, = carried(mined["west"])
        self.check_job(stack, job)
        self.assertFalse(carried(after["west"]) or carried(after["east"]))
        self.assertNotIn(JOB, block_data(after["cpu"]))
        self.assertEqual(cell_stock(block_data(after["drive"])), REPORT["supplied"])

    def test_recovered_materials_crafted_and_saved(self):
        crafted = capture("owner-crafted")
        self.assertEqual(cell_stock(block_data(crafted["drive"])), REPORT["crafted"])
        self.assertEqual(crafted["west"]["counts"]["minecraft:chest"], REPORT["start"]["chest"])
        final, disk, restored = [capture("owner-" + s) for s in ("finish", "disk", "rollback")]
        for guest in ("west", "east"):
            self.assertIn("ON  (server default)", final["result"][guest])
            for item in ("minecraft:blue_wool", "minecraft:chest", BASE):
                self.assertNotIn(item, final[guest]["counts"])
        self.assertEqual(final["ground"], [[], []])
        self.assertIn("not marked", restored["forced"])
        self.assertIn("20.0 per second", restored["tick"])
        for data in (final, restored):
            self.assertEqual(cell_stock(block_data(data["drive"])), REPORT["finish"])
            self.assertNotIn(JOB, block_data(data["cpu"]))
            self.assertEqual(block_data(data["cpu"])["id"], BASE)
        self.assertEqual(cell_stock(disk["405,220,299"]), REPORT["finish"])
        self.assertNotIn(JOB, disk["406,220,299"])

    def test_hoppers_collect_targeted_items_with_delay(self):
        def entity_value(line):
            self.assertIn(" has the following entity data: ", line)
            # Wrap scalar NBT so the parser sees the delimiter following a numeric suffix.
            payload = line.split(" has the following entity data: ", 1)[1]
            return block_data("value has the following block data: {v:" + payload + "}")["v"]

        original, _ = loose(capture("owner-loose"))
        for prefix in ("scoop-", "scoop-idle-"):
            before, after = [capture(prefix + s) for s in ("before", "after")]
            self.assertEqual(block_data(before["hopper"])["Items"], [])
            self.assertEqual(entity_value(before["cart"]), [])
            collected = (block_data(after["hopper"])["Items"], entity_value(after["cart"]))
            self.assertEqual(len(before["items"]), 2)
            for x, fields, items in zip((406, 411), before["items"], collected):
                owner, item, delay, pos = map(entity_value, fields)
                self.assertEqual(owner, [747, 220, 299, 9])  # Synthetic pickup target
                self.assertEqual(pos, [x + 0.5, 226.125, 296.5])
                self.assertEqual(delay, 300)
                expected = {"id": BASE, "count": 1}
                if prefix == "scoop-":
                    expected["components"] = component(original["item"])
                self.assertEqual(item, expected)
                self.assertEqual(items, [dict(expected, Slot=0)])
            self.assertEqual(after["items"], [["No entity was found"] * 4] * 2)

    def test_temporary_hopper_rig_removed_before_shutdown(self):
        clean, disk = capture("scoop-clean"), capture("scoop-disk")
        self.assertEqual(clean["items"] + [clean["cart"]], ["No entity was found"] * 3)
        self.assertEqual(clean["air"], ["Test passed"] * 8)
        self.assertIn("not marked", clean["forced"])
        self.assertIn("running normally", clean["tick"])
        self.assertEqual(disk["air"], ["minecraft:air"] * 8)
        self.assertEqual(cell_stock(disk["405,220,299"]), REPORT["finish"])
        self.assertNotIn(JOB, disk["406,220,299"])
        log = (CAPTURES / "scoop.log").read_bytes()
        self.assertNotIn(b"joined the game", log)
        self.assertEqual(log.count(b"Saving worlds"), 1)
