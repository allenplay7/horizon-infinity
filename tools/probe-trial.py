"""Run starter checks on the marked disposable trial world with both players online."""
import argparse
from pathlib import Path
import runpy
import time

api = runpy.run_path(str(Path(__file__).with_name("probe-native.py")))


def setup(console):
    api["player_uuids"](console)
    console.run("tp TestOne 49.5 105 40.5")
    console.run("fill 46 104 37 55 104 43 minecraft:stone")
    for pos, block in [
        ("51 103 40", "minecraft:stone"), ("51 104 40", "minecraft:sand"), ("51 105 40", "minecraft:cactus"),
        ("49 105 42", "minecraft:enchanting_table"), ("47 105 40", "minecraft:grindstone"),
        ("54 105 40", "occultism:spirit_fire")
    ]:
        console.setblock(pos, block, may_already_match=True)
    print(console.run('summon minecraft:item 54.5 105.1 40.5 {Item:{id:"minecraft:diamond",count:1}}'))
    time.sleep(2)
    print(console.run('data get entity @e[type=minecraft:item,x=54,y=105,z=40,distance=..3,limit=1,sort=nearest] Item'))
    for player, item in [("TestOne", "minecraft:bone_meal 4"), ("TestTwo", "things:mining_gloves")]:
        print(console.run(f"item replace entity {player} hotbar.0 with {item}"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dir", type=Path, required=True)
    parser.add_argument("--server", type=Path, required=True)
    args = parser.parse_args()
    setup(api["Console"](args.server, api["guard"](args.dir)))
