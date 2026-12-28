"""Replay the dedicated-server CPU guard trial without publishing player saves."""
from collections import Counter
from hashlib import sha256
import json
import unittest
from zipfile import ZipFile

from test_workshop_carry import DATA, component
from test_workshop_core_pair import (
    BASE, CAPTURES, JOB, ROOT, TESTS, block_data, capture, cell_stock, held_stock, wood_value,
)

REPORT = json.loads((TESTS / "workshop-cpu-guard.json").read_bytes())
PATCH = ROOT / "integrations/terminal/ae2-controls-guard.patch"


def read(stage):
    return capture("guard8-" + stage)


def occupied(record):
    inv = record["inventory"]
    return sum(bool(s.get("item")) for s in inv["hotbar"] + inv["main"])


def pick_damage(record):
    return record["inventory"]["hotbar"][0]["damage"]


class GuardReceipt(unittest.TestCase):
    def test_backport_and_item_balance(self):
        controls = json.loads((ROOT / "pack/outlands-controls.json").read_bytes())
        self.assertEqual(REPORT["source"], controls["version"])
        self.assertEqual(sha256(PATCH.read_bytes()).hexdigest(), REPORT["patch_sha256"])
        self.assertIn('+version = "' + REPORT["version"] + '"', PATCH.read_text())
        self.assertEqual(wood_value(REPORT["supplied"]), wood_value(REPORT["recovered"]))
        self.assertEqual(wood_value(REPORT["recovered"]), wood_value(REPORT["crafted"]))
        self.assertEqual(Counter(REPORT["start"]) + Counter(REPORT["crafted"]), REPORT["finish"])


@unittest.skipUnless(CAPTURES, "requires local Workshop CPU guard captures")
class GuardTrial(unittest.TestCase):
    def test_only_guard_source_and_build_metadata_changed(self):
        old = CAPTURES.parent / "ae2-v7.hmod"
        new = CAPTURES.parent / "ae2-v8.hmod"
        controls = json.loads((ROOT / "pack/outlands-controls.json").read_bytes())
        self.assertEqual(sha256(old.read_bytes()).hexdigest(), controls["sha256"])
        self.assertEqual(sha256(new.read_bytes()).hexdigest(), REPORT["sha256"])
        with ZipFile(old) as prior, ZipFile(new) as candidate:
            self.assertEqual(set(prior.namelist()), set(candidate.namelist()))
            changed = {k for k in prior.namelist() if prior.read(k) != candidate.read(k)}
        self.assertEqual(changed, {"Cargo.lock", "Cargo.toml", "horizon-mod.toml", "uses.json",
                                   "mod.wasm", "src/autocrafting.rs", "src/lib.rs"})

    def denied(self, record, slots):
        result = record["extra"]["result"]
        self.assertEqual(occupied(record), slots)
        self.assertGreater(result["ticks"], 0)
        self.assertEqual(result["block_before"], result["block"])
        self.assertIn("busy=true", result["block"])
        self.assertEqual((result["picked_up"], result["drops"], record["ground"]), ({}, {}, []))
        self.assertNotIn(BASE, record["inventory"]["counts"])

    def test_paused_job_survives_four_refusals(self):
        before = read("paused")
        job = block_data(before["cpu"])[JOB]
        self.assertEqual((job["paused"], job["sequence"]), (1, REPORT["paused_sequence"]))
        self.assertEqual(held_stock(job["inventory"]), REPORT["recovered"])
        for label in ("denied", "bare", "rule", "creative"):
            with self.subTest(label=label):
                record = read(label)
                self.denied(record, 36 if label == "denied" else 35)
                self.assertEqual(record["extra"]["gamemode"], "creative" if label == "creative" else "survival")
                self.assertTrue(record["extra"]["gamerule"].endswith("false" if label == "rule" else "true"))
                self.assertEqual(record["extra"]["result"]["held"] is None, label == "bare")
                self.assertEqual(record["cpu"], before["cpu"])
                self.assertEqual(pick_damage(record), pick_damage(before))
                self.assertEqual(cell_stock(block_data(record["drive"])), {})

    def test_one_free_slot_takes_the_whole_job_once(self):
        before, allowed, returned = map(read, ("bare", "allowed", "returned"))
        self.assertEqual((occupied(before), occupied(allowed), occupied(returned)), (35, 36, 35))
        self.assertEqual(allowed["extra"]["result"]["picked_up"], {BASE: 1})
        self.assertEqual(allowed["extra"]["block"], "minecraft:air")
        self.assertEqual(allowed["ground"], [])
        self.assertEqual(pick_damage(allowed), pick_damage(before) + 1)
        self.assertEqual(allowed["inventory"]["counts"][BASE], 1)
        stack, = [s for s in allowed["inventory"]["hotbar"] if s.get("item") == BASE]
        job = component(stack)[DATA][JOB]
        self.assertEqual((job["remaining"], job["tasks"], job["work"]), (0, [], []))
        self.assertEqual(job["sequence"], REPORT["paused_sequence"])
        self.assertEqual(held_stock(job["inventory"]), REPORT["recovered"])
        self.assertNotIn(BASE, returned["inventory"]["counts"])
        self.assertNotIn(JOB, block_data(returned["cpu"]))
        self.assertEqual(cell_stock(block_data(returned["drive"])), REPORT["recovered"])

    def test_idle_storage_still_drops_and_running_order_finishes(self):
        idle = read("idle")
        self.assertEqual(occupied(idle), 36)
        self.assertIn("busy=false", idle["extra"]["result"]["block_before"])
        self.assertEqual(idle["extra"]["result"]["drops"], {BASE: 1})
        entity, = idle["ground"]
        self.assertEqual((entity["item"]["item"], entity["item"]["count"]), (BASE, 1))
        start, refused, crafted = map(read, ("running", "running-denied", "crafted"))
        self.denied(refused, 36)
        for record in (start, refused):
            job = block_data(record["cpu"])[JOB]
            self.assertFalse(job.get("paused"))
            self.assertEqual(job["sequence"], REPORT["running_sequence"])
            self.assertEqual(pick_damage(record), pick_damage(idle))
        self.assertNotIn(JOB, block_data(crafted["cpu"]))
        self.assertEqual(cell_stock(block_data(crafted["drive"])), REPORT["crafted"])
        self.assertEqual(crafted["inventory"]["counts"]["minecraft:chest"], REPORT["start"]["chest"])

    def test_clean_save_and_restart(self):
        start, final, disk = map(read, ("start", "finished", "disk"))
        self.assertEqual(cell_stock(block_data(start["drive"])), REPORT["start"])
        self.assertEqual(final["inventory"]["counts"], start["inventory"]["counts"])
        self.assertNotIn(REPORT["temporary_filler"], final["inventory"]["counts"])
        self.assertEqual(final["ground"], [])
        self.assertIn("20.0 per second", final["extra"]["result"]["tick"])
        self.assertEqual(final["extra"]["gamemode"], "survival")
        self.assertTrue(final["extra"]["gamerule"].endswith("true"))
        self.assertEqual(cell_stock(block_data(final["drive"])), REPORT["finish"])
        self.assertNotIn(JOB, disk["406,220,299"])
        self.assertEqual(cell_stock(disk["405,220,299"]), REPORT["finish"])
        for pos in ("408,220,301", "408,221,301"):
            self.assertEqual(disk[pos]["Items"], [])
        for label in ("noise1-world", "noise1-back-world"):
            restored = capture(label)
            self.assertNotIn(JOB, block_data(restored["cpu"]))
            self.assertEqual(cell_stock(block_data(restored["drive"])), REPORT["finish"])
            self.assertIn("not marked", restored["forced"])
