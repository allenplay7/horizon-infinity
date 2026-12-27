"""Keep the seven Workshop silver recipes usable after storage conversions."""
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


def build(original):
    if sha256(original).hexdigest() != BASE["world"][NAME]:
        raise ValueError("Unexpected Workshop Regions recipe ZIP")
    output = BytesIO()
    with ZipFile(BytesIO(original)) as base, ZipFile(output, "w") as updated:
        for name in base.namelist():
            data = base.read(name)
            if name == "pack.mcmeta":
                meta = json.loads(data)
                meta["pack"]["description"] = "Infinity Regions and silver recipes"
                data = json.dumps(meta, sort_keys=True).encode()
            info = ZipInfo(name)
            info.create_system = 0
            updated.writestr(info, data)
        for name, recipe in sorted(recipes().items()):
            info = ZipInfo(name)
            info.create_system = 0
            updated.writestr(info, json.dumps(recipe, sort_keys=True).encode())
    return output.getvalue()


def payload(original: bytes) -> bytes:
    pin = json.loads((ROOT / "pack/workshop-silver.json").read_bytes())
    if pin["file"] != NAME or pin["original"] != BASE["world"][NAME]:
        raise ValueError("Unexpected Workshop silver upgrade input")
    data = build(original)
    if sha256(data).hexdigest() != pin["sha256"]:
        raise ValueError("Unexpected Workshop silver upgrade output")
    return data
