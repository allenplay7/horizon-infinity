"""Verify observed solo logic processing and the remaining Storage Kit inputs."""

from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import runpy
import unittest
from zipfile import ZipFile

from test_outlands_travel import EVIDENCE, TESTS, read


RECEIPT = read(TESTS / "outlands-logic.json")
ROOT = TESTS.parent
KIT = read(ROOT / "progression/storage-kit.json")
PIN = read(ROOT / "pack/pack.lock.json")["ae2_horizon"]
STOCK_AE2 = ROOT / ".cache" / PIN["url"].rsplit("/", 1)[1]
CERTUS = "ae2:certus_quartz_crystal"
QUARTZ = "minecraft:quartz"
REDSTONE = "minecraft:redstone"
GLASS = "minecraft:glass"
QGLASS = "ae2:quartz_glass"
DUST = "ae2:certus_quartz_dust"
SILICON = "ae2:silicon"
LOGIC = "ae2:logic_processor"


def stock(sample):
    return Counter(sample["inventory"]["counts"])


def items_from(rows):
    return Counter((row["item"], row["count"], json.dumps(json.loads(row.get("components", "{}")), sort_keys=True),
                    row.get("damage"), row.get("durability_left"), row.get("max_damage"))
                   for row in rows if row["item"] is not None)


class OutlandsLogicTests(unittest.TestCase):
    def test_completed_material_steps_fit_the_storage_kit(self):
        earlier = read(TESTS / "outlands-accelerator.json")
        self.assertEqual(RECEIPT["versions"], {key: earlier[key] for key in RECEIPT["versions"]})
        certus, outputs = RECEIPT["certus"], RECEIPT["outputs"]
        self.assertEqual(certus["opening"], earlier["meteorite"]["harvest"]["crystals"])
        self.assertEqual(certus["opening"] - certus["stored"], sum(
            certus[key] for key in ("cut_to_dust", "charged", "used_in_1k_component", "used_in_formation_core")))
        replacement = earlier["replacement"]
        held_glass = replacement["quartz_glass_before_after"][-1] - replacement["ingredients"][QGLASS]
        self.assertEqual(held_glass, KIT["carry_over"][QGLASS])
        self.assertEqual(outputs["water_batches"], KIT["batches"]["ae2:fluix_crystal"])
        self.assertEqual(outputs["fluix_crystals"], 2 * outputs["water_batches"])
        self.assertEqual(outputs["logic_processors"], KIT["batches"][LOGIC])
        self.assertEqual((outputs["silicon"], outputs["printed_silicon"]), (outputs["logic_processors"],) * 2)

    def test_remaining_recipes_need_exactly_the_reported_chest_shortfall(self):
        quests = runpy.run_path(str(ROOT / "tools/quests.py"))
        goal = next(goal for goal in quests["goals"](quests["load_catalog"]()) if goal["id"] == "storage_kit")
        targets = Counter(dict.fromkeys(goal["items"], 1))
        remaining = RECEIPT["storage_kit"]
        required = targets.copy()
        for recipe in reversed(remaining["remaining_recipes"]):
            count = required.pop(recipe["product"])
            self.assertGreater(count, 0)
            self.assertLessEqual(count, recipe["count"])
            required.update(recipe["ingredients"])
        chest = Counter(RECEIPT["chest"]["tracked_stock"])
        self.assertEqual(required - chest, remaining["shortfall"])
        stock = chest + Counter(remaining["shortfall"])
        for recipe in remaining["remaining_recipes"]:
            ingredients = Counter(recipe["ingredients"])
            self.assertLessEqual(ingredients, stock)
            stock.subtract(ingredients)
            stock[recipe["product"]] += recipe["count"]
        self.assertLessEqual(targets, stock)
        self.assertEqual(stock["ae2:semi_dark_monitor"], KIT["spares"]["ae2:semi_dark_monitor"])

    @unittest.skipUnless(STOCK_AE2.is_file(), "requires the cached stock AE2 archive")
    def test_remaining_inputs_match_the_exact_stock_recipes(self):
        self.assertEqual(sha256(STOCK_AE2.read_bytes()).hexdigest(), PIN["sha256"])
        with ZipFile(STOCK_AE2) as archive:
            for recipe in RECEIPT["storage_kit"]["remaining_recipes"]:
                namespace, path = recipe["id"].split(":", 1)
                row = json.loads(archive.read(f"data/{namespace}/recipe/{path}.json"))
                if row["type"] == "minecraft:crafting_shaped":
                    ingredients = [row["key"][symbol] for line in row["pattern"] for symbol in line if symbol != " "]
                else:
                    self.assertEqual(row["type"], "minecraft:crafting_shapeless")
                    ingredients = row["ingredients"]
                self.assertEqual(Counter(ingredients), recipe["ingredients"])
                self.assertEqual(row["result"]["id"], recipe["product"])
                self.assertEqual(row["result"].get("count", 1), recipe["count"])


@unittest.skipUnless(EVIDENCE, "requires the offline Journey 6 captures")
class OutlandsLogicFixtureTests(unittest.TestCase):
    @staticmethod
    def capture(label):
        return read(Path(EVIDENCE) / f"journey6-{label}.json")

    def test_every_ground_stack_is_recovered_with_its_metadata(self):
        outcome = RECEIPT["death_and_recovery"]
        opened, dead, recovered, finish = (self.capture(label) for label in ("open", "death", "recovery", "finish"))
        for label, sample in zip(("open", "death", "recovery", "finish"), (opened, dead, recovered, finish), strict=True):
            state = sample["state"]
            self.assertEqual((state["gamemode"], state["dimension"]), ("survival", "minecraft:overworld"))
            self.assertEqual(state["player"]["xp"]["total"], outcome["total_xp"][label])
        self.assertEqual((dead["state"]["screen"], dead["state"]["player"]["health"]), ("dead", 0))
        self.assertEqual(stock(dead), {})
        self.assertEqual(recovered["state"]["screen"], "playing")
        for label, sample in (("death", dead), ("recovery", recovered)):
            self.assertEqual(sample["state"]["player"]["block_pos"], outcome["positions"][label])

        entities = self.capture("ground")["entities"]
        self.assertTrue(all(entity["type"] == "minecraft:item" for entity in entities))
        dropped = items_from(entity["item"] for entity in entities)
        inventory = recovered["inventory"]
        slots = inventory["hotbar"] + inventory["main"] + inventory["armor"] + [inventory["offhand"]]
        self.assertEqual(items_from(slots), dropped)
        self.assertEqual(dropped.total(), outcome["ground_stacks_recovered"])
        self.assertEqual(sum(quantity * count for (_, quantity, *_), count in dropped.items()), outcome["items_recovered"])
        self.assertEqual(sum(stock(recovered).values()), outcome["items_recovered"])

    def test_dust_glass_water_and_cabling_match_the_material_balance(self):
        certus, outputs = RECEIPT["certus"], RECEIPT["outputs"]
        opened, cut, charged, wet, cable, smelted = (stock(self.capture(label)) for label in
                                                   ("open", "dust", "charge", "water", "cable", "smelted"))
        self.assertEqual(opened[CERTUS], certus["opening"])
        self.assertEqual(cut[GLASS], outputs["glass"])
        self.assertEqual(opened[CERTUS] - cut[CERTUS], certus["cut_to_dust"])
        self.assertEqual(cut[DUST] + smelted[SILICON], certus["cut_to_dust"])
        self.assertEqual(smelted[SILICON], outputs["silicon"])
        self.assertEqual(charged[QGLASS], KIT["carry_over"][QGLASS] + outputs["quartz_glass"])
        self.assertEqual((charged["ae2:charged_certus_quartz_crystal"], cut[CERTUS] - charged[CERTUS]),
                         (certus["charged"], certus["charged"]))
        self.assertEqual(charged - wet, Counter(dict.fromkeys(
            ("ae2:charged_certus_quartz_crystal", QUARTZ, REDSTONE), outputs["water_batches"])))
        self.assertEqual(wet - charged, Counter({"ae2:fluix_crystal": outputs["fluix_crystals"]}))
        self.assertEqual(wet - cable, Counter({"ae2:fluix_crystal": 4, "ae2:quartz_fiber": 1}))
        self.assertEqual(cable - wet, Counter({"ae2:fluix_dust": outputs["fluix_dust"],
                                               "ae2:fluix_glass_cable": outputs["fluix_glass_cables"]}))

    def test_inscriber_and_final_component_transitions(self):
        outputs, certus = RECEIPT["outputs"], RECEIPT["certus"]
        for label, product, expected in (("printed-screen", "ae2:printed_silicon", outputs["printed_silicon"]),
                                         ("logic-screen", LOGIC, outputs["logic_processors"])):
            screen = self.capture(label)
            output, = [row for row in screen["slots"] if row["slot"] == 303]
            self.assertEqual((output["item"], output["count"]), (product, expected))

        smelted, printed, logic, components = (stock(self.capture(label)) for label in
                                               ("smelted", "printed", "logic", "components"))
        self.assertEqual(smelted - printed, Counter({SILICON: outputs["silicon"]}))
        self.assertEqual(printed - smelted, Counter({"ae2:printed_silicon": outputs["printed_silicon"]}))
        self.assertEqual(printed - logic, Counter(dict.fromkeys(
            ("ae2:printed_logic_processor", "ae2:printed_silicon", REDSTONE), outputs["logic_processors"])))
        self.assertEqual(logic - printed, Counter({LOGIC: outputs["logic_processors"]}))
        self.assertEqual(logic - components, Counter({
            CERTUS: certus["used_in_1k_component"] + certus["used_in_formation_core"],
            "ae2:fluix_dust": 2, LOGIC: 3, QUARTZ: 1, REDSTONE: 4,
        }))
        self.assertEqual(components - logic, Counter({
            "ae2:annihilation_core": outputs["annihilation_cores"], "ae2:formation_core": outputs["formation_cores"],
            "ae2:cell_component_1k": outputs["cell_components_1k"],
        }))

    def test_chest_contains_exact_tracked_stock_and_prepared_parts(self):
        screen = self.capture("safe")
        chest = RECEIPT["chest"]
        self.assertEqual(screen["container"], chest["position"])
        stored = Counter()
        for row in screen["slots"]:
            if 300 <= row["slot"] < 327 and row["item"] is not None:
                stored[row["item"]] += row["count"]
        self.assertEqual({item: stored[item] for item in chest["tracked_stock"]}, chest["tracked_stock"])
        self.assertEqual(stored[CERTUS], RECEIPT["certus"]["stored"])
        carried = stock(self.capture("components"))
        terminal_parts = set(chest["tracked_stock"]) - {"ae2:growth_accelerator"}
        self.assertEqual({item: carried[item] for item in terminal_parts}, {item: stored[item] for item in terminal_parts})
        self.assertTrue(all(stock(self.capture("finish"))[item] == 0 for item in chest["tracked_stock"]))


if __name__ == "__main__":
    unittest.main()
