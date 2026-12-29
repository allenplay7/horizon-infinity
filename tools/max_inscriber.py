"""Validate sanitized Max .23 multiplayer Inscriber evidence."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re

VERSION = "0.1.0-experimental.119.8.23"
PACK_SHA256 = "05f5e61d8004e997fcab3a1c4b493001f885fb1671a139bbea168e06853a8970"
AE2_SHA256 = "815e6a4014c5950042eb19b4ba126bfc0e868237e40a344f56b65acc0dd1d447"
JEI_SHA256 = "5db10b9deb66beeb6303c1e7138feb152dd8222200bc39dda008999b45e3106c"
TOP, BOTTOM, CENTER = "300", "301", "302"
PRINTED_SILICON = "ae2:printed_silicon"
LOGIC = "ae2:logic_processor"
ITEM_ID = re.compile(r"[a-z0-9_.-]+:[a-z0-9_./-]+")
FIELDS = {"version", "pack_sha256", "ae2_sha256", "jei_sha256", "initial", "steps",
          "saved", "rejoined", "resaved", "client", "server"}
STEP_FIELDS = {"result", "variant", "inputs", "remaining", "supplied", "output_count", "inventory", "retry"}


def recipe_specs():
    # Canonical literal inputs for the pinned .13.3 AE2 source table.
    plate_materials = {
        "ae2:logic_processor_press": ("minecraft:gold_ingot", "ae2:printed_logic_processor"),
        "ae2:calculation_processor_press": ("ae2:certus_quartz_crystal", "ae2:printed_calculation_processor"),
        "ae2:engineering_processor_press": ("minecraft:diamond", "ae2:printed_engineering_processor"),
        "ae2:silicon_press": ("ae2:silicon", PRINTED_SILICON),
    }
    specs = {}
    for press, (material, printed) in plate_materials.items():
        specs[printed] = ({TOP: press, CENTER: material}, (TOP,))
        specs[press] = ({TOP: press, CENTER: "minecraft:iron_block"}, (TOP,))
    for kind in ("logic", "calculation", "engineering"):
        specs[f"ae2:{kind}_processor"] = (
            {TOP: f"ae2:printed_{kind}_processor", BOTTOM: PRINTED_SILICON,
             CENTER: "minecraft:redstone"}, ()
        )
    for output, material in {
        "certus_quartz_dust": "ae2:certus_quartz_crystal",
        "fluix_dust": "ae2:fluix_crystal",
        "ender_dust": "minecraft:ender_pearl",
        "sky_dust": "ae2:sky_stone_block",
    }.items():
        specs[f"ae2:{output}"] = ({CENTER: material}, ())
    return specs, frozenset(plate_materials)


def expected_variants(specs):
    swap = {TOP: BOTTOM, BOTTOM: TOP, CENTER: CENTER}
    variants = {}
    for result, (slots, retain) in specs.items():
        variants[result, "canonical"] = (slots, {slot: slots[slot] for slot in retain})
        if TOP in slots:
            variants[result, "swapped_plates"] = (
                {swap[slot]: item for slot, item in slots.items()},
                {swap[slot]: slots[slot] for slot in retain},
            )
    return variants


def require(condition, message):
    if not condition:
        raise ValueError(message)


def inventory(value, label):
    require(isinstance(value, dict) and all(
        isinstance(item, str) and ITEM_ID.fullmatch(item) and type(count) is int and count > 0
        for item, count in value.items()
    ), f"{label}: invalid item counts")
    return Counter(value)


def check(evidence):
    """Reconcile all 30 collected results, using only sanitized evidence fields."""
    require(isinstance(evidence, dict) and evidence.keys() == FIELDS, "Unexpected evidence fields")
    require((evidence["version"], evidence["pack_sha256"], evidence["ae2_sha256"], evidence["jei_sha256"])
            == (VERSION, PACK_SHA256, AE2_SHA256, JEI_SHA256), "Expected exact Max .23 and AE2/JEI archives")
    require(all(type(evidence[k]) is int for k in ("client", "server"))
            and (evidence["client"], evidence["server"]) == (119, 104), "Wrong runtime mod counts")

    specs, presses = recipe_specs()
    variants = expected_variants(specs)
    raw = {item for slots, _ in specs.values() for item in slots.values()} - specs.keys()
    initial = inventory(evidence["initial"], "Initial inventory")
    require(initial[LOGIC] == 2 and not (initial.keys() & (specs.keys() - {LOGIC})),
            "Expected exactly two initial Logic Processors and no other Inscriber results")
    running = initial.copy()
    supplied = Counter()
    seen = Counter()
    steps = evidence["steps"]
    require(isinstance(steps, list) and len(steps) == 30, "Expected 30 operations")
    for number, step in enumerate(steps, 1):
        prefix = f"Step {number}"
        require(isinstance(step, dict) and step.keys() == STEP_FIELDS, f"{prefix}: unexpected fields")
        product, orientation = step["result"], step["variant"]
        require(isinstance(product, str) and isinstance(orientation, str) and (product, orientation) in variants,
                f"{prefix}: unknown recipe or orientation")
        slots, retained = variants[product, orientation]
        require(step["inputs"] == slots and step["remaining"] == retained,
                f"{prefix}: wrong input or retained slots")
        require(type(step["output_count"]) is int and step["output_count"] == 1,
                f"{prefix}: expected exactly one result")

        seed = inventory(step["supplied"], f"{prefix} supplies")
        require(seed.keys() <= raw | presses, f"{prefix}: supplied a manufactured ingredient or result")
        supplied.update(seed)
        require(all(supplied[press] <= 1 for press in presses), f"{prefix}: repeated press supply")
        running.update(seed)
        needed = Counter(slots.values())
        require(all(running[item] >= count for item, count in needed.items()),
                f"{prefix}: inputs were unavailable before this operation")
        running.subtract(needed)
        running.update(retained.values())
        running[product] += 1
        running = +running

        collected = inventory(step["inventory"], f"{prefix} collection")
        retry = inventory(step["retry"], f"{prefix} retry")
        require(collected == running, f"{prefix}: lost, duplicated, or unexpected inventory")
        require(retry == collected, f"{prefix}: empty retry changed inventory")
        seen[product, orientation] += 1

    require(set(seen) == variants.keys()
            and all(count == 1 for (result, _), count in seen.items() if result != PRINTED_SILICON)
            and sum(count for (result, _), count in seen.items() if result == PRINTED_SILICON) == 6,
            "Expected all 26 variants plus four additional printed silicon operations")
    require(all(supplied[press] == 1 for press in presses), "Expected one supplied seed press of each type")
    for label in ("saved", "rejoined", "resaved"):
        require(inventory(evidence[label], label) == running, f"Inventory differs at {label}")
    return {"verified": True, "steps": len(steps), "recipes": len(specs), "variants": len(seen),
            "duplicated_presses": sum(running[press] - supplied[press] for press in presses)}


def unique_object(pairs):
    parsed = dict(pairs)
    require(len(pairs) == len(parsed), "Duplicate JSON field")
    return parsed


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("evidence", type=Path)
    args = parser.parse_args()
    data = json.loads(args.evidence.read_bytes(), object_pairs_hook=unique_object)
    print(json.dumps(check(data), sort_keys=True))
