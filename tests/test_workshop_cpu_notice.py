"""Replay the Workshop CPU chat notice trial and its remaining Vein Miner pickup gap."""

from collections import Counter
from hashlib import sha256
import json
import re
import unittest
from zipfile import ZipFile

from test_workshop_carry import DATA, component
from test_workshop_core_pair import BASE, CAPTURES, JOB, ROOT, TESTS, UNIT, cell_stock, held_stock, wood_value
from test_workshop_cpu_plain import MEMBERS, PAUSED, PICK, REPORT as PLAIN, WOOL, data, sample


REPORT = json.loads((TESTS / "workshop-cpu-notice.json").read_bytes())
PATCH = ROOT / "integrations/terminal/ae2-controls-notice.patch"
NOTICE = "Free an inventory slot before mining a CPU with a crafting job."
NOTICES, DIRECT, VEIN = (REPORT[k] for k in ("notice", "direct_recovery", "vein"))


def player(frame, number=0):
    return list(frame["players"].values())[number]


def stacks(guest):
    inv = guest["inventory"]
    return [item for item in inv["main"] + inv["hotbar"] if item.get("item")]


def counts(guest):
    return Counter(guest["inventory"]["counts"])


def pick_damage(guest):
    pick, = (item for item in stacks(guest) if item["item"] == PICK)
    return pick["damage"]


def notices(lines):
    return sum(line.endswith(NOTICE) for line in lines)


def clock(frame):
    return int(re.fullmatch(r"The game time is (\d+) tick\(s\)", frame["time"])[1])


class NoticeReceiptTests(unittest.TestCase):
    def test_patch_pin_and_per_player_cooldown(self):
        self.assertEqual(REPORT["source"], PLAIN["version"])
        self.assertEqual(sha256(PATCH.read_bytes()).hexdigest(), REPORT["patch_sha256"])
        patch = PATCH.read_text(encoding="utf-8")
        self.assertIn(f'+version = "{REPORT["version"]}"', patch)
        self.assertIn(f'slot.insert({NOTICES["cooldown_ticks"]})', patch)
        self.assertLess(NOTICES["rapid_attempt_start_gap_ticks"], NOTICES["cooldown_ticks"])
        self.assertEqual(NOTICES["miner_chat_counts"], [0, 1, 1, 2])
        self.assertEqual(NOTICES["other_guest_chat_counts"], [0] * 4)

    def test_both_held_inventories_cover_the_same_order(self):
        self.assertEqual(wood_value(PAUSED["held"]), wood_value(VEIN["held_and_returned"]))
        self.assertEqual(wood_value(VEIN["held_and_returned"]), wood_value({"chest": VEIN["chests_remaining"]}))
        self.assertEqual(VEIN["planned"], VEIN["broken"])
        self.assertEqual(VEIN["broken"], VEIN["miner_ordinary_units"] + VEIN["visitor_loaded_units"])


@unittest.skipUnless(CAPTURES, "requires private Workshop CPU notice captures")
class NoticeFixtureTests(unittest.TestCase):
    def assert_cancelled(self, job, sequence, stock):
        self.assertEqual(job["sequence"], sequence)
        self.assertEqual(held_stock(job["inventory"]), stock)
        self.assertEqual((job["remaining"], job.get("paused", 0), job["tasks"], job["work"]), (0, 0, [], []))

    def loaded_stack(self, items, sequence, stock):
        loaded, = (item for item in items if JOB in item.get("components", ""))
        self.assertEqual((loaded["item"], loaded["count"]), (UNIT, 1))
        saved = component(loaded)[DATA]
        self.assertEqual(saved["id"], UNIT)
        self.assert_cancelled(saved[JOB], sequence, stock)
        return saved[JOB]

    def test_archive_changes_are_limited_to_code_and_build_metadata(self):
        previous, candidate = (CAPTURES.parent / f"ae2-v{n}.hmod" for n in (9, 10))
        self.assertEqual(sha256(previous.read_bytes()).hexdigest(), PLAIN["sha256"])
        self.assertEqual(sha256(candidate.read_bytes()).hexdigest(), REPORT["sha256"])
        with ZipFile(previous) as old, ZipFile(candidate) as new:
            self.assertEqual(set(old.namelist()), set(new.namelist()))
            changed = {path for path in old.namelist() if old.read(path) != new.read(path)}
        self.assertEqual(changed, {"Cargo.lock", "Cargo.toml", "horizon-mod.toml", "mod.wasm", "uses.json",
                                   "src/autocrafting.rs", "src/lib.rs"})

    def test_private_notice_repeats_only_after_cooldown_and_the_job_stays_saved(self):
        disk, resume = map(sample, ("disk", "resume"))
        before, repeat, expired = map(sample, ("guests", "repeat", "expired"))
        self.assertEqual(player(resume)["inventory"], player(sample("denied"))["inventory"])
        first, second = repeat["result"]
        self.assertEqual(second["start"] - first["start"], NOTICES["rapid_attempt_start_gap_ticks"])
        self.assertGreater(clock(expired) - clock(repeat), NOTICES["cooldown_ticks"])
        observations = [[notices(player(before, i)["server"]["chat"]), notices(first["chat"][i]),
                         notices(second["chat"][i]), notices(player(expired, i)["server"]["chat"])] for i in range(2)]
        self.assertEqual(observations, [NOTICES["miner_chat_counts"], NOTICES["other_guest_chat_counts"]])
        for result in (first["mine"], second["mine"], expired["result"]):
            self.assertEqual(result["pos"], MEMBERS["plain"])
            self.assertGreater(result["ticks"], 0)
            self.assertEqual(result["block"], result["block_before"])
            self.assertEqual((result["picked_up"], result["drops"], result["on_ground"]), ({}, {}, []))
        for frame in (resume, before, repeat, expired):
            self.assertEqual(data(frame, "plain"), disk["data"]["plain"])
            self.assertEqual(data(frame, "drive"), disk["data"]["drive"])
            self.assertEqual(player(frame)["inventory"], player(resume)["inventory"])
            self.assertEqual(player(frame)["ground"]["entities"], [])
        for frame in (repeat, expired):
            self.assertEqual(player(frame, 1)["inventory"], player(before, 1)["inventory"])

    def test_one_free_slot_recovers_the_singleton_and_reforming_returns_stock(self):
        expired, gap, carried, waiting, returned = map(sample, ("expired", "gap", "carried", "waiting", "returned"))
        self.assertEqual(counts(player(expired)) - counts(player(gap)), {WOOL: DIRECT["removed_wool"]})
        self.assertEqual(data(gap, "plain"), data(expired, "plain"))
        self.assertEqual([len(stacks(player(frame))) for frame in (gap, carried)], [35, 36])
        self.assertEqual(pick_damage(player(carried)) - pick_damage(player(gap)), DIRECT["pick_wear"])
        self.assertEqual(carried["blocks"]["plain"], ["minecraft:air"] * 2)
        self.assertEqual(counts(player(carried)), counts(player(gap)) + Counter({UNIT: 1}))
        job = self.loaded_stack(stacks(player(carried)), PAUSED["sequence"], PAUSED["held"])
        self.assertEqual(data(waiting, "plain")[JOB], job)
        self.assertTrue(all("formed=false" in state for state in waiting["blocks"]["plain"]))
        self.assertEqual(cell_stock(data(waiting, "drive")), {})
        self.assertTrue(all("formed=true" in state for state in returned["blocks"]["plain"]))
        self.assertNotIn(JOB, data(returned, "plain"))
        self.assertEqual(cell_stock(data(returned, "drive")), PAUSED["held"])
        self.assertEqual(counts(player(returned)), counts(player(gap)) - Counter({BASE: 1}))
        self.assertEqual(counts(player(returned))[UNIT], DIRECT["ordinary_units_kept"])
        for i in range(2):
            self.assertEqual(player(carried, i)["ground"]["entities"], [])

    def test_secondary_mining_leaves_one_untargeted_loaded_unit_for_the_visitor(self):
        before, after, visitor, returned, restaged = map(sample, ("one-before", "one-after", "visitor", "visitor-return", "restaged"))
        self.assertEqual(len(stacks(player(before))), VEIN["occupied_before"])
        self.assertEqual(before["result"]["target"]["block"]["pos"], MEMBERS["corner"])
        paused = data(before, "plain")[JOB]
        sequence, stock = VEIN["job_sequence"], VEIN["held_and_returned"]
        self.assertEqual((paused["sequence"], paused["paused"], paused["remaining"], len(paused["work"])),
                         (sequence, 1, VEIN["chests_remaining"], VEIN["in_flight_before_break"]))
        self.assertEqual(held_stock(paused["inventory"]), stock)
        mine = after["result"]["mine"]
        self.assertEqual(mine["pos"], MEMBERS["corner"])
        logged = f'Shapeless broke {VEIN["broken"]} of {VEIN["planned"]} planned blocks'
        self.assertTrue(any(logged in line for line in after["result"]["logs"]))
        self.assertEqual(pick_damage(player(after)) - pick_damage(player(before)), VEIN["broken"])
        ordinary = VEIN["miner_ordinary_units"]
        self.assertEqual(mine["picked_up"], {UNIT: ordinary})
        self.assertEqual(counts(player(after)), counts(player(before)) + Counter({UNIT: ordinary}))
        self.assertTrue(all(JOB not in item.get("components", "") for item in stacks(player(after))))
        self.assertEqual(after["blocks"]["plain"], ["minecraft:air"] * 2)
        drops = [player(after, i)["ground"]["entities"] for i in range(2)]
        first, = drops[0]
        second, = drops[1]
        self.assertEqual((first["id"], first["item"]), (second["id"], second["item"]))
        loaded = self.loaded_stack([first["item"]], sequence, stock)
        self.assertEqual(visitor["result"]["Owner"], "Found no elements matching Owner")
        self.assertFalse(VEIN["pickup_target_present"])
        self.assertEqual(counts(player(visitor, 1)), counts(player(before, 1)) + Counter({UNIT: VEIN["visitor_loaded_units"]}))
        self.assertEqual(self.loaded_stack(stacks(player(visitor, 1)), sequence, stock), loaded)
        self.assertEqual(player(visitor)["inventory"], player(after)["inventory"])
        self.assertEqual(player(returned, 1)["inventory"], player(before, 1)["inventory"])
        self.assertEqual(cell_stock(data(visitor, "drive")), {})
        for frame in (returned, restaged):
            self.assertEqual(cell_stock(data(frame, "drive")), stock)
            self.assertNotIn(JOB, data(frame, "plain"))
            self.assertEqual(counts(player(frame))["minecraft:chest"], PLAIN["drive_start"]["chest"])
            self.assertTrue(all(not player(frame, i)["ground"]["entities"] for i in range(2)))
        for role in MEMBERS:
            self.assertTrue(all("formed=true" in state for state in restaged["blocks"][role]))
