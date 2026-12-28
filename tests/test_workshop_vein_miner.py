"""One free slot, three units and a job that must follow the miner."""

from collections import Counter
from hashlib import sha256
import json
import unittest
from zipfile import ZipFile

from test_workshop_carry import DATA, component
from test_workshop_core_pair import CAPTURES, JOB, ROOT, TESTS, UNIT, cell_stock, held_stock, wood_value
from test_workshop_cpu_plain import REPORT as FIRST, WOOL, data, sample


REPORT = json.loads((TESTS / "workshop-vein-miner.json").read_bytes())
PATCH = ROOT / "integrations/veinminer/crafting-job.patch"
NOTICE = json.loads((TESTS / "workshop-cpu-notice.json").read_bytes())


def inventory(frame, role="west"):
    return frame["players"][role]["inventory"]


def stacks(frame):
    player = inventory(frame)
    return [stack for stack in player["hotbar"] + player["main"] if stack.get("item")]


class VeinMinerReceipt(unittest.TestCase):
    def test_linked_trials_and_patch(self):
        self.assertEqual(REPORT["ae2"], NOTICE["sha256"])
        self.assertEqual(sha256(PATCH.read_bytes()).hexdigest(), REPORT["patch_sha256"])
        self.assertEqual(wood_value(REPORT["start"]), wood_value(FIRST["drive_loaded"]))
        self.assertEqual(wood_value(REPORT["start"]), wood_value(REPORT["crafted"]))
        self.assertEqual(Counter(FIRST["drive_start"]) + Counter(REPORT["crafted"]), REPORT["finish"])


@unittest.skipUnless(CAPTURES, "requires private two-player Workshop Vein Miner captures")
class VeinMinerFixture(unittest.TestCase):
    def test_changes_only_the_drop_hook_and_build_files(self):
        path = CAPTURES.parent / "vein1.hmod"
        self.assertEqual(sha256(path.read_bytes()).hexdigest(), REPORT["sha256"])
        base = CAPTURES / "west/Workshop/server/horizon-mods/gearbox_veinminer-0.1.3.hmod"
        self.assertEqual(sha256(base.read_bytes()).hexdigest(), REPORT["original"])
        with ZipFile(base) as old, ZipFile(path) as new:
            self.assertEqual(set(old.namelist()), set(new.namelist()))
            self.assertEqual({n for n in new.namelist() if new.read(n) != old.read(n)} - {"uses.json"},
                             {"mod.wasm", "horizon-mod.toml", "Cargo.toml", "Cargo.lock", "src/lib.rs"})
            self.assertEqual(old.read("LICENSE"), (PATCH.parent / "LICENSE").read_bytes())

    def check_break(self, key, run):
        before, after = sample(key + "-before"), sample(key + "-after")
        self.assertEqual(len(stacks(before)), 35)
        self.assertIn("Backquote", before["result"]["keys"])
        self.assertEqual(before["result"]["target"]["block"]["pos"], FIRST["members"]["corner"])
        self.assertEqual(after["result"]["mine"]["pos"], FIRST["members"]["corner"])
        self.assertTrue(any("Shapeless broke 3 of 3 planned blocks" in s for s in after["result"]["logs"]))
        self.assertEqual(inventory(after)["hotbar"][0]["damage"] - inventory(before)["hotbar"][0]["damage"], 3)
        job = data(before, "plain")[JOB]
        self.assertEqual((job["sequence"], job["remaining"], job["paused"]), (run["sequence"], 8, 1))
        self.assertEqual(held_stock(job["inventory"]), run["held"])
        self.assertEqual(wood_value(run["held"]), wood_value(REPORT["start"]))
        for name in ("plain", "corner", "top"):
            self.assertEqual(after["blocks"][name], ["minecraft:air"] * 2)
        self.assertEqual(inventory(before, "east"), inventory(after, "east"))
        self.assertEqual(cell_stock(data(after, "drive")), {})
        return after

    def check_payload(self, stack, run):
        self.assertEqual((stack["item"], stack["count"]), (UNIT, 1))
        payload = component(stack)[DATA]
        self.assertEqual(payload["id"], UNIT)
        job = payload[JOB]
        self.assertEqual(job["sequence"], run["sequence"])
        self.assertEqual((job["remaining"], job["tasks"], job["work"]), (0, [], []))
        self.assertEqual(held_stock(job["inventory"]), run["held"])

    def test_loaded_unit_gets_last_slot_before_ordinary_stack(self):
        start = sample("fixed-start")
        self.assertTrue(all("ON  (server default)" in s for s in start["result"].values()))
        self.assertEqual(cell_stock(data(start, "drive")), NOTICE["vein"]["held_and_returned"])
        self.assertEqual(cell_stock(sample("restaged-disk")["data"]["drive"]), REPORT["start"])
        run = REPORT["automatic"]
        after = self.check_break("fixed", run)
        self.assertEqual(len(stacks(after)), 36)
        self.assertEqual(after["result"]["mine"]["picked_up"], {UNIT: run["miner_loaded"]})
        loaded, = [item for item in stacks(after) if item["item"] == UNIT]
        self.check_payload(loaded, run)
        for guest in after["players"].values():
            ordinary, = guest["ground"]["entities"]
            self.assertEqual(ordinary["item"], {"item": UNIT, "count": run["ordinary_on_ground"]})
        for stage in ("fixed-return", "fixed-restaged"):
            frame = sample(stage)
            self.assertEqual(cell_stock(data(frame, "drive")), run["held"])
            self.assertNotIn(JOB, data(frame, "plain"))
        self.assertFalse(sample("fixed-restaged")["players"]["west"]["ground"]["entities"])

    def test_pickup_off_preserves_the_miner_target(self):
        west, east = sample("manual-settings")
        self.assertIn("OFF (admin override)", west)
        self.assertIn("ON  (server default)", east)
        run = REPORT["manual"]
        after = self.check_break("manual", run)
        visitor, picked, returned = map(sample, ("manual-visitor", "manual-picked", "manual-return"))
        raw = visitor["result"]
        owner = raw["Owner"].split("entity data: ")[1]
        self.assertTrue(owner.startswith("[I;"))
        self.assertEqual(owner, raw["miner_id"].split("entity data: ")[1])
        self.assertTrue(raw["PickupDelay"].endswith("data: 0s"))
        entity, = visitor["players"]["east"]["ground"]["entities"]
        self.assertLess(entity["distance"], 0.1)
        self.check_payload(entity["item"], run)
        for frame in (after, visitor):
            for guest in frame["players"].values():
                drop, = guest["ground"]["entities"]
                self.assertEqual((drop["id"], drop["item"]), (entity["id"], entity["item"]))
        for frame in (visitor, picked, returned):
            self.assertEqual(inventory(frame, "east"), inventory(after, "east"))
        loaded, = [s for s in stacks(picked) if JOB in s.get("components", "")]
        self.check_payload(loaded, run)
        self.assertFalse(picked["players"]["west"]["ground"]["entities"])
        self.assertEqual(cell_stock(data(returned, "drive")), run["held"])
        self.assertTrue(all("ON  (server default)" in s for s in sample("cleared")))

    def test_no_residual_job_or_extra_output_on_disk(self):
        crafted, end = sample("crafted"), sample("end")
        self.assertEqual(cell_stock(data(crafted, "drive")), REPORT["crafted"])
        self.assertEqual(inventory(crafted)["counts"]["minecraft:chest"], FIRST["drive_start"]["chest"])
        self.assertEqual(inventory(end)["counts"], inventory(sample("start"))["counts"])
        self.assertEqual(inventory(end, "east"), inventory(sample("guests"), "east"))
        self.assertNotIn(WOOL, inventory(end)["counts"])
        self.assertEqual(cell_stock(data(end, "drive")), REPORT["finish"])
        self.assertIn("20.0 per second", end["result"]["tick"])
        self.assertIn("not marked", end["result"]["forced"])
        for player in end["players"].values():
            self.assertFalse(player["ground"]["entities"])
            self.assertEqual(player["server"]["decode_errors"], 0)
        disk = sample("end-disk")
        self.assertEqual(disk, sample("stock-disk"))
        for name in ("base", "top", "drive"):
            self.assertEqual(disk["data"][name], data(end, name))
            self.assertNotIn(JOB, disk["data"][name])
        for name in ("corner", "plain"):
            self.assertEqual(disk["blocks"][name], "minecraft:air")
