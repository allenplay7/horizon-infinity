# Horizon Infinity Materials

Optional content add-on for the locked Horizon 26.4.1 native preview. Install the same [materials package](build/infinity_materials-0.1.0.hmod) on the server and each client that joins. Keep the add-on enabled for worlds that contain Silver Ingots. It has its own mod ID, `infinity_materials`, and depends on the pinned Mekanism port.

## Material changes

- Adds `infinity_materials:silver_ingot` to `#c:ingots/silver`. Craft one Silver Ingot from two vanilla iron ingots and one vanilla gold ingot in any arrangement. The recipe consumes all three inputs. The item uses the vanilla iron ingot model and has its own display name.
- Adds matching block and item tags under `#c:ores/` for Mekanism fluorite, lead, osmium, tin, and uranium, with both stone and deepslate variants. Infinity Nexus Miner retains the recipes, upgrade levels, energy costs, and outputs from its upstream package.
- The miner's salt and sulfur integrations still lack matching ore blocks in this Mekanism build. Its existing Mekanism salt item and sulfur dust item are not equivalent to ore blocks.

## Ore placement

The pinned SDK accepts flattened `minecraft:ore` definitions in `worldgen/feature/`. The add-on defines one configured feature and one placed feature per ore under its own namespace. A single `neoforge:add_features` modifier adds the five placed features to the Overworld biome tag at the `underground_ores` step. Features replace the vanilla stone or deepslate ore-replaceable tags. They place the blocks already registered by Mekanism and preserve Mekanism's drop tables.

| Ore | Attempts per chunk | Vein parameter | Y range | Air exposure discard chance |
| --- | --- | --- | --- | --- |
| Fluorite | 2 | 5 | −48 to 24 | 25% |
| Lead | 2 | 5 | −48 to 16 | 35% |
| Osmium | 4 | 6 | −56 to 40 | 20% |
| Tin | 3 | 5 | −24 to 64 | 15% |
| Uranium | 1 | 4 | −60 to −16 | 65% |

These are initial balance settings. Attempts are placement starts, not guaranteed vein or block counts. Newly generated chunks can receive the ores. The package contains no retrogen, recipes for free ore, or changes to existing terrain. Use either this ore-generation package or another integration that supplies the same Mekanism ores. The build guard checks the locked package inputs for overlapping files and data-defined generation of the same blocks. It cannot inspect extra world datapacks or predict dynamic generation in arbitrary code.

The package uses forms accepted by the pinned worldgen decoder. Archive and profile checks are automated. In a [dedicated test](../../tests/native-network.json), a player crafted silver and used the tag to craft a Foundry silver furnace. A separate 48-block survey found all five ore types in fresh terrain. The miner still needs an extraction test. Inputs were supplied through the console.

The separate [Occultism Dust Smelting add-on](occultism-dust-smelting/README.md) supplies three furnace recipes for the optional Occultism trial. It has its own package ID and dependency.

## ATM10 ore settings

**For Workshop with Outlands**, run the following after [adding the late recipes](../../docs/late-crafts.md) and before the first world start. Use the same trial root for both commands. The first command checks both sides without changing them.

```powershell
python tools/align-ores.py .\trial
python tools/align-ores.py .\trial --apply
```

The tool installs the ATM10 Materials variant and updates the Workshop Capstone dependency together. It keeps the original Capstone recipe. Replacing Materials alone prevents Capstone from loading, which breaks the Valor Core recipe and stops the server. Keep these packages paired for the life of the save. There is no need to recompile the native client.

**For the earlier 18-input profile only**, build the alternative Materials package with the same inputs as the original. Use Python 3.11 or newer.

```sh
python integrations/materials/build-materials.py native-artifacts wasm-artifacts --atm-ores
```

Use only one Materials archive per profile. In a stopped disposable profile, move the original outside the mods directory and put `infinity_materials-0.1.1-atm8.8.hmod` in its place on both sides. This experimental variant has a different checksum and is outside the standard installer lock. The original release stays unchanged.

The [8.8 settings snapshot](../../database/atm-settings.json) supplies ten bands for five ores. These use the original vein sizes, height anchors, distribution shapes, plateaus and air discard probabilities. The per-chunk attempts sum to 8 for fluorite, 8 for lead, 79 for osmium, 26 for tin and 11 for uranium. Upper osmium alone makes 65 attempts. Many can fall in empty space. Actual yields depend on the terrain and generator. Salt remains unavailable.

### Full Workshop trial

The [matched survey](../../tests/workshop-ore-survey.json) compared 675 Overworld chunk positions on seed `4242` with the [13 world ZIPs](../../docs/structures.md). Both runs used the same engine, mods and world packs apart from the paired Materials and Capstone change.

| Ore | Original stone / deepslate | ATM10 bands stone / deepslate |
| --- | --- | --- |
| Fluorite | 137 / 341 | 296 / 654 |
| Lead | 96 / 364 | 526 / 642 |
| Osmium | 333 / 442 | 636 / 621 |
| Tin | 370 / 211 | 661 / 541 |
| Uranium | 0 / 270 | 22 / 661 |

Each number counts chunks whose saved string palettes mention the ore. A chunk may appear in both columns. This check measures presence. Total block counts and Java yield parity remain unverified. To compare two stopped worlds at matching coordinates, run `python integrations/materials/survey.py NEW_REGION_DIR --baseline OLD_REGION_DIR` with each world's Overworld region directory.

### Earlier terrain check

On Nightly `0342a42`, a fresh disposable dedicated world with the 25-project native build and the alternative archive loaded successfully. The [survey of 144 saved chunks](../../tests/atm-ore-survey.json) found both stone and deepslate entries for all five ores. The survey counts chunks containing each name in string palettes. It skips compound palettes and does not measure block counts or establish equal yields. This new world had no repair ZIPs, so the six Powah loot errors returned alongside the known Lootr, sprite and VastStar errors. The original Harvest world retained its fixes.

To repeat the check on a stopped server with inline zlib region files, run the following command from the project root.

```sh
python integrations/materials/survey.py WORLD/dimensions/minecraft/overworld/region
```

## Rebuild

Run from the project root with Python 3.11 or later, passing the directories containing the exact 18 artifacts from both lockfiles.

```sh
python integrations/materials/build-materials.py native-artifacts wasm-artifacts
python -m unittest discover -s tests -p test_materials.py
```
