# Outlands storage and Miner shopping list

[Build the powered network](outlands-power.md) / [Install Outlands](setup.md)

Derived from the locked Refined Storage 2.1.9 and Infinity Nexus Miner 1.0.2 recipes.
Vanilla items count as finished ingredients. Include fuel for the furnace separately if using fuel-based smelting.
The list covers ordinary undyed parts. Place the Grid and Disk Drive next to the Controller and insert the 1k disk.

| Crafting goal | Vanilla ingredients | Left after crafting |
| --- | --- | --- |
| Controller, Disk Drive, Grid and 1k disk | 1 chest, 2 diamonds, 8 glass, 1 glowstone dust, 2 gold ingots, 32 iron ingots, 24 Nether quartz, 10 redstone dust, 1 slimeball, 3 stone, 2 string | 2 Processor Binding, 1 Quartz Enriched Iron |
| Miner and one coal | 4 planks, 1 amethyst shard, 1 barrel, 1 coal, 3 copper blocks, 2 ender pearls, 2 netherite pickaxes, 4 polished deepslate | None |
| Both goals | 4 planks, 1 amethyst shard, 1 barrel, 1 chest, 1 coal, 3 copper blocks, 2 diamonds, 2 ender pearls, 8 glass, 1 glowstone dust, 2 gold ingots, 32 iron ingots, 2 netherite pickaxes, 4 polished deepslate, 24 Nether quartz, 10 redstone dust, 1 slimeball, 3 stone, 2 string | See leftovers above. |

## Crafting and smelting

`/` separates crafting rows. A dot marks an empty slot. The middle column counts finished items. Ingredients and layouts show one batch. IDs omit the namespace.

| Result | Make | Layout and ingredients |
| --- | ---: | --- |
| Quartz Enriched Iron (`hierro_enriquecido`) | 40 | `II/IQ` · I `iron_ingot`, Q `quartz` |
| Processor Binding (`aglutinante_procesador`) | 8 | `SLS` · S `string`, L `slime_ball` |
| Silicon (`silicio`) | 13 | Smelt 1 `quartz` |
| Raw Advanced Processor (`procesador_crudo_avanzado`) | 2 | Shapeless · 1 `diamond`, 1 `redstone`, 1 `aglutinante_procesador`, 1 `silicio` |
| Advanced Processor (`procesador_avanzado`) | 2 | Smelt 1 `procesador_crudo_avanzado` |
| Machine Casing (`carcasa_maquina`) | 3 | `EEE/ESE/EEE` · E `hierro_enriquecido`, S `stone` |
| Controller (`controlador_red`) | 1 | `EPE/SMS/ESE` · E `hierro_enriquecido`, P `procesador_avanzado`, S `silicio`, M `carcasa_maquina` |
| Disk Drive (`drive_almacen`) | 1 | `ECE/EME/EPE` · E `hierro_enriquecido`, C `chest`, M `carcasa_maquina`, P `procesador_avanzado` |
| Raw Improved Processor (`procesador_crudo_mejorado`) | 2 | Shapeless · 1 `gold_ingot`, 1 `redstone`, 1 `aglutinante_procesador`, 1 `silicio` |
| Improved Processor (`procesador_mejorado`) | 2 | Smelt 1 `procesador_crudo_mejorado` |
| Raw Basic Processor (`procesador_crudo_basico`) | 2 | Shapeless · 1 `iron_ingot`, 1 `redstone`, 1 `aglutinante_procesador`, 1 `silicio` |
| Basic Processor (`procesador_basico`) | 2 | Smelt 1 `procesador_crudo_basico` |
| Construction Core (`nucleo_construccion`) | 1 | Shapeless · 1 `glowstone_dust`, 1 `procesador_basico` |
| Destruction Core (`nucleo_destruccion`) | 1 | Shapeless · 1 `quartz`, 1 `procesador_basico` |
| Grid (`panel_almacen_1`) | 1 | `PCG/EMG/PDG` · P `procesador_mejorado`, C `nucleo_construccion`, G `glass`, E `hierro_enriquecido`, M `carcasa_maquina`, D `nucleo_destruccion` |
| Storage Housing (`carcasa_disco`) | 1 | `GRG/R.R/EEE` · G `glass`, R `redstone`, E `hierro_enriquecido` |
| 1k Storage Part (`pieza_almacen_1k`) | 1 | `SES/GRG/SGS` · S `silicio`, E `hierro_enriquecido`, G `glass`, R `redstone` |
| 1k Storage Disk (`disco_1k`) | 1 | Shapeless · 1 `carcasa_disco`, 1 `pieza_almacen_1k` |
| Wood Structure (`wood_structure`) | 1 | `BAB/ACA/BAB` · A `polished_deepslate`, B `planks`, C `amethyst_shard` |
| Miner (`miner`) | 1 | `ABA/CDC/EEE` · A `netherite_pickaxe`, B `barrel`, C `ender_pearl`, D `wood_structure`, E `copper_block` |

## What this establishes

The Miner fuel slot can consume coal before the structure check. One coal is rated at 8,000 energy in the Miner's own buffer. Structure blocks and components are needed for mining runs and are outside this shopping list.
This audit covers ingredients. The [power and storage test](outlands-power.md) used a 64k disk and supplied items. Gathering every ingredient in Survival remains unverified.
