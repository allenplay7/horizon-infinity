# Outlands per-mod checks

[Outlands setup and results](outlands.md) · [Known limitations](limitations.md) · [Workshop configuration index](workshop-config-index.md) · [Exact package versions and sides](ports/included.md#experimental-4--outlands)

Base Outlands ran on Windows with Minecraft 26.4.1 and Horizon nightly `0342a42`. The 62-package client opened a fresh solo world at seed `4242` and reopened it. A 50-package dedicated server accepted one local Windows guest and saved all three dimensions on shutdown. The smoke run does not verify that every hook executed or every resource loaded. [Outlands test record](../tests/windows-outlands.json)

**Earlier trial** and **Workshop** observations apply to those separate profiles. They supplement the base smoke check. Command lookups and recipe unlocks verify that the specific IDs resolve. They leave natural acquisition, crafting, progression and larger multiplayer sessions open. [Registry fixture](../tests/network.json), [AE2 storage](../tests/storage.json), [Expansion multiplayer](../tests/expanded-network.json), [Field trial](trial-results.md#field-trial), [Frontier record](../tests/windows-frontier.json), [Workshop Outlands](../tests/workshop-outlands.json)

The [full installer test](outlands-smoke.md) checks 70 client archives, ten world ZIPs and the complete crafting index on launch and reopen. The matching dedicated setup has 55 archives. A stopped mod fails the test even when the client exits normally.

The [fresh installer](setup.md) also includes [FPS Overlay, Particle Rain and Smooth Swapping](client-extras.md). See the [two-player results](outlands-multiplayer.md) for storage, claim access, combat and performance.

## Quest rewards

[All 15 current goals](outlands-core.md) passed together on the ten-ZIP server. A Survival guest crafted the two Relays and the Core with supplied ingredients. The saved advancement file confirmed all 15 and the server reported 261 XP.

[All 13 base Expedition quests](outlands.md#expedition-quests) passed with supplied items on the full nine-ZIP client and server. Both saved players kept all 196 XP.

## World generation

[Visits, loot, inhabitants and End portals](world-checks.md) cover the nine-ZIP setup. [Map recovery](map-recovery.md) covers an observed failure when reopening a heavily explored world.

## Test conditions

The solo checks used a disposable world, fixture items and commands. They exercised the original 62 mods with the eight world ZIPs and the corrected Certus condition. The separate Workshop Survival journey used ordinary controls. A single observation tests the named interaction only. The last column lists work that is still open.

## Crafting and block recovery

A Survival guest crafted [all 20 starter recipes](outlands-power-cost.md), placed the machines and recovered all six stored items after restart. [Field tests](outlands-field.md) cover hopper feeding, XP, inventory overflow and the wooden Miner frame. [Block recovery](outlands-drops.md) covers 501 loot tables and player breaks with filled machines.

## Refined Storage power

A [coal-fed Miner powered an ordinary Controller](outlands-power.md) in the full ten-ZIP install. The Grid and Disk Drive drew 140 FE over 200 ticks. A non-operator guest recovered all 1,088 tuff from a 64k disk after restarting the server. [Crafting list](outlands-power-cost.md) / [Measurements](../tests/miner-power.json)

The [Importer checks](outlands-power.md#importer-checks) covered absent, read-only, full and mixed-capacity disks. The Miner supplied power while producing Certus crystals, which the guest recovered through the Grid after restart.

## Miner production and extraction

In the [nine-ZIP setup](client-extras.md), the Miner assembled 32 Stone Structure blocks around a Basic Component. We supplied two coal and 18 supported AE2 Quartz Clusters. Three Certus Quartz Crystals survived a solo restart. Shift-clicking moved all three into inventory, emptied the output and triggered the First Certus advancement. A dedicated server confirmed a guest extracted exactly two crystals in a separate test. The output was empty afterwards. [Solo output](images/outlands-miner.png) and [test record](../tests/outlands-extras.json)

Use **Ctrl+O** to hide the item list if it covers the status panel. This worked with both viewers.

## Building and storage test

On the nine-ZIP server, the guest used a crafting table in Survival mode with supplied ingredients. Eleven grid operations produced the expected counts and left empty grids. The server confirmed the outputs in the guest inventory. Two furnaces ran separate smelting tests. This batch used the [native viewer](outlands-viewer.md) and all three [client extras](client-extras.md). The crafting checks used manual grid placement.

In this earlier Refined Storage test we supplied a Creative Controller, Grid, Disk Drive and 1k disk. The guest stored the diamonds from Vein Miner and crystals from Infinity Nexus Miner. After a full client and server restart, both stacks were still on the disk. The guest retrieved all five items. The server confirmed exact player counts and an empty disk. [Grid after restart](images/outlands-storage.png)

[Door, path, hedge and HUD](images/outlands-door.png) · [Machine-readable results](../tests/outlands-extras.json)

## Dedicated server review

One guest joined a loopback server with the eight world ZIPs. The first sweep found **5,123 of 5,181** recipe IDs across 22 packages. Of those, 5,101 unlocked and 22 were already known. The only missing IDs belonged to Infinity Nexus Miner. After correcting the AE2 condition, the guest rejoined and the server accepted the Certus recipe. The retest covered all 123 Miner IDs. A recipe unlock shows registration. A [separate Workshop test](combined.md#certus-quartz) exercised actual production, storage and extraction.

[Recipe and location evidence](../tests/outlands-review.json) · [Guest inventory](images/outlands-hud.png) · [JEI width check](images/outlands-jei.png)

| Package | Recorded result | Next gameplay check |
| --- | --- | --- |
| Additional Lights | Server recognized all 52 recipe IDs. Crafted four blackstone lamps. The placed lamp measured block light 15. | Other styles and switching. |
| AppleSkin + | Visible yellow markers on the food bar. The exact saturation calculation remains unchecked. | Hunger and saturation overlays. |
| Applied Energistics 2 (unofficial Horizon port) | Server recognized all 526 recipe IDs. Server located `ae2:meteorite` at X 112, Z 144. Earlier trials: online controller, powered drive and 1k cell in registry multiplayer. Native preview imported, persisted and exported two ingots. | Survival sourcing and broader automation. |
| AutoPickup | With all 36 slots full, one oak log stayed on the ground. With room available, one birch log went straight into inventory. Walking to the oak log recovered it. Both logs survived restart. | [Partial stack passed](outlands-field.md). Check damaged tool drops. |
| Better Ping Display | Latency text appeared in the player list. The original label overlapped the guest name. The shorter label still sits close to the name and bars. | Spacing with longer names and higher latency. |
| Block Meter | M opened Chunk Map with the original controls. After moving Block Meter to J, a temporary Y binding for measurement produced an outline. Mouse 4 remains the default measurement key. | Measure a block span and change mode. |
| Boat Item View | A held diamond pickaxe remained visible while rowing an oak boat. | Offhand items and a second passenger. |
| Chunk Map | [Paged scan and migration](map-recovery.md#folder-scan-results) preserved 64 test regions. Workshop texture trial: 60 map colours loaded after a local ElevatorID texture fix, with zero missing colours reported on reopen. The [multiplayer map](images/outlands-camp.png) showed the snow and meadow biomes after changing dimensions. A waypoint survived a restart after [offline recovery](map-recovery.md). Claims survived a restart and [blocked a guest from unclaiming](images/outlands-claim.png). Chests and blocks remained accessible. | Check unusually large individual folders and journals. |
| ClickThrough | A normal click on a wall sign opened the chest behind it. | Item frames and sneak interactions. |
| Clumps | Two overlapping XP orbs valued 2 and 3 became one orb valued 5 with count 1. | [32,768 XP preserved](outlands-field.md). Check mixed larger groups. |
| Crystalix | Server recognized all 4 recipe IDs. Crafted four bordered glass blocks using ordinary glass and iron. Placed a block beside an Xtones tile. | Transparency settings and other variants. |
| Day Counter | Outlands dedicated: command reported 24,000 ticks per day. Advanced time to tick 23,980. The HUD rolled from Day 0 to [Day 1](images/outlands-door.png) when the timeline rolled over. Day 1 persisted after restarting. | Other dimensions and longer sessions. |
| Durability Viewer | [Low durability warnings](outlands-hud.md#tool-wear-and-repair) use client equipment. Inventory HUD Next supplies the counts at the hotbar. | The unmodified viewer shows no warning on this nightly. |
| Enchantment Descriptions | A Sharpness II book showed the damage explanation beneath its enchantment. | Multiple enchantments on one book. |
| Factory Blocks | Server recognized the single recipe ID. Four iron ingots and four stone produced 32 Factory blocks. Placed one by the trapdoor. | Other finishes. |
| Flesh to Leather | Server recognized the single recipe ID. Outlands dedicated: zombie-flesh recipe unlocked by command. The furnace consumed one rotten flesh and returned one leather. | [Hopper feeding and seven XP passed](outlands-field.md). Check output extraction. |
| GearBox WAILA | Identified snow with a shovel icon. The tooltip cleared [two guest rows](images/outlands-pair-hud.png) and displayed zombie health. [Camp chest](images/outlands-hot-camp.png) grouped nine occupied slots into five item types. [Forty paired reconnects](outlands-multiplayer.md#block-details-after-a-disconnect) passed with the new reply timing. Locked contents stayed hidden. | Longer player lists and high latency. |
| Infinity Nexus Core | Server recognized all 16 recipe IDs. Earlier trial: three advanced components appeared in player inventory in a server fixture. | [Both early components crafted](outlands-field.md). Check higher grades. |
| Infinity Nexus Miner | 66 of 123 recipe IDs resolved after fixing the Certus condition. The remaining 57 depend on absent integrations. Frontier logged four duplicate runtime sprites and skipped their registrations. | [Production and extraction passed](#miner-production-and-extraction). Check Fortune and higher tiers. |
| Inventory HUD Next | Four bread appeared on the inventory panel. [Mining, repair and tool break](outlands-hud.md#tool-wear-and-repair) matched the server. Press I to toggle the gear panel. | Other scales and unusual equipment. |
| Item Scroller | With shortcuts enabled, scrolling moved one stone from a chest and transferred one emerald in each direction. Shortcuts start off. | Full destination slots and split stacks. |
| Jei | A guest searched for Certus and saw 18 columns at GUI scale 1. Original JEI sometimes timed out. The [patched viewer](outlands-smoke.md) transferred ingredients for compressed gravel in solo and compressed tuff on a server. Both crafts persisted. | Test larger recipe sets and slower hosts. [Native transfer results](outlands-viewer.md). |
| Karak Tea | Drinking the tea consumed it and started the regeneration timer at 5,991 ticks when sampled. | Find the house and obtain tea without commands. |
| Kotost Gems | The Exceptional Ruby command resolved and the hotbar contained one ruby_5. The archive lacks a crafting route. | Obtain gems and craft representative items. |
| Kotost Mage Items | Crafted the hat, dress and staff with supplied ingredients. The [equipped hat and dress](images/outlands-mage.png) gave four armor points together. The inventory avatar showed neither garment. | Worn textures and staff behavior. |
| Librarian Filter | The sign needed an explicit level. With `mending 1`, the lectern changed a Power III offer to Mending I for ten emeralds. | Excluded books and a restock cycle. |
| Macaw's Doors | Server recognized all 251 recipe IDs. Crafted an [Oak Mesh Door](images/outlands-door.png), placed it and verified closed, open and closed states. | Other prints and paired doors. |
| Macaw's Fences and Walls | Server recognized all 192 recipe IDs. Four oak leaves produced four hedges. Adjacent hedges connected east to west. | Fence and wall variants. |
| Macaw's Paths and Pavings | Server recognized all 315 recipe IDs. One oak slab produced three planks paths. Placed a path next to the door. | Other orientations and variants. |
| Macaw's Trapdoors | Server recognized all 191 recipe IDs. Crafted and placed the Oak Mesh Trapdoor and verified closed, open and closed states. | Redstone operation. |
| More Villages | Outlands dedicated: located a Colombages village at X 352, Z 288. 31 nearby villagers, an iron golem and 17 stacks in a house chest. | Villager trades. |
| MoStructures | Server located `mostructures:air_balloon` at X 1440, Z 464. Earlier field trial: located air balloon in new terrain and confirmed matching block counts in two surveys. Visited the [lime and pink balloon](images/outlands-balloon.png). | Other variants. |
| MVS - Moog's Voyager Structures | Server located `mvs:acacia_tree` at X 1472, Z -864. Opened mushroom pond loot and a sealed rare barrel at separate sites. | Access and balance in Survival. |
| Nismo's Better Double Doors | Workshop with Outlands: one oak door opened by default, non-operator rejected, and both doors opened after the operator enabled pairing. | Other door pairs and behavior in base Outlands. |
| Papillon Combat Animations | On 1.1.0 a charged axe aimed at a zombie [hit a nearby guest twice in two open tests](outlands-multiplayer.md). A wall blocked the side hit. [Both co-op settings](outlands-multiplayer.md#protect-teammates) prevented side and direct player damage. | Combo timing and a comparison without the mod. |
| Papillon Compass | Crafted a compass from four shards and a compass. [Cold Camp](images/outlands-compass-menu.png) matched the structure lookup. The [target survived restart](images/outlands-compass-camp.png). | Biome targets and other dimensions. |
| Refined Storage Horizon | Server recognized all 443 recipe IDs. Earlier trial: controller reopened after server restart. [Stored and withdrew](images/outlands-storage.png) three diamonds and two Certus crystals after a server restart. [24 simultaneous withdrawal attempts](outlands-multiplayer.md) each left one shell across both guests and the disk. | [Normal Controller and 64k disk passed](outlands-power.md). Test concurrent autocrafting. |
| Repurposed Structures | Server located `repurposed_structures:igloo_stone` at X -1632, Z -2032. Base Outlands: ten mineshaft start pools skipped due to oversized weights. Optional overlay removed those warnings in the solo run. Found the [stone igloo](images/outlands-igloo.png) with gray glass and a blast furnace. | Other variants and loot. |
| Right-Click Crops | Carrots, potatoes and beetroots reset from mature to age zero. One harvest yielded one carrot, four potatoes, one beetroot and two seeds. All three crops and the harvested items persisted. A [Survival field](outlands.md#what-worked-in-survival) also retained all 29 plants on reopening. | Tool use and modded crops. |
| Salvage | Server recognized all 29 recipe IDs. Outlands dedicated: bow-to-string recipe unlocked by command. Smelting a stone axe recovered two cobblestone. | Other tools and damaged items. |
| Shulker Box Tooltip | Shift preview combined two diamond stacks of three and four into seven. | Empty and nested containers. |
| Silent's Gems | Server recognized all 42 recipe IDs. Base Outlands: 28 configured-feature sources unread and 11 placements unavailable. The overlay removed placement warnings. Direct placement commands failed, but we [mined ruby, moldavite and garnet](outlands-mining.md) in three dimensions. | Other gems and seeds. |
| Silk touch spawners | A full zombie spawner with weighted spawn data retained its mob after Silk Touch mining and normal placement. Sparse test data failed. Test unusual spawners before moving them. | Confirm spawning after relocation and restart. |
| Simply Light | Server recognized all 234 recipe IDs. Crafted eight bulbs using glowstone and stone. The placed bulb measured block light 14. | Powered variants. |
| SnapLook | Holding V switched the camera to rear view. Releasing restored first person. | Camera restoration after switching dimensions. |
| Totem Counter | A lethal hit consumed one of two totems. The counter [showed one after reconnect](images/outlands-pair-hud.png). | Other HUD sizes. |
| Underground Villages Mod | Server located `underground_villages:underground_village` at X 384, Z 304. 22 nearby villagers, an iron golem and a house chest containing 11 stacks. | Trades and player access. |
| useful armory | Server recognized all 124 recipe IDs. Outlands: Aquite axe recipe unlocked by command and opened in JEI on solo retry and guest. A guest [crafted the axe](outlands-viewer.md) using the native viewer. | Check tool behavior. |
| Vast Compressed | Server recognized all 1656 recipe IDs. Nine dirt made one compressed dirt block. Reversing the recipe returned nine dirt. | Higher compression levels. |
| Vast Depths | Server recognized all 87 recipe IDs. [Mined, blasted and crafted](outlands-mining.md) Stellarite, Infernium and Voidium. Netherite gave no Voidium drop. | Full Survival tool progression. |
| Vast Ores | Server recognized all 310 recipe IDs. Mined tin and ruby. Blast-smelted one raw tin into one ingot. | Other ores and processing methods. |
| Vast Unify | A held Vast Ores osmium ingot passed the `#c:ingots/osmium` tag test. [Mixed rubies](outlands-mining.md) produced a Vast Ores block and unpacked to nine Vast Ores gems. | Other mixed recipes. |
| Vein Miner | Workshop Survival used the bound key to recover four diamonds in one vein. With a temporary Y binding, mining three adjacent diamond ores produced three diamonds. Server pickaxe damage rose from 1,530 to 1,533. Restored the original binding. | Other vein shapes and limits. |
| Wild Ruins | Outlands dedicated: located a campsite at X 304, Z −128. Optional solo reopen confirmed a tent on site. Campsite and ruin loot produced torches and emeralds respectively. | Other variants. |
| Xtones Reworked | Server recognized all 580 recipe IDs. Eight tiles and a stone slab produced eight Agon blocks. Placed one beside the glass. | Cycling and other styles. |
| YUNG's Better Desert Temples | Server located `betterdeserttemples:desert_temple` at X 2992, Z -400. Outlands log recorded the intended vanilla desert pyramid biome-tag replacement. Found TNT and dispensers near a storage barrel with ten stacks. | Trap behavior. |
| YUNG's Better Jungle Temples | Server located `betterjungletemples:jungle_temple` at X 2000, Z -1120. Observed dispensers, sticky pistons and campsite loot. | Trap behavior. |
| YUNG's Better Nether Fortresses | Server located `betterfortresses:fortress` at X -384, Z -416. Found 11 nearby wither skeletons and 18 stacks in a quarters chest. | Blaze farming and progression. |
| YUNG's Better Ocean Monuments | Server located `betteroceanmonuments:ocean_monument` at X 1264, Z 864. Outlands log recorded the intended ocean monument surrounding-biome tag replacement. Three elder guardians and a full upper chamber chest. | Survival combat. |
| YUNG's Better Strongholds | Server located `betterstrongholds:stronghold` at X -864, Z -1280. Earlier trial: located a mod stronghold. One site lacked detectable frames. [A second portal worked](world-checks.md#reaching-the-end). | Portal availability on other seeds. |
| YUNG's Better Witch Huts | Server located `betterwitchhuts:witch_hut` at X 3104, Z 1248. Found a witch, cat and 17 stacks of hut loot. | Respawning and other layouts. |
| Zoom | Holding Z magnified the terrain. Releasing Z restored the original view. | Adjust magnification and confirm it persists. |

## Controls

- The [new layout](outlands-hud.md) leaves the **Papillon Compass** visible. For an older top-left minimap, press **Ctrl+M** and close the full map with **Esc**. Repeat to restore it.
- Right-click the crafted compass while looking into the air. Choose **Structures**, click the search box and type `small`. **Cold Camp** returned X -464, Z 544 on the seed 4242 test world, matching `/locate structure small_structures:cold/camp`. We teleported to the snowy camp and confirmed the distance changed from 558 blocks to seven. The compass points to the structure origin. The unlit campfire was at -461, 72, 547.

- Press **M** for Chunk Map and **J** to toggle Block Meter. Use Mouse 4 to mark a corner. Existing key choices take priority. Change bindings under Options, Controls, Key Binds.
- For Item Scroller, open Mods, Item Scroller, Config and turn on **Enable gameplay shortcuts** if permitted by your server.
- Hold **V** for rear view, **Z** to zoom or **Left Shift** over a shulker box to preview its contents.

## Default world packs

The current installer adds ten world ZIPs and a registration companion to a fresh Outlands world by default. The original 62-package base smoke run had no optional ZIPs. The first five observations and the overlay check come from the six-ZIP solo trial. The ship and Nether Trials checks also ran in solo and with one loopback guest in the eight-ZIP setup. [Six-ZIP run](../tests/windows-outlands.json) · [Eight-ZIP hashes and results](../tests/structures.json#L185)

| ZIP or companion | Recorded result | Still open |
| --- | --- | --- |
| Explorify | [Campsite](world-checks.md) with campfire, workbench and hay. | Loot and other variants. |
| Nullscape | Located Crystal Peaks. Visited a [ship, skeleton and rift](world-checks.md). | More seeds and surface details. |
| Structory | Visited the [chapel area](world-checks.md) and found library and graveyard loot tables. | Loot rolls and other layouts. |
| Structory Towers | Located a farmer outpost. The [engineer tower area](world-checks.md) had wiring and workshop loot tables. | Farmer outpost loot. |
| Towns and Towers | Revisited the sunflower plains village. Two [forest sites](world-checks.md) returned zero and 17 nearby villagers. | Trades and other variants. |
| Infinity feature overlay | Ten mineshaft pool warnings and eleven placed-feature reference warnings cleared in the six-ZIP run. | Survey generated ores and corrected mineshafts. |
| Illager Warship | Ship chest, barrel and 16 nearby pillagers observed in solo and with a guest. | Survival boarding and combat balance. |
| Nether Trials | Spawner and both vault variants observed in solo and with a guest. Both key types appeared in solo loot-table probes. | Survival keys and spawner lifecycle in Outlands. |
| Small Structures | Guests saw an unlit snow campfire and a [lit meadow campfire](images/outlands-camp.png) with the full nine ZIPs. Both [hot camps](outlands-hud.md#hot-camp) had lit fires and chest loot tables. | Other variants. |
| [Compact Blocks exchanges](compression.md) | One ZIP on both sides with 102 stonecutter choices. | Workshop uses a separate combined ZIP. |
| Local registration companion | Included on both sides in the eight-, nine- and ten-ZIP runs. | Coverage beyond the observed structures and biomes. |
