"""Build original recipe replacements only for the two reviewed Regions collisions."""
from pathlib import Path
import argparse
import hashlib
import json
from zipfile import ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[2]
PREFIX = "data/regions_unexplored/recipe/"
CHANGES = {
    PREFIX + "blackstone_cluster.json": {
        "type":"minecraft:crafting_shaped", "category":"building",
        "pattern":[" B ","B B"," B "], "key":{"B":"minecraft:blackstone"},
        "result":{"id":"regions_unexplored:blackstone_cluster","count":2}
    },
    PREFIX + "yellow_dye_from_tall_yellow_bioshroom.json": {
        "type":"minecraft:crafting_shapeless", "category":"misc",
        "ingredients":["regions_unexplored:tall_yellow_bioshroom"] * 2,
        "result":{"id":"minecraft:yellow_dye","count":2}
    },
}


def verify(regions):
    pin = json.loads((ROOT / "database/content-catalog.json").read_bytes())["packages"]["regions_unexplored"]
    if hashlib.sha256(regions.read_bytes()).hexdigest() != pin["sha256"]:
        raise ValueError("Unexpected Regions Unexplored package")
    with ZipFile(regions) as archive:
        for path, update in CHANGES.items():
            old = json.loads(archive.read(path))
            if old["result"]["id"] != update["result"]["id"]:
                raise ValueError("Recipe output changed")
            if "pattern" in update:
                if old["pattern"] != ["##","##"] or old["key"] != {"#":"minecraft:blackstone"} or old["result"]["count"] != 2:
                    raise ValueError("Expected the conflicting blackstone recipe")
            elif old["ingredients"] * 2 != update["ingredients"] or old["result"]["count"] != 1:
                raise ValueError("Expected the conflicting dye recipe")


def write(regions, destination):
    verify(regions)
    entries = {"pack.mcmeta":{"pack":{"min_format":[129,0], "max_format":[129,0],
                                      "description":"Infinity Regions crafting compatibility"}}} | CHANGES
    with ZipFile(destination, "x") as archive:
        for name, record in entries.items():
            info = ZipInfo(name)
            info.create_system = 0
            archive.writestr(info, json.dumps(record, sort_keys=True).encode())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("regions", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    write(args.regions, args.output)
