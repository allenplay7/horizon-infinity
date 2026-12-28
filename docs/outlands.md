# Experimental 4 · Outlands

[Install on Windows](setup.md) · [All 62 packages](ports/included.md) · [Windows test data](../tests/windows-outlands.json) · [Limitations](limitations.md)

Outlands keeps the 43 Frontier packages and adds 19 more. Use a new world with Minecraft 26.4.1 on Horizon Nightly `0342a42`.

| What changed | New packages |
| --- | --- |
| Exploration and materials | Wild Ruins, Villages, Karak House, Vast Depths, Kotost Gems, Kotost Mage Items and Useful Armory |
| Crafting and drops | Flesh to Leather, Salvage and Silk Spawners |
| Building and interaction | Block Meter, Better Double Doors, Clickthrough and Item Scroller |
| Trading and experience | Librarian Filter and Clumps |
| Client tools and time | Zoom, Durability Viewer and Day Counter |

Paired doors are off by default. An operator can use `/doubledoors on` in player chat to enable them for a world. The [Workshop group](combined.md#workshop-with-outlands) verified both settings.

The [pins](../pack/outlands.json) cover 11 data archives and eight WASM mods. No native compilation is required. The original registry edition includes 34 of the 41 data-only projects that passed the catalog’s first checks. The other seven have specific tradeoffs.

- Crate Delight, End’s Delight, Nether’s Delight and Ocean’s Delight rely on food companions for complete recipes. Trinket Lantern needs its equipment dependencies. The [full Workshop install](setup.md#install-workshop-with-outlands) includes these integrations.
- [Better End Island](workshop-play.md#end-island) supplies templates. Two Workshop worlds showed no automatic central arena replacement. Nether Star Recipe provides a route around the Wither fight, so it ships only with Workshop. Both are included in the full Workshop install.

## Power a storage network

Place a standard Infinity Nexus Miner directly under a regular Refined Storage Controller. Add a Grid, Disk Drive and disk, then put coal in the Miner. Fresh full Outlands includes this power connection and protects the Miner's output when an Importer cannot fit it onto a disk. The registry-only edition uses the original storage port. [Layout and limits](outlands-power.md) · [Shopping list](outlands-power-cost.md) · [Tier-one field test](outlands-field.md)

## Expedition quests

Open **Advancements** and select **Infinity Expedition**. Keep a crafting table, a stone pickaxe and a torch together in your inventory for **Camp kit** and five XP. The [quest log](quests.html) covers the wider project. Full Outlands includes 13 base goals and [two Infinity Core goals](outlands-core.md). Workshop adds its own goals for machinery and personal loot.

The source installer puts Expedition, Infinity Core and its quest add-on on both sides. With the registration companion, that makes 70 client archives and 55 server archives including [Compact Blocks](compression.md). The original registry download, bare setup and six-ZIP setup omit Expedition.

**Tested in solo and on a dedicated server.** The 13 base goals awarded 196 XP in total using supplied items. Progress and XP persisted after reopening the solo world and restarting the server. Removing and replacing a torch after the restart left the reward unchanged. That earlier solo test still used the original registry viewer. These checks cover rewards and saving. Obtaining every ingredient in Survival is a separate test.

[In-game tab](images/outlands-expedition.png) · [Check a saved player](../progression/README.md#check-a-saved-player) · [Test record](../tests/expedition-gameplay.json)

### Survival route to the Infinity Core

You can [automate the final recipes with AE2](outlands-core.md#automate-the-core-with-ae2). We continued the seven-goal save on an assisted copy, built a blaze farm and a crafting network, then finished **15 of 15**. We used coordinates, teleportation, temporary protection, faster ticks and supplied materials including the End drops, shards, star, processors and Advanced Components. The network made the second Relay and the Core. The earlier seven-goal checkpoint is unchanged.

Keep each milestone’s required items together until its advancement appears. Several kits contain blocks you’ll later place or use as ingredients. The chapter order allows you to follow the resources you find first.

| Milestones | Survival route |
| --- | --- |
| Camp kit, Conductors, Workshop fittings | Craft a table, stone pickaxe and torch. Smelt raw iron and copper, mine redstone, and craft a furnace, chest and hopper. |
| Field trial, Enchanter’s bench | Harvest wheat, carrots and potatoes. Craft a book and enchanting table with paper, leather, two diamonds and four obsidian. Gather lapis. |
| Nether samples | Light a Nether portal. Gather quartz and glowstone dust, and find a fortress for blaze rods and Wither skeleton skulls. Keep soul sand for the Wither. |
| Workshop power, Storage kit | Craft the AE2 Charger, Crank and Inscriber. Charge a vanilla compass to locate a meteorite. Mine its Mysterious Cube without Silk Touch for all four presses and harvest mature Certus clusters. Charge Certus in the Charger, then drop it into water with redstone and Nether quartz for Fluix. Use an Inscriber and the Engineering, Logic and Silicon Presses to make processors for the ME Drive, 1k item cell and terminal. Fuel the Vibration Chamber with coal or charcoal to test Workshop power with an Energy Cell. |
| Pattern workshop, Bulk grid | Use Certus in the Calculation Press and smelt Certus dust for silicon. Make the Pattern Provider, Molecular Assembler and 1k Crafting Storage before expanding to 4k Crafting Storage and a 16k item cell. To test a crafting request, also craft a Pattern Encoding Terminal, a blank pattern and Fluix cable. |
| End expedition, Dark archive | Use Eyes of Ender to reach the End. Bottle the [perched dragon’s direct breath](outlands-multiplayer.md#collecting-dragons-breath-together) during the fight and [crawl through the gateway](outlands-multiplayer.md#using-an-end-gateway) to look for an End city for a shulker shell. Loot Ancient City chests for at least four echo shards. |
| Engineering stock, Resonance relay, The Infinity Core | Summon and defeat a Wither with four soul sand and three Wither skeleton skulls. Use the Engineering Press on diamonds and finish two processors in the Inscriber. Craft two Infinity Nexus Advanced Components for two Relays. Follow the [final crafting grids](outlands-core.md), using both Relays, both processors, four echo shards and the Nether Star. |

### Assisted playthrough

A copy of the five-goal Survival world reached **15 of 15 milestones**. The player returned from another Nether trip with three quartz before the copy was made. The test then used supplied materials, teleports, faster ticks and a cleared work area. It checks the crafting sequence and rewards. A [second trip](#finding-the-rare-ingredients) tested the rare drops used here.

| Stage | What happened | XP from milestones |
| --- | --- | --- |
| [Storage kit](../tests/outlands-accelerated.json) | Four mature clusters yielded 16 Certus. The player made the kit, stored two each of cable, fiber and monitor, then recovered all six after restart. | 15 |
| Pattern workshop and Bulk grid | Printed and assembled nine Calculation Processors. Used supplied 1k components to craft the two CPU sizes and a 16k cell. [The 64-plank order](outlands-terminal.md#recovery-test) needed an AE2 repair. | 18 + 25 |
| Enchanter’s bench and exploration | Made paper, two books and an enchanting table. Supplied the Nether, End and Deep Dark samples. | 12 + 15 + 25 + 15 |
| [Engineering stock through the Core](../tests/outlands-finish.json) | Pressed two Engineering Processors, supplied the star, crafted both Nexus component chains, two Relays and one Core. Only the first Relay awarded XP. | 30 + 15 + 50 |

The player finished with 379 total XP, including XP earned outside the quest line. All inventory slots matched after restart. Storing the Core in a chest and taking it back left XP at 379.

### Finding the rare ingredients

In a [separate Survival copy](../tests/outlands-exploration.json) we put the first Core and the previously supplied blaze rod, dragon’s breath and shulker shell in an Ender Chest. The following coordinates are for **seed 1**, full Outlands with AE2 +infinity.4 and JEI .5 on Horizon `0342a42`. Other worlds can differ.

| Where | What worked |
| --- | --- |
| Ancient City near `-1840, -35, 1232` | Three of eight chests yielded **five echo shards**. We took only the shards. All remaining stacks matched the saved slots, and the three chests were unchanged when reopened. |
| Stronghold at `-1115, 13, 912` | All 12 frames were empty. Filling them with supplied Eyes opened nine portal blocks. We teleported onto the portal and arrived on the End platform at `100, 49, 0`. |
| End island and city near `-2016, 158, 1280` | Using a glass bottle in the dragon’s direct breath yielded one dragon’s breath. Shulkers dropped three shells. We teleported to the city and left the dragon alive. |
| Nether fortress near `-96, 61, 144` | A blaze dropped three rods. The spawner at `-98, 61, 183` reset its delay and a new blaze appeared. |
| Wither on a test platform | A batch of 38 summoned Wither skeletons yielded three skulls. We mined four soul sand, built the Wither and collected one Nether Star after nine damaging sword hits. |

We also checked the [same eight chests](../tests/outlands-city-return.json) in the assisted InfinityBlaze campaign on seed 1 with AE2 +infinity.7 and JEI .3. We used coordinate travel, resistance and night vision in Survival. All eight matched the earlier run by slot, item and count. These three held the five shards.

| Chest coordinates | Echo shards |
| --- | ---: |
| `-1856, -49, 1188` | 1 |
| `-1891, -50, 1203` | 2 |
| `-1833, -49, 1294` | 2 |

The [saved-world check](../tests/test_outlands_city_return.py) found all 89 remaining chest stacks in their expected slots. The five shards came back to camp in the player’s inventory. The trophy chest still held the first Core and the supplied shell and dragon’s breath. XP stayed at 275 and all 15 reward records were unchanged.

**The second Core in the earlier exploration run used the gathered star and four of the five shards.** We supplied two Engineering Processors and two Resonance Relays already tested in the first run. The inventory matched after reopening, including one shard and the new Core. XP stayed at 781 through the craft and reload. The original four items were still in the Ender Chest.

We used coordinates, teleports, protective effects, Strength, a Looting III sword and supplied equipment. We raised the target to 55–64 ticks per second for the breath, spawner and skeleton tests, returning to 20 after each. This checks the sources and crafting recipe. It leaves travel, gearing, unassisted combat and multiplayer exploration open.

### A blaze farm for seed 1

We tested this layout on a disposable copy of full Outlands on Horizon `0342a42`. The fortress cage is at **−98, 61, 183**. The first open ladder shaft let a blaze spawn behind the player. That cost a death and 21 XP even though all items came back. Enclose the approach before waiting for spawns.

The table follows the passage east from the cage at Z 183. Use solid nonflammable walls on both sides and support the floor over the drop. Check your footing before digging down.

| X | Layout |
| --- | --- |
| −98 | Preserve the spawner at Y 61. Close the space above it. |
| −97 | Leave a single spawn space with floor at Y 60, air at Y 61 and 62, and a roof at Y 63. Fill other spawn spaces around the cage to concentrate the blazes. |
| −96 through −93 | Floor at Y 59, air at Y 60, **top slabs** at Y 61. This leaves a half-block opening at the blaze's feet. |
| −92 | Put the ladder here from Y 60 through 65, attached to the east wall. Exit west into the tunnel at Y 65. |

Crouch and walk west until the step stops you. Face west and aim straight ahead at the blaze's feet. Aiming up at the middle of the blaze hit the slab. Four fully charged hits with a Sharpness I stone sword took its health from 20 to 14, 8, 2 and 0. The drops came through the opening.

We used teleports, supplied building blocks, an early heal, moved stray blazes and sped up the waits. The kills used normal speed and Normal difficulty. Eight kills yielded five rods before restart. The player reopened safely under the slabs with all five rods, then earned a sixth. The nine kills gave 90 XP with no further injury. Back at camp, picking up four stored quartz awarded **Nether samples** once for 15 XP. Neither ingredient was supplied. This brought the assisted copy to 8 of 15. The command-free save remains at 7. [Farm measurements](../tests/outlands-blaze.json)

### What worked in Survival

A [fresh Windows playthrough on seed 1](../tests/outlands-survival.json) reached five goals from an empty inventory. A [copy of that save](../tests/outlands-enchanting.json) added Enchanter’s bench. The [Storage kit run](../tests/outlands-kit.json) brought the same player to **7 of 15** with the Infinity Core pickaxe repair, JEI .3 and stock AE2. We used block coordinates from saved terrain and Horizon’s control tool for normal Survival actions. The test used no operator commands, spawned items or teleports.

| Goal | Last step | Total XP before → after |
| --- | --- | --- |
| Camp kit | Pick up the table after crafting a stone pickaxe and torches. Placing and picking it up again after restart gave no extra reward. | 2 → 7 |
| Workshop fittings | Keep a spare furnace and craft two chests. Use one chest and five iron ingots for a hopper. | 12 → 20 |
| Conductors | Retrieve the copper from a chest after collecting redstone and smelting iron. | 42 → 50 |
| Field trial | Keep wheat from a hay bale and a harvested carrot, then collect a potato. Replanting and harvesting it again gave no extra XP. | 56 → 64 |

**Food for a longer trip.** On seed 1, start at the northwest edge of the village farm near (239, 66, 188). Right-click mature crops with an empty hand from the wooden border. In our [Survival test](../tests/outlands-farm.json), 20 wheat plants and one carrot plant gave 20 wheat, 39 seeds and three carrots. Each plant reset to age zero. Clicking three immature plants gave nothing. We planted two more carrots on spare farmland. All 29 plants kept their growth stages on reopening.

A hay bale at (242, 66, 196) supplied another nine wheat. That made nine bread in total with two wheat left. The butcher’s chest at (218, 64, 141) held five raw mutton and two porkchops. Cooking the mutton first and the porkchops immediately afterwards used five oak planks in the smoker at (218, 64, 138). Village contents and ripe crops can vary.

**Guard the mine entrance.** A zombie reached the player just after Vein Miner collected eight raw iron. A second zombie attack interrupted the first recovery. A lower tunnel let the player recover the last stacks from below. The 102 dropped items were accounted for, including a bread eaten during recovery. The sword kept Sharpness I and the shield retained full durability. XP dropped from 90 before mining to 43 after recovery. Smelting the eight raw iron brought XP back to 49. With five ingots already on hand, we made an iron chestplate and helmet. The save kept both equipped alongside the shield.

**Enchanter’s bench.** Keep a spare book when crafting the table. On seed 1, lapis ore at (162, 27, 175) dropped five lapis and a village bookshelf at (159, 72, 134) dropped three books. One book, four obsidian and two diamonds made the table. Holding it with the remaining books and lapis earned 12 XP (160 → 172). All slots matched on reopening.

The table at (163, 28, 171) worked without bookshelves. The third offer cost three lapis and three levels for Sharpness I. The anvil at (222, 64, 156) applied it to a stone sword for one level. Offers vary. The reward only requires the items, so check it before spending the lapis. Visit in daylight. A baby zombie killed the player outside the smithy. All eight stacks were recovered on foot, with the sword still enchanted. The player recovered 42 XP. The inventory and XP matched after another restart.

**Make a Meteorite Compass.** Save nine iron ingots, three copper ingots, four sticks and one redstone dust for the Charger, Crank and regular compass. Place the Crank on top of the Charger. Use the compass on the Charger, then turn the Crank with an empty hand. Wait for each turn to finish. Rapid clicks can leave the compass uncharged. Use the Charger with an empty hand to retrieve the result. If it still gives a regular compass, put it back and keep turning. The Meteorite Compass survived a restart.

**Find the presses.** Explore new chunks if the compass has no target. It tracks cubes in generated terrain. For this test we used seed math to choose a direction, then confirmed the compass target in the inventory data. The target matched a natural Mysterious Cube under the seabed at X 173, Y 36, Z −186. We did not check the needle visually.

An **iron pickaxe** worked on Sky Stone and the cube. Without Silk Touch, one cube gave all four presses and cleared the compass target. A mature cluster one block east yielded four Certus Quartz Crystals. The first dive cost 29 XP after recovering the dropped items. On the return trip, birch doors placed on solid blocks provided air pockets. Check that your air refills before mining.

**Charge one crystal at a time.** Back at camp, all four presses and all four crystals survived a restart. The hand-cranked Charger turned one crystal into Charged Certus Quartz. After another restart all 27 chest slots matched, including the four presses, one charged and three ordinary crystals.

**Keep a dry ledge when mining obsidian.** An iron pick yielded five diamonds. Three went into a pickaxe. Water cooled a lava pool, but the current pushed the player toward exposed lava and cost nine health points. From a stable ledge, leave water above the block you mine to cool any lava underneath. The run yielded 14 obsidian. Ten made a portal without corners, leaving four for an enchanting table.

**Bring quartz home.** Light the frame with flint and steel. Store spare tools and valuables before leaving. The same portal brought the player back with four Nether quartz and 16 more XP. The six active portal blocks and both camp chests survived a restart. Keep one quartz to carry alongside a blaze rod for Nether samples.

**Make Fluix away from the portal.** Dig a one-block basin, fill it with water and step back far enough to avoid picking up the ingredients. Face the water before dropping one Charged Certus Quartz, one redstone dust and one Nether quartz together. Each set made two Fluix crystals. Two missed throws sent quartz through the portal. The player recovered both pieces on the next Nether trip. All six Fluix crystals survived a chest restart.

**Use the meteorite floor for Workshop power.** On a second visit an iron pick recovered four Certus Quartz Blocks from one ordinary and three damaged budding blocks. Each unpacked into four crystals. We also collected two dust and left the flawless budding block intact. Leave yourself a way out, especially underwater.

1. Gather five Fluix crystals, eight iron ingots, three copper ingots, eight glass and a furnace. A stonecutter costs another iron ingot and three stone.
2. Reserve four ordinary Certus crystals. Stonecut enough of the others to reach ten Certus dust. The test needed eight cuts because two dust came from the meteorite. Stonecut four Fluix into four Fluix dust.
3. Craft Quartz Glass twice for eight blocks. Use one in the Energy Cell and four in the Energy Acceptor. Combine the Acceptor, furnace, last required Fluix crystal and remaining metals to make the Vibration Chamber.
4. Carry the Cell and Chamber together before placing either. The reward took the player from 94 to 106 XP. Storing and retrieving the Cell left XP at 106.
5. Place the Cell directly above the Chamber and add coal. The Cell can look empty below 50,000 AE. Nine coal powered this test. The first save held 33,680 AE with four coal still in the slot. After reopening, the Chamber finished burning and the Cell showed one bar at 70,120 AE. [Check the saved charge](../progression/README.md#check-a-saved-player).

**Power the Inscriber from the Cell.** The Survival player crafted two pistons and an Inscriber with seven iron ingots, one copper ingot, six oak planks, eight cobblestone and two redstone in total. Placing the Inscriber directly on top of the Cell powered it without a cable.

- Print two diamonds with the Engineering Press. Stonecut two Certus crystals, smelt the dust into silicon and print both with the Silicon Press. Remove the press before assembly. For each processor, put a printed circuit on top, Printed Silicon below and redstone in the middle. We took one finished processor and left the other in the output. Both survived a restart.
- To print Logic circuits, put the Logic Press on top and four gold ingots in the middle. The batch resumed after saving partway through the second ingot. It produced four circuits and kept the press. These circuits still need Printed Silicon and redstone.
- The ten operations used 20,000 AE. The Chamber supplied its last 160 AE and the Cell fell from 70,120 to 50,280 AE. Budget 2,000 AE per operation with no upgrades. The [Survival record](../tests/outlands-survival.json) includes the saved machine slots, energy and partial progress.

**Viewer warning.** This save still uses [JEI .3](outlands-viewer.md). It stopped on the fifth launch before reporting a crafting list. The player continued with manual crafting. The next eleven launches each loaded 5,588 recipes. Thirteen of sixteen sessions logged a dropped leave notification on exit. All fourteen recorded comparisons of inventory and XP across restarts matched.

To see the next goals, close the world and run the [saved player check](../progression/README.md#check-a-saved-player) with `--checklist`.

### Storage kit shopping list

[Grow more Certus](#grow-more-certus) · [Budget for both later milestones](#pattern-workshop-and-bulk-grid)

Keep **three Quartz Glass and one Fluix crystal** from Workshop power. The [calculated route](../progression/storage-kit.json) includes a new Inscriber, an ME Drive, a 1k Item Storage Cell and a Terminal. It assumes you have the Charger, a power source, a stonecutter, a crafting table, a furnace, and the Logic, Silicon and Engineering Presses. These quantities match the staged recipes. The Survival player has the Inscriber, both Engineering Processors and four printed Logic circuits. The list below includes those steps.

| Gather | Quantity |
| --- | --- |
| Certus Quartz Crystals | 21 |
| Iron, gold and copper ingots | 14 iron, 4 gold, 2 copper |
| Redstone, glowstone dust and diamonds | 18 redstone, 2 glowstone dust, 2 diamonds |
| Nether quartz | 3, plus one to keep for Nether samples |
| Glass, cobblestone and planks | 10 ordinary glass, 8 cobblestone, 6 planks |

Allow fuel for smelting the glass and ingots, plus one coal for six silicon in a continuous furnace run. The list counts finished glass and ingots.

1. Craft two pistons and the Inscriber. Place it against the charged Energy Cell. Keep the three presses nearby.
2. Keep five Certus crystals whole. Charge two more and make two batches of Fluix in water. Stonecut the other 14 Certus into dust. Smelt six dust into silicon, use five in one Quartz Glass craft and three in one Quartz Fiber craft.
3. Use one fiber and two Fluix for four glass cables. Stonecut two other Fluix for the Formation and Annihilation Cores.
4. Print four Logic circuits from gold, two Engineering circuits from diamonds and six Printed Silicon from silicon. Use the matching press at the top and the raw material in the middle. Clear the output before changing products.
5. For each processor put a printed circuit on top, redstone in the middle and Printed Silicon below. Use two Engineering Processors and two cables in the Drive. Use one Logic Processor for the 1k component, one for each core recipe and the last for the Terminal.
6. Craft the 1k cell directly around the component. Make a batch of three Semi-Dark Monitors. Combine one monitor, one of each core and the remaining Logic Processor for the Terminal. Hold the finished Drive, cell and Terminal together for Storage kit.

You should have two spare cables, two Quartz Fiber, two Quartz Glass, two monitors, one of each core and one Fluix crystal.

**Using earlier supplies.** On the [command-free route](../tests/outlands-logic.json) the player already had two Engineering Processors, four printed Logic circuits and spare Quartz Fiber. That cut the remaining Certus cost to **16**. Nine went into dust for silicon and Quartz Glass, two went through the Charger, and five went directly into the 1k component and Formation Core. Four finished Logic Processors covered the component, both core recipes and the future Terminal. The chest held 24 spare Certus. At this point the player still needed seven iron ingots, two more redstone dust and two glowstone dust.

Close off cave entrances before leaving a machine screen open. During this visit the player died near the camp stairs. All nine observed stacks returned, including a Sharpness I sword and diamond pickaxe. XP fell from 52 to 28 after recovery. The cause of death was unclear.

**Finishing the kit on seed 1.** Hold the Vein Miner key (grave accent by default) while mining connected ore. Starting at (166, 31, 180) yielded 13 raw iron. Starting at (160, 12, 171) yielded 28 redstone. The diamond pick lost one durability point per ore block. The player smelted eight iron with one coal and crafted the Drive and 1k cell.

For glowstone, we used a protected shaft beside the Nether portal and dug at Y 111. Press Ctrl and the vein key to cycle to **Small tunnel 1×2**. Aim at the upper block. Check the preview and take spare picks. The first two cuts each mined 64 netherrack. The next pick had 24 uses left and broke after 24 blocks. The player reached glowstone at (−24, 106, 2) and collected four dust. Keep a return stairway. Dropping down the last seven blocks of our shaft cost four health.

Two glowstone dust went into three Semi-Dark Monitors. The Terminal completed the kit and earned 15 XP (54 → 69). The three items and XP survived a restart.

**Try the network before filling it.** Put the ME Drive beside a charged Energy Cell. Open the Drive and insert the 1k cell in its first slot. Sneak and click the top face of the Drive with the Terminal. Check for power and an available channel before inserting items.

In the [Survival storage test](../tests/outlands-kit-storage.json), the player shift-clicked 185 items into the Terminal. The 1k cell held 153 netherrack, 26 redstone, two glowstone dust, two monitors, the Sharpness I sword and a diamond pickaxe. All 185 returned after a restart. Both tools kept their damage and the sword kept its enchantment and repair cost. The closed save showed the empty 1k cell still in the Drive.

### Grow more Certus

**Check the [AE2 pickaxe repair](outlands-drops.md#recover-ae2-machines-with-a-pickaxe) before moving equipment.** On a command-free trip the first Accelerator attached to the ceiling and drew no power. A stone pick destroyed it. On a repaired copy, sneaking and clicking the side of a charged Cell powered the Accelerator horizontally. Two mature clusters yielded eight crystals and a stone pick recovered the running machine. Aim at the Cell itself so the facing axis lines up with the power source.

If you found a flawless budding block, leave it where it grew. Give it open faces and use a Growth Accelerator. Mine the **mature clusters** with a pickaxe. The smaller buds still need time. Two lower-grade sources wore out in our test and became ordinary Certus Quartz Blocks.

| How to build the farm | What to check |
| --- | --- |
| Craft a Fluix Block from four Fluix crystals. Put it in the middle of the grid, with iron ingots in all four corners, Fluix glass cables above and below, and Quartz Glass on either side. | This uses the two cables and two Quartz Glass left by Storage kit. Make replacements before following the next shopping list. |
| Place a Vibration Chamber, an Energy Cell on top and the Accelerator above that, facing up. Put the Accelerator directly beside the budding block. | Sneak when placing against a machine to avoid opening it. On seed 1 the Accelerator at (174, 35, −186) touched the flawless block at (174, 35, −185). |
| Add coal and stay nearby. Harvest only mature clusters. | The Accelerator spends 80 AE every ten ticks, even between harvests. Plan around continuous power use. |

**A charged Cell can power a short mining trip.** On the [command-free return trip](../tests/outlands-accelerator.json), the player made a replacement Accelerator after losing the first one. Two deaths near the Nether portal cost the first three quartz. A cobblestone barrier helped on the next trip, which brought back eight. The budding block at camp wore out before a cluster matured, so the player took the Accelerator and a Cell with 36,440 AE back to the meteorite.

A birch door provided air while the player mined ten mature clusters with an ordinary stone pick. Seven grew on the flawless source and three on a damaged neighbor that wore out. The player collected **40 Certus**, enough for the Storage kit. Growth stopped with 40 AE left. The pick recovered both machines and the Cell kept its remaining charge. After a swim back to shore and a stop for five sand, the inventory, position and 45 XP matched across a restart at camp. The route used block coordinates and normal Survival controls at default speed.

In an [assisted Survival test](../tests/outlands-growth.json), we supplied the accelerator ingredients, cleared access beside the meteorite and moved the camp’s charged Cell. We used teleportation, water breathing, night vision and up to 65 ticks per second. Random tick speed stayed at three.

The Cell kept 50,280 AE when moved. It powered six harvests before restart and six afterward, then stopped with 40 AE. A supplied Chamber and 12 coal restarted the Accelerator and powered another 20 harvests. The diamond pick had no Fortune. Each cluster yielded four crystals for **128 in total**. The flawless source survived. The yield depends on the available faces, random growth and wear.

### Pattern workshop and Bulk grid

Keep the [Storage kit leftovers](#storage-kit-shopping-list) for this route. You can keep the Drive, Terminal and 1k item cell intact. The [24-step recipe list](../progression/pattern-bulk.json) covers the hardware for both milestones. A working order also needs an encoded pattern and a connected network. See the [terminal guide](outlands-terminal.md).

| Gather | Quantity |
| --- | --- |
| Certus, redstone and Nether quartz | 100 Certus crystals, 99 redstone dust, 3 Nether quartz |
| Finished materials | 18 iron ingots, 17 gold ingots, 1 copper ingot, 8 glass, 4 glowstone dust |
| Wood | 12 oak planks for three crafting tables |
| Furnace fuel | 4 coal for 26 silicon. Allow 9 total if smelting the metals and glass too, with continuous feeding. |
| AE power | 156,000 AE for 78 Inscriber operations and 3,200 AE for two Charger cycles |

1. Stonecut 36 Certus into dust. Smelt 26 dust into silicon and use the remaining ten for two batches of Quartz Glass. Charge two Certus for four Fluix in water. Use two Fluix for cable and two for dust. Keep the spare Fluix crystal.
2. Print 26 silicon, 17 gold and nine Certus with the matching presses. Remove the press and assemble 17 Logic and nine Calculation Processors with redstone and Printed Silicon.
3. Make a pair of each core, using one Certus and the last Nether quartz. Craft the Pattern Provider and Molecular Assembler. Set aside both blocks.
4. Use 52 Certus for 13 new 1k components. Make two Crafting Units. Combine one with a 1k component and hold it with the Provider and Assembler to earn **Pattern workshop**.
5. Use the other 12 components to craft four 4k components. Combine one with the second Crafting Unit for 4k Crafting Storage. Use the other three for a 16k component. Craft the 16k item cell around it and hold it with the 4k Crafting Storage to earn **Bulk grid**.

In the [assisted crafting run](../tests/outlands-bulk-run.json), the player set aside 28 of the 128 farmed crystals. The other 100, three logs and three Nether quartz came from the save. We supplied the Storage kit leftovers, metals, glass, glowstone, redstone, fuel, a barrel and an empty Energy Cell. We used teleports around camp and ran at up to 115 ticks per second, then returned to 20.

Twenty coal in the existing Vibration Chamber powered the machines with 800 AE left. Four more coal smelted the silicon. The player earned 18 XP for Pattern workshop and 25 for Bulk grid. All five items survived restart. Storing and retrieving them left XP unchanged at 208.

### Check the recipes offline

An offline check of a fresh full Outlands server stage found ingredient routes for all 15 goals. It used the 55 pinned archives, ten world ZIPs and a local Minecraft 26.4.1 archive. It traces ordinary recipes, staged loot definitions and selected engine or AE2 operations. Natural structure generation, harvesting and drops, machine behavior, and a continuous command-free Survival playthrough remain to be checked in-game.

Repeat the offline check from the repository with a fresh, full Outlands stage from [the server setup](setup.md#host-a-server) and your local Minecraft 26.4.1 Java archive.

```powershell
python progression/outlands-survival.py "PATH_TO_26.4.1.jar" "PATH_TO_STAGED_SERVER" --server
```

Add `--storage-kit` to show only the material totals, recipe batches, spare parts and silicon furnace time. A changed total or missing route fails the check.

The full result lists every milestone and shows which ingredients and operations satisfy its route. Remove `--server` for a default local client profile. For the staged regression, set `OUTLANDS_SURVIVAL_MINECRAFT_JAR` and `OUTLANDS_SURVIVAL_SERVER` to the same paths and run `python -m unittest discover -s tests -p test_expedition_survival.py`.

## Earlier Windows results with registry JEI

The engine opened and reopened a new save with seed `4242`. **JEI stopped on the first launch** after hitting Horizon’s 100 ms limit while a server was starting. The engine still reported success. The reopen had no recorded timeout. A second fresh solo run and a dedicated guest both showed three pages for `@useful` and opened the Aquite axe recipe. If the recipe list disappears, close and restart the game. The underlying timeout remains possible.

The dedicated test used 50 server packages and one guest over loopback. The server found a Wild Ruins campsite and a Colombages village, accepted four recipe unlocks and reported 24,000 ticks per day for Day Counter. The server saved all three dimensions on shutdown. These checks used commands. A [later full Outlands run](outlands-power-cost.md#dedicated-survival-crafting-check) made the starter storage network through the Survival crafting and furnace screens from supplied materials. Long active sessions and larger servers still need testing.

[View the Aquite axe recipe on the connected guest](images/outlands-aquite-axe.png)

## Recipe viewer

Fresh full installs apply a [WASM recipe viewer fix](outlands-smoke.md) to both client and server. It splits the decoding of 5,588 crafting recipes across multiple ticks. Existing profiles and registry-only installs keep their original viewer, which can hit the 100 ms startup limit. Restart if the list disappears. The built-in recipe book remains available. The [optional native viewer](outlands-viewer.md) works in the same Outlands profile and passed solo and local multiplayer crafting tests. It requires explicit native trust. Keep only one viewer active. [Fresh install options](outlands-viewer.md#fresh-install) and [reopen test](outlands-smoke.md).

## What changed in the main install

The [map scan](map-recovery.md#folder-scan-results) lists up to 16 saved map entries per tick. The source installer prepares ten ZIPs for solo play and hosting. Clients also get [three extras](client-extras.md). [Two-player results](outlands-multiplayer.md) cover storage, claims, combat and short performance samples. The compatibility ZIP corrects the Certus Quartz recipe's mod check from `ae2` to `ae2_horizon` and fixes 501 self-drop tables. The matched Infinity Nexus packages fix machine inventory handling and check the whole frame before assembly. [Recipe audit and retest](outlands-checks.md#dedicated-server-review) · [Moving machines and upgrading a Miner](outlands-drops.md)

Fresh client profiles put the minimap at bottom right and FPS at bottom left. The compass and totem counter share the left edge above the compact inventory. Equipment numbers show remaining uses. [New layout and controls](outlands-hud.md) · [Settings](../configs/outlands-hud.json)

## Verify your installation

[Checks by mod](outlands-checks.md) cover the evidence for each package. Run these commands from the extracted repository, substituting the actual profile and log paths.

```powershell
python tools/check-outlands.py PATH_TO_PROFILE --defaults
python tools/check-outlands.py PATH_TO_SERVER --server --defaults
python tools/check-atm-defaults.py PATH_TO_PROFILE
python tools/check-atm-defaults.py PATH_TO_SERVER --server
python tools/check-session.py PATH_TO_PROFILE/logs/latest.log --kind trap --kind mod-load
```

If you installed the native viewer, add `--native-jei` to both `check-outlands.py` commands for profiles using it. Add `--hud` to the client check to flag differences from the [fresh layout](outlands-hud.md). The first two checks require ten ZIPs on both sides and all three extras on clients. If `logs/latest.log` exists, the checker also reports stopped mods, load failures and errors from that session. Add `--last-session` to require a nonempty log or `--files-only` for an installation check before playing. A clean log cannot confirm every feature worked. Omit `--defaults` to check older profiles, custom client extras or setups without Expedition, compression or Small Structures. They read package hashes, enable flags and the world folder without changing anything. The last command checks a log separately. Remove both `--kind` filters to review other warnings. A nonzero exit flags findings or a file the checker could not read. [Known issues](limitations.md)

## Local ATM10 structures

[Current installer instructions](setup.md#add-the-two-atm10-structures) · [Test record](../tests/structures.json) · [Screenshots](structures.md)

The regular Horizon engine ran Illager Warship and Nether Trials on Windows with the 62 client packages, 50 server packages, one registration companion on each side and eight matching world ZIPs. Use `--no-small-structures --no-compression` on both sides and `--no-client-extras` on the client for those eight ZIPs. The current installer also includes Expedition. The original Experimental 4 release archive predates it. Both installer commands produced the same eight ZIP hashes as the runtime tests. The isolated launcher shared all 62 registry archives through hard links and restored its previous selection.

On seed `4242`, solo play and a guest on the dedicated server confirmed a ship with 16 nearby pillagers, a chest and a barrel. In the Nether, both saw a spawner and two vault variants. Both key types dropped in solo loot-table probes. The tests used commands. The [larger Workshop test](nether-trials.md) also checked key use and the spawner lifecycle.

<a id="optional-world-packs"></a>

## Earlier world pack test

The [current installer](setup.md#add-world-packs) includes all six ZIPs from this test by default, along with four more. The original test used five publisher downloads, a locally built registration companion and a generated compatibility ZIP. Keep them enabled for the life of the save. Removing Nullscape can break the world.

![A windmill, farms and houses in the Towns and Towers village after reopening the test world](images/outlands-sunflower-village.png)

In the original solo test, all six ZIPs stayed enabled after reopening. The table records command lookups. Spectator visits confirmed buildings at the sunflower plains village and a tent at the Wild Ruins campsite.

| Data pack | Located feature | X, Z |
| --- | --- | --- |
| Explorify | Campsite | 0, 544 |
| Nullscape | Crystal Peaks in the End | −736, −768 |
| Structory | Abandoned chapel | −1200, 1024 |
| Structory Towers | Farmer outpost | −1184, 768 |
| Towns and Towers | Sunflower plains village | 6944, −1488 |

The local overlay removed ten invalid mineshaft pool warnings and the eleven unavailable placed-feature references. Horizon still reports 28 unread Silent’s Gems inputs and unsupported world pack files. Direct feature commands for ruby and garnet failed to resolve. Later checks found [natural ores in three dimensions](outlands-mining.md), [structure loot](world-checks.md) and [two guests playing together](outlands-multiplayer.md).
