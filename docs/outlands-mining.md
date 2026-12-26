# Mining in Outlands

[Install](setup.md) · [Other mods](outlands-checks.md) · [Saved chunk survey](../tests/outlands-ore-survey.json)

**Take an Infernium pickaxe to the End for Voidium.** A netherite pickaxe broke the block and gave us nothing. The correct tool recovered raw Voidium from the next block in the vein.

## Vast Depths tool path

| Where to go | Mine this ore | Pickaxe that produced a drop | What to make next |
| --- | --- | --- | --- |
| Overworld | Stellarite | Netherite | Stellarite pickaxe |
| Nether | Infernium | Stellarite | Infernium pickaxe |
| End | Voidium | Infernium | Voidium pickaxe |

Each raw ore produced one ingot in a coal-fired blast furnace. Put three ingots across the top of a crafting table and two blaze rods down the middle. [Voidium pickaxe recipe](images/outlands-voidium.png)

## Which rubies can you combine?

Vast Ores and Silent’s Gems each dropped their own ruby. The crafting table accepted [eight Vast Ores rubies around one Silent’s Gems ruby](images/outlands-mixed-ruby.png). It produced one Vast Ores ruby block. Unpacking it returned **nine Vast Ores rubies**. Keep your gems separate if you need a specific item ID. The test left ten gems from ten inputs, including one spare. This conversion does not establish that all recipes accept either ruby.

## What we tested

The Windows solo run used the nine-ZIP world, three client extras and stock JEI on Minecraft 26.4.1, Horizon `0342a42`, seed `4242`. The world had already been explored. We located ore in saved chunks and checked the actual blocks in game. Commands moved the player, cleared space beside the ore and provided tools, fuel and protection. The mining, furnace and crafting interactions used Survival controls. For each pickaxe we added two supplied ingots to one smelted ingot, plus two supplied blaze rods. Eight extra rubies came from a command.

| Dimension | Block | Tested coordinates | Drop |
| --- | --- | --- | --- |
| Overworld | Vast Ores tin | 86, 61, 578 | Raw tin, blast-smelted into one ingot |
| Overworld | Stellarite | 85, −49, 591 | Raw Stellarite |
| Overworld | Vast Ores deepslate ruby | 85, −25, 579 | Vast Ores ruby |
| Overworld | Silent’s Gems deepslate ruby | 95, −15, 580 | Silent’s Gems ruby |
| Nether | Moldavite | −483, 64, −512 | Moldavite |
| Nether | Infernium | −488, 9, −509 | Raw Infernium |
| End | Garnet | 31, 51, 1 | Garnet |
| End | Voidium | 15, 30, 7 and 16, 30, 7 | None with netherite, raw Voidium with Infernium |

The [survey](../tests/outlands-ore-survey.json) examined 6,634 Overworld, 502 Nether and 1,275 End chunks after the run. It counts chunks whose string palettes mention each ore and skips compound palettes. These are explored areas on one seed. The counts cannot establish ore abundance, expected yield or a match to ATM10.

To repeat the read-only survey, stop the game and point this command at a dimension’s region directory. Substitute `the_nether` or `the_end` for `overworld` as needed.

```powershell
python integrations/materials/survey.py PATH_TO_WORLD/dimensions/minecraft/overworld/region --outlands
```
