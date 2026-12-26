# Outlands per-mod checks

[Outlands setup and results](outlands.md) · [Known limitations](limitations.md) · [Workshop configuration index](workshop-config-index.md) · [Exact package versions and sides](ports/included.md#experimental-4--outlands)

Base Outlands ran on Windows with Minecraft 26.4.1 and Horizon nightly `0342a42`. The 62-package client opened a fresh solo world at seed `4242` and reopened it. A 50-package dedicated server accepted one local Windows guest and saved all three dimensions on shutdown. The smoke run does not verify that every hook executed or every resource loaded. [Outlands test record](../tests/windows-outlands.json)

**Earlier trial** and **Workshop** observations apply to those separate profiles. They supplement the base smoke check. Command lookups and recipe unlocks verify that the specific IDs resolve. They leave natural acquisition, crafting, progression and larger multiplayer sessions open. [Registry fixture](../tests/network.json), [AE2 storage](../tests/storage.json), [Expansion multiplayer](../tests/expanded-network.json), [Field trial](trial-results.md#field-trial), [Frontier record](../tests/windows-frontier.json), [Workshop Outlands](../tests/workshop-outlands.json)

## Test conditions

The solo checks used a disposable world, fixture items and commands. They exercised the original 62 mods with the eight world ZIPs and the corrected Certus condition. The separate Workshop Survival journey used ordinary controls. A single observation tests the named interaction only. The last column lists work that is still open.

## Dedicated server review

One guest joined a loopback server with the eight world ZIPs. The first sweep found **5,123 of 5,181** recipe IDs across 22 packages. Of those, 5,101 unlocked and 22 were already known. The only missing IDs belonged to Infinity Nexus Miner. After correcting the AE2 condition, the guest rejoined and the server accepted the Certus recipe. The retest covered all 123 Miner IDs. A recipe unlock shows registration. It does not prove that the machine produces the output.

[Recipe and location evidence](../tests/outlands-review.json) · [Guest inventory](images/outlands-hud.png) · [JEI width check](images/outlands-jei.png)

| Package | Recorded result | Next gameplay check |
| --- | --- | --- |
| Additional Lights | Server recognized all 52 recipe IDs. | Craft, place and toggle lights. |
| AppleSkin + | Visible yellow markers on the food bar. The exact saturation calculation remains unchecked. | Hunger and saturation overlays. |
| Applied Energistics 2 (unofficial Horizon port) | Server recognized all 526 recipe IDs. Server located `ae2:meteorite` at X 112, Z 144. Earlier trials: online controller, powered drive and 1k cell in registry multiplayer. Native preview imported, persisted and exported two ingots. | Survival sourcing and broader automation. |
| AutoPickup | Earlier trial: two oak logs collected and retained after restart. | Full inventory and varied drops. |
| Better Ping Display | Latency text appeared in the player list. The original label overlapped the guest name. The shorter label still sits close to the name and bars. | Ping display in multiplayer. |
| Block Meter | M opened Chunk Map with the original controls. After moving Block Meter to J, a temporary Y binding for measurement produced an outline. Mouse 4 remains the default measurement key. | Measure a block span and change mode. |
| Boat Item View | A held diamond pickaxe remained visible while rowing an oak boat. | Held-item rendering while boating. |
| Chunk Map | Workshop texture trial: 60 map colours loaded after a local ElevatorID texture fix, with zero missing colours reported on reopen. | Base Outlands map UI, exploration and persistence. |
| ClickThrough | A normal click on a wall sign opened the chest behind it. | Interact through the intended blocks. |
| Clumps | Two overlapping XP orbs valued 2 and 3 became one orb valued 5 with count 1. | Orb merging and XP conservation. |
| Crystalix | Server recognized all 4 recipe IDs. | Craft and place blocks and inspect visuals. |
| Day Counter | Outlands dedicated: command reported 24,000 ticks per day. | Day rollover and persistence. |
| Durability Viewer | A pickaxe with 840 of 1,561 durability displayed 54%. | HUD updates and low-durability alerts. |
| Enchantment Descriptions | A Sharpness II book showed the damage explanation beneath its enchantment. | Tooltip text on enchanted books. |
| Factory Blocks | Server recognized the single recipe ID. | Craft, place and inspect block variants. |
| Flesh to Leather | Server recognized the single recipe ID. Outlands dedicated: zombie-flesh recipe unlocked by command. | Craft and verify consumed inputs. |
| GearBox WAILA | Identified snow with a shovel icon. The new position clears the single guest row. | Block and entity tooltips. |
| Infinity Nexus Core | Server recognized all 16 recipe IDs. Earlier trial: three advanced components appeared in player inventory in a server fixture. | Survival crafting and component use. |
| Infinity Nexus Miner | 66 of 123 recipe IDs resolved after fixing the Certus condition. The remaining 57 depend on absent integrations. Frontier logged four duplicate runtime sprites and skipped their registrations. | Miner menus, extraction and output. |
| Inventory HUD Next | Moving four bread from the hotbar displayed four bread on the repositioned panel. | HUD updates and visibility controls. |
| Item Scroller | With shortcuts enabled, scrolling moved one stone from a chest and transferred one emerald in each direction. Shortcuts start off. | Inventory transfers and edge cases. |
| Jei | After restart, the guest searched for Certus and saw 18 columns at GUI scale 1. Startup timeouts remain intermittent. Outlands: first fresh run hit the 100 ms limit. Reopen had no timeout. A second fresh run and a guest searched for Useful Armory and opened the Aquite axe recipe. | Repeat on fresh worlds, verify recipe coverage and transfer. |
| Karak Tea | Drinking the tea consumed it and started the regeneration timer at 5,991 ticks when sampled. | Find the house and verify obtaining and drinking tea. |
| Kotost Gems | The Exceptional Ruby command resolved and the hotbar contained one ruby_5. The archive lacks a crafting route. | Obtain gems and craft representative items. |
| Kotost Mage Items | Server recognized all 3 recipe IDs. Outlands dedicated: mage dress recipe unlocked by command. | Crafting, equipment and effects. |
| Librarian Filter | The sign needed an explicit level. With `mending 1`, the lectern changed a Power III offer to Mending I for ten emeralds. | Allowed and excluded book trades. |
| Macaw's Doors | Server recognized all 251 recipe IDs. | Craft, place and use a door. |
| Macaw's Fences and Walls | Server recognized all 192 recipe IDs. | Craft, place and inspect connections. |
| Macaw's Paths and Pavings | Server recognized all 315 recipe IDs. | Craft, place and inspect path variants. |
| Macaw's Trapdoors | Server recognized all 191 recipe IDs. | Craft, place and use a trapdoor. |
| More Villages | Outlands dedicated: located a Colombages village at X 352, Z 288. | Visit and check inhabitants, trades and loot. |
| MoStructures | Server located `mostructures:air_balloon` at X 1440, Z 464. Earlier field trial: located air balloon in new terrain and confirmed matching block counts in two surveys. | Loot and other structures. |
| MVS - Moog's Voyager Structures | Server located `mvs:acacia_tree` at X 1472, Z -864. | Locate, enter and check loot in a structure. |
| Nismo's Better Double Doors | Workshop with Outlands: one oak door opened by default, non-operator rejected, and both doors opened after the operator enabled pairing. | Other door pairs and behavior in base Outlands. |
| Papillon Combat Animations | Earlier trial used 1.0.0: one charged swing damaged two mobs. Vanilla sweeping could explain the result. | Combos and animations on the shipped 1.1.0. |
| Papillon Compass | Server recognized the single recipe ID. Earlier trial: compass menu opened. | Targeting and persistence. |
| Refined Storage Horizon | Server recognized all 443 recipe IDs. Earlier trial: controller reopened after server restart. | Disk and grid operations and item movement. |
| Repurposed Structures | Server located `repurposed_structures:igloo_stone` at X -1632, Z -2032. Base Outlands: ten mineshaft start pools skipped due to oversized weights. Optional overlay removed those warnings in the solo run. | Natural generation and loot across variants. |
| Right-Click Crops | Earlier field trial: empty-hand click harvested one wheat and replanted at age zero. Both persisted. | Other supported plants and tools. |
| Salvage | Server recognized all 29 recipe IDs. Outlands dedicated: bow-to-string recipe unlocked by command. | Crafting output and material recovery. |
| Shulker Box Tooltip | Shift preview combined two diamond stacks of three and four into seven. | Preview empty, filled and nested containers. |
| Silent's Gems | Server recognized all 42 recipe IDs. Base Outlands: 28 configured-feature sources unread and 11 placements unavailable. Optional overlay removed the placement warnings, but direct ruby and garnet placement commands still did not resolve. | Natural ore placement in all dimensions. |
| Silk touch spawners | A full zombie spawner with weighted spawn data retained its mob after Silk Touch mining and normal placement. Sparse test data failed. Test unusual spawners before moving them. | Harvest, place and reactivate a spawner. |
| Simply Light | Server recognized all 234 recipe IDs. | Craft, place and check light output. |
| SnapLook | Holding V switched the camera to rear view. Releasing restored first person. | Activate and restore camera view. |
| Totem Counter | Two separate totems appeared as a count of two. | Count items and check counter after use. |
| Underground Villages Mod | Server located `underground_villages:underground_village` at X 384, Z 304. | Locate and explore a generated village. |
| useful armory | Server recognized all 124 recipe IDs. Outlands: Aquite axe recipe unlocked by command and opened in JEI on solo retry and guest. | Crafting and tool behavior. |
| Vast Compressed | Server recognized all 1656 recipe IDs. | Compress and decompress a representative resource. |
| Vast Depths | Server recognized all 87 recipe IDs. | Find and explore generated features. |
| Vast Ores | Server recognized all 310 recipe IDs. | Find ores and test drops and processing. |
| Vast Unify | A held Vast Ores osmium ingot passed the `#c:ingots/osmium` tag test. | Resolve mixed-material tags in representative recipes. |
| Vein Miner | Workshop Survival used the bound key to recover four diamonds in one vein. | Mine connected blocks and check tool wear and drops. |
| Wild Ruins | Outlands dedicated: located a campsite at X 304, Z −128. Optional solo reopen confirmed a tent on site. | Campsite loot and other ruins. |
| Xtones Reworked | Server recognized all 580 recipe IDs. | Craft, place and cycle block variants. |
| YUNG's Better Desert Temples | Server located `betterdeserttemples:desert_temple` at X 2992, Z -400. Outlands log recorded the intended vanilla desert pyramid biome-tag replacement. | Locate and explore the replacement temple. |
| YUNG's Better Jungle Temples | Server located `betterjungletemples:jungle_temple` at X 2000, Z -1120. | Locate a temple and inspect traps and generation. |
| YUNG's Better Nether Fortresses | Server located `betterfortresses:fortress` at X -384, Z -416. | Locate a fortress and check progression and loot. |
| YUNG's Better Ocean Monuments | Server located `betteroceanmonuments:ocean_monument` at X 1264, Z 864. Outlands log recorded the intended ocean monument surrounding-biome tag replacement. | Locate and explore the replacement monument. |
| YUNG's Better Strongholds | Server located `betterstrongholds:stronghold` at X -864, Z -1280. Earlier trial: located a mod stronghold. | Natural exploration and loot. |
| YUNG's Better Witch Huts | Server located `betterwitchhuts:witch_hut` at X 3104, Z 1248. | Locate a hut and check occupants. |
| Zoom | Holding Z magnified the terrain. Releasing Z restored the original view. | Activate, adjust and reset camera zoom. |

## Controls

- Press **M** for Chunk Map and **J** to toggle Block Meter. Use Mouse 4 to mark a corner. Existing key choices take priority. Change bindings under Options, Controls, Key Binds.
- For Item Scroller, open Mods, Item Scroller, Config and turn on **Enable gameplay shortcuts** if permitted by your server.
- Hold **V** for rear view, **Z** to zoom or **Left Shift** over a shulker box to preview its contents.

## Default world packs

The current installer adds eight world ZIPs and a registration companion to a fresh Outlands world by default. The original 62-package base smoke run had no optional ZIPs. The first five observations and the overlay check come from the six-ZIP solo trial. The ship and Nether Trials checks also ran in solo and with one loopback guest in the eight-ZIP setup. [Six-ZIP run](../tests/windows-outlands.json) · [Eight-ZIP hashes and results](../tests/structures.json#L185)

| ZIP or companion | Recorded result | Still open |
| --- | --- | --- |
| Explorify | Campsite command lookup. | Visit, loot and other variants. |
| Nullscape | Crystal Peaks biome command lookup. | End traversal and more seeds. |
| Structory | Abandoned chapel command lookup. | Visit and loot. |
| Structory Towers | Farmer outpost command lookup. | Visit and loot. |
| Towns and Towers | Located and visited the sunflower plains village after reopening. | Inhabitants, trades and other variants. |
| Infinity feature overlay | Ten mineshaft pool warnings and eleven placed-feature reference warnings cleared in the six-ZIP run. | Survey generated ores and corrected mineshafts. |
| Illager Warship | Ship chest, barrel and 16 nearby pillagers observed in solo and with a guest. | Survival boarding and combat balance. |
| Nether Trials | Spawner and both vault variants observed in solo and with a guest. Both key types appeared in solo loot-table probes. | Survival keys and spawner lifecycle in Outlands. |
| Local registration companion | Included on both sides in the eight-ZIP runtime test and installer output. | Coverage beyond the observed structures and biomes. |
