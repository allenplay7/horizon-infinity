"""Offline checks for a powered Certus farm in full Outlands."""
from collections import Counter
import json
import os
from pathlib import Path
import re
import unittest


REPORT = json.loads(Path(__file__).with_name("outlands-growth.json").read_bytes())
ROOT = os.environ.get("INFINITY_OUTLANDS_EXPLORATION_DIR")
CRYSTAL = "ae2:certus_quartz_crystal"
FLAWLESS = "ae2:flawless_budding_quartz"


def read(name):
    return json.loads((Path(ROOT) / f"growth{name}.json").read_bytes())


def block_map(sample):
    return {tuple(row[:3]): row[3] for row in sample["area"]["blocks"]}


def energy(sample):
    return int(sample["energy"][0].split()[-1])


def crystals(sample):
    return sample["inventory"]["counts"].get(CRYSTAL, 0)


class GrowthTests(unittest.TestCase):
    def test_cell_alone_stops_with_less_than_one_cycle_left(self):
        cell = REPORT["cell"]
        cycles, remaining = divmod(cell["initial_ae"], REPORT["cost_per_cycle_ae"])
        self.assertEqual(cycles, cell["cycles"])
        self.assertEqual(remaining, cell["stopped_ae"])
        self.assertGreater(cell["saved_ae"], cell["reopened_ae"])
        self.assertGreater(cell["reopened_ae"], remaining)
        self.assertEqual(cell["crystals_at_restart"] % 4, 0)

    def test_harvest_is_whole_clusters_in_each_phase(self):
        total = 0
        for phase in REPORT["harvests"]:
            self.assertEqual(sum(phase["by_face"].values()), phase["clusters"])
            self.assertEqual(phase["crystals"], 4 * phase["clusters"])
            total += phase["crystals"]
            self.assertEqual(total, phase["inventory_total"])
        self.assertEqual(REPORT["harvests"][0]["crystals"], REPORT["cell"]["crystals_at_restart"])
        self.assertEqual(total, REPORT["final"]["crystals"])

    @unittest.skipUnless(ROOT, "Requires the private full Outlands Survival farm captures")
    def test_real_craft_and_charged_cell_transfer(self):
        start, supplied, crafted, removed = [read("1-" + name)["inventory"]
                                            for name in ("open", "inputs", "craft", "cell")]
        self.assertEqual(Counter(supplied["counts"]) - Counter(start["counts"]), REPORT["recipe"])
        self.assertEqual(crafted["counts"], start["counts"] | {"ae2:growth_accelerator": 1})
        cell, = [slot for slot in removed["hotbar"] + removed["main"] if slot.get("item") == "ae2:energy_cell"]
        charge = REPORT["cell"]["initial_ae"] * 1000
        self.assertIn(f"energy:{charge},", cell["components"])
        self.assertEqual(crystals(read("-powered")), 0)
        self.assertEqual(crystals(read("-fast")), 0)

    @unittest.skipUnless(ROOT, "Requires the private full Outlands Survival farm captures")
    def test_real_save_and_restart_allow_regrowth(self):
        cell = REPORT["cell"]
        first = read("-first-disk")
        self.assertEqual(first["cell"]["energy"], 1000 * cell["saved_ae"])
        self.assertEqual(first["blocks"][str(tuple(REPORT["source_position"]))], FLAWLESS)
        self.assertEqual(read("1-finish")["inventory"], read("-reopened")["inventory"])
        self.assertEqual(energy(read("-reopened")), 1000 * cell["reopened_ae"])
        stopped = read("-depleted")
        self.assertEqual(energy(stopped), cell["stopped_ae"] * 1000)
        for phase, active in (("powered", True), ("reopened", True), ("depleted", False), ("restarted", True)):
            current = read("-" + phase)
            blocks = block_map(current)
            self.assertEqual(blocks[tuple(REPORT["source_position"])], FLAWLESS)
            self.assertEqual(blocks[tuple(REPORT["accelerator"])],
                             f"ae2:growth_accelerator[facing=up,powered={str(active).lower()}]")
            self.assertEqual(current["random"], ["Game rule random_tick_speed is currently set to 3"])

    @unittest.skipUnless(ROOT, "Requires the private full Outlands Survival farm captures")
    def test_final_cell_and_replaced_budding_blocks(self):
        final = REPORT["final"]
        sample, disk = read("-spent"), read("-final-disk")
        self.assertEqual(crystals(sample), final["crystals"])
        self.assertEqual(crystals(read("2-finish")), final["crystals"])
        self.assertIn(f"Target tick rate: {final['ticks_per_second']}.0 per second", sample["tps"][1])
        self.assertEqual(energy(sample), final["remaining_ae"] * 1000)
        self.assertEqual(disk["cell"]["energy"], energy(sample))
        self.assertEqual(disk["chamber"]["fuel_remaining"], 0)
        self.assertFalse(disk["chamber"].get("Items"))
        self.assertIn("powered=false", block_map(sample)[tuple(REPORT["accelerator"])])
        source = tuple(REPORT["source_position"])
        self.assertEqual(disk["blocks"][str(source)], FLAWLESS)
        self.assertTrue(final["flawless_intact"])
        for position in final["worn_to_quartz_block"]:
            self.assertIn("budding_quartz", block_map(read("-powered"))[tuple(position)])
            self.assertEqual(disk["blocks"][str(tuple(position))], "ae2:quartz_block")

    @unittest.skipUnless(ROOT, "Requires the private full Outlands Survival farm captures")
    def test_each_recorded_mature_block_yielded_four_items(self):
        total = 0
        last_tick = 0
        for phase in REPORT["harvests"]:
            observed = Counter()
            for name in phase["captures"]:
                sample = read("-" + name)
                tick = int(re.fullmatch(r"The game time is (\d+) tick\(s\)", sample["game_time"][0])[1])
                self.assertGreater(tick, last_tick)
                last_tick = tick
                self.assertEqual(block_map(sample)[tuple(REPORT["source_position"])], FLAWLESS)
                self.assertEqual(sample["random"], ["Game rule random_tick_speed is currently set to 3"])
                for event in read("-" + name + "-drops"):
                    self.assertTrue(event["ok"])
                    self.assertEqual(event["picked_up"], {CRYSTAL: 4})
                    self.assertEqual(event["items_left_on_ground"], 0)
                    self.assertEqual(event["held"]["item"], "minecraft:diamond_pickaxe")
                    self.assertNotIn("enchantments", event["held"].get("components", ""))
                    match = re.fullmatch(r"ae2:quartz_cluster\[facing=(\w+),waterlogged=false\]", event["block_before"])
                    observed[match[1]] += 1
                    total += 4
                self.assertEqual(crystals(sample), total)
            self.assertEqual(observed, phase["by_face"])
            self.assertEqual(total, phase["inventory_total"])
        self.assertEqual(crystals(read("2-end")), total)


if __name__ == "__main__":
    unittest.main()
