"""Check real and deliberately malformed Max .23 Inscriber receipts."""
from collections import Counter
import json
from pathlib import Path
import runpy
import unittest

TOOL = runpy.run_path(str(Path(__file__).resolve().parents[1] / "tools/max_inscriber.py"))
CHECK = TOOL["check"]


def fixture():
    evidence = {
        "version": "0.1.0-experimental.119.8.23",
        "pack_sha256": "05f5e61d8004e997fcab3a1c4b493001f885fb1671a139bbea168e06853a8970",
        "ae2_sha256": "815e6a4014c5950042eb19b4ba126bfc0e868237e40a344f56b65acc0dd1d447",
        "jei_sha256": "5db10b9deb66beeb6303c1e7138feb152dd8222200bc39dda008999b45e3106c",
        "client": 119, "server": 104,
        "initial": {"ae2:logic_processor": 2, "minecraft:coal": 2, "minecraft:iron_ingot": 8},
        "steps": [],
    }
    stock = Counter(evidence["initial"])
    prints = [
        ("logic_processor_press", "minecraft:gold_ingot", "printed_logic_processor"),
        ("calculation_processor_press", "ae2:certus_quartz_crystal", "printed_calculation_processor"),
        ("engineering_processor_press", "minecraft:diamond", "printed_engineering_processor"),
        ("silicon_press", "ae2:silicon", "printed_silicon"),
    ]

    def step(result, orientation, ingredients, retained=None):
        result = "ae2:" + result
        slots = dict(ingredients)
        rest = {retained: slots[retained]} if retained else {}
        supplied = {}
        for item in slots.values():
            if not stock[item]:
                supplied[item] = 1
                stock[item] += 1
        for slot, item in slots.items():
            if slot != retained:
                stock[item] -= 1
        stock[result] += 1
        totals = dict(+stock)
        evidence["steps"].append(dict(result=result, variant=orientation, inputs=slots, remaining=rest,
                                      supplied=supplied, output_count=1, inventory=totals, retry=dict(totals)))

    for variant, plate, other in [("canonical", "300", "301"), ("swapped_plates", "301", "300")]:
        for press, material, output in prints + [prints[-1]] * 2:
            step(output, variant, [(plate, "ae2:" + press), ("302", material)], plate)
        for kind in ("logic", "calculation", "engineering"):
            step(kind + "_processor", variant,
                 [(plate, "ae2:printed_" + kind + "_processor"), (other, "ae2:printed_silicon"),
                  ("302", "minecraft:redstone")])
    for variant, plate in [("canonical", "300"), ("swapped_plates", "301")]:
        for press, _, _ in prints:
            step(press, variant, [(plate, "ae2:" + press), ("302", "minecraft:iron_block")], plate)
    for output, ingredient in [
        ("certus_quartz_dust", "ae2:certus_quartz_crystal"), ("fluix_dust", "ae2:fluix_crystal"),
        ("ender_dust", "minecraft:ender_pearl"), ("sky_dust", "ae2:sky_stone_block"),
    ]:
        step(output, "canonical", [("302", ingredient)])
    for label in ("saved", "rejoined", "resaved"):
        evidence[label] = dict(+stock)
    return evidence


class InscriberTest(unittest.TestCase):
    def test_saved_dedicated_run_matches_the_pack_lock(self):
        root = Path(__file__).resolve().parents[1]
        receipt = json.loads((root / "tests/max-inscriber-cycles.json").read_bytes(),
                             object_pairs_hook=TOOL["unique_object"])
        trial = runpy.run_path(str(root / "tools/max_registry_trial.py"))
        pins = trial["inscriber_pins"]()
        pack = trial["TAB"]["metadata"]("inscriber")
        self.assertEqual(receipt["pack_sha256"], pack["sha256"])
        self.assertEqual(receipt["ae2_sha256"], pins["ae2_horizon"]["sha256"])
        self.assertEqual(receipt["jei_sha256"], pins["jei_hzn"]["sha256"])
        self.assertEqual(CHECK(receipt), {"verified": True, "steps": 30, "recipes": 15,
                                          "variants": 26, "duplicated_presses": 8})
        self.assertEqual(receipt["resaved"]["ae2:logic_processor"], 4)
        self.assertEqual(receipt["resaved"]["ae2:calculation_processor"], 2)
        self.assertEqual(receipt["resaved"]["ae2:engineering_processor"], 2)

    def test_full_circuit_press_and_dust_trial(self):
        self.assertEqual(CHECK(fixture()), {
            "verified": True, "steps": 30, "recipes": 15, "variants": 26, "duplicated_presses": 8,
        })

    def test_rejects_uncollected_press_or_wrong_orientation(self):
        value = fixture()
        value["steps"][0]["remaining"] = {}
        with self.assertRaisesRegex(ValueError, "wrong input or retained slots"):
            CHECK(value)
        value = fixture()
        value["steps"][0]["variant"] = "swapped_plates"
        with self.assertRaisesRegex(ValueError, "wrong input or retained slots"):
            CHECK(value)

    def test_rejects_given_processor_parts_and_repeated_seed_press(self):
        value = fixture()
        value["steps"][0]["supplied"]["ae2:printed_silicon"] = 1
        with self.assertRaisesRegex(ValueError, "manufactured ingredient"):
            CHECK(value)
        value = fixture()
        value["steps"][9]["supplied"]["ae2:logic_processor_press"] = 1
        with self.assertRaisesRegex(ValueError, "repeated press supply"):
            CHECK(value)

    def test_rejects_unavailable_center_and_duplicates_after_take(self):
        value = fixture()
        value["steps"][0]["supplied"].pop("minecraft:gold_ingot")
        with self.assertRaisesRegex(ValueError, "inputs were unavailable"):
            CHECK(value)
        value = fixture()
        value["steps"][0]["retry"]["ae2:printed_logic_processor"] += 1
        with self.assertRaisesRegex(ValueError, "retry changed inventory"):
            CHECK(value)
        value = fixture()
        value["steps"][0]["inventory"]["ae2:printed_logic_processor"] += 1
        with self.assertRaisesRegex(ValueError, "duplicated"):
            CHECK(value)

    def test_rejects_missing_swapped_coverage_even_with_correct_inventory(self):
        value = fixture()
        step = value["steps"][9]
        step["variant"] = "canonical"
        step["inputs"]["300"] = step["inputs"].pop("301")
        step["remaining"]["300"] = step["remaining"].pop("301")
        with self.assertRaisesRegex(ValueError, "26 variants"):
            CHECK(value)

    def test_rejects_corrupt_closed_receipts_and_duplicate_json_fields(self):
        value = fixture()
        value["resaved"]["ae2:logic_processor"] -= 1
        with self.assertRaisesRegex(ValueError, "resaved"):
            CHECK(value)
        with self.assertRaisesRegex(ValueError, "Duplicate JSON"):
            json.loads('{"300":"ae2:silicon","300":"minecraft:redstone"}',
                       object_pairs_hook=TOOL["unique_object"])


if __name__ == "__main__":
    unittest.main()
