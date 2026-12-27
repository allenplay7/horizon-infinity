# Silver, gems and blackstone

[Update Workshop](workshop-terminal.md#update-workshop) · [Recipe checks](economy.md) · [Mod list](workshop-coverage.md)

## My silver stopped working after I unpacked it

**Update Workshop on the host and every client.** The repair updates seven silver recipes and the [AE2 cable anchor recipe](workshop-anchors.md) in the existing world compatibility ZIP. It keeps the two Regions Unexplored fixes. You can use your existing silver. Leave the ZIP enabled in the same world.

Nine Vast Ores silver ingots made an Occultism block in our crafting table. Unpacking returned nine Occultism ingots. Before the repair, the new ingots could no longer make Vast Ores rods. The same problem affected raw silver and dust from Occultism.

**Try two silver ingots in a vertical line.** You should get four Vast Ores rods. The two ingots can come from different mods.

![A silver ingot from Infinity Materials and one from Occultism make four rods](images/workshop-silver.png)

## What you can craft

Use ingots from **Vast Ores, Occultism or Infinity Materials**. Raw silver and silver dust can come from **Vast Ores or Occultism**. Keep the other ingredients shown here.

| Result | Crafting table inputs |
| --- | --- |
| 4 silver rods | Two silver ingots, one above the other |
| 1 silver gear | A silver ingot in the center with one Vast Ores silver plate on each side, one above and one below |
| 1 silver plate | A Vast Ores ore hammer and a silver ingot |
| 2 silver dust | A Vast Ores ore hammer and one raw silver |
| 2 electrum dust | A Vast Ores gold dust and a silver dust |
| 4 lumium dust | Three Vast Ores tin dust, one silver dust and two glowstone dust |
| 4 signalum dust | Three Vast Ores copper dust, one silver dust and four redstone dust |

The hammer stays in the crafting grid after the tested crafts. In these seven recipes, the repair changes only the silver ingredient. Other metals, machines and processing costs are unchanged.

## What comes out of storage

Watch the mod name when setting an exact item filter on a pipe. Two items can share a material tag and still have different IDs.

| Test | Output we collected |
| --- | --- |
| Smelt or blast silver ore, deepslate silver ore, raw silver or silver dust | One ingot from the same mod as the input |
| Pack nine silver ingots, raw silver or nuggets and unpack the result | Nine of the same material from Occultism |
| Unpack a supplied Vast Ores raw silver block | Nine Vast Ores raw silver |
| Unpack a supplied Vast Ores silver block | Nine Occultism silver ingots |
| Put one Vast Ores silver ingot in the grid | Nine Occultism nuggets |
| Pack nine rubies, sapphires or peridots from Silent's Gems or Vast Ores and unpack | Nine Vast Ores gems of the same kind |

Vast Unify changes the gem results. The silver recipes use shared tags, so a storage round trip can still change the mod name.

## Which furnace will I get?

Eight blackstone around an empty center made the **Nether's Delight Blackstone Furnace**. Use eight cobblestone if your next recipe calls for a regular **Minecraft furnace**.

## How we tested

We used a Survival guest with supplied ingredients on a local Windows dedicated server and reopened the same world after the repair. All seven grids rejected Occultism silver before the repair and produced the expected items afterward. We also repeated all seven with Vast Ores silver. Infinity Materials ingots worked in all three ingot recipes.

The guest tested thirteen storage round trips. We loaded the sixteen furnaces with commands and checked the resulting ingots and recorded recipe IDs again in the stopped save. In a separate repaired solo world, one Vast Ores ingot became nine Occultism nuggets. We crafted those back into one ingot and combined it with an Infinity Materials ingot to make four rods.

[Crafting and furnace results](../tests/workshop-silver.json) · [Save checks](../tests/test_workshop_silver.py) · [Recipe generator](../tools/workshop-silver.py)
