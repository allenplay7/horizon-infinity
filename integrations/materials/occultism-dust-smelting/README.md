# Optional Occultism dust smelting

This source-only content add-on lets a furnace turn **one Occultism copper, gold or iron dust into one matching vanilla ingot**. It targets Horizon 26.4.1 nightly `0342a42` with `occultism_horizon 0.14.0-alpha.1`. The current [Infinity Materials package](../README.md) and its locks remain separate.

## What it closes

The pinned Mekanism recipes match `mekanism:dust_copper`, `mekanism:dust_gold` and `mekanism:dust_iron` literally, independent of the common dust tags. The pinned Occultism data lacks corresponding furnace recipes for its three literal item IDs. Occultism's Crusher chooses the first available member of its result tag. The overlay is useful when that result is an Occultism dust.

Each added recipe uses one literal input, produces one ingot in 200 furnace ticks, and awards zero smelting XP. The recipe IDs belong to the overlay. Mekanism's Energized Smelter also queries vanilla smelting recipes when it has no machine-specific match. Its use of these overlays remains a gameplay check.

Silver is already shared through `#c:ingots/silver`. Occultism's block and nugget recipes accept both silver variants. Obsidian dust already crosses the shared tag through Mekanism infusing and Occultism crystallization. Both areas use their existing paths.

## Build the Max .36 update

The historical build remains at 0.1.0. For Max 119.8.36, build 0.1.1 with the exact
Occultism 0.14.1-alpha.1 dependency. The three recipes stay the same.

```powershell
python tools/stage-recipes.py --build-occultism-dusts infinity_occultism_dusts-0.1.1.hmod
```

The command checks the archive against the reviewed .36 lock before writing.
Choose an output path that does not already exist.

## Verify

Run from the pack repository:

```powershell
python -m unittest discover -s integrations/materials -p test_occultism_dust_smelting.py
```

The data uses Horizon's built-in `minecraft:smelting` serializer. Against the 39-package trial's static recipes and tags, the overlay added three recipes to the 2,991 supported recipes without a new input or resource conflict. The ingot-crushing recipes already return one dust and bypass the crushing multiplier. The source is available as a separate package layout. Test the three inputs in a vanilla furnace and the Energized Smelter on a disposable world, then reopen the save and repeat before promoting the add-on.
