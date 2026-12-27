"""Check the command-free Survival accelerator replacement and first harvests."""

from collections import Counter
import json
from pathlib import Path
import re
import unittest

from test_outlands_travel import EVIDENCE, TESTS, read


RECEIPT = read(TESTS / "outlands-accelerator.json")
ACCELERATOR = "ae2:growth_accelerator"
CELL = "ae2:energy_cell"
CERTUS = "ae2:certus_quartz_crystal"
QUARTZ = "minecraft:quartz"
STONE_PICKAXE = "minecraft:stone_pickaxe"


def stock(sample):
    return Counter(sample["inventory"]["counts"])


def xp(sample):
    return sample["state"]["player"]["xp"]


def row_for(sample, item):
    row, = [row for bar in ("hotbar", "main") for row in sample["inventory"][bar] if row["item"] == item]
    return row


def stored_energy_milli_ae(sample):
    cell = row_for(sample, CELL)
    return int(re.search(r"\benergy:(\d+)", cell["components"])[1])


class OutlandsAcceleratorTests(unittest.TestCase):
    def test_stock_mods_and_reviewed_core_match_the_other_runs(self):
        enchanting = read(TESTS / "outlands-enchanting.json")
        for key in ("minecraft", "nightly", "ae2", "jei", "seed"):
            self.assertEqual(RECEIPT[key], enchanting[key])
        harvest = read(TESTS / "ae2-harvest.json")
        self.assertEqual(RECEIPT["infinity_core"], harvest["infinity_core"]["version"])
        self.assertIn(ACCELERATOR, harvest["blocks"])
        growth = read(TESTS / "outlands-growth.json")
        self.assertEqual(RECEIPT["replacement"]["ingredients"], growth["recipe"])
        self.assertEqual(RECEIPT["meteorite"]["source_position"], growth["source_position"])
        self.assertEqual(RECEIPT["meteorite"]["accelerator_position"], growth["accelerator"])
        self.assertEqual(RECEIPT["meteorite"]["cell_position"], growth["cell"]["position"])

    def test_costs_and_first_harvest_balance(self):
        recipe = RECEIPT["replacement"]
        certus = recipe["prepared_certus"]
        self.assertEqual(certus["carried"] + certus["from_one_damaged_budding_block"],
                         certus["charged"] + certus["cut_to_dust"])
        self.assertEqual(certus["cut_to_dust"], recipe["quartz_glass_inputs"]["ae2:certus_quartz_dust"])
        self.assertEqual(recipe["water_batches"], certus["charged"])
        self.assertEqual(recipe["fluix_produced"], 2 * recipe["water_batches"])
        self.assertEqual(recipe["ingredients"]["ae2:fluix_crystal"], recipe["fluix_produced"])
        nether = RECEIPT["nether"]
        self.assertEqual(nether["new_quartz_mined"], nether["quartz_returned"])
        self.assertEqual(nether["quartz_returned"] + 1 - recipe["water_batches"], recipe["nether_quartz_remaining"])
        farm = RECEIPT["meteorite"]
        self.assertEqual([row["crystals"] for row in farm["first_clusters"]], [4, 4])
        self.assertEqual(sum(row["crystals"] for row in farm["first_clusters"]), farm["first_harvest_total"])

    def test_total_harvest_wear_and_energy_balance(self):
        farm = RECEIPT["meteorite"]
        harvest, stop = farm["harvest"], farm["shutdown"]
        clusters = harvest["clusters"]
        self.assertEqual(sum(harvest["clusters_by_face"].values()), clusters)
        self.assertEqual(sum(harvest["clusters_by_source"].values()), clusters)
        self.assertEqual(harvest["crystals"], clusters * 4)
        before, after = harvest["stone_pick_damage_before_after"]
        self.assertEqual(after - before, clusters)
        self.assertEqual(stop["stone_pick_damage_after_each"], [after + 1, after + 2])
        self.assertEqual(stop["ae_per_activation"], read(TESTS / "outlands-growth.json")["cost_per_cycle_ae"])
        self.assertEqual(farm["carried_cell_ae"] - stop["packed_cell_ae"], stop["energy_spent_ae"])
        self.assertEqual(divmod(stop["energy_spent_ae"], stop["ae_per_activation"]), (stop["activations"], 0))
        self.assertLess(stop["packed_cell_ae"], stop["ae_per_activation"])


@unittest.skipUnless(EVIDENCE, "requires the offline Survival accelerator captures")
class OutlandsAcceleratorFixtureTests(unittest.TestCase):
    @staticmethod
    def capture(label):
        return read(Path(EVIDENCE) / f"{label}.json")

    def test_core_update_preserves_saved_inventory_xp_and_position(self):
        saved, reopened = (self.capture(label) for label in ("journey4-finish", "journey5-open"))
        checkpoint = RECEIPT["reopen"]
        self.assertEqual(saved["inventory"], reopened["inventory"])
        self.assertEqual(xp(saved), xp(reopened))
        self.assertEqual(saved["state"]["player"]["position"], reopened["state"]["player"]["position"])
        self.assertEqual(reopened["state"]["player"]["block_pos"], checkpoint["block_position"])
        self.assertEqual((xp(reopened)["total"], xp(reopened)["level"]), (checkpoint["total_xp"], checkpoint["level"]))
        _, old = self.capture("journey4-wrong-tool")
        self.assertEqual(old["held"]["item"], STONE_PICKAXE)
        self.assertTrue(old["ok"])
        self.assertEqual(old["block"], "minecraft:air")
        self.assertEqual(old["picked_up"], {})
        self.assertEqual(stock(self.capture("journey4-accelerator"))[ACCELERATOR], 1)
        self.assertEqual(stock(reopened)[ACCELERATOR], 0)

    def test_nether_deaths_and_new_quartz_return(self):
        failures = [self.capture(f"journey5-{name}") for name in ("netherdeath", "death2")]
        self.assertEqual(len(failures), RECEIPT["nether"]["deaths"])
        for sample in failures:
            self.assertEqual(sample["state"]["dimension"], "minecraft:the_nether")
            self.assertEqual(sample["state"]["screen"], "dead")
            self.assertEqual(sample["state"]["player"]["health"], 0)
            self.assertFalse(stock(sample))
        recovered, ore, home = (self.capture(f"journey5-{name}") for name in ("recover", "ore", "home"))
        self.assertEqual(stock(recovered)[QUARTZ], 0)
        self.assertEqual(ore["state"]["dimension"], "minecraft:the_nether")
        self.assertEqual(home["state"]["dimension"], "minecraft:overworld")
        self.assertEqual(stock(ore)[QUARTZ], RECEIPT["nether"]["new_quartz_mined"])
        self.assertEqual(stock(home)[QUARTZ], RECEIPT["nether"]["quartz_returned"])
        self.assertEqual(xp(home)["total"], RECEIPT["nether"]["xp_on_return"])

    def test_replacement_water_reactions_and_craft_consume_exact_ingredients(self):
        recipe = RECEIPT["replacement"]
        initial = stock(self.capture("journey5-open"))
        glass, fluix, craft = (stock(self.capture(f"journey5-{label}")) for label in ("glass", "fluix", "replacement"))
        self.assertEqual(initial[CERTUS], recipe["prepared_certus"]["carried"])
        self.assertEqual(initial["ae2:damaged_budding_quartz"], 1)
        self.assertEqual(glass["ae2:damaged_budding_quartz"], 0)
        self.assertEqual(glass["ae2:charged_certus_quartz_crystal"], recipe["prepared_certus"]["charged"])
        self.assertEqual([row["ae2:quartz_glass"] for row in (initial, glass)], recipe["quartz_glass_before_after"])
        self.assertEqual(initial["minecraft:glass"] - glass["minecraft:glass"], recipe["quartz_glass_inputs"]["minecraft:glass"])
        before_reactions = stock(self.capture("journey5-home"))[QUARTZ] + initial[QUARTZ]
        self.assertEqual(glass[QUARTZ], before_reactions)
        self.assertEqual(glass - fluix, Counter({item: recipe["water_batches"] * count
                                                for item, count in recipe["per_water_batch"].items()}))
        self.assertEqual(fluix - glass, Counter({"ae2:fluix_crystal": recipe["fluix_produced"]}))
        self.assertEqual(fluix - craft, Counter(recipe["ingredients"]))
        self.assertEqual(craft - fluix, Counter({ACCELERATOR: 1}))
        self.assertEqual(craft[QUARTZ], recipe["nether_quartz_remaining"])

    def test_camp_accelerator_returns_and_charged_cell_arrives_at_the_meteorite(self):
        camp, farm = RECEIPT["camp"], RECEIPT["meteorite"]
        placed, worn, result, trip, dive, installed = (self.capture(f"journey5-{label}") for label in
                                                       ("placed", "worn", "break", "trip", "dive", "farm"))
        position = camp["position"]
        state = f'{ACCELERATOR}[facing={camp["facing"]},powered={str(camp["powered"]).lower()}]'
        for sample in (placed, worn):
            gaze = sample["state"]["looking_at"]["block"]
            self.assertEqual((gaze["pos"], gaze["state"]), (position, state))
            self.assertEqual(stock(sample)[CERTUS], 0)
        self.assertEqual(stock(placed), stock(worn))
        self.assertTrue(result["ok"])
        self.assertEqual((result["pos"], result["block_before"], result["block"]), (position, state, "minecraft:air"))
        self.assertEqual((result["held"]["item"], result["picked_up"]), (STONE_PICKAXE, camp["returned"]))
        self.assertEqual((result["drops"], result["items_left_on_ground"]), ({}, 0))
        for sample in (trip, dive):
            self.assertEqual(stock(sample)[ACCELERATOR], 1)
            self.assertEqual(stock(sample)[CELL], 1)
            self.assertEqual(stored_energy_milli_ae(sample), farm["carried_cell_ae"] * 1000)
        for key in ("counts", "hotbar", "main", "armor", "offhand", "carried"):
            self.assertEqual(dive["inventory"][key], trip["inventory"][key])
        gaze = installed["state"]["looking_at"]["block"]
        self.assertEqual((gaze["pos"], gaze["state"]), (farm["accelerator_position"], ACCELERATOR + "[facing=up,powered=true]"))
        self.assertEqual(stock(dive) - stock(installed), Counter({ACCELERATOR: 1, CELL: 1}))

    def test_full_harvest_preserves_flawless_source_and_measures_pickaxe_wear(self):
        farm = RECEIPT["meteorite"]
        harvest = farm["harvest"]
        first = farm["first_clusters"]
        with (Path(EVIDENCE) / "journey5-harvest.jsonl").open(encoding="utf-8") as stream:
            rows = [json.loads(line) for line in stream]
        self.assertEqual(len(rows), harvest["clusters"])
        start, finished = (self.capture(f"journey5-{name}") for name in ("farm", "farmed"))
        current = stock(start)
        initial = current[CERTUS]
        before, after = harvest["stone_pick_damage_before_after"]
        self.assertEqual(row_for(start, farm["pickaxe"])["damage"], before)
        self.assertEqual(row_for(finished, farm["pickaxe"])["damage"], after)
        self.assertEqual(xp(start), xp(finished))

        offsets = {"up": (0, 1, 0), "south": (0, 0, 1), "north": (0, 0, -1), "west": (-1, 0, 0)}
        worn = harvest["damaged_source"]
        sources = {tuple(farm["source_position"]): "flawless", tuple(worn["position"]): "damaged_at_start"}
        faces, backing = Counter(), Counter()
        for index, row in enumerate(rows, 1):
            with self.subTest(harvest=index):
                blocks = {(x, y, z): state for x, y, z, state in row["blocks"]}
                self.assertEqual(blocks[tuple(farm["source_position"])], "ae2:flawless_budding_quartz")
                worn_stage = "before" if index < worn["first_seen_as_quartz_at_harvest"] else "after"
                self.assertEqual(blocks[tuple(worn["position"])], worn[worn_stage])
                self.assertEqual(blocks[tuple(farm["accelerator_position"])], ACCELERATOR + "[facing=up,powered=true]")
                self.assertTrue(blocks[tuple(farm["cell_position"])].startswith(CELL + "["))
                reply = row["result"]
                face = re.search(r"facing=(\w+)", reply["block_before"])[1]
                state = f"ae2:quartz_cluster[facing={face},waterlogged=false]"
                position = reply["pos"]
                self.assertEqual(blocks[tuple(position)], state)
                self.assertEqual((reply["ok"], reply["block_before"], reply["block"]), (True, state, "minecraft:air"))
                faces[face] += 1
                source = tuple(value - delta for value, delta in zip(position, offsets[face], strict=True))
                backing[sources[source]] += 1
                held = reply["held"]
                self.assertEqual((held["item"], held["count"], held["damage"]), (farm["pickaxe"], 1, before + index))
                self.assertEqual(json.loads(held["components"]), {"minecraft:damage": held["damage"]})
                self.assertEqual((reply["drops"], reply["items_left_on_ground"]), ({}, 0))
                pickup = Counter({CERTUS: 4})
                self.assertEqual(reply["picked_up"], pickup)
                if index <= len(first):
                    self.assertEqual(first[index - 1], {"position": position, "face": face, "crystals": pickup[CERTUS]})
                self.assertEqual(row["before"], current)
                current += pickup
                self.assertEqual(row["after"], current)
                if index == len(first):
                    self.assertEqual(current[CERTUS] - initial, farm["first_harvest_total"])
        self.assertEqual(faces, harvest["clusters_by_face"])
        self.assertEqual(backing, harvest["clusters_by_source"])
        self.assertEqual(current[CERTUS] - initial, harvest["crystals"])
        self.assertEqual(stock(finished), current)

    def test_exhausted_cell_and_accelerator_pack_up_intact(self):
        farm = RECEIPT["meteorite"]
        stop = farm["shutdown"]
        blocks = {(x, y, z): state for x, y, z, state in self.capture("journey5-stopped")}
        self.assertEqual(blocks[tuple(farm["source_position"])], "ae2:flawless_budding_quartz")
        self.assertEqual(blocks[tuple(farm["harvest"]["damaged_source"]["position"])], "ae2:quartz_block")
        self.assertTrue(blocks[tuple(stop["mature_cluster_left"])].startswith("ae2:quartz_cluster["))
        self.assertEqual(blocks[tuple(farm["accelerator_position"])], ACCELERATOR + "[facing=up,powered=false]")
        positions = {ACCELERATOR: farm["accelerator_position"], CELL: farm["cell_position"]}
        picked_up = self.capture("journey5-pickups")
        total = Counter()
        for reply, (item, position), damage in zip(picked_up, positions.items(),
                                                   stop["stone_pick_damage_after_each"], strict=True):
            self.assertEqual((reply["ok"], reply["pos"], reply["block_before"], reply["block"]),
                             (True, position, blocks[tuple(position)], "minecraft:air"))
            self.assertEqual(reply["picked_up"], {item: 1})
            self.assertEqual((reply["drops"], reply["on_ground"], reply["items_left_on_ground"]), ({}, [], 0))
            held = reply["held"]
            self.assertEqual((held["item"], held["count"], held["damage"]), (farm["pickaxe"], 1, damage))
            self.assertEqual(json.loads(held["components"]), {"minecraft:damage": damage})
            total.update(reply["picked_up"])
        self.assertEqual(total, stop["machine_pickups"])
        start, packed = (self.capture(f"journey5-{label}") for label in ("farmed", "packed"))
        self.assertEqual(stock(packed), stock(start) + total)
        self.assertEqual(xp(packed), xp(start))
        self.assertEqual(row_for(packed, farm["pickaxe"])["damage"], stop["stone_pick_damage_after_each"][-1])
        self.assertEqual(stored_energy_milli_ae(packed), stop["packed_cell_ae"] * 1000)


    def test_camp_return_preserves_harvest_machines_and_charge(self):
        farm = RECEIPT["meteorite"]
        checkpoint = farm["return_to_camp"]
        packed, returned = (self.capture(f"journey5-{label}") for label in ("packed", "returned"))
        self.assertEqual(returned["state"]["player"]["block_pos"], checkpoint["position"])
        self.assertEqual(returned["state"]["gamemode"], "survival")
        self.assertEqual((xp(returned)["total"], xp(returned)["level"]), (checkpoint["total_xp"], checkpoint["level"]))
        self.assertEqual(xp(returned), xp(packed))
        self.assertEqual(stock(returned), stock(packed) + Counter({"minecraft:sand": checkpoint["sand_collected"]}))
        self.assertEqual(stock(returned)[CERTUS], farm["harvest"]["crystals"])
        self.assertEqual(stored_energy_milli_ae(returned), farm["shutdown"]["packed_cell_ae"] * 1000)
        for item in (farm["pickaxe"], ACCELERATOR, CELL):
            before, after = (row_for(sample, item) for sample in (packed, returned))
            self.assertEqual((before["count"], before.get("components")), (after["count"], after.get("components")))


    def test_final_restart_preserves_exact_camp_inventory_position_and_xp(self):
        returned, saved, reopened = (self.capture(label) for label in
                                     ("journey5-returned", "journey5-finish", "journey6-open"))
        for sample in (saved, reopened):
            self.assertEqual(sample["inventory"], returned["inventory"])
            self.assertEqual(xp(sample), xp(returned))
            for key in ("dimension", "gamemode", "screen"):
                self.assertEqual(sample["state"][key], returned["state"][key])
            self.assertEqual(sample["state"]["player"]["position"], returned["state"]["player"]["position"])
        checkpoint = RECEIPT["meteorite"]["return_to_camp"]
        self.assertTrue(checkpoint["restart_preserved_inventory_position_and_xp"])
        self.assertEqual(reopened["state"]["player"]["block_pos"], checkpoint["position"])
        self.assertEqual((xp(reopened)["total"], xp(reopened)["level"]), (checkpoint["total_xp"], checkpoint["level"]))


if __name__ == "__main__":
    unittest.main()
