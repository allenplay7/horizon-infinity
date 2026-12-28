"""Check the isolated Workshop AutoPickup .3 ore and crop replay."""

from collections import Counter
from hashlib import sha256
import json
import tomllib
import unittest
from zipfile import ZipFile

from test_workshop_core_pair import CAPTURES, ROOT, TESTS, block_data, capture, cell_stock
from test_workshop_mining_pair import BREAKS, barrier_intervals
from test_workshop_mining_sources import LEGACY_PINS, PINS, PREP
from test_workshop_ore_baseline import (
    AIR, DEEPSLATE, ORE, PICK, block_drops_enabled, ground_items, inventory_counts, ore_views,
    pickup_enabled, players, xp_totals,
)


REPORT = json.loads((TESTS / "workshop-mining-history.json").read_bytes())
PATCH = ROOT / "integrations/autopickup/mining-history.patch"
WHEAT = "minecraft:wheat"
SEEDS = "minecraft:wheat_seeds"
YOUNG = f"{WHEAT}[age=0]"
RIPE = f"{WHEAT}[age=7]"
CROP_POS = [408, 221, 298]
GUESTS = ("west", "east")
ORE_LOOT = [{ORE: 3, DEEPSLATE: 3}, {"minecraft:emerald_ore": 3, "minecraft:deepslate_emerald_ore": 3}]
BUTTONS = {
    "harvest-first": ("right", "left"),
    "break-first": ("right", "left"),
    "double": ("right", "right"),
    "mixed": ("right", "left"),
    "reverse": ("left", "right"),
}


def sample(stage):
    return capture("duo-harvest3-" + stage)


class MiningHistoryResultTests(unittest.TestCase):
    def test_history_archive_is_not_an_installer_pin(self):
        prior = json.loads((TESTS / "workshop-mining-owners.json").read_bytes())["autopickup"]
        trial = LEGACY_PINS["autopickup"]
        measured = REPORT["autopickup"]
        self.assertEqual(measured["version"], "1.4.21+infinity.3")
        self.assertEqual(sha256(PATCH.read_bytes()).hexdigest(), REPORT["patch"])
        self.assertIn(f'+version = "{measured["version"]}"', PATCH.read_text(encoding="utf8"))
        self.assertEqual((trial["version"], trial["sha256"]), (prior["version"], prior["sha256"]))
        for name in ("sha256", "source_sha256"):
            with self.subTest(digest=name):
                self.assertRegex(measured[name], r"^[0-9a-f]{64}$")
                self.assertNotEqual(measured[name], trial[name])
                self.assertNotEqual(measured[name], PINS["autopickup"][name])
        stock = json.loads((ROOT / "pack/workshop-outlands.json").read_bytes())
        for side in ("client", "server"):
            self.assertEqual(stock[side]["autopickup"], trial["original"])

    def test_public_results_account_for_each_mature_crop_and_silk_vein(self):
        self.assertEqual(REPORT["xp"], [1215, 388])
        self.assertEqual(REPORT["ore"]["inventory_gain"], ORE_LOOT)
        self.assertEqual(REPORT["ore"]["wear"], [6, 6])
        self.assertGreater(REPORT["ore"]["timing_ns"][1], 0)
        self.assertEqual(set(REPORT["crops"]), set(BUTTONS))
        for stage, row in REPORT["crops"].items():
            with self.subTest(stage=stage):
                self.assertEqual(row["buttons"], dict(zip(GUESTS, BUTTONS[stage], strict=True)))
                skew, overlap = row["timing_ns"]
                self.assertGreaterEqual(skew, 0)
                self.assertEqual(row["parallel"], stage in {"double", "mixed", "reverse"})
                self.assertEqual(overlap > 0, row["parallel"])
                for gain in row["inventory_gain"]:
                    self.assertEqual(len(gain), 2)
                    self.assertTrue(all(type(count) is int and count >= 0 for count in gain))
                wheat, seeds = map(sum, zip(*row["inventory_gain"], strict=True))
                self.assertEqual(wheat, 1)
                self.assertIn(row["crop"], (AIR, YOUNG))
                self.assertIn(seeds, range(0, 4) if row["crop"] == YOUNG else range(1, 5))
        self.assertEqual(REPORT["crops"]["double"]["crop"], YOUNG)
        for stage in ("harvest-first", "break-first"):
            self.assertEqual(REPORT["crops"][stage]["crop"], AIR)


@unittest.skipUnless(CAPTURES, "requires private Workshop mining history captures")
class MiningHistoryCaptureTests(unittest.TestCase):
    def assert_checkpoint(self, frame, stock):
        self.assertEqual(list(xp_totals(frame)), REPORT["xp"])
        self.assertEqual(cell_stock(block_data(frame["drive"])), stock)
        for guest in players(frame):
            self.assertEqual(guest["state"]["gamemode"], "survival")
            self.assertTrue(guest["server"]["joined"])
            self.assertFalse(ground_items(guest))
        self.assertEqual([view["entities"] for view in frame["orbs"]], [[], []])

    def test_private_archive_matches_the_recorded_sources_and_is_rejected_by_the_trial_installer(self):
        path = CAPTURES.parent / "pickup3.hmod"
        measured = REPORT["autopickup"]
        self.assertEqual(sha256(path.read_bytes()).hexdigest(), measured["sha256"])
        with ZipFile(path) as archive:
            manifest = tomllib.loads(archive.read("horizon-mod.toml").decode())
            self.assertEqual((manifest["id"], manifest["version"]), ("autopickup", measured["version"]))
            files = ((name, archive.read(name)) for name in archive.namelist() if name not in ("mod.wasm", "uses.json"))
            self.assertEqual(PREP["source_digest"](files), measured["source_sha256"])
        with self.assertRaisesRegex(ValueError, "autopickup archive differs from the reviewed input"):
            PREP["package"]("autopickup", path, None)

    def test_simultaneous_silk_breaks_award_each_guest_only_their_vein(self):
        initial, before, after = map(sample, ("initial", "ore-before", "ore-after"))
        stock = cell_stock(block_data(initial["drive"]))
        for frame in (initial, before, after):
            self.assert_checkpoint(frame, stock)
        expected = REPORT["ore"]
        self.assertTrue(block_drops_enabled(before))
        self.assertEqual(before["keys"], [["Backquote"], ["Backquote"]])
        ores = Counter(ORE_LOOT[0]) + Counter(ORE_LOOT[1])
        self.assertEqual([Counter(view) for view in ore_views(before)], [ores, ores])
        self.assertEqual(ore_views(after), ((AIR,) * 12,) * 2)
        self.assertEqual(list(barrier_intervals(after["outcomes"])), expected["timing_ns"])
        self.assertCountEqual([m.groups() for line in after["log"] if (m := BREAKS.search(line))],
                              [("6", "6")] * 2)
        targets = [DEEPSLATE, "minecraft:deepslate_emerald_ore"]
        for i, (old, new) in enumerate(zip(players(before), players(after), strict=True)):
            with self.subTest(guest=i):
                target = before["target"][i]["block"]
                result = after["outcomes"][i][2]
                self.assertEqual(target["state"], targets[i])
                self.assertTrue(result["ok"])
                self.assertEqual((result["pos"], result["block_before"], result["block"]),
                                 (target["pos"], targets[i], AIR))
                gain = expected["inventory_gain"][i]
                self.assertEqual((result["picked_up"], result["items_left_on_ground"]), (gain, 0))
                inv_before, inv_after = old["inventory"], new["inventory"]
                self.assertEqual(inv_after["counts"], Counter(inv_before["counts"]) + Counter(gain))
                first, second = (inv["held"] for inv in (inv_before, inv_after))
                self.assertEqual(second.get("damage", 0) - first.get("damage", 0), expected["wear"][i])
                for pick in (first, second):
                    self.assertEqual((pick["item"], pick["count"]), (PICK, 1))
                    self.assertEqual(json.loads(pick["components"])["minecraft:enchantments"],
                                     {"minecraft:silk_touch": 1})

    def test_crop_controls_and_overlapping_inputs_account_for_harvest_and_replanting(self):
        initial, final = map(sample, ("initial", "final"))
        stock = cell_stock(block_data(initial["drive"]))
        before = inventory_counts(initial)
        for frame in (initial, final):
            self.assert_checkpoint(frame, stock)
            self.assertTrue(block_drops_enabled(frame))
            self.assertEqual([pickup_enabled(line) for line in frame["pickup"]], [True, True])
            self.assertEqual(frame["field"], [AIR, AIR])
            self.assertEqual(frame["crop"], [AIR, AIR])
            self.assertEqual(ore_views(frame), ((AIR,) * 12,) * 2)
            self.assertIn("Target tick rate: 20.0 per second.", frame["tick"])
        self.assertEqual(final["random"], initial["random"])
        for old, new in zip(players(initial), players(final), strict=True):
            self.assertEqual(new["inventory"], old["inventory"])
            self.assertEqual(new["state"]["player"]["position"], old["state"]["player"]["position"])
        self.assertEqual(capture("harvest3-disk"), capture("ore-final-disk"))
        for name, row in REPORT["crops"].items():
            with self.subTest(stage=name):
                frame = sample(name)
                self.assert_checkpoint(frame, stock)
                self.assertEqual(frame["buttons"], row["buttons"])
                self.assertEqual(frame["parallel"], row["parallel"])
                self.assertEqual(list(barrier_intervals(frame["actions"])), row["timing_ns"])
                self.assertEqual(frame["crop"], [row["crop"]] * 2)
                first, second = frame["field"]
                self.assertEqual(first, second)
                self.assertRegex(first, r"^minecraft:farmland\[moisture=[0-7]\]$")
                self.assertEqual(len(frame["views"]), 2)
                for view in frame["views"]:
                    self.assertEqual(view["kind"], "block")
                    aimed = view["block"]
                    self.assertTrue(aimed["loaded"])
                    self.assertEqual((aimed["pos"], aimed["state"]), (CROP_POS, RIPE))
                gains = [[new[item] - old[item] for item in (WHEAT, SEEDS)]
                         for old, new in zip(before, inventory_counts(frame), strict=True)]
                self.assertEqual(gains, row["inventory_gain"])
                first, second = [outcome for _, _, outcome in frame["actions"]]
                self.assertTrue(first["ok"])
                self.assertTrue(second["ok"])
                broken = [action for action in (first, second) if "block_before" in action]
                if name == "double":
                    self.assertEqual(broken, [])
                else:
                    result, = broken
                    self.assertEqual((result["pos"], result["block"]), (CROP_POS, AIR))
                    self.assertEqual(result["items_left_on_ground"], 0)
                if name == "harvest-first":
                    self.assertEqual((second["block_before"], second["picked_up"]), (YOUNG, {SEEDS: 1}))
                    self.assertEqual([gain[0] for gain in gains], [1, 0])
                if name == "break-first":
                    self.assertEqual((first["block_before"], first["picked_up"][WHEAT]), (RIPE, 1))
                    self.assertEqual([gain[0] for gain in gains], [0, 1])
