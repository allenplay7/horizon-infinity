"""Repair Workshop silver recipes, AE2 cable anchors and the salt ore block tag."""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from zipfile import ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
NAME = "zz_infinity_regions_recipes.zip"
BASE = json.loads((ROOT / "pack/workshop-outlands.json").read_bytes())
INGOT = "#c:ingots/silver"
DUST = "#c:dusts/silver"
RAW = "#c:raw_materials/silver"
LITERAL = {INGOT: "vastores:silver_ingot", DUST: "vastores:silver_dust", RAW: "vastores:raw_silver"}
SALT_TAG = "data/c/tags/block/ores/salt.json"
SALT_ORES = ("expandeddelight:salt_ore", "expandeddelight:deepslate_salt_ore")


def recipes():
    def result(item, count=1):
        return {"id": "vastores:" + item, **({"count": count} if count != 1 else {})}

    def mix(output, count, inputs):
        return {"type": "minecraft:crafting_shapeless", "ingredients": inputs, "result": result(output, count)}

    rows = {
        "rod/silver_rod": {"type": "minecraft:crafting_shaped", "pattern": ["I", "I"],
                           "key": {"I": INGOT}, "result": result("silver_rod", 4)},
        "gear/silver_gear": {"type": "minecraft:crafting_shaped", "pattern": [" P ", "PIP", " P "],
                             "key": {"P": "vastores:silver_plate", "I": INGOT}, "result": result("silver_gear")},
        "hammer/silver_plate": mix("silver_plate", 1, ["vastores:ore_hammer", INGOT]),
        "hammer/silver_dust": mix("silver_dust", 2, ["vastores:ore_hammer", RAW]),
        "alloy/electrum_dust": mix("electrum_dust", 2, ["vastores:gold_dust", DUST]),
        "alloy/lumium_dust": mix("lumium_dust", 4, ["vastores:tin_dust"] * 3 + [DUST] + ["minecraft:glowstone_dust"] * 2),
        "alloy/signalum_dust": mix("signalum_dust", 4, ["vastores:copper_dust"] * 3 + [DUST] + ["minecraft:redstone"] * 4),
    }
    return {"data/vastores/recipe/" + path + ".json": recipe for path, recipe in rows.items()}


def verify_inputs(archive):
    """Require identical recipes when each shared silver ingredient is expanded back to the stock ID."""
    if sha256(archive).hexdigest() != BASE["server"]["vastores"]:
        raise ValueError("Unknown Workshop Vast Ores archive")
    with ZipFile(BytesIO(archive)) as stock:
        for path, recipe in recipes().items():
            encoded = json.dumps(recipe)
            if sum(encoded.count(tag) for tag in LITERAL) != 1:
                raise ValueError(f"Expected one silver ingredient in {path}")
            for tag, item in LITERAL.items():
                encoded = encoded.replace(tag, item)
            if json.loads(encoded) != json.loads(stock.read(path)):
                raise ValueError(f"Unexpected Vast Ores recipe at {path}")


ANCHOR_RECIPE = "data/ae2/recipe/network/parts/cable_anchor.json"
ANCHOR_METALS = ("copper", "gold", "tin", "brass", "nickel", "aluminium")
# The client parses recipes before it can see new world item tags. Use the
# six confirmed non-iron members of this locked installation directly.
ANCHOR_ITEMS = ("mekanism:ingot_tin", "minecraft:copper_ingot", "minecraft:gold_ingot",
                "vastores:brass_ingot", "vastores:nickel_ingot", "vastores:tin_ingot")


def anchor_changes():
    return {
        ANCHOR_RECIPE: {
            "type": "minecraft:crafting_shapeless", "category": "misc",
            "ingredients": ["#ae2:knife", list(ANCHOR_ITEMS)],
            "result": {"count": 4, "id": "ae2:cable_anchor"},
        },
    }


def verify_anchor(archive):
    pin = json.loads((ROOT / "pack/workshop-terminal.json").read_bytes())["ae2"]
    if sha256(archive).hexdigest() != pin["sha256"]:
        raise ValueError("Unrecognized Workshop AE2 package")
    with ZipFile(BytesIO(archive)) as stock:
        recipe = anchor_changes()[ANCHOR_RECIPE]
        recipe["ingredients"][1] = "#ae2:metal_ingots"
        if recipe != json.loads(stock.read(ANCHOR_RECIPE)):
            raise ValueError("Unexpected AE2 cable anchor recipe")
        metals = json.loads(stock.read("data/ae2/tags/item/metal_ingots.json"))["values"]
        metals.remove({"id": "#c:ingots/iron", "required": False})
        if metals != [{"id": "#c:ingots/" + name, "required": False} for name in ANCHOR_METALS]:
            raise ValueError("The non-iron metals differ from AE2")


def build(original, *, anchors=True):
    pin = json.loads((ROOT / "pack/workshop-silver.json").read_bytes())
    source = sha256(original).hexdigest()
    if source != BASE["world"][NAME] and not (anchors and source == pin.get("silver_only")):
        raise ValueError("Unexpected Workshop Regions recipe ZIP")
    output = BytesIO()
    with ZipFile(BytesIO(original)) as base, ZipFile(output, "w") as updated:
        for name in base.namelist():
            if name.startswith("data/vastores/recipe/"):
                continue
            data = base.read(name)
            if name == "pack.mcmeta":
                meta = json.loads(data)
                meta["pack"]["description"] = ("Infinity Regions, silver and AE2 recipes" if anchors
                                                else "Infinity Regions and silver recipes")
                data = json.dumps(meta, sort_keys=True).encode()
            info = ZipInfo(name)
            info.create_system = 0
            updated.writestr(info, data)
        changes = recipes()
        if anchors:
            changes.update(anchor_changes())
        for name, recipe in sorted(changes.items()):
            info = ZipInfo(name)
            info.create_system = 0
            updated.writestr(info, json.dumps(recipe, sort_keys=True).encode())
    return output.getvalue()


def _append_salt_tag(base):
    output = BytesIO(base)
    with ZipFile(output, "a") as archive:
        if SALT_TAG in archive.namelist():
            raise ValueError("Workshop Regions recipe ZIP already has the salt ore block tag")
        member = ZipInfo(SALT_TAG)
        member.create_system = 0
        archive.writestr(member, json.dumps({"replace": False, "values": SALT_ORES}, sort_keys=True).encode())
    return output.getvalue()


def payload(original: bytes) -> bytes:
    pin = json.loads((ROOT / "pack/workshop-silver.json").read_bytes())
    if pin["file"] != NAME or pin["original"] != BASE["world"][NAME]:
        raise ValueError("Unexpected Workshop silver upgrade input")
    base = original if sha256(original).hexdigest() == pin["silver_anchors"] else build(original)
    if sha256(base).hexdigest() != pin["silver_anchors"]:
        raise ValueError("Unexpected Workshop silver and anchors ZIP")
    data = _append_salt_tag(base)
    if sha256(data).hexdigest() != pin["sha256"]:
        raise ValueError("Unexpected Workshop silver upgrade output")
    return data
