# Workshop checks by mod

[Install](workshop-full.md) · [Known issues](limitations.md) · [Settings](workshop-config-index.md) · [Base Outlands checks](outlands-checks.md)

The [full Windows setup](workshop-full.md#what-passed) has **119 client packages, 104 server packages and 13 world ZIPs**. Search this page by name or package ID.

The last column links to the scope of each check. **Workshop with fix** covers the revised Lootr build. **Full Workshop** covers the earlier combined build. Other trials used different groups of mods. Each row covers only the named interaction. The [16-package dedicated gameplay session](workshop-play.md) used supplied materials. See the linked results for the conditions and limits of each check.

[Native projects](#native-projects) · [Shared archives](#shared-archives) · [Client only](#client-only) · [World packs](#world-packs)

## What still needs a playthrough

A [basic reactor powered the Builder and a Powah cell](workshop-reactor.md) in solo play. We also tested [Cyanite output across a restart](workshop-reactor.md#collect-cyanite-from-a-solid-access-port) and [Inferium growth and seed crafting](workshop-field.md). The [dragon fight and return trip](workshop-end.md) passed with supplied gear and travel assistance. Dragon resummoning and a multiplayer fight still need testing. [Two simultaneous guests](workshop-pair.md) tested shared storage, personal loot and reconnects.

## Native projects

| Package | Version | What was checked | Test setup |
| --- | --- | --- | --- |
| Carry On <br>`carryon` | 0.3.2 | Barrel moved with its contents | [Native trial](combined.md#multiplayer-gameplay-checks) |
| CC: Tweaked <br>`computercraft` | 0.2.88 | Program stored 42, full ROM absent | [Native trial](combined.md#multiplayer-gameplay-checks) |
| craftingpad <br>`craftingpad` | 0.4.1 | Opened 3×3 crafting on a dedicated guest | [Workshop with fix](workshop-play.md) |
| DimStorage <br>`dimstorage` | 0.2.37 | [Full inventory](workshop-smelter.md#try-it) and [dual hoppers across dimensions](workshop-dimensional.md#two-hoppers-on-the-same-channel). Older builds can lose or duplicate items | [DimStorage repair](workshop-dimensional.md) |
| easymagic <br>`easymagic` | 0.4.3 | Sword and lapis survived restart | [Field trial](trial-results.md) |
| ElevatorMod <br>`elevatorid` | 0.2.19 | Two-way travel over seven blocks | [Native trial](combined.md#multiplayer-gameplay-checks) |
| EnderStorage <br>`enderstorage` | 0.2.26 | Recovered 11 emeralds and [tested 16 contested withdrawals](workshop-pair.md) | [Workshop with fix](workshop-play.md) |
| Expanded Delight <br>`expandeddelight` | 0.6.2 | [Cinnamon sapling and tree](workshop-checks.md#cinnamon-saplings-and-xnet-blocks), cinnamon rice and four juices | [Kitchen test](workshop-kitchen.md) |
| Extreme Reactors <br>`bigreactors` | 0.2.38 | [Basic reactor supplied two taps](workshop-reactor.md) and switched the power port both ways | [Workshop with fix](workshop-play.md) |
| Farmer's Delight <br>`farmersdelight` | 0.5.6 | [Stove and food textures](workshop-checks.md), cooking and serving across restarts. [Both guests received tomato seeds](workshop-pair.md#personal-lootr-chest) | [Kitchen test](workshop-kitchen.md) |
| Functional Storage <br>`functionalstorage` | 0.2.31 | Recovered seven flint after restart | [Workshop with fix](workshop-play.md) |
| Gateways to Eternity <br>`gateways` | 0.2.37 | Command listed six entries | [Native trial](combined.md#multiplayer-gameplay-checks) |
| grindenchantments <br>`grindenchantments` | 0.4.2 | Sharpness transferred to a book | [Field trial](trial-results.md) |
| Hippeds JEI + Foundry Item Guide <br>`jei_hzn` | 0.10.12+foundry.17.2 | [Recipe lookup](combined.md#native-recipe-viewer) and transfer to Foundry, wired ME terminals and the [wireless crafting grid](workshop-wireless.md#send-a-recipe-from-jei) | [Solo](workshop-terminal.md) · [Two guests](workshop-terminal.md#two-players-sharing-one-cell) |
| Integrated Dynamics <br>`integrateddynamics` | 0.2.49 | Coal generated energy | [Workshop with fix](workshop-play.md) |
| Iron Furnaces: Foundry Edition <br>`ironfurnaces_foundry` | 0.3.5-dev.17 | Resumed mid-batch with XNet and held eight ingots while storage was full | [Workshop solo](workshop-smelter.md#try-it) |
| Lootr for Horizon <br>`lootr` | 0.4.7+hz.0342a42 | 104 claims survived restart. [Two simultaneous players kept separate loot](workshop-pair.md#personal-lootr-chest) | [Workshop with fix](workshop-full.md#personal-loot) |
| Mekanism for Horizon <br>`mekanism` | 0.4.0+hz.0342a42 | Cable powered ore processing | [Native trial](results.md) |
| Mekanism: Tools <br>`mekanismtools` | 0.2.9 | Refined Obsidian Pickaxe opened cages and the sword damaged the dragon | [Workshop solo](workshop-end.md#stronghold-and-dragon) |
| Mining Gadgets <br>`mininggadgets` | 0.2.25 | Mining stone consumed 200 FE | [Native trial](combined.md#multiplayer-gameplay-checks) |
| Mystical Agriculture <br>`mysticalagriculture` | 0.2.46 | [Grew, harvested, crafted seeds and replanted Inferium](workshop-field.md) | [Workshop with fix](workshop-play.md) |
| Occultism <br>`occultism_horizon` | 0.14.0-alpha.1 | Spirit Fire converted a diamond. [Silver storage](workshop-silver.md#what-comes-out-of-storage) | [Field trial](trial-results.md) |
| Powah <br>`powah` | 0.2.78 | Cell [received 48,000 FE through XNet](workshop-smelter.md#try-it) and [retained reactor energy](workshop-reactor.md) | [Harvest trial](harvest-results.md) |
| Radiant Gear <br>`radiantgear` | 0.4.2 | A Wearable Lantern lit the room while equipped. Removing it restored darkness with both hands empty and Dynamic lights enabled. | [Workshop with fix](workshop-play.md) |
| RFTools Builder <br>`rftoolsbuilder` | 0.2.39 | [Three placements at 500 FE each](workshop-reactor.md), a 5×5×5 card check and a [quarry duplication issue](limitations.md#quarry-output-in-workshop) | [Workshop with fix](workshop-play.md) |
| RFToolsBase <br>`rftoolsbase` | 0.2.34 | Frame resolved four XNet recipes | [Harvest trial](harvest-results.md) |
| Storage Delight <br>`storagedelight` | 0.2.7 | Drawer contents survived six rejoins | [Full Workshop](workshop-full.md#what-passed) |
| Things <br>`things` | 0.4.3 | Glove applied Haste II | [Field trial](trial-results.md) |
| Tom's Simple Storage <br>`toms_storage` | 0.4.1 | Extracted three ingots | [Native trial](combined.md#multiplayer-gameplay-checks) |
| Trinkets <br>`trinkets` | 0.4.4 | Glove stayed equipped | [Field trial](trial-results.md) |
| universalbonemeal <br>`universalbonemeal` | 0.4.2 | Cactus grew and persisted | [Field trial](trial-results.md) |
| XNet <br>`xnet` | 0.2.51 | [Three item channels and a power channel](workshop-smelter.md) ran together. Paired controllers handled full barrels across dimensions. [Five replacement models rendered](workshop-checks.md#cinnamon-saplings-and-xnet-blocks) | [Dedicated server](workshop-xnet.md#what-passed) |
| YUNG's Bridges <br>`yungsbridges` | 0.4.2 | River crossing persisted | [Field trial](trial-results.md) |

## Shared archives

| Package | Version | What was checked | Test setup |
| --- | --- | --- | --- |
| Additional Lights <br>`additional_lights` | 3.1.5 | See individual result and limitations | [Outlands](outlands-checks.md) |
| Applied Energistics 2 (Horizon preview) <br>`ae2_horizon` | 0.8.7-preview.12.1+infinity.4 | [Both knives and seven ingots](workshop-anchors.md). [11 crystals recovered](workshop-full.md#what-passed) in the earlier trial. [Parallel orders](workshop-wireless.md#run-two-orders-together) and [CPU repair, travel and Level Emitter](workshop-wireless.md#travel-during-a-crafting-job) | [Solo](workshop-terminal.md) · [Two guests](workshop-terminal.md#two-players-sharing-one-cell) · [Shared CPU and display fix](workshop-terminal.md#keep-the-cpu-display-in-sync) |
| AutoPickup <br>`autopickup` | 1.4.21 | See individual result and limitations | [Outlands](outlands-checks.md) |
| Chunk Map <br>`chunkmap` | 0.3.0+infinity.1 | 60 colours present on rejoin | [Workshop trial](combined.md#workshop-with-outlands) |
| ClickThrough <br>`clickthrough` | 0.3.1 | See individual result and limitations | [Outlands](outlands-checks.md) |
| Clumps <br>`clumps` | 26.3.2 | See individual result and limitations | [Outlands](outlands-checks.md) |
| Compact Blocks <br>`compact_blocks` | 0.1.0 | Stonecutter conversions | [Outlands](compression.md) |
| Crate Delight <br>`cratedelight` | 26.7.1-horizon.3 | Crafted an apple crate | [Workshop with fix](workshop-play.md) |
| Crystalix <br>`crystalix` | 0.2.3 | See individual result and limitations | [Outlands](outlands-checks.md) |
| Day Counter <br>`day_counter` | 1.0.0 | See individual result and limitations | [Outlands](outlands-checks.md) |
| End's Delight <br>`ends_delight` | 2.5-horizon.5 | Crafted a chorus fruit crate and [made ender congee and chorus fruit wine](workshop-kitchen.md) | [Workshop with fix](workshop-play.md) |
| Factory Blocks <br>`factory_blocks` | 1.4.2 | See individual result and limitations | [Outlands](outlands-checks.md) |
| Flesh to Leather <br>`flesh_to_leather` | 1.0.0 | See individual result and limitations | [Outlands](outlands-checks.md) |
| GearBox WAILA <br>`gearbox_waila` | 0.1.2+infinity.1 | Drawer identified after rejoining | [Full Workshop](workshop-full.md#what-passed) |
| Horizon Infinity Materials <br>`infinity_materials` | 0.1.1-atm8.8 | Silver crafted and used in furnace. [Mixed silver rods](workshop-silver.md) | [Native trial](results.md) |
| Horizon Infinity Occultism Dust Smelting <br>`infinity_occultism_dusts` | 0.1.0 | Three dusts smelted into ingots | [Harvest trial](harvest-results.md) |
| Infinity Core <br>`infinity_core` | 0.1.0 | Core crafted with two Relays | [Native trial](results.md) |
| Infinity Expedition <br>`infinity_expedition` | 0.1.0 | Quest progression | [Outlands](outlands-core.md) |
| Infinity Expedition · Core <br>`infinity_expedition_core` | 0.1.0 | Final quest and rewards | [Outlands](outlands-core.md) |
| Infinity Expedition · Foundry and Lootr <br>`infinity_expedition_frontier` | 0.1.1 | Both guests kept their own milestones | [Workshop with fix](workshop-full.md#personal-loot) |
| Infinity Expedition · Harvest Quartermaster <br>`infinity_expedition_harvest` | 0.1.0 | Six quest milestones saved | [Workshop trial](combined.md#earlier-workshop-results) |
| Infinity Expedition · Mekanism <br>`infinity_expedition_mechanical` | 0.1.0 | All six item objectives awarded 99 XP total. Completions and XP survived a dedicated server restart. | [Workshop with fix](workshop-play.md) |
| Infinity Local World Registrations <br>`infinity_local_world_registrations` | 0.1.0 | Local world data | [World checks](world-checks.md) |
| Infinity Nexus Core <br>`infinity_nexus_core` | 1.0.1+infinity.1 | See individual result and limitations | [Outlands](outlands-checks.md) |
| Infinity Nexus Miner <br>`infinity_nexus_miner` | 1.0.2+infinity.1 | Miner and contents recovered | [Full Workshop](workshop-full.md#what-passed) |
| Infinity Power <br>`infinity_power` | 0.1.0 | Casing recipe unlocked | [Harvest trial](harvest-results.md) |
| Infinity Workshop <br>`infinity_workshop` | 0.1.0 | Refined glowstone pickaxe crafted | [Workshop trial](combined.md#earlier-workshop-results) |
| Karak Tea <br>`karak_house` | 0.2.0 | See individual result and limitations | [Outlands](outlands-checks.md) |
| Kotost Gems <br>`kotost_gems` | 0.2.0 | See individual result and limitations | [Outlands](outlands-checks.md) |
| Kotost Mage Items <br>`kotost_mage_items` | 0.6.2 | See individual result and limitations | [Outlands](outlands-checks.md) |
| Librarian Filter <br>`librarian_filter` | 0.1.0 | See individual result and limitations | [Outlands](outlands-checks.md) |
| Macaw's Doors <br>`mcwdoors` | 0.1.0 | See individual result and limitations | [Outlands](outlands-checks.md) |
| Macaw's Fences and Walls <br>`mcwfences` | 1.0.1 | See individual result and limitations | [Outlands](outlands-checks.md) |
| Macaw's Paths and Pavings <br>`mcwpaths` | 0.1.0 | See individual result and limitations | [Outlands](outlands-checks.md) |
| Macaw's Trapdoors <br>`mcwtrpdoors` | 1.1.5 | See individual result and limitations | [Outlands](outlands-checks.md) |
| Mo' Structures <br>`mostructures` | 0.1.1 | See individual result and limitations | [Outlands](outlands-checks.md) |
| MoogsVoyagerStructures <br>`mvs` | 0.1.0 | See individual result and limitations | [Outlands](outlands-checks.md) |
| More Villages <br>`villages` | 1.0.0 | See individual result and limitations | [Outlands](outlands-checks.md) |
| Nether Star Crafting <br>`netherstarrecipe` | 1.0.0 | Crafted a Nether Star | [Workshop with fix](workshop-play.md) |
| Nether's Delight <br>`nethersdelight` | 4.1.1-horizon.5 | Crafted a blackstone furnace and [made strider moss stew and magma gelatin](workshop-kitchen.md) | [Workshop with fix](workshop-play.md) |
| Nismo's Better Double Doors <br>`nismos_better_double_doors` | 1.0.1 | Both doors opened after enabling | [Workshop trial](combined.md#workshop-with-outlands) |
| Ocean's Delight <br>`oceansdelight` | 1.0.2-horizon.4 | Crafted a Tentacle on a Stick and [made guardian soup and braised sea pickle](workshop-kitchen.md) | [Workshop with fix](workshop-play.md) |
| Papillon Combat Animations <br>`papillon_combat` | 1.0.0 | See individual result and limitations | [Outlands](outlands-checks.md) |
| Papillon Compass <br>`papillon_compass` | 1.0.0 | See individual result and limitations | [Outlands](outlands-checks.md) |
| Refined Storage Horizon <br>`refined_storage_horizon` | 2.1.9+infinity.3 | Disk retrieval after restart | [Full Workshop](workshop-full.md#what-passed) |
| Regions Unexplored <br>`regions_unexplored` | 0.5.12 | Four collision fixes crafted and [Blue Crystalite rendered](workshop-reactor.md#blue-crystalite) | [Harvest trial](harvest-results.md) |
| Repurposed Structures (Outposts, Witch Huts, Mineshafts and Ruins) <br>`repurposed_structures` | 0.1.11 | See individual result and limitations | [Outlands](outlands-checks.md) |
| Right-Click Crops <br>`right_click_crops` | 2.0.1 | See individual result and limitations | [Outlands](outlands-checks.md) |
| Salvage <br>`salvage` | 1.2.0 | See individual result and limitations | [Outlands](outlands-checks.md) |
| Silent's Gems <br>`silentgems` | 5.2.0 | All 28 ore families found in solo and on the server. [Three gem round trips](workshop-silver.md#what-comes-out-of-storage) | [Three dimensions](workshop-terrain.md) |
| Silk Spawners <br>`silk_spawners` | 1.3.0 | See individual result and limitations | [Outlands](outlands-checks.md) |
| Simply Light <br>`simplylight` | 0.2.3 | See individual result and limitations | [Outlands](outlands-checks.md) |
| Underground Villages Mod <br>`underground_villages` | 0.1.2 | See individual result and limitations | [Outlands](outlands-checks.md) |
| Useful Armory <br>`useful_armory` | 0.1.6 | See individual result and limitations | [Outlands](outlands-checks.md) |
| Vast Compressed <br>`vastcompressed` | 0.1.1 | See individual result and limitations | [Outlands](outlands-checks.md) |
| Vast Depths <br>`vastdepths` | 0.4.2 | See individual result and limitations | [Outlands](outlands-checks.md) |
| Vast Ores <br>`vastores` | 0.4.1 | All seven repaired silver recipes and both furnace types | [Silver](workshop-silver.md) |
| Vast Star <br>`vaststar` | 0.1.1 | Replacement Valor Core recipe unlocked | [Full Workshop](workshop-full.md#what-passed) |
| Vast Unify <br>`vastunify` | 0.1.0 | [260 recipe rules](economy.md#full-workshop) and gem storage conversions | [Storage](workshop-silver.md#what-comes-out-of-storage) |
| Vein Miner <br>`gearbox_veinminer` | 0.1.3 | See individual result and limitations | [Outlands](outlands-checks.md) |
| Wearable lanterns <br>`trinketlantern` | 1.0.1-horizon.3 | Lantern equipped in slot 310 | [Workshop with fix](workshop-play.md) |
| Wild Ruins <br>`wildruins` | 1.0.0 | See individual result and limitations | [Outlands](outlands-checks.md) |
| Workshop Capstone · Frontier Beacon Core <br>`infinity_workshop_capstone` | 0.1.0 | Beacon Core crafted and kept | [Workshop trial](combined.md#workshop-with-outlands) |
| Xtones Reworked <br>`xtonesreworked` | 1.1.1-1.21.1 | See individual result and limitations | [Outlands](outlands-checks.md) |
| YUNG's Better Desert Temples <br>`betterdeserttemples` | 0.2.4 | See individual result and limitations | [Outlands](outlands-checks.md) |
| YUNG's Better End Island <br>`betterendisland` | 0.2.2 | Manually placed platform persisted. [Two fresh worlds showed no automatic central arena replacement](workshop-play.md#end-island). A [later solo fight](workshop-end.md) used the original arena. | [Workshop with fix](workshop-play.md) |
| YUNG's Better Jungle Temples <br>`betterjungletemples` | 0.2.0 | See individual result and limitations | [Outlands](outlands-checks.md) |
| YUNG's Better Nether Fortresses <br>`betterfortresses` | 0.2.4 | See individual result and limitations | [Outlands](outlands-checks.md) |
| YUNG's Better Ocean Monuments <br>`betteroceanmonuments` | 0.2.2 | See individual result and limitations | [Outlands](outlands-checks.md) |
| YUNG's Better Strongholds <br>`betterstrongholds` | 0.2.6 | Opened a 12-eye portal and returned after restart | [Workshop solo](workshop-end.md#stronghold-and-dragon) |
| YUNG's Better Witch Huts <br>`betterwitchhuts` | 0.2.0 | See individual result and limitations | [Outlands](outlands-checks.md) |

## Client only

| Package | Version | What was checked | Test setup |
| --- | --- | --- | --- |
| AppleSkin + <br>`appleskin_plus` | 2.0.1 | See individual result and limitations | [Outlands](outlands-checks.md) |
| Better Ping Display <br>`betterpingdisplay` | 1.0.2 | See individual result and limitations | [Outlands](outlands-checks.md) |
| Block Meter <br>`blockmeter` | 0.1.0 | See individual result and limitations | [Outlands](outlands-checks.md) |
| Boat Item View <br>`boatiview` | 1.0.3 | See individual result and limitations | [Outlands](outlands-checks.md) |
| Durability Viewer <br>`durabilityviewer` | 1.13.1+infinity.1 | Low durability warnings | [Tool wear](outlands-hud.md#tool-wear-and-repair) |
| Enchantment Descriptions <br>`ench_desc` | 1.0.5 | See individual result and limitations | [Outlands](outlands-checks.md) |
| FPS Counter <br>`fps_overlay` | 3.0.4 | FPS display | [Client trial](client-extras.md) |
| Inventory HUD Next <br>`inventory_hud_next` | 1.0.0 | See individual result and limitations | [Outlands](outlands-checks.md) |
| Item Scroller for Horizon <br>`item_scroller` | 0.5.1 | See individual result and limitations | [Outlands](outlands-checks.md) |
| Particle Rain (unofficial port) <br>`particlerain` | 0.1.0 | Weather particles | [Client trial](client-extras.md) |
| Shulker Box Tooltip <br>`shulkerboxtooltip_hzn` | 1.0.3 | See individual result and limitations | [Outlands](outlands-checks.md) |
| Smooth Swapping <br>`smooth_swapping` | 1.0.0 | Inventory animation | [Client trial](client-extras.md) |
| SnapLook <br>`snaplook` | 0.1.1 | See individual result and limitations | [Outlands](outlands-checks.md) |
| TotemCounter <br>`totemcounter` | 1.1.8 | See individual result and limitations | [Outlands](outlands-checks.md) |
| Zoom <br>`zoom` | 3.0.5 | See individual result and limitations | [Outlands](outlands-checks.md) |

## World packs

Both roles use the same files. The [world checks](world-checks.md) describe visits and loot for individual structures. The [recipe report](late-crafts.md) covers the crafting changes. We confirmed all 13 ZIPs were enabled on the dedicated test server.

- `explorify.zip`
- `illager-warship-local.zip`
- `infinity_powah_loot-0.1.0.zip`
- `nether-trials-local.zip`
- `nullscape.zip`
- `structory-towers.zip`
- `structory.zip`
- `supplement-small-structures.zip`
- `towns-and-towers.zip`
- `zz_infinity_deserts.zip`
- `zz_infinity_regions_recipes.zip`
- `zzz_infinity_endgame.zip`
- `zzz_infinity_features.zip`
