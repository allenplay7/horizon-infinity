"""Audit the combined Pattern Workshop and Bulk Grid bill of materials."""

from collections import Counter
from hashlib import sha256
import json
import os
from pathlib import Path
import runpy
import unittest
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
PLAN = json.loads((ROOT / "progression/pattern-bulk.json").read_bytes())
COAL = "minecraft:coal"
STEPS = PLAN["steps"]
RAW_PREP = PLAN["raw_preparation"]
GOODS = Counter({item: count for goal in PLAN["milestones"].values() for item, count in goal.items()})


def batches(step, key):
    return Counter({item: count * step["batches"] for item, count in step[key].items()})


class PatternBulkTests(unittest.TestCase):
    def test_carry_over_and_simultaneous_targets_match_the_pack(self):
        kit = json.loads((ROOT / "progression/storage-kit.json").read_bytes())
        self.assertEqual(PLAN["carry_over"], kit["spares"])
        quests = runpy.run_path(str(ROOT / "tools/quests.py"))
        goals = {goal["id"]: goal["items"] for goal in quests["goals"](quests["load_catalog"]())
                 if goal["id"] in PLAN["milestones"]}
        self.assertEqual(PLAN["milestones"], {goal: dict.fromkeys(items, 1) for goal, items in goals.items()})
        self.assertEqual(len(GOODS), 5)

    def apply_steps(self, stock, steps):
        pattern_kit = Counter(PLAN["milestones"]["pattern_workshop"])
        pattern_ready = False
        stock = Counter(stock)
        for step in steps:
            with self.subTest(output=step["yield"]):
                self.assertIs(type(step["batches"]), int)
                self.assertGreater(step["batches"], 0)
                for key in ("ingredients", "yield"):
                    self.assertTrue(all(type(count) is int and count > 0 for count in step[key].values()))
                ingredients = batches(step, "ingredients")
                self.assertLessEqual(ingredients, stock)
                stock.subtract(ingredients)
                stock.update(batches(step, "yield"))
                if pattern_ready:
                    self.assertLessEqual(pattern_kit, stock)
                pattern_ready |= pattern_kit <= stock
        return +stock

    def test_ready_and_raw_shopping_lists_execute_every_step_and_leave_exact_spares(self):
        out = GOODS + Counter(PLAN["remaining_spares"])
        start = Counter(PLAN["materials"]) + Counter(PLAN["carry_over"])
        start.pop(COAL)
        self.assertEqual(self.apply_steps(start, STEPS), out)
        raw = Counter(PLAN["materials_from_raw"])
        raw.pop(COAL)
        ready = Counter(PLAN["materials"])
        ready.pop(COAL)
        self.assertEqual(self.apply_steps(raw, RAW_PREP), ready)
        self.assertEqual(self.apply_steps(raw + Counter(PLAN["carry_over"]), RAW_PREP + STEPS), out)

    def test_every_component_batch_is_needed(self):
        needed = GOODS.copy()
        needed.subtract(PLAN["carry_over"])
        for step in reversed(STEPS):
            ((product, yield_count),) = step["yield"].items()
            required = needed.pop(product, 0)
            self.assertGreater(required, 0)
            self.assertEqual(step["batches"], (required + yield_count - 1) // yield_count)
            needed.update(batches(step, "ingredients"))
        self.assertEqual(+needed + Counter({COAL: PLAN["materials"][COAL]}), Counter(PLAN["materials"]))
        operations = {next(iter(step["yield"])): step["batches"] for step in STEPS}
        self.assertEqual(operations["ae2:cell_component_1k"], 13)
        self.assertEqual(operations["ae2:cell_component_4k"], 4)
        self.assertEqual(operations["ae2:calculation_processor"], 9)
        self.assertEqual(operations["ae2:logic_processor"], 17)

    def test_furnace_and_machine_budgets_match_the_batches(self):
        costs = PLAN["operation_budget"]
        raw_ticks = sum(step.get("ticks_per_batch", 0) * step["batches"] for step in RAW_PREP)
        ticks = sum(step.get("ticks_per_batch", 0) * step["batches"] for step in STEPS)
        furnace = costs["furnace"]
        self.assertEqual((ticks, ticks + raw_ticks), (furnace["ticks"], furnace["total_ticks_from_raw"]))
        for name, total in (("materials", ticks), ("materials_from_raw", ticks + raw_ticks)):
            fuel = furnace["ticks_per_coal"]
            self.assertEqual(PLAN[name][COAL], (total + fuel - 1) // fuel)
        for name in ("inscriber", "charger"):
            count = sum(step["batches"] for step in STEPS if step["method"] == name)
            self.assertEqual(costs[name]["operations"], count)
            self.assertEqual(costs[name]["total_ae"], costs[name]["ae_each"] * count)


class PatternBulkFixtureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        jar = os.getenv("OUTLANDS_SURVIVAL_MINECRAFT_JAR")
        profile = os.getenv("OUTLANDS_SURVIVAL_SERVER")
        if jar is None and profile is None:
            raise unittest.SkipTest("Requires OUTLANDS_SURVIVAL_MINECRAFT_JAR and OUTLANDS_SURVIVAL_SERVER")
        if not jar or not profile:
            raise ValueError("Set both local Survival fixtures")
        cls.audit = runpy.run_path(str(ROOT / "progression/outlands-survival.py"))
        cls.jar, cls.profile = Path(jar), Path(profile)
        cls.pin = json.loads((ROOT / "pack/pack.lock.json").read_bytes())["ae2_horizon"]
        filename = cls.pin["url"].rsplit("/", 1)[1]
        cls.stock = ROOT / ".cache" / filename
        if not cls.stock.is_file():
            cls.stock = cls.profile / "horizon-mods" / filename

    def test_raw_recipes_match_cached_stock_and_the_verified_full_outlands_stage(self):
        self.assertEqual(self.audit["OUTLANDS"]["check"](self.profile, server=True, require_defaults=True), [])
        self.assertEqual(sha256(self.stock.read_bytes()).hexdigest(), self.pin["sha256"])
        sources = PLAN["recipe_sources"]
        self.assertEqual(sources["stock_ae2_sha256"], self.pin["sha256"])
        self.assertEqual(sources["ae2"], self.pin["version"])
        read = self.audit["read_staged"]
        staged_mods = sorted((self.profile / "horizon-mods").glob("*.hmod"))
        datapacks = sorted((self.profile / "InfinityOutlandsPlus/datapacks").glob("*.zip"))
        staged, tags, _, _, mods = read(self.jar, staged_mods, datapacks)
        stock, *_ = read(self.jar, [self.stock], [])
        with ZipFile(self.jar) as vanilla:
            self.assertEqual(json.loads(vanilla.read("version.json"))["id"], sources["minecraft"])

        resolve = self.audit["ROUTES"]["tag_resolver"](tags["item"])
        reusable = set(PLAN["reusable"])
        for step in RAW_PREP + STEPS:
            if "recipe" not in step:
                continue
            with self.subTest(recipe=step["recipe"]):
                row = stock[step["recipe"]]
                self.assertEqual(staged[step["recipe"]], row)
                self.assertEqual(row["type"], step["method"])
                if "pattern" in row:
                    slots = sum(symbol != " " for line in row["pattern"] for symbol in line)
                elif "ingredients" in row:
                    slots = len(row["ingredients"])
                else:
                    slots = 1
                rule = self.audit["recipe_rule"](step["recipe"], row, mods)
                actual = Counter()
                for slot in rule.inputs[:slots]:
                    item, = step["ingredients"].keys() & {name for choice in slot for name in resolve(choice)}
                    actual[item] += 1
                self.assertEqual(actual, step["ingredients"])
                for station, in rule.inputs[slots:]:
                    self.assertIn(station, reusable | {COAL})
                self.assertEqual(step["yield"], {rule.output: row["result"].get("count", 1)})
                if row["type"] == "minecraft:smelting":
                    self.assertEqual(step["ticks_per_batch"], row["cookingtime"])

    def test_charging_printing_and_assembly_match_the_stock_machine_source(self):
        pin = PLAN["recipe_sources"]["stock_ae2_sha256"]
        self.assertEqual(sha256(self.stock.read_bytes()).hexdigest(), pin)
        with ZipFile(self.stock) as archive:
            inscriber = " ".join(archive.read("src/inscriber.rs").decode().split())
            charger = " ".join(archive.read("src/crystal_processing.rs").decode().split())
            power = " ".join(archive.read("src/power.rs").decode().split())
        self.assertIn('registrar.item_key(CERTUS), registrar.item_key(CHARGED)', charger)
        for identity in ('const CERTUS: &str = "ae2:certus_quartz_crystal"',
                         'const CHARGED: &str = "ae2:charged_certus_quartz_crystal"'):
            self.assertIn(identity, charger)
        energy = PLAN["operation_budget"]
        self.assertIn('const CRANK_TURN: u32 = 160_000;', charger)
        self.assertIn('const CHARGE_CAP: u32 = 10 * CRANK_TURN;', charger)
        self.assertEqual(energy["charger"]["ae_each"], 10 * 160_000 // 1000)
        work_ticks = energy["inscriber"]["work_ticks_each"]
        self.assertIn(f"const WORK_TICKS: i32 = {work_ticks};", inscriber)
        self.assertIn("const FE_PER_TICK: u32 = 40;", inscriber)
        self.assertIn("const MILLI_AE_PER_FE: u32 = MILLI_AE / 2;", power)
        self.assertEqual(energy["inscriber"]["ae_each"], work_ticks * 40 // 2)
        self.assertIn("const PRESS_TICK: i32 = WORK_TICKS + 8;", inscriber)
        self.assertIn("ingredients: [plate, None, Some(middle)], result, consume_plates: false", inscriber)
        self.assertIn("ingredients: [Some(item(printed)), Some(PRINTED_SILICON), Some(REDSTONE)]", inscriber)
        self.assertIn("consume_plates: true", inscriber)

        read = self.audit["read_staged"]
        recipes, tags, *_ = read(self.jar, [self.stock], [])
        machine_rules = {rule.output: rule for rule in self.audit["machine_rules"](recipes, tags)}
        alias = {
            "ae2:logic_processor_press": "LOGIC_PRESS", "ae2:calculation_processor_press": "CALC_PRESS",
            "ae2:silicon_press": "SILICON_PRESS", "ae2:certus_quartz_crystal": "CERTUS",
            "minecraft:gold_ingot": "GOLD", "ae2:silicon": "SILICON", "ae2:printed_silicon": "PRINTED_SILICON",
        }
        tools = set(PLAN["reusable"])
        for step in STEPS:
            if step["method"] not in ("charger", "inscriber"):
                continue
            product, = step["yield"]
            self.assertEqual(step["yield"][product], 1)
            expected = Counter(item for item, in machine_rules[product].inputs if item not in tools)
            self.assertEqual(step["ingredients"], expected)
            if step["method"] == "charger":
                continue
            slots = step["slots"]
            self.assertEqual(Counter(item for item in slots.values() if item not in tools), expected)
            if slots["top"] in tools:
                output = f'"{product}"' if product != "ae2:printed_silicon" else "PRINTED_SILICON.item"
                self.assertIn(f'inscribe(Some({alias[slots["top"]]}), {alias[slots["middle"]]}, {output})', inscriber)
                self.assertEqual(set(slots), {"top", "middle"})
            else:
                self.assertIn(f'processor("{slots["top"]}", "{product}")', inscriber)
                self.assertEqual((slots["bottom"], slots["middle"]), ("ae2:printed_silicon", "minecraft:redstone"))


if __name__ == "__main__":
    unittest.main()
