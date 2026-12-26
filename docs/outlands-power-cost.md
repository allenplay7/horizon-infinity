# Outlands storage and Miner shopping list

[Build the powered network](outlands-power.md) / [Install Outlands](setup.md)

Derived from the locked Refined Storage 2.1.9 and Infinity Nexus Miner 1.0.2 recipes.
Vanilla items count as finished ingredients. The totals include furnace fuel for the modded parts.
The list covers ordinary undyed parts. Place the Grid and Disk Drive next to the Controller and insert the 1k disk.

| Crafting goal | Vanilla ingredients | Left after crafting |
| --- | --- | --- |
| Controller, Disk Drive, Grid and 1k disk | 1 chest, 3 coal, 2 diamonds, 8 glass, 1 glowstone dust, 2 gold ingots, 32 iron ingots, 24 Nether quartz, 10 redstone dust, 1 slimeball, 3 stone, 2 string | 2 Processor Binding, 1 Quartz Enriched Iron |
| Miner and one coal | 4 planks, 1 amethyst shard, 1 barrel, 1 coal, 3 copper blocks, 2 ender pearls, 2 netherite pickaxes, 4 polished deepslate | None |
| Both goals | 4 planks, 1 amethyst shard, 1 barrel, 1 chest, 4 coal, 3 copper blocks, 2 diamonds, 2 ender pearls, 8 glass, 1 glowstone dust, 2 gold ingots, 32 iron ingots, 2 netherite pickaxes, 4 polished deepslate, 24 Nether quartz, 10 redstone dust, 1 slimeball, 3 stone, 2 string | See leftovers above. |

## Furnace order

Set aside **3 coal for the furnace** and **one coal for the Miner**. The 19 smelts take 3,800 ticks (190 seconds at 20 TPS) in one standard furnace. Long pauses between batches can burn extra fuel.

1. Start 13 Nether quartz with two coal. Keep the other 11 quartz for crafting.
2. Make the enriched iron, binding, casings and Miner while the quartz smelts.
3. Use six silicon to craft two raw processors of each grade. Save seven silicon for the Controller and disk part.
4. Add the third coal and smelt the three pairs in succession. Collect each pair before switching grades.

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

## Dedicated Survival crafting check

A fresh non-operator Survival guest started with an empty inventory on Nightly `0342a42` (pack commit `d7b9527`). Full Outlands had 68 client archives, 53 server archives and 10 world ZIPs.
The server supplied the vanilla ingredients, with four oak planks for the plank tag and seven coal in total. It also supplied the crafting table and furnace. Gathering the ingredients in Survival remains unverified.

The guest made and counted all **20 recipe outputs** through the crafting and furnace screens. The 19 smelts used 3 coal. The guest placed the crafted blocks and fed 1 coal into the Miner. After 3 seconds, the ordinary Controller held 200 FE and the Miner held 7,772 FE.

The guest deposited 3 coal, 2 Processor Binding, 1 Quartz Enriched Iron into the crafted 1k disk. After restarting the client and server, the guest started with an empty inventory and shift-clicked all 6 items back out. The disk was empty afterwards.

[Crafting the Miner](images/craft-miner.png) · [Crafting the Grid](images/craft-grid.png) · [Test record](../tests/starter-crafts.json)

The Miner can burn coal before the structure check. One coal supplies 8,000 FE to its own buffer. Mining runs require structure blocks and a component outside this shopping list.
