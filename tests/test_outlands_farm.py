"""Check the Survival village supplies and protected field across a reload."""
from collections import Counter
from pathlib import Path
import unittest

from test_outlands_travel import EVIDENCE, TESTS, read

RUN = read(TESTS / "outlands-farm.json")
FARM = RUN["farm"]


def capture(label):
    return read(Path(EVIDENCE) / f"journey{label}.json")


def counts(shot):
    return Counter({name.removeprefix("minecraft:"): count for name, count in shot["inventory"]["counts"].items()})


def plants(rows):
    return {tuple(row[:3]): row[3].split("[")[0].removeprefix("minecraft:") for row in rows}


class FarmBalanceTests(unittest.TestCase):
    def test_fuel_food_and_replanting(self):
        crops = read(TESTS.parent / "pack/field-trial.json")["right_click_crops"]
        self.assertEqual(crops["version"], FARM["right_click_crops"])
        coal = RUN["coal"]
        self.assertEqual(coal["yield"], coal["chamber"] + coal["furnace"] + coal["stored"])
        self.assertEqual(coal["ingots"], 5)
        self.assertEqual(FARM["harvested"], {"wheat": 20, "carrots": 1})
        self.assertEqual(FARM["items"]["wheat"] + 9, 3 * FARM["bread"] + RUN["reopen"]["wheat"])
        self.assertEqual(FARM["bread"], RUN["reopen"]["bread"] + 1)
        self.assertEqual(FARM["items"]["carrot"], FARM["extra_carrots_planted"] + 1)
        self.assertEqual(FARM["harvested"]["carrots"] + FARM["extra_carrots_planted"],
                         RUN["reopen"]["plants"]["carrots"])
        self.assertEqual(RUN["oak"]["yield"], RUN["oak"]["used_for_table"] + RUN["reopen"]["oak_log"])


@unittest.skipUnless(EVIDENCE, "requires the private Survival farm snapshots")
class VillageCropsTests(unittest.TestCase):
    def test_vein_miner_yield_and_tool_wear(self):
        for section, item in (("coal", "coal"), ("oak", "oak_log")):
            goal = RUN[section]
            action = capture("10-" + ("wood" if section == "oak" else "coal"))
            reply = action["reply"]
            self.assertEqual(reply["pos"], goal["position"])
            self.assertEqual(reply["picked_up"], {"minecraft:" + item: goal["yield"]})
            self.assertEqual(reply["items_left_on_ground"], 0)
            self.assertEqual(action["after"]["held"]["damage"] - action["before"]["held"]["damage"], goal["yield"])
        disk = capture("10-disk")
        self.assertEqual(disk["furnace"]["Items"], [{"Slot": 2, "count": RUN["coal"]["ingots"],
                                                    "id": "minecraft:iron_ingot"}])

    def test_mature_crops_reset_once_and_immature_stalks_stay(self):
        hits = [capture("10-farm-first")]
        for side in ("nw", "ne", "se", "sw"):
            hits.extend(capture("10-farm-" + side)["hits"])
        positions, crops, gained = set(), Counter(), Counter()
        for hit in hits:
            pos = tuple(hit["block"]["pos"])
            self.assertNotIn(pos, positions)
            positions.add(pos)
            kind = hit["block"]["block"]
            self.assertTrue(hit["ok"] and hit["changed"])
            self.assertEqual(hit["block_before"], f"{kind}[age=7]")
            self.assertEqual(hit["block"]["state"], f"{kind}[age=0]")
            crops[kind.removeprefix("minecraft:")] += 1
            gained.update({k.removeprefix("minecraft:"): v for k, v in hit["inventory_change"].items()})
        self.assertEqual(crops, FARM["harvested"])
        self.assertEqual(gained, FARM["items"])
        self.assertEqual(counts(capture("10-farm-start")) + gained, counts(capture("10-harvest")))
        early = capture("10-farm-premature")
        self.assertEqual(len(early["hits"]), FARM["immature_clicks"])
        for hit in early["hits"]:
            self.assertTrue(hit["ok"])
            self.assertNotIn("age=7", hit["block_before"])
            self.assertEqual(hit["block_before"], hit["block"]["state"])
            self.assertFalse(hit["changed"] or hit["inventory_change"])
        self.assertEqual(early["start"], early["end"])

    def test_second_launch_and_saved_plants(self):
        closed, opened = capture("10-finish"), capture("11-open")
        self.assertEqual(closed["inventory"], opened["inventory"])
        self.assertEqual(counts(capture("10-bread"))["bread"], FARM["bread"])
        for item in ("bread", "wheat", "oak_log"):
            self.assertEqual(counts(opened)[item], RUN["reopen"][item])
        self.assertEqual(counts(opened)["wheat_seeds"], FARM["items"]["wheat_seeds"])
        player = opened["state"]["player"]
        for key in ("health", "food"):
            self.assertEqual(player[key], RUN["reopen"][key])
        self.assertEqual(player["xp"]["total"], RUN["reopen"]["xp"])
        before, after = capture("10-field"), capture("11-field")
        self.assertEqual(before, after)
        self.assertEqual(Counter(plants(after).values()), RUN["reopen"]["plants"])
        self.assertEqual(plants(capture("10-disk")["crops"]), plants(after))
        for z in (193, 194, 195):
            self.assertEqual(plants(after)[239, 66, z], "carrots")

    def test_iron_vein_and_drops_recovered_after_two_deaths(self):
        record = RUN["recovery"]
        mining = capture("11-ironB")
        self.assertEqual(mining["reply"]["pos"], record["vein"])
        self.assertEqual(mining["reply"]["picked_up"], {"minecraft:raw_iron": record["raw_iron"]})
        self.assertEqual(mining["state"]["player"]["xp"]["total"], record["xp_before_mining"])
        self.assertEqual(mining["after"]["counts"], {})
        lost = Counter(mining["before"]["counts"]) + Counter(mining["reply"]["picked_up"])
        drops = mining["ground"]["entities"]
        self.assertEqual(len(drops), record["first_death_stacks"])
        self.assertEqual(sum(lost.values()), record["first_death_items"])
        ground = Counter()
        for entity in drops:
            item = entity["item"]
            ground[item["item"]] += item["count"]
        self.assertEqual(lost, ground)
        first = capture("11-recoverA")
        self.assertEqual(counts(first)["raw_iron"], record["raw_iron"])
        self.assertNotIn("stone_sword", counts(first))
        self.assertEqual(counts(capture("11-recoverB"))["bread"], lost["minecraft:bread"])
        rescue = capture("11-recovered")
        recovered = Counter(rescue["inventory"]["counts"])
        recovered["minecraft:bread"] += 1
        self.assertFalse(lost - recovered)
        self.assertEqual(rescue["state"]["player"]["xp"]["total"], record["xp_after_recovery"])
        for name in ("stone_sword", "shield", "stone_pickaxe"):
            key = "minecraft:" + name
            item, = [v["item"] for v in drops if v["item"]["item"] == key]
            found, = [s for part in ("hotbar", "main") for s in rescue["inventory"][part] if s["item"] == key]
            self.assertEqual(item, {k: v for k, v in found.items() if k != "slot"})
        self.assertEqual(capture("11-smelt")["inventory"]["offhand"]["item"], "minecraft:shield")
        self.assertEqual(counts(capture("11-ingots"))["iron_ingot"],
                         record["raw_iron"] + lost["minecraft:iron_ingot"])

    def test_recovered_iron_and_equipment_on_disk(self):
        disk = capture("11-disk")
        finish = capture("11-finish")
        ingots = counts(capture("11-ingots"))
        self.assertEqual(ingots.pop("iron_ingot"), 8 + 5)
        ingots.update(iron_chestplate=1, iron_helmet=1)
        self.assertEqual(counts(finish), ingots)
        saved = Counter()
        for stack in [*disk["Inventory"], *disk["equipment"].values()]:
            saved[stack["id"].removeprefix("minecraft:")] += stack["count"]
        self.assertEqual(saved, ingots)
        self.assertEqual(disk["playerGameType"], 0)
        self.assertEqual(disk["XpTotal"], RUN["recovery"]["xp_after_smelting"])
        self.assertEqual((disk["Health"], disk["foodLevel"]), (20, 20))
        for slot, name in (("head", "iron_helmet"), ("chest", "iron_chestplate"), ("offhand", "shield")):
            self.assertEqual(disk["equipment"][slot], {"id": "minecraft:" + name, "count": 1})
        sword, = [entry for entry in disk["Inventory"] if entry["id"] == "minecraft:stone_sword"]
        self.assertEqual(sword["components"]["minecraft:enchantments"], {"minecraft:sharpness": 1})
        self.assertEqual(sword["components"]["minecraft:repair_cost"], 1)

    def test_smoker_cooks_both_batches_from_village_supplies(self):
        smoker = RUN["smoker"]
        final = capture("11-smoked")
        stock = counts(final)
        self.assertEqual(stock["oak_planks"], 4 * (RUN["reopen"]["oak_log"] - stock["oak_log"]) - smoker["oak_planks"])
        for food in ("cooked_mutton", "cooked_porkchop"):
            screen = capture("11-" + food)
            self.assertEqual(screen["title"][0]["text"], "Smoker")
            output, = [v for v in screen["slots"] if v["slot"] == 302]
            self.assertEqual((output["item"], output["count"]), ("minecraft:" + food, smoker[food]))
            self.assertEqual(stock[food], smoker[food])
            self.assertFalse(stock[food.removeprefix("cooked_")])
        self.assertEqual(final["state"]["player"]["xp"]["total"], smoker["xp_after"])


if __name__ == "__main__":
    unittest.main()
