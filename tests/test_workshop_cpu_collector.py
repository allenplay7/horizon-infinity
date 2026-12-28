"""Check reviewed Workshop collector guard inputs and replay completed cases."""

from collections import Counter
from hashlib import file_digest, sha256
import json
import re
import tomllib
import unittest
from zipfile import ZipFile

from test_workshop_carry import DATA, component
from test_workshop_core_pair import (
    CAPTURES, JOB, ROOT, TESTS, UNIT, block_data, cell_stock, capture, held_stock, wood_value,
)
from test_workshop_cpu_notice import REPORT as NOTICE, stacks
from test_workshop_ore_baseline import (
    AIR, block_drops_enabled, ground_items, inventory_counts, ore_views, pickup_enabled, players, xp_totals,
)


REPORT = json.loads((TESTS / "workshop-cpu-collector.json").read_bytes())
ORE_XP = json.loads((TESTS / "workshop-ore-xp.json").read_bytes())
PATCH = ROOT / "integrations/terminal/ae2-controls-collector.patch"
TAGS = ("enabled", "secondary", "locked", "idle", "cart", "distant", "returned", "disabled")
PAUSED, CART, SAVED = (REPORT[key] for key in ("paused_job", "cart", "checkpoints"))
NO_BLOCK_ENTITY = "The target block is not a block entity"
NO_ENTITY = "No entity was found"
NOTICES = {
    "hopper": "Lock the hopper below before mining a CPU with a crafting job.",
    "cart": "Move or disable the hopper minecart before mining a CPU with a crafting job.",
}


def sample(stage):
    return capture("duo-collector-" + stage)


def mine_result(frame):
    result = frame["result"]
    return result.get("mine", result)


def notice_delta(before, after, message):
    """Count occurrences added to each guest's private chat history."""
    def count(guest):
        return sum(line.endswith(message) for line in guest["server"]["chat"])

    return tuple(count(new) - count(old) for old, new in zip(players(before), players(after), strict=True))


def pick_damage(guest):
    pick = guest["inventory"]["held"]
    if not pick or not pick["item"].endswith("_pickaxe"):
        raise ValueError("The miner was not holding a pickaxe in this capture")
    return pick.get("damage", 0)


def loaded_stacks(guest):
    """Return the captured carried stacks with a serialized crafting job."""
    return [item for item in stacks(guest) if JOB in item.get("components", "")]


def cart_data(text):
    return block_data(text.replace("following entity data", "following block data", 1))


def assert_return_waiting(test, stack, source_job):
    """Check the exact job carried by a mined, now cancelled CPU item."""
    test.assertEqual(stack["count"], 1)
    saved = component(stack)[DATA]
    test.assertEqual(saved["id"], stack["item"])
    job = saved[JOB]
    test.assertEqual(job["sequence"], source_job["sequence"])
    test.assertEqual(held_stock(job["inventory"]), held_stock(source_job["inventory"]))
    test.assertEqual((job["remaining"], job.get("paused", 0), job["tasks"], job["work"]), (0, 0, [], []))


def assert_case(test, before, after, expected):
    """Check one captured mining attempt and its expected collector behavior."""
    miner_before, observer_before = players(before)
    miner_after, observer_after = players(after)
    for guest in (miner_before, observer_before, miner_after, observer_after):
        test.assertEqual(guest["state"]["gamemode"], "survival")
        test.assertTrue(guest["server"]["joined"])
    target = REPORT["positions"][expected["target"]]
    result = mine_result(after)
    test.assertTrue(result["ok"])
    test.assertEqual(before["target"]["block"]["pos"], target)
    test.assertEqual(result["pos"], target)
    test.assertGreater(result["ticks"], 0)
    test.assertEqual(pick_damage(miner_after) - pick_damage(miner_before), expected["wear"])
    test.assertEqual(observer_after["inventory"], observer_before["inventory"])
    test.assertEqual(loaded_stacks(miner_before), [])
    test.assertEqual([pickup_enabled(line) for line in before["pickup"]], [expected.get("miner_pickup", True), True])
    test.assertTrue(block_drops_enabled(before))
    test.assertEqual(before["keys"], ["Backquote"] if expected.get("vein") else [])
    for frame in (before, after):
        test.assertEqual(xp_totals(frame), tuple(SAVED["xp"]))
        test.assertEqual(cell_stock(block_data(frame["drive"])), SAVED["drive"])
        test.assertEqual([ground_items(guest) for guest in players(frame)], [{}, {}])
    picked_up = Counter({UNIT: expected["picked_up"]}) if "picked_up" in expected else Counter()
    test.assertEqual(result["picked_up"], picked_up)
    test.assertEqual(inventory_counts(after)[0], inventory_counts(before)[0] + picked_up)
    test.assertEqual((result["drops"], result["on_ground"], result["items_left_on_ground"]), ({}, [], 0))
    for reason, message in NOTICES.items():
        test.assertEqual(notice_delta(before, after, message), (int(reason == expected["notice"]), 0))
    unit = block_data(before["cpu"])
    test.assertEqual(unit["id"], UNIT)
    test.assertEqual([unit[axis] for axis in "xyz"], REPORT["positions"]["cpu"])
    if expected.get("idle"):
        test.assertNotIn(JOB, unit)
    else:
        job = unit[JOB]
        test.assertEqual((job["sequence"], job["remaining"], job["paused"]), (PAUSED["sequence"], PAUSED["remaining"], 1))
        test.assertEqual(held_stock(job["inventory"]), PAUSED["held"])
    if expected["cpu"] == "unchanged":
        test.assertEqual(block_data(after["cpu"]), unit)
    else:
        test.assertEqual(expected["cpu"], "removed")
        test.assertEqual(after["cpu"], NO_BLOCK_ENTITY)
    expected_block = AIR if expected.get("picked_up") else result["block_before"]
    test.assertEqual(result["block"], expected_block)
    if expected["target"] == "side":
        test.assertEqual(block_data(before["side"])["id"], UNIT)
        test.assertNotIn(JOB, block_data(before["side"]))
        test.assertEqual(after["side"], NO_BLOCK_ENTITY)
    if "hopper_enabled" in expected:
        hopper = block_data(before["beneath"])
        test.assertEqual(hopper["id"], "minecraft:hopper")
        test.assertEqual(hopper["Items"], [])
        test.assertEqual(block_data(after["beneath"]), hopper)
        state = 'true' if expected["hopper_enabled"] else 'false'
        for frame in (before, after):
            test.assertEqual([view[2] for view in frame["ores"]], [f"minecraft:hopper[enabled={state},facing=down]"] * 2)
    if "cart" in expected:
        for frame in (before, after):
            cart = cart_data(frame["cart"])
            location = 'distant_x' if expected["cart"] == "distant" else 'near_x'
            test.assertEqual(round(cart["Pos"][0], 2), CART[location])
            test.assertEqual(cart["Pos"][1:], CART["rail_yz"])
            test.assertEqual(cart["Enabled"], int(expected["cart"] != "disabled"))
            test.assertEqual(cart["Items"], [])
    else:
        test.assertEqual((before["cart"], after["cart"]), (NO_ENTITY, NO_ENTITY))
    if expected.get("recovered_job"):
        candidate, = loaded_stacks(miner_after)
        assert_return_waiting(test, candidate, unit[JOB])
    else:
        test.assertEqual(loaded_stacks(miner_after), [])


class CollectorReceiptTests(unittest.TestCase):
    def test_collector_patch_starts_from_the_reviewed_notice_trial(self):
        ae2 = REPORT["ae2"]
        self.assertEqual(ae2["source"], NOTICE["version"])
        self.assertEqual(sha256(PATCH.read_bytes()).hexdigest(), ae2["patch_sha256"])
        patch = PATCH.read_text(encoding="utf-8")
        self.assertIn(f'-version = "{ae2["source"]}"', patch)
        self.assertIn(f'+version = "{ae2["version"]}"', patch)
        self.assertIsNotNone(re.fullmatch(r"[a-f0-9]{40}", ae2["port"]))
        self.assertTrue(all(message in patch for message in NOTICES.values()))
        self.assertEqual(REPORT["veinminer"]["sha256"], ORE_XP["veinminer"]["sha256"])

    def test_fixture_geometry_and_case_names(self):
        x, y, z = REPORT["positions"]["cpu"]
        self.assertEqual(REPORT["positions"]["side"], [x + 1, y, z])
        self.assertEqual(REPORT["positions"]["beneath"], [x, y - 1, z])
        self.assertEqual(tuple(REPORT["cases"]), TAGS)
        self.assertEqual(wood_value(PAUSED["held"]), wood_value({"chest": PAUSED["remaining"]}))


@unittest.skipUnless(CAPTURES, "requires the private Workshop collector captures")
class CollectorFixtureTests(unittest.TestCase):
    def test_pinned_archives_match_reviewed_versions(self):
        archives = (("ae2-v11.hmod", "ae2_horizon", REPORT["ae2"]),
                    ("pickup2.hmod", "autopickup", REPORT["autopickup"]),
                    ("vein2.hmod", "gearbox_veinminer", REPORT["veinminer"]))
        for file, identity, expected in archives:
            with self.subTest(mod=identity):
                path = CAPTURES.parent / file
                with path.open("rb") as stream:
                    self.assertEqual(file_digest(stream, "sha256").hexdigest(), expected["sha256"])
                with ZipFile(path) as archive:
                    manifest = tomllib.loads(archive.read("horizon-mod.toml").decode())
                self.assertEqual((manifest["id"], manifest["version"]), (identity, expected["version"]))
        previous = CAPTURES.parent / "ae2-v10.hmod"
        with previous.open("rb") as stream:
            self.assertEqual(file_digest(stream, "sha256").hexdigest(), NOTICE["sha256"])
        with ZipFile(previous) as old, ZipFile(CAPTURES.parent / archives[0][0]) as new:
            self.assertEqual(set(old.namelist()), set(new.namelist()))
            changed = {name for name in old.namelist() if old.read(name) != new.read(name)}
        self.assertEqual(changed, {"Cargo.lock", "Cargo.toml", "horizon-mod.toml", "mod.wasm", "uses.json", "src/autocrafting.rs"})

    def test_recorded_collector_cases(self):
        for tag, expected in REPORT["cases"].items():
            with self.subTest(case=tag):
                assert_case(self, sample(tag + "-before"), sample(tag + "-after"), expected)

    def test_recorded_checkpoints(self):
        initial, final = map(sample, ("initial", "final"))
        for frame in (initial, final):
            self.assertEqual(list(xp_totals(frame)), SAVED["xp"])
            self.assertEqual(cell_stock(block_data(frame["drive"])), SAVED["drive"])
            self.assertEqual([ground_items(guest) for guest in players(frame)], [{}, {}])
            self.assertEqual([pickup_enabled(line) for line in frame["pickup"]], [True, True])
            self.assertEqual(ore_views(frame), ((AIR,) * SAVED["clear_ore_cells"],) * 2)
            self.assertEqual([frame[k] for k in ("cpu", "side", "beneath")], [NO_BLOCK_ENTITY] * 3)
            self.assertEqual(frame["cart"], NO_ENTITY)
        for first, last in zip(players(initial), players(final), strict=True):
            self.assertEqual(first["inventory"], last["inventory"])
            self.assertEqual(first["state"]["player"]["position"], last["state"]["player"]["position"])
            self.assertEqual(first["state"]["dimension"], last["state"]["dimension"])
        disk = capture("collector-disk")
        self.assertEqual(disk["ore_area"], [AIR] * SAVED["clear_ore_cells"])
        self.assertEqual(disk, capture("ore-final-disk"))
        self.assertEqual(cell_stock(disk["data"]["drive"]), SAVED["drive"])

    def test_cart_rolls_outside_intake_and_returns(self):
        near, far = CART["near_x"], CART["distant_x"]
        cart_id = cart_data(sample("cart-before")["cart"])["UUID"]
        for direction, start, end, sign in (("east", near, far, 1), ("west", far, near, -1)):
            with self.subTest(direction=direction):
                run = sample("roll-" + direction)
                phases = ("before", "started", "rolled", "stopped")
                before, started, rolled, stopped = (cart_data(run[phase]) for phase in phases)
                self.assertEqual([round(cart["Pos"][0], 2) for cart in (before, started, rolled, stopped)],
                                 [start, start, end, end])
                self.assertEqual(started["Motion"], [sign * CART["push_speed"], 0, 0])
                self.assertGreater(sign * rolled["Motion"][0], 0)
                self.assertEqual((before["Motion"], stopped["Motion"]), ([0, 0, 0], [0, 0, 0]))
                for cart in (before, started, rolled, stopped):
                    self.assertEqual(cart["Pos"][1:], CART["rail_yz"])
                    self.assertEqual((cart["Enabled"], cart["Items"]), (1, []))
                    self.assertTrue(cart["UUID"] == cart_id)
        for stage in ("distant-before", "returned-before", "disabled-before"):
            self.assertTrue(cart_data(sample(stage)["cart"])["UUID"] == cart_id)
