"""Compare the player's own equipment with the powered network and stopped saves."""
from collections import Counter
import json
from pathlib import Path
import unittest

from test_outlands_travel import EVIDENCE, TESTS, read


RUN = read(TESTS / "outlands-kit-storage.json")


def capture(label):
    return read(Path(EVIDENCE) / f"journey{label}.json")


def inventory(sample):
    return Counter(sample["inventory"]["counts"])


def visible(sample):
    return [slot for slot in sample["screen"]["slots"] if slot["slot"] >= 300 and slot["item"]]


def gear(sample):
    return {row["item"]: json.loads(row["components"])
            for group in ("hotbar", "main") for row in sample["inventory"][group]
            if row["item"] in RUN["tools"]}


class StorageKitBalanceTests(unittest.TestCase):
    def test_terminal_accounts_for_multiple_stacks_and_both_tools(self):
        self.assertEqual(sum(RUN["stored"].values()), RUN["items"])
        self.assertEqual(RUN["items"], RUN["returned"] + RUN["remaining"])
        self.assertEqual((RUN["returned"], RUN["remaining"]), (185, 0))
        self.assertGreater(RUN["stored"]["minecraft:netherrack"], 2 * 64)
        self.assertEqual(len(RUN["stored"]), 6)
        self.assertEqual({name: RUN["stored"][name] for name in RUN["tools"]},
                         {"minecraft:stone_sword": 1, "minecraft:diamond_pickaxe": 1})
        recipes = read(TESTS / "outlands-logic.json")["storage_kit"]["remaining_recipes"]
        self.assertIn(RUN["cell"], [step["product"] for step in recipes])


@unittest.skipUnless(EVIDENCE, "requires isolated solo storage captures")
class StorageKitFixtureTests(unittest.TestCase):
    def test_power_channels_and_terminal_views(self):
        for label in ("8-empty", "8-loaded", "9-terminal", "9-retrieved"):
            with self.subTest(label=label):
                sample = capture(label)
                self.assertEqual(sample["screen"]["title"][0]["text"], "ME Terminal")
                self.assertIsNone(sample["screen"]["carried"])
                state = {tuple(b[:3]): b[3] for b in sample["network"]["blocks"]}
                for key in ("drive", "terminal"):
                    block = state[tuple(RUN[key])]
                    self.assertTrue(block.startswith("ae2:" + key + "["))
                    self.assertIn("powered=true", block)
                self.assertIn("with_channel=true", state[tuple(RUN["terminal"])])
                expected = RUN["stored"].keys() if label in ("8-loaded", "9-terminal") else ()
                self.assertCountEqual([row["item"] for row in visible(sample)], expected)

    def test_cell_contents_on_disk_and_empty_after_withdrawal(self):
        old, new = (capture(label) for label in ("8-disk", "9-disk"))
        self.assertEqual([s[str(tuple(RUN["energy_cell"]))]["energy"] for s in (old, new)], RUN["saved_milli_ae"])
        self.assertGreater(RUN["saved_milli_ae"][1], 0)
        address = str(tuple(RUN["drive"]))
        full, = old[address]["Items"]
        cleared, = new[address]["Items"]
        self.assertEqual(cleared, {"id": RUN["cell"], "count": 1, "Slot": 0})
        self.assertEqual({k: v for k, v in full.items() if k != "components"}, cleared)
        cell = full["components"]["minecraft:custom_data"]["ae2:cell"]
        self.assertEqual(len(cell["k"]), len(RUN["stored"]))
        self.assertEqual({key.split("|")[0]: n for key, n in zip(cell["k"], cell["a"], strict=True)}, RUN["stored"])
        self.assertEqual(visible(capture("8-drive")), visible(capture("9-drive")))
        self.assertEqual(visible(capture("9-cleared")), [{"item": RUN["cell"], "slot": 300, "count": 1}])

    def test_returned_stacks_damage_enchantment_and_xp(self):
        before, stored, saved, opened, returned, final = (capture(label) for label in
            ("8-empty", "8-loaded", "8-finish", "9-open", "9-complete", "9-finish"))
        self.assertEqual(inventory(before), inventory(stored) + Counter(RUN["stored"]))
        self.assertEqual(inventory(stored), inventory(saved))
        self.assertEqual(saved["inventory"], opened["inventory"])
        self.assertEqual(gear(stored), {})
        for sample in (before, returned, final):
            self.assertEqual(inventory(sample), inventory(before))
            self.assertEqual(gear(sample), RUN["tools"])
        for sample in (before, stored, saved, opened, returned, final):
            self.assertEqual(sample["state"]["player"]["xp"]["total"], RUN["total_xp"])
            self.assertEqual(sample["state"]["gamemode"], "survival")
            self.assertIsNone(sample["inventory"]["carried"])


if __name__ == "__main__":
    unittest.main()
