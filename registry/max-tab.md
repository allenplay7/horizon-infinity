# Max 119 in Horizon Modpacks

**1 January 2027.** The public [Max listing](https://playhorizon.dev/mods/horizon_infinity_max) still installs [56 mods](editions.md). Search **Horizon Infinity Max** to find it. The [signed catalog review](../database/max-registry.json) found 94 exact matches for the 119-mod test. Twelve projects are unlisted, twelve lack the required version and the public Nexus Core 1.0.3 differs from the build paired with the private Miner. Keep the two tested Nexus files together. Jade 0.1.4 matches. The public JEI 0.10.12 targets Minecraft 26.3. The test uses JEI 0.10.16 on 26.4.1.

## Max 119.8.39 is a development build

Use .38 for local play. In the [.39 test](../tests/max-coop-atlas.json), World Registrations 0.1.16 exceeded Horizon’s 100 ms hook budget on the first reopen. The game loaded but **J** could not open the Atlas. A later retry worked. The .39 player kit is on hold.

The test copy retained all 119 packages. The upgrade backup matched all 34 files from the closed .38 save, excluding its session lock. At 960 × 720 and on the successful 1280 × 720 retry, we checked the chapter heading gap, both ritual maps, the updated six Crusher instructions, and keyboard and mouse navigation. The summoner now gets an explicit reminder to fill all four outer bowls personally.

In a separate offline test, stock Launcher 0.2.181 imported the private .39 catalog through its command line. Max appeared after listing the installed versions with the Dec 28 Nightly pinned. Before that query, the same profile found only Outlands and Plus. We corrected a stale .38 summary after import and checked the new label in search. The pack and all dependency hashes stayed the same. Import enabled 86 mods and held 33 for review. We selected Max explicitly and verified the selection on restart. The graphical Modpacks flow still needs testing.

To review a set of client visits, use `python tools/check_atlas_sessions.py PATH`. Each direct child directory with a client log, exit record or smoke report must contain all three files. A stopped mod fails the check even if the process exits cleanly or another visit passes.

## Max 119.8.38 in the private catalog

Run **Open Max 119.8.38 test** on the QA computer. This opens stock Launcher 0.2.179 with a private three-edition catalog and a separate **Max1838** profile. Choose **Modpacks → Horizon Infinity Max → Import as an instance** once. Select Max on the left, then check Home for 119 installed mods. Choose the Dec 28 Nightly **a397cae** under Instance settings → Installation. Review the 33 native projects before enabling and building the ones you trust. Use a new world or a copy of a save.

**If import reaches 100% and you still see Modpacks**, check the left sidebar for Max. If it appears, select it and check Home. If it is missing and the log reports Windows error 3 in a `mod-browser/downloads` folder, try a fresh profile on a shorter local path. Keep the original profile and saves. The private shortcut already uses a short path.

The [clean command-line test](../tests/max-crusher-atlas.json) imported all 119 files, enabled 86 and held 33 for review. In a [separate Windows test](../tests/max-import-windows.json), a temporary download path reached 260 characters on Launcher 0.2.179. Import stopped at step 46 before registering Max. With extended Windows paths the same profile succeeded on 0.2.179 and a fresh profile succeeded on 0.2.180. Both remembered Max and the Nightly after explicit selection. The graphical import still needs a separate check.

In an isolated Survival test, the only migration prompt was for World Registrations 0.1.14 → 0.1.15. We chose **Back Up and Open** on a copy and verified the ZIP. The same spirit processed raw iron before and after restarting. Both visits used the matching native build with all 119 mods enabled. We used supplied ore, protection and faster ticks. We also checked the diagram and page controls at 1280 × 720 and 960 × 720.

Press **J → 6**, click **Arcane network** and press **↓** once for the Janitor circle, twice for the Crusher, or three times for ore processing. In the [browser journal](https://allenplay7.github.io/horizon-infinity/atlas.html#quest/arcane_network), choose **Foliot Janitor** or **Foliot Crusher** under **Foliot ritual guide**. Each opens on **Prepare**. New journals keep two separate circles. Open **Set coordinates**, enter the X, Y and Z of the golden bowl and choose **Set**. Hover, focus or tap a tile to see where it goes. Tapping also checks off the tile.

If you reuse one site, open the Crusher coordinate panel and turn on **Use Janitor circle**. This shares the bowl coordinates and 29 fixed tiles. The four offerings stay separate. Turn sharing off to return to the saved second site. Older journals with marked tiles start in shared mode. **Clear center** removes coordinates and **Reset layout** clears marks after confirmation. A reset on a shared site clears the common tiles for both spirits. Neither action changes quest completion. The [Crusher](../tests/max-foliot-crusher.json) is optional. Its test leaves the Janitor field challenge and XP unchanged in the journal.

In a [two-player Survival test](../tests/max-crusher-guests.json), both guests saw the same ritual diagram as the solo player. With the summoner offline, one guest dropped a supplied raw iron and the other collected two Mekanism iron dust. The Janitor then took one supplied prismarine shard to the bound chest. After shutdown we checked the chest, both inventories and the unchanged owner data. The 104-mod dedicated server and both 119-mod clients ran locally. This covered existing spirits in loaded chunks, one task at a time.

In a [new two-player test](../tests/max-foliot-summon-guests.json), the builder placed all five bowls. The summoner had to fill every outer bowl to start a new Crusher ritual. To fix a mixed offering, take your partner's item out with an empty hand and put it back yourself. Use the same bound book again. In [Arcane network](https://allenplay7.github.io/horizon-infinity/atlas.html#quest/arcane_network), open either ritual and expand **Playing together** to switch between **Builder** and **Summoner**.

## Max 119.8.37 in the private catalog

Use **Open Max 119.8.37 test** on the QA computer. It opens stock Launcher 0.2.162 with the private catalog in a separate **Max1837** profile. Choose Max **119.8.37** in Modpacks and import it once. Go to Home and select the new instance. In Instance settings → Installation, select **a397cae** from Dec 28. Review the 33 native projects before enabling them and building. Start a new world or use a copy of a save.

The [fresh command-line import](../tests/max-foliot.json) verified all 119 archives, enabled 86 and held 33 for review. The solo test used the matching .36 native build with all 119 enabled. The .37 graphical import still needs a separate check.

**Keep your previous profile.** Both 0.2.161 and 0.2.162 can show .35 after importing over .34 while retaining the old `infinity-xnet.zip`. Fresh imports installed the right file on both versions. The optional **Check Max 119.8.37** shortcut flags missing or outdated XNet models without changing any files.

Press **J**, choose a chapter with **1–8** and click a quest to see what to gather. **↑ / ↓** turns the guide pages. Try the [enchanting table](https://allenplay7.github.io/horizon-infinity/atlas.html#quest/enchanting_basics) in chapter 6. The saved journal checks Max1838 first, then Max1837 and earlier profiles.

To see the XNet icons from .35, hover over a diamond and press **U** in JEI. Look for gold bands on the advanced XNet connectors. We [checked 16 new item models](../tests/max-xnet-items.json) alongside two original blue items in a barrel, saved and reopened the world. The [updated resource pack](max-xnet-items-trial.json) changes inventory models. All 119 mod files and the existing blockstates stayed the same. The [item routing test](../tests/max-xnet-route.json) below covers a single blue channel.

### Check the twelve Infinity modules

Horizon’s package checker accepted the 12 exact .37 modules and verified four original downloads. An exact public dependency is still missing for nine modules, counting indirect dependencies. The other three are World Registrations, Occultism Dusts and Power. The module listings and permissions for distribution are still outstanding.

For a local audit, use the numbered files from the private preview and the raw Horizon checker reports named `<id>.json`. Supply a separately verified public index. The tool matches each archive by SHA-256 and checks the receipts without changing the kit.

```powershell
python tools/max_module_admission.py --target atlas-ritual --cache ../Max119-Preview/119.8.37/files --checks $checks --index $publicIndex
```

### Build a Foliot circle

Open [Beyond the portal → Arcane network](https://allenplay7.github.io/horizon-infinity/atlas.html#quest/arcane_network) in the browser Atlas. **Foliot ritual guide** shows a 9 × 9 top view. Use **Prepare** to make Spirit Fire and follow any of the seven recipe cards. **Draw** shows the four candles and 24 chalk marks. Mark one square at a time or use the group buttons. The layout belongs to the active journal and survives a reload when browser storage is available.

Under **Offer**, the summoning player should fill all four bowls. Follow **Summon** to bind the book and set a delivery chest. Test the delivery in game before marking the challenge complete. Resetting the layout only clears the 33 tile marks. In game, press **J → 6**, select **Arcane network** and press **↓** for the same map. Each white square takes one use of purified chalk. North is up. The four outer bowls can move within reach. The summoning player must fill all four, even in a shared workshop. A fresh Book of Calling starts in **Set Base Location**. Sneak-use it on the ground before you switch to **Set Deposit** in the air, then sneak-use it on the delivery chest.

In [Spirit Hall](../tests/max-spirit-hall.json), we smelted copper, iron and gold dust plus raw silver, then crafted a silver sword and all seven guide recipes. In a [solo copy](../tests/max-foliot.json) we marked all 24 chalk squares, placed four unlit candles, filled the four outer bowls and summoned the Janitor at the golden bowl. We set a base and deposit chest, then put the calling book away. The Janitor delivered an amethyst shard. After a complete restart it delivered an emerald to the same chest without rebinding.

We then moved a copy to a [local dedicated server](../tests/max-foliot-guests.json) with 104 server packages. Two new guests joined with 119 mods each. Both saw the solo layout in the J guide. The summoner stayed offline. One guest dropped a prismarine shard. The same Janitor collected it and brought it to the original chest. The saved chest contained exactly one of each of the three items and the absent player’s data stayed byte-identical. Keep the area loaded for this test.

These were assisted tests with supplied ingredients, purified chalk, candles, containers and test drops. The Arcane network challenge stays manual. It gives no automatic XP. Multiplayer summoning and the full gathering route remain untested.

### Try a filtered XNet line

Open [Digital storage → Item routing](https://allenplay7.github.io/horizon-infinity/atlas.html#quest/routing_test) in the browser Atlas. Choose **XNet build guide** and select any of the eight blocks to see where it belongs. The guide includes the RFTools Machine Frame, controller, connector and cable recipes. **Operator setup** calculates two commands for this layout. You need an operator to create the barrel connections in this port. Enter your controller’s block coordinates and use a fresh item channel 0. The guide never sends commands to a server.

In a copy of the .35 workshop, we supplied ingredients and crafted the four recipes at a workbench. We powered the controller with a coal-fired Mekanism Heat Generator and a Basic Universal Cable. With cobblestone selected in the hotbar, we clicked the first filter slot in the controller’s second row.

| Check | Input barrel | Output barrel |
| --- | --- | --- |
| Paused | 3 dirt and 8 cobblestone | Empty |
| Enabled | 3 dirt | 8 cobblestone |
| Paused with another batch | 3 dirt and 4 cobblestone | 8 cobblestone |
| Reloaded, still paused | 3 dirt and 4 cobblestone | 8 cobblestone |
| Resumed | 3 dirt | 12 cobblestone |

The controller retained 3,918 FE during the restart. Its operation counter reset, so we checked both inventories directly. The character died during setup in the disposable copy. We recovered all dropped stacks and restored the level and total XP using commands. This solo test covers XNet 0.2.51 on a397cae. The map and coordinate helper are browser features. The in-game **J** menu retains the original ME Import Bus objective.

## Max 119.8.34 in the private catalog

On the QA computer, open **Max 119.8.34 test**. Import the .34 card in Modpacks into the new **Max1834** profile. Select Nightly **a397cae** from Dec 28 and review the 33 native projects before enabling them. Use a new world or a backup copy. If the card says RC1, you're looking at public Max.

Press **J** for the eight chapters. Try **6** for the [live Enchantment checklist](#live-quest-checklists-in-max-119833) or **5** to check the five personal Treasure trail awards. The companion journal checks saved progress in Max1834 first. Local saves remain separate between profiles.

### Keeping storage out of the furnace

AE2 0.8.7-preview.13.5 removes the fuel property that ten devices inherited from barrels and seven tools inherited from sticks. JEI **R** still shows the 1k Crafting Storage recipe. **U** no longer suggests burning it. Jade identifies the enchanting table and the tool requirement. Some XNet connector recipes still show missing icons when you check diamond uses. The XNet archive includes only the blue connector item model.

We [checked an empty furnace](../tests/max-ae2-fuel.json) in a copy of the .33 workshop. It rejected all 17 items and a diamond, and accepted coal, planks, a stick and a barrel. We recovered every stack and repeated five checks after restarting. The ME drive contents, 22 earned milestones, 100 personal claims and Smite I sword survived. The previous .33 warning below still applies to that build.

The [eight updated files](max-ae2-fuel-trial.json) include AE2 and seven dependent manifests. The other 111 pins and the Atlas are unchanged. Fresh and upgrade tests used the stock 0.2.161 CLI and private catalog. Gameplay used the existing reviewed native build. These checks leave the public Modpacks screen and a fresh native build unverified.

## Live quest checklists in Max 119.8.33

Open **Max 119.8.33 test** on the QA computer. Import Max from Modpacks into the separate Max1833 profile. Select the Dec 28 build **a397cae** and review the 33 native projects. Check that you trust each project before enabling it. The [private import and game check](../tests/max-trail-guide.json) covered a fresh CLI import and a .32 upgrade. Both retained all 119 projects.

Press **J**, then **6** to try [Enchantment](https://allenplay7.github.io/horizon-infinity/atlas.html#quest/enchanting_basics). Carry the enchanting table, lapis and a spare book together before placing the table. The **In bag** rows count the hotbar and main inventory up to each requirement. A check stays on the quest after you use the items. You can click the numbered tabs or press **1–8**. Use **↑ / ↓** or **Page Up / Page Down** for instructions. On small screens, long objectives use the original paged text.

In the test, crafting the table completed the quest for 12 XP. We used one lapis and one level to enchant a book, then another level to apply Smite I to an iron sword at the anvil. The sword, milestone and all 100 personal claims survived a clean restart. We supplied ingredients and bookshelves and used a copy of the saved workshop.

**Keep AE2 crafting storage out of fuel slots in .33.** The 1k unit inherited fuel behavior from a barrel. JEI shows the fuel use and the game accepts the item. We recovered both units from an empty furnace before smelting.

## JEI and ME terminals in Max 119.8.32

**[Quest Atlas](https://allenplay7.github.io/horizon-infinity/atlas.html)** · [Digital storage walkthrough](#digital-storage-in-max-119831) · [Test results](../tests/max-terminal-transfer.json) · [Eight updated files](max-atlas-terminal-trial.json)

The .32 private preview changes how AE2 handles JEI transfers. Opening a crafting interface used to request the entire crafting recipe list. That could stop AE2 before the menu finished drawing. The new build reads the selected shaped or shapeless crafting recipe and checks the game’s recipe match before moving ingredients. It skips unsupported crafting recipes. Stonecutting and smithing still use their previous lookup.

1. Open a powered **Pattern Encoding Terminal**. Search JEI for a crafting table, open its recipe, click **+** and press **Esc** once to close the recipe view. Four planks should appear in the preview. Put in a Blank Pattern and choose the down arrow. Move the pattern into a Pattern Provider next to a Molecular Assembler.
2. Try the same recipe in an **ME Crafting Terminal**. This time the four planks come out of your stock. Take one crafting table. The grid can refill immediately. Use the small **up arrow** to send spare ingredients back to storage.
3. To make planks in the Crafting Terminal, use **+** beside the result showing **four** planks. The nine-plank result requires a compressed block. You can also press **R** on a 1k Crafting Storage item to load its recipe with a Crafting Unit and 1k component available.

The two test sessions opened the encoder first. The draft, two patterns and all 16 milestones survived a restart. With no log, the transfer left storage and the grid alone. We also used the new pattern to order two crafting tables, which consumed eight planks. We left the CPU screen closed. If a terminal ever opens blank, save and restart before moving items or ordering again.

Use **Open Max 119.8.32 test** on the QA computer. Choose Max .32 in Modpacks and import once into the separate Max1832 profile. Pin **a397cae** and review the native projects. Stock Launcher 0.2.161’s CLI verified all 119 packages on a fresh import and an upgrade from .31. Both kept 33 native projects disabled. The in-game checks used the existing native build in a separate profile. AE2 and seven dependent manifests changed. No mod IDs were removed.

[Two-player checks](../progression/multiplayer-atlas.md#try-two-co-op-challenges) used two 119-mod clients with the 104 server-side mods on a copy of this workshop. Both terminals agreed during a diamond handoff before and after restarting. Each player kept their personal loot and earned First claim.

## Digital storage in Max 119.8.31

**[Open the Quest Atlas](https://allenplay7.github.io/horizon-infinity/atlas.html)** · [Storage test results](../tests/max-digital-storage.json) · [Pack hashes](max-atlas-storage-trial.json)

Press **J** and go to chapter 4. **Storage kit**, **Pattern workshop** and **Bulk grid** give a total of 58 XP when you hold the listed parts together. Keep your 1k Crafting Storage until the first two milestones register. **First signal**, **Item routing** and **Shift change** are manual challenges. Save the last one for a teammate.

The browser companion has 74 illustrated recipes in 24 groups, including both master crafts. Open **Pattern workshop → Crafting recipes**, select the ME Crafting Terminal ingredient and use **View ME Crafting Terminal recipe**. You can keep following ingredients and go back one recipe at a time. **Any order** means you can put those ingredients anywhere in the grid.

1. Power the drive and insert an item cell. Deposit 22 diamonds through the ME Terminal and right-click to take 11 back.
2. Empty the furnace buffer chest. Attach an Import Bus to it and bring the cable to the back of the bus. Our hopper line smelted eight raw gold on one coal. All eight ingots appeared in storage.
3. Open the ME Crafting Terminal first and give the network a few seconds. In the Pattern Encoding Terminal, use the crafting tab to encode one oak log into four planks. Put the pattern in a provider next to a Molecular Assembler.
4. Start with zero planks in storage and deposit 16 oak logs. Click the craftable planks in the Crafting Terminal, enter 64 and choose **Next**. Check the 16 logs on the plan and press **Start** once. Leave the CPU screen closed. Our 4k CPU produced exactly 64 planks.

**If a terminal opens blank, save and restart.** Check your stored items and any [saved job](../docs/outlands-terminal.md) before placing another order. In one .30 run AE2 stopped when we opened the Pattern Encoding Terminal first. The next run worked. The .31 update changes block drops and leaves that AE2 build in place.

The .30 mining test lost an empty ME Chest and a Pattern Encoding Terminal. In .31 the iron pickaxe returned both, plus a Storage Bus, a red glass cable and a control ME Drive. All 90 repaired AE2 tables passed two rounds of loot checks. Empty machines and remove cells before moving them. We did not test carrying installed contents inside a dropped block.

Our assisted Survival test used a copy of the saved workshop. The .31 restart retained 16 milestones, 187 total player XP and the exact drive contents. The public catalog still needs 26 matching packages. A private catalog import and a same-instance upgrade through Launcher 0.2.161's CLI verified 119 files and kept 33 native mods disabled. Gameplay used the existing native build.

On the QA computer use **Open Max 119.8.31 test**. Select Max .31 in Modpacks and import once. Select the instance in Home, check Installed mods 119 and pin Nightly **a397cae**. Review the 33 native projects before enabling or building them. Use a fresh Max1831 profile. Save the world, then run **Open Infinity Quest Atlas** to view your progress.

## Engines and power in Max 119.8.30

**[Open the Quest Atlas](https://allenplay7.github.io/horizon-infinity/atlas.html)** · [Engine test results](../tests/max-engine-works.json) · [Pack hashes](max-atlas-drops-trial.json)

Press **J** in the private preview and select **Engines & power**. The five milestones award XP when you hold the required items together. **Steady supply** is a field challenge you check off in the browser. The graph suggests an order, so you can start with the machine you want to build. In the [browser guide](https://allenplay7.github.io/horizon-infinity/atlas.html) open **Crafting recipes**. Choose a result and select an ingredient to highlight the slots. The 29 illustrated recipes cover 12 quest groups.

1. For **Workshop power**, place an AE2 Energy Cell on top of a Vibration Chamber. Feed the chamber coal. In our test the first segment lit after the cell had been charging for a while.
2. For **Furnace upgrade**, craft an Iron Furnace with eight iron ingots around a furnace. For **Steady supply** we used a regular furnace, eight coal in a side hopper and 64 sand in a top hopper. A hopper below sent 64 glass into a chest.
3. For **Heat into power**, place an east-facing Heat Generator, a Basic Universal Cable and an east-facing Basic Energy Cube in a row. Fuel the generator and check that the empty cube gains charge. Connect two cables on the cube’s output side. Give each machine a cable connection.
4. For **First alloy**, put a copper ingot in the Infuser’s processing slot. Add one redstone dust on the left for infusion and another on the right for power. In .30 you can collect the alloy and mine the empty Infuser with an iron pickaxe to complete the milestone. **Leave the Infuser placed on .29.** It can disappear when mined there.
5. For **Ore processing**, face both machines south. Put the Enrichment Chamber west of the Energized Smelter, with power behind each. Set the chamber’s Right item port to Out and the smelter’s Left to In. Feed the chamber three raw iron. Turn on Eject to send the iron dust to the smelter and collect four iron ingots.

### Opening the private preview

On the QA computer use **Open Max 119.8.30 test**. Choose Max in Modpacks, confirm .30 and import once. Select the instance in Home. Check Installed mods 119. Pin Nightly **a397cae** before reviewing and building the 33 native projects. Start in the separate Max1830 profile. The [Atlas controls](#quest-atlas-in-max-119829) still apply. The companion shortcut prefers readable Max1830 saves.

Stock 0.2.161 passed fresh and same-instance .29 upgrade checks via the CLI. Both used the private catalog and left the native projects disabled. Graphical import and a fresh build remain unverified for .30. The game test used a copy of the .29 workshop and the existing native build. It kept 119 saved mod versions, 13 earned milestones and 129 XP on restart.

World Registrations 0.1.11 corrects a legacy loot condition in 12 Mekanism tables. The .30 test checked all 12 twice and recovered the Infuser, Heat Generator and Basic Universal Cable with an iron pickaxe. The [staging tool](../tools/stage_atlas.py) generates the fixes from the pinned archive. No separate datapack is needed.

## Quest Atlas in Max 119.8.29

**[Explore the map](https://allenplay7.github.io/horizon-infinity/atlas.html)** · [Harvest walkthrough](#harvest-and-storage-in-max-119827) · [Install and restart results](../tests/max-atlas-resources.json)

Press **J** in play. Pick an item to see its objective and XP, then use the small arrows to turn the guide pages. The left and right keys change chapters. Press **J** or **Esc** to return. The eight chapters contain 36 automatic milestones, 11 field challenges you can check off in your journal and one planned quest. Start with **First light → Camp kit**.

In the browser, pin a quest and open **Journal → Packing list**. Select **Crafting recipes** on a supported quest to explore the 29 illustrated recipes. In game, hover over an item and press **R** for JEI recipes or **U** for uses. **Numpad 0** toggles Jade.

**Private preview on the QA computer**

1. Open **Open Max 119.8.29 test**. In Horizon’s Modpacks tab, confirm **119.8.29** and choose **Import as an instance** once. Check Home for Max with 119 installed mods. This uses the separate Max1829 profile.
2. In Installation select Nightly **a397cae** for 26.4.1. Horizon starts with 86 enabled mods. Review the 33 native projects before enabling and building them. Keep the matching build selected. Start a new world.
3. After saving, open **Open Infinity Quest Atlas** for a local snapshot. It checks Max1830, Max1829, Max1827 and Max1826 in order and uses the first with readable progress. You can also drop a world folder onto the shortcut. Reopen to refresh.

**Which saves were tested?** A separate full game test used the existing native build and a copy of a .26 world. Horizon showed one changed mod. We chose **Back Up and Open**. The save kept 119 versions, nine milestones, 75 XP, inventory counts and linked quartz after restart. All 56 storage icons rendered. JEI showed the drawer recipe and Jade showed the drawer contents.

**Use a fresh profile.** Stock Launchers 0.2.160 and 0.2.161 both passed fresh command-line imports. The .26 upgrade also passed on 0.2.160. The .27 upgrade installed all 119 files but kept the .27 resource ZIP. The private shortcut keeps earlier instances and worlds separate. Graphical import and a fresh native build still need verification for .29.

World Registrations 0.1.10 supplies 39 drawer item models as an always-active client resource pack. The other 118 archives and all .26 overrides stayed the same. See the [build instructions](../progression/game/README.md), [version pins](max-atlas-resources-trial.json) and [registry watcher](../tools/watch-max.py). Use `--atlas-resources` with the pack builder and `--target atlas-resources` with the catalog, import and status tools.

## Harvest and storage in Max 119.8.27

**[Open the Quest Atlas](https://allenplay7.github.io/horizon-infinity/atlas.html)** · [Harvest test results](../tests/max-harvest.json) · [Pack and resource hashes](max-drawer-trial.json)

Start with **First light → Camp kit → Crafting recipes**. Choose a result, then select an ingredient to see where it goes. The browser guide has 29 illustrated recipes across 12 quest groups. It works on desktop and mobile. Search by name or item ID. The two Oak Drawers have different recipes. Pack the bench uses Storage Delight. Bulk workshop uses Functional Storage.

In **Harvest & home**, grow wheat, a carrot and a potato. Keep them together until Field trial registers. Cook a cabbage and a carrot in a pot over magma for Road rations. For Compost loop, stack a chest, downward hopper, composter and another downward hopper in that order. Feed spare seeds into the top. Mark the challenge in your journal once you collect bone meal below.

For storage, right-click the controller with the Linking Tool, then the nearby Simple Compacting Drawer. Set the drawer to quartz before feeding quartz through the controller. Four quartz and one block are two views of the same stock. The controller info command adds them together and reports five. Taking the block empties both views.

**Private launcher test.** On the QA computer open **Open Max 119.8.27 test**. In Horizon Modpacks check the version before importing. Select Max in Home, check **Installed mods 119** and pin Nightly **a397cae** in Installation. Review native projects before enabling them. The separate Max1827 profile leaves previous instances intact. The Atlas shortcut can read saved progress there. You can also drop a world folder onto the shortcut. Press **J** for objectives and guide pages in play. The illustrated grids and journal are in the browser. In game use **R** on an item for JEI recipes.

**Use a fresh profile for .27.** Re-importing .27 over .26 twice updated the version label but kept the old `infinity-layers.zip`. The status check detects this, even when the 119 mod files and resource selection order match. Keep the old instance and its saves intact. The Max1827 shortcut uses a separate home.

Stock Launcher 0.2.160 imported all 119 cached archives through the command line and kept the Nightly pin through two selections. It enabled 86 content mods and held 33 native projects for review. A separate Survival run used the existing native build. Graphical import and a fresh native build still need checking for .27.

The five Harvest milestones awarded 27 XP in .26. After copying the save into .27 and restarting, all nine earned milestones and 75 total XP remained. The resource update fixed 39 missing inventory icons without changing any of the 119 mod archives. All 56 Functional Storage items rendered in the test chests. Jade displayed the drawer and its stock. JEI showed the compacting drawer, Cooking Pot and Cabbage Rolls recipes.

**Reproduce the update.** Use the [model builder](../tools/functional_drawer_models.py) with the pinned Functional Storage 0.2.31 archive and the .26 pack’s original `infinity-layers.zip`. Run [build_drawer_pack.py](../tools/build_drawer_pack.py) with the .26 cache directory, the resulting ZIP, the reviewed public index and a new output folder. Use `--target drawers` with the catalog, import and status tools.

**Compatibility check.** In an isolated follow-up test the launcher accepted two archives claiming the same namespace. The game skipped Harvest, saved only 118 versions and showed one of five Harvest milestones. We rejected that candidate. The [import test](../tools/max_import.py) checks namespace ownership both before installation for local archives and after download for the complete set. The .27 trial passes with 126 distinct namespaces.

## Quest Atlas in Max 119.8.26

**[Explore the map](https://allenplay7.github.io/horizon-infinity/atlas.html)** · [Offline version](../docs/atlas.html) · [Game module source](../progression/game) · [Exact trial locks](max-quest-atlas-trial.json) · [Test results](../tests/max-quest-atlas.json)

Press **J** in a world to open the Expedition Atlas. Use the large arrows or the left and right keys to change chapters. Select an item, then use the small arrows below its objective for the field guide. Press **J** or **Esc** to return. Change the binding under Controls if needed. The first movement tutorial can temporarily cover Close.

There are **36 automatic milestones**. For Camp kit, carry a crafting table, a stone pickaxe and a torch together for five XP. The game tracks 31 inventory milestones worth 439 XP in total. The five Lootr milestones count distinct personal claims and give no XP. The 11 field challenges are self-checks. The planned fission plant is excluded from the 47 playable goals.

Open the companion map for search, pins and step checklists. The lines suggest an order. You can take another route. Choose **Load progress**, give this player a journal name and select their JSON file from the world’s `players/advancements` folder. Reuse the same name to refresh it. The browser records manual progress locally. Only the game awards XP. A loaded save is a snapshot.

With the source checkout, run `python tools/open_atlas.py --home PATH_TO_INSTANCE_HOME` to read saved worlds into a separate local page. The page can contain world names and shortened player identifiers. Keep it private. To use the guide without saves, open `docs/atlas.html` with its adjacent `images` directory.

On the QA computer, **Open Max 119.8.26 test** opens the private three-edition catalog in Horizon Launcher. Choose Max and Import, then select the installed instance in Home. Check **Installed mods 119**. In Installation use Nightly **a397cae**. Review and build the 33 native projects before playing. A fresh profile starts with 86 content mods enabled. Existing profiles and worlds stay separate. The public Max entry has 56 mods and does not include this in-game screen.

World Registrations 0.1.9 adds the screen. The other 118 archives, original world data registrations and pack settings match .25. Fresh stock CLI import on 0.2.158 verified all 119 files and selected the pinned instance twice. The in-game test used a separate guest save with the existing native build. Testers supplied items to check inventory triggers and opened 100 seeded chests for the Lootr goals. These checks cover completion, XP and save persistence. Some crafting routes still need testing.

The [First Light crafting run](../tests/max-first-light.json) earned Camp kit, Conductors, Workshop fittings and Furnace upgrade in Survival. The player started at an existing table with supplied materials and mined a prepared redstone ore block. The four milestones awarded 33 XP. The save retained all four, the inventory and 48 total XP after restart. In the browser, select Camp kit and expand **First Light supply run** for the quantities.

**Crafting tip.** On Nightly a397cae, Shift-clicking the result of a multi-craft recipe can show the whole batch briefly and leave most ingredients in the grid. Check the remaining inputs and take one result at a time. The test helper now checks both inventory and grid after each batch. The underlying game behavior remains.

A [two-player test](../tests/max-atlas-multiplayer.json) ran the 119-mod clients together on a 104-mod dedicated server. The two Atlas screens updated independently while open. Camp kit awarded five XP to one player and Conductors awarded eight to the other. The server saved both inventories and remembered which items each guest took from one seeded Lootr chest. After restart, repeating the inventory triggers gave no extra XP. This checks the shared survey interaction with a prepared chest. Natural structure generation and online account play remain separate checks.

[Load a server save](../progression/multiplayer-atlas.md) or import two player files in the browser and choose **Compare progress**. For a materials checklist, pin quests and open **Journal → Packing list**.

The signed Windows launcher 0.2.159 reproduced the 0.2.158 import and status results in a fresh CLI profile. The private catalog showed all three editions. Max imported all 119 cached archives and verified four original world downloads, 98 registration definitions and 11 publisher signatures. The new instance needed an explicit pin to Nightly `nightly-2026-12-28-a397cae` for Minecraft 26.4.1. It retained the pin through two selections. Status showed 86 content mods enabled and 33 native projects held for review. The 0.2.159 trial covered import and selection. Graphical import, a fresh native build and gameplay on that launcher remain untested.

Use `--target quest-atlas` for the catalog, import and status tools. Rebuild the pack with `python tools/max_registry_trial.py PATH_TO_APIARY --quest-atlas --output max-26.hpack`. That command requires the exact private .18 Apiary pack. The resulting pack names the required archives. It cannot supply unpublished releases.

## Max 119.8.25 on stock 0.2.158

The [private .25 trial](../tests/max-jade-scale.json) keeps the same 119 archives, including JEI 0.10.16, Jade 0.1.4 and Zoom 3.1.0. Only the pack version and one first-install setting changed. At 1280 × 720, the default Jade Size 0.5 leaves the full Inscriber tooltip visible beside the movement tutorial. For larger text use **Options → Mods → Jade for Horizon → Config**. A registered upgrade retains existing settings. An older instance with no saved size keeps Jade's own default.

On the QA computer, **Open Max 119.8.25 test** opens the private Modpacks catalog. Import once. Select Max on the left and look for **Installed mods 119** and **Resource packs 3**. The Import button can still appear after registration. On Home, choose the pencil next to the game version, then **Installation → Nightly → Engine version → Dec 28 update (a397cae)** and Save. Keep the matching native build selected once built. Review all 33 native projects before enabling them. Check 119 enabled, 33 compiled and zero excluded. Avoid Update all.

The stock CLI registered the fresh instance, pinned the Nightly and selected it twice. The graphical launcher opened the installed instance from the sidebar and showed all 119 entries. In a second .158 profile, choosing **Import** on the .25 card in Modpacks upgraded .24 and returned directly to Home. One selected Max instance retained both version archives, its a397cae pin, the custom 1.2 Jade size and a save marker. All 119 files matched. The 33 native projects stayed off even though the repeat import raised no new holds. The latest fresh graphical import used .24 on .157. Native approval and account sign-in stayed untouched. Separate guest runs used the imported files with the matching native build. Both saves kept all 119 versions. JEI returned the Logic Processor recipe with R and its Printed Logic Circuit use with U. Numpad 0 toggled Jade. The Inscriber still needs manual loading.

To reproduce the archive with the exact private .18 Apiary pack, run `python tools/max_registry_trial.py PATH_TO_APIARY --jade --output max-25.hpack`. This creates only the pack manifest and overrides. It does not supply unpublished dependencies. Use `--target jade` for the catalog and import checks. The latest public comparison is in the [Max tracker](../docs/max.html).

## Max 119.8.24 on stock 0.2.156

**Launcher 0.2.158 on a397cae.** The [fresh command-line tests](../tests/max-zoom.json) found all three editions, installed Max from the private catalog, and selected the same Max instance twice. Both the cached run and the run with 93 public downloads and 26 local files verified 119 archives and 11 publisher signatures. The import used the same reviewed registry snapshot as the .24 catalog. A separate check compared the installed files with a newer signed index. The last graphical test used 0.2.157.

A fresh import follows the Nightly channel even when the launcher has the tested game installed and selected. After Import, open **Max → Instance settings → Installation**. Select **nightly-2026-12-28-a397cae** before building. The instance has to exist first. On 0.2.158 the saved pin survived a fresh instance lookup with 119 verified archives and all 33 native projects still off. The newer game build `fbf1ec3` has separate compatibility requirements. If you already have a verified native build selected for this release, keep it.

**Also verified on 0.2.157.** The newer launcher imported a fresh Max from its Modpacks details page. Home showed the installed list. Closing and reopening retained one selected Max instance, the earlier Outlands instance and all 119 files. Both the cached and the 93-public, 26-local command-line imports passed on this release. The [second registry audit](../tests/max-zoom.json) used the newer signed snapshot and retained the same 26 gaps. The local shortcut now uses 0.2.157.

**Local Windows preview.** Open the **Open Max 119.8.24 test** shortcut on the QA computer. It points the stock launcher at a private three-edition catalog for that process. Choose **Import** in Max details. After registration, open **Home → Max → Installed mods**. Check **Instance settings → Installation** and pin Nightly `a397cae` for Minecraft 26.4.1 before the first native build. Review the 33 native projects individually. They run with your permissions. For the full pack, check for 119 enabled, 33 compiled and zero excluded, keep the matching native build selected and start with a new world. Avoid **Update all** because sibling editions use different versions of shared mods. Four original downloads still need network access.

On 0.2.156 the [test results](../tests/max-zoom.json) cover two fresh command-line imports and an upgrade from .23 through Modpacks in the launcher window. The first fresh import used cached Max files. The other downloaded 93 public files and read 26 local files. Both selected Max twice. The upgrade opened the installed list and retained the same instance after a restart. All three verified 119 archives, including 11 publisher signatures. Both .23 and .24 pack files remained on disk after the upgrade. Horizon reported zero newly held projects while 33 native projects were still disabled. Use the actual enabled count and current build record to assess readiness.

Only Zoom changed, from 3.0.5 to 3.1.0 for the current Nightly. All 33 native source hashes and ten pack defaults stayed the same. The catalog keeps 3.0.5 available for Outlands and Plus. The public Max listing is still RC1. Jade 0.1.4 matches the signed index. JEI 0.10.16 needs an owner release. The full trial has 12 unlisted projects and 14 missing versions.

**Controls and saves.** Hold **Z**, scroll to adjust the view, then release **Z**. A solo copy offered a one-mod upgrade and completed a verified 34-file backup. The guest client reused the reviewed .23 build with all 119 mods. It retained its hotbar selection and restored the field of view. Hover over a Logic Processor and press **R**, or over a Printed Logic Circuit and press **U**. Both reached the same Inscriber assembly. **Numpad 0** toggled Jade. At 1280 × 720, the first movement hint covered part of Jade. **Options → Mods → Jade for Horizon → Config → Size 0.5** with **Top center** showed the full Inscriber details after restart. The pack keeps the original size for larger screens.

The first offscreen trial omitted six inventory and totem preferences. All three recorded HUD checks repeated the tests after restoring them and verifying resource pack order. Gameplay used a guest and prepared local resources. This check did not include authenticated Play or a fresh native compilation. The [multiplayer retest](../tests/max-zoom.json) used the same .24 client with a local account-free guest and the .157 launcher supervising the server. The 104 server projects match .23 because Zoom is client-only. Before and after a full server restart the client kept its hotbar selection, Jade identified the machine and JEI showed five lookups from actual produced stacks. U on a Silicon Press returned both machine uses. R on a Calculation Press worked inside the Inscriber. Both saves retained all 13 item types. There were zero network decode errors. This test used a single guest. The original powered production run was on .23.

**Two Survival guests.** A separate test on the .157 launcher and the same game build connected two local clients with 119 mods each to a 104-project server. Jade identified the Inscriber, and JEI showed an Engineering Processor recipe and two Silicon Press uses. In a second session, both guests opened the same powered Inscriber, saw one Printed Silicon and tried to collect it together. One received the item. A retry produced nothing. The press returned to its owner. After saving and reopening, both inventories matched the closed save, the machine was empty and neither connection had decode errors. This tests a single competing claim. It does not establish the ordering of clicks on the server.

Maintainers can reproduce the .24 archive with `tools/max_registry_trial.py --zoom` and the original Apiary input. Use `--target zoom` with the catalog, import, status and upgrade tools. The reviewed public snapshot digest and pack hash are in the test results. Existing targets remain available.

### Tracking a direct Modpacks install

The [public package comparison](https://allenplay7.github.io/horizon-infinity/max.html) separates the three listed editions from the 119-file candidate. Search for `jei_hzn` or `jade_horizon` to compare the tested files with the first public release. An older exact match still counts. A new first release needs a compatibility test before it replaces a pin.

The scheduled `python tools/watch-max.py` check writes the current candidate first under `current` in [max-registry.json](../database/max-registry.json) and retains earlier comparisons. Regenerate the page with `python tools/generate-dashboard.py`. The watcher reads the public registry over HTTPS. For release review, take the SHA-256 from the public registry envelope after Horizon's `verify-list` succeeds. Supply the exact snapshot and that digest. The watcher compares the digest and checks metadata. Horizon verifies the downloaded archives and publisher signatures during import.

```powershell
python tools/watch-max.py --target zoom --index $snapshot --index-sha256 $verifiedDigest --owner-plan $ownerReport --output $comparison --require-public
python tools/watch-max.py --target zoom --index $cachedIndex --installed-home $instanceHome --output $localReport --require-listed
```

For isolated import testing, add `--pin-nightly` to `tools/max_import.py` with `--target zoom`, `--nightly` and the reviewed `--public-index`. The option pins only the newly created test instance after import. It verifies the files again and checks that the pin survives two selections. Native approvals stay unchanged. Players can select the same version in Installation.

The first check requires all public files and the exact pack listing. It writes a report and exits with code 1 while releases are missing. The second checks the selected test catalog and the installed files. It also reports how many mods are enabled and how many were held during import. Keep local reports private. Before Play, check the compiled native build separately with `tools/max_status.py`.

## Max 119.8.23 install checks

The [Inscriber trial](max-inscriber-trial.json) keeps the same 119 IDs as 119.8.22. JEI changes from 0.10.15 to 0.10.16. The other 118 archives and all ten overrides stay identical. The private catalog has three entries, Outlands RC4 (49), Plus RC1 (52) and Max (119). The default Horizon catalog still offers Max RC1 (56).

**Stock launcher 0.2.154.** The [fresh import results](../tests/max-inscriber-import.json) cover 119 cached mod files and a second test with 93 public downloads plus 26 local files. Each used the stock CLI, verified all 119 hashes and 11 publisher signatures, checked four original downloads and 98 registrations, and selected the installed instance twice. Both left the 33 native projects off. The graphical checks below use the same three-edition cached catalog as the first CLI test.

**Graphical import on 119.8.23.** The [window and gameplay checks](../tests/max-inscriber-game.json) cover two separate imports on stock 0.2.154. In each, Horizon opened the Max details page in Modpacks. Selecting **Import** opened Home with a populated **Installed mods** list. The fresh test retained the selection after the launcher closed and reopened. The upgrade test kept its existing pin to Nightly `a397cae`. Both had one Max instance, 119 verified files, 11 verified signatures, all ten overrides, and 33 native projects still off. The existing Outlands instance stayed unchanged.

**Recheck on stock 0.2.156.** The signed Windows release repeated the fresh graphical import and restored the selected Max list after restart. Both CLI imports also passed with the same three-edition catalogs. The newer signed registry still has the same 26 gaps, split between 12 unlisted projects and 14 missing versions. The test shortcut now opens 0.2.156. The earlier QA native build and gameplay checks used 0.2.154 with Nightly `a397cae`.

**Using the local preview.** The **Open Max 119.8.23 test** shortcut on the test PC selects the private catalog for one process. It opens Max first and returns to Home once the matching pack is registered. **Back to results** shows all three editions. Complete any first-run prompts. Horizon allows **Not now** on its sign-in prompt while browsing. Select **Import** on Max details or **Import as an instance** on its card. After registration, use **Home → Max → Installed mods**. The catalog can still show Import.

A fresh import selects the Nightly channel without pinning a specific version. Under **Instance settings → Installation**, select the tested Nightly `a397cae` for Minecraft 26.4.1 before the first native build. Review each native project before enabling it in **Mods**. These projects run with your account’s permissions. Check **Build** for 33 compiled, none excluded and 119 active mods before Play. Keep the matching native build selected and use a new world. Avoid **Update all** during this test. The three editions can require different versions of a shared mod.

**Updating in place.** A separate CLI test used an isolated profile with no saves or native approval. It pinned Nightly a397cae, imported .23 over .22 and repeated the .23 import. One Max instance remained selected. The .22 pack archive stayed on disk. Its JEI file was replaced correctly. The historical hold count fell from 33 to zero while all 33 native mods remained disabled. Check **Mods** and **Build** before Play. A switch alone cannot validate the compiled JEI version. The earlier .22 native build has a different source hash.

The following maintainer commands reproduce the three-edition import checks with the reviewed snapshot, cached local catalog, official launcher and installed Nightly. Use new short output directories. These commands leave native approval and gameplay untouched.

```powershell
python tools/max_catalog.py --target inscriber --public $snapshot --local $privateIndex --cached --output $cachedIndex
python tools/max_import.py --target inscriber --launcher $launcher --nightly $nightly --public-index $snapshot --index $cachedIndex --cached --output $cachedTest
python tools/max_catalog.py --target inscriber --public $snapshot --local $privateIndex --compact --output $mixedIndex
python tools/max_import.py --target inscriber --launcher $launcher --nightly $nightly --public-index $snapshot --index $mixedIndex --output $mixedTest
python tools/max_status.py $instanceHome $launcherHome --target inscriber
```

The private test catalog contains machine-specific locations. Keep these files local. The tested 0.10.16 requires a release from [JEI’s publisher](https://github.com/HippedPainter68/hippeds-jei/pull/2) before this build can go through the default catalog. The exact public count remains 93. Chunk Map 0.3.1 still requires its owner’s signature in a full local registry rehearsal. The signed 0.3.0 diagnostic control passes and lacks the newer paging and HUD changes.

### JEI and Jade on 119.8.23

The separate QA build enabled 119 mods and compiled all 33 native projects. **R** on a Logic Processor and **U** on its printed circuit now open the Inscriber recipe in JEI 0.10.16. All 15 fixed outputs displayed in a reloaded single-player world. Eight recipes label the reusable press. Load the machine manually. The dynamic Name Press is outside these 15 recipes. A normal crafting-table transfer still filled the eight ingredients for the Inscriber block.

**Numpad 0** toggled Jade 0.1.4 in solo play and on a dedicated server before and after restart. Jade displays the Inscriber’s local energy buffer. A connected AE2 grid can supply the machine directly while that buffer reads zero. At 1280 × 720 the opening movement tutorial can cover part of the panel.

The dedicated test used one guest per session and the 104 server-side projects. With supplied ingredients and a Creative Energy Cell, the machine produced one Logic Processor. Retrying collection produced no duplicate. Two processors including the inherited one, an empty Inscriber and the adjacent cell persisted through reconnect. Both source worlds remained unchanged. The solo save recorded all 119 versions. Each world load still logged 68 unresolved feature references for Repurposed Structures 0.1.11. The test did not cover every structure or recipe.

### All 15 powered Inscriber recipes

The [dedicated run](../tests/max-inscriber-cycles.json) covered each fixed output displayed by JEI. Commands supplied raw materials and one of each press. A Creative Energy Cell powered the machine. The guest handled the real menu slots. The Inscriber produced its own printed circuits and silicon for all six processor assemblies.

| Operation | Standard | Reversed plates | Total |
| --- | ---: | ---: | ---: |
| Print logic, engineering and calculation circuits | 3 | 3 | 6 |
| Print silicon | 3 | 3 | 6 |
| Assemble processors | 3 | 3 | 6 |
| Copy the four presses with iron blocks | 4 | 4 | 8 |
| Grind dusts in the center slot | 4 | 0 | 4 |

The 30 cycles cover 26 distinct layouts. Four extra silicon prints supplied the assemblies. Each collection yielded one result. Trying the empty output slot a second time never changed the inventory. The save, reconnect and second save matched, with four Logic Processors including the two at the start, two Engineering Processors, two Calculation Processors, three of each press and four different dusts. The test used the canonical ingredient IDs without speed cards or a Name Press.

Run `python tools/max_inscriber.py tests/max-inscriber-cycles.json` to check the slots, supplied inputs, press returns, collection retries and saved counts. This validates recorded gameplay. It does not run a new server.

### Checking an upgraded instance

Horizon may retain two pack archives when updating in place. `tools/max_registry_plan.py --installed-home` now reads the archive registered in `pack.json` and checks its bytes against the requested build. Leaving the previous archive on disk is safe. An older archive cannot substitute for an absent or damaged active one. Four isolated profiles, including a graphical upgrade and a repeated CLI import, verified all 119 installed files and 11 signatures. The public release check still fails with 26 missing matches.

## Max 119.8.22 on the test PC

The separate **Open Max 119.8.22 test** shortcut opens stock Horizon Launcher 0.2.154 in a private Max1822 profile. It points Horizon at a local catalog for that process. Horizon performs the import. No separate installer is required. The [three entries](../tests/max-three-editions.json) are Outlands RC4 (49), Plus RC1 (52) and the private Max test (119). Keep the catalog folder in place. It holds the Max pack and all 119 of its mod archives for this machine. The original **Max1818** preview remains available separately.

1. Close older previews. In Versions confirm Minecraft 26.4.1 and Nightly 2026-12-28 (`a397cae`). Wait for the list to refresh.
2. Go to **Mods → Horizon → Modpacks**. Leave the search box empty or search **Horizon Infinity Max**. Confirm the version ends in **119.8.22** before choosing **Import as an instance**. If it says **RC1**, the public catalog is active. The import also retrieves four original files from Modrinth.
3. Check **Home → Max → Installed mods**. The shortcut opens Home after registration. A catalog page can still show **Import** for an installed pack. If the instance is present, select it in the sidebar. Before the first Build, use **Instance settings → Installation** to select the tested Nightly if Horizon shows Latest. After Build keep the matching native build selected.
4. Horizon enables 86 projects and leaves 33 native projects off for review. Native mods run with your account’s permissions. The private catalog’s **Review.html** lists titles, versions, sources and hashes. Review each project before enabling it in Mods. Review the selected group in **Build**. For the full pack, check for **119 enabled**, **33 compiled** and **zero excluded**. Use a fresh world. Keep older saves with the build that created them.
5. The optional **Check Max 119.8.22** shortcut reads this profile and reports the next step. The check never installs files or grants approval. Horizon checks account access, game preparation and current permissions at launch.

Maintainers can run `python tools/max_status.py "$homeDir" "$launcherDir" --json` with the instance’s `home` folder and the launcher folder containing `versions`. This checks the 119 locks, enabled flags, linked WASM files, original downloads, resource selection and selected native build. It returns 0 only for a matching installation and 1 for an outstanding step. For a file and activation audit alone, use `python tools/max_upgrade.py "$homeDir" --target panels --require-enabled`.

### Catalog and display checks

The 0.2.151 Glass test window imported Max from the three-entry catalog with all 119 mod files cached. The 0.2.151 Blocky test window used a Max-only catalog with 93 official downloads and 26 local mods. Each window found the registered instance at 100%, opened it on Home and kept the selection across a new process. Both stock 0.2.154 command-line imports verified all 119 files, including 11 signed releases. The command-line tests selected Max explicitly. The [stock 0.2.154 window](../tests/max-window154.json) imported Max from the private Max-only catalog into a test profile that already contained Outlands. Windows accessibility controls showed Home and a populated Installed mods list. A separate read confirmed that Max was selected automatically. Outlands stayed unchanged. GPU capture returned a blank window, so the test did not measure progress or verify the screen layout. Onboarding and native approval were outside this test.

The new instance followed Latest Nightly. The stock launcher command `instance version pack:horizon_infinity_max nightly-2026-12-28-a397cae` pinned this QA instance. Reopening through the three-entry catalog kept Max selected and the exact Nightly pinned. Its details page still offered Import. Reopening on Home showed the installed mods directly.

For a local reproduction, use the reviewed public snapshot identified by `PANEL_SNAPSHOT` in [max_catalog.py](../tools/max_catalog.py). The private index must contain the matching pack and local archives. The raw catalog includes local file locations and stays on the test machine. Use a new output path for each run.

```powershell
python tools/max_catalog.py --public $snapshot --local $privateIndex --target panels --cached --output $threeCached
python tools/max_catalog.py --public $snapshot --local $privateIndex --target panels --compact --output $threeMixed
```

The first command checks all 119 local mods and retains the public signatures. The second keeps the 93 official routes and shortens local filenames. Both keep the other two editions and the distinct Papillon Combat versions they require. The checks include the 15 plant records in World Registrations 0.1.8 and the overrides applied to signed Regions Unexplored.

At 1280 × 720, use **GUI Scale 2** if the Component label clips. With the movement tutorial completed, both Miner menus showed full labels at scale 2. Toggling JEI changed zero measured status pixels at both tested scales. Jade showed the Compact Miner, and JEI opened the apple juice recipe. The test used a copy of the saved world and restored the original profile settings.

### Multiplayer on 119.8.22

The [saved results](../tests/max-miner-multiplayer.json) cover two simultaneous local survival clients with 119 mods each and a dedicated server with 104 server-compatible mods. Commands prepared a platform and supplied materials. Both players opened the same Iron Furnace, saw eight iron ingots and tried to collect them at once. One got eight ingots and 5 XP. The other got neither. A repeat attempt, menu reopen and server restart preserved the single payout.

- The collector used **U** and **R** on iron while the other player kept the furnace open. **Numpad 0** hid and restored Jade for one player. The other player’s overlay stayed identical in all three captures.
- The regular Miner left 31 frames untouched, then used 32 of 33. One coal charged it to 8,000 FE. The players competed for two coal and retried. Two entered one inventory. A second batch stayed in the machine. After restart the Miner had 7,200 FE, four points of wear and all 27 ore blocks below it.
- The Compact Miner produced nothing with a newly registered coal Data Core. A separate command-supplied 256/256 core produced two coal. The save retained both, 7,600 FE and two points of wear. A player used Silk Touch on coal ore with the first core in inventory and earned 1/256. That test ended at 1/256. The follow-up below completed the same core.

The [linked Miner test](../tests/max-linked-miner.json) continued from a dedicated copy with one returning player. A Silk Touch pick broke 255 more coal ore blocks in survival. Commands replenished the ore and applied Haste. All 255 steps matched the core counter, pick wear and ore collected. The player removed the supplied core, installed the earned 256/256 core and ran one Compact Miner cycle. The saved machine held one coal, 7,400 FE and three points of wear. The supplied core and earlier output stayed in a separate chest.

The regular Miner produced coal with an empty linked chest, but kept three coal in its first output slot. A test command added a cobblestone to output slot eight to trigger export on the next paid cycle. The chest received four coal and one cobblestone. With a second chest full, the machine retained its output. Freeing one slot moved two coal. Freeing another let it merge the third coal and export the cobblestone. Both chests, the storage chest, machine energy, tool wear and both player inventories matched across a dedicated restart. This checks the late-slot trigger and recovery. It does not establish immediate export on the first drop. Linked chest coordinates can clip at 1280 × 720.

On a second copy, two players used an AE2 Inscriber. Jade identified it. The machine held the gold and logic press without power. A test creative energy cell powered three operations. Both players saw a printed logic circuit, printed silicon and then one Logic Processor. Both presses survived. A single player collected the processor, and a second attempt gave no duplicate. Both inventories, XP totals and empty machine survived a server restart.

**JEI 0.10.15 limitation.** R opened the Inscriber crafting recipe and U showed uses for iron. U on the printed circuit and R on the finished processor stayed on the inventory. For this version, manually place the printed circuit at the top, printed silicon at the bottom and redstone in the middle of a powered Inscriber.

For offline test names with capital letters, stop the isolated server. Use `horizon-server --dir <directory> whitelist add <ExactName>` with a configured supervisor directory before joining. A directory with just server.properties did not work for this command. The test used a temporary offline, loopback-only server.toml and copied the generated whitelist into an isolated server that had no prior list. The running console lowercased two unknown names and produced the wrong offline identities in this trial. Keep the allowlist enabled.

## Installing the earlier 119.8.18 preview

The private catalog needs the Max pack and **26 local mod files**. The other 93 come from official Horizon registry releases. On the test PC, **Open Max 119 preview** starts stock Horizon with the private index in an isolated profile. It leaves installation, privacy choices and native approval to the player. The [maintainer checks](#maintainer-checks) describe how to reproduce the setup.

1. In **Versions**, install and select Nightly **2026-12-28** (`a397cae`) for Minecraft **26.4.1**. Let the releases refresh before opening Modpacks. The preview profile on the test PC already has this Nightly. If Horizon says ClickThrough needs a rebuild, confirm that the selected game is installed, refresh Versions and reopen Modpacks.
2. Go to **Mods → Horizon → Modpacks** and search for **Max 119**. Confirm **Horizon Infinity: Max 0.1.0-experimental.119.8.18** and choose **Import as an instance**. If you see **0.1.0-rc.1**, that is the public 56-mod release. Horizon also downloads four original files from Modrinth. Use a short game directory on Windows. On 0.2.151 a 95-character test root failed while staging Regions Unexplored. The new catalog shortens local download names. All 119 passed in a 99-character test root. Public download names and other nested paths can still exceed the Windows limit.
3. Select **Max** in the instance list. The command-line installer can leave the previous instance selected. Both sidebar themes in the 0.2.151 test window opened the newly registered pack on Home with [#30575](https://github.com/horizon-rust/horizon/pull/30575). Review the 33 native projects in **Mods**. They run with your account's permissions. Only enable and build them if you trust them. The other 86 mods start enabled.
4. Check for **33 compiled and zero left out**. Horizon can select a partially successful build. Stop if the engine, counts or version differ. Check the enabled count again after reinstalling. Use a fresh test world and keep previous saves on the build that created them.

Maintainers can check the registered instance after approval with `python tools/max_upgrade.py "$homeDir" --target apiary --require-enabled`, where `$homeDir` is the instance’s `home` folder. This read-only check fails if JEI, Jade or any other expected mod is still off. `withheld_at_last_install` is historical. Check `native_disabled` and `content_disabled` for the current list. Verify the native build separately.

## What changed in 119.8.18

[Apiary](../tests/max-apiary.json) keeps all 119 IDs. Only World Registrations changed, from 0.1.6 to 0.1.7. The private shortcut requests the Modpacks tab on startup. Search for **Max 119** and import once. The shortcut itself installs nothing.

- **Installation.** In automated Glass and Blocky windows, stock 0.2.151 registered Max at 100% and opened the new instance. A separate launcher process still showed it selected. Both profiles verified 119 archives, four original downloads and ten overrides. Horizon enabled 86 mods and held the 33 native mods for review. The final catalog also passed a fresh CLI import and two instance selections.
- **Play.** Separate approved tests ran 119 mods with all 33 native projects compiled and none excluded. The two solo sessions and the dedicated server bound all 98 registrations. JEI 0.10.15 showed the apple juice recipe and uses for a glass bottle. Jade 0.1.4 identified the Juicer before and after reload. Use **R** for recipes, **U** for uses and **Numpad 0** for Jade. The Cooking Pot and Juicer still require manual loading.
- **Multiplayer.** [Two local players](../tests/max-shared-furnace-apiary.json) saw the same eight ingots in an Iron Furnace. Their pickup commands overlapped. One received eight ingots and 5 XP, the other received neither. A second attempt, menu reopen and dedicated restart gave no duplicate payout. One player used JEI while the other kept the furnace open. Switching Jade off and on left the other player's overlay unchanged. This covers a loopback server with 104 mods.
- **World generation.** The [18-plot test](../tests/max-bee-trees.json) covers restored azalea and cherry tree definitions and their survival checks. Both players inspected bee nests in the test world. The eight nests were still in place after restart. Repurposed Structures now reports 76 unresolved feature references, down from 78. This test used prepared plots.

For public distribution, [26 dependencies](../database/max-registry.json) still need matching releases. These include the tested native JEI build. Jade already matches the public catalog. The private files stay outside this repository.

## Registry tests with all 119 mods

**119.8.20 through 119.8.22 are isolated tests.** The public listing still offers 56 mods. The .18 and .22 shortcuts use separate profiles. Search **Horizon Infinity: Max** in the public catalog. The **Max 119** search depends on extra words in the private listing.

The [registration results](../tests/max-registry-trial.json) cover one pack and all 119 dependencies. The launcher and the public registry check different things. Horizon can install a private catalog before every dependency is available to the public.

| Trial | Exact public files | Local mods | Registry result |
| --- | ---: | ---: | --- |
| 119.8.19 | 93 | 26 | Six versions contain unsupported build suffixes. Three more use existing public versions for different files. |
| 119.8.20 | 93 | 26 | All nine naming problems are resolved. Chunk Map 0.3.1 requires its publisher’s signature. |
| 119.8.21 | 93 | 26 | Five WASM archives were rebuilt from versioned source. The same signature is required. |
| 119.8.22 | 93 | 26 | The paired Nexus builds pass local pack checks and review. The staged check and full index build both require the Chunk Map 0.3.1 owner signature. |
| Diagnostic control | 94 | 25 | With signed Chunk Map 0.3.0, the 119.8.22 control passed all four checks and the generated index resolved all 119 locks. |

The [technical rehearsal](../tests/max-registry-rehearsal22.json) used local candidate archives. Public installation still requires review and publication of all missing dependencies. [Occultism review](https://github.com/horizon-rust/horizon-mods/pull/4116#issuecomment-8072831114) requested changes to bundled textures. After a corrected release, recheck the archive hash, the Infinity Occultism Dusts dependency and the affected textures in game. The signed older Chunk Map is a diagnostic control only. Max keeps the tested paging and HUD fixes.

The 119.8.20 pack uses the original 119 project IDs. It changes sixteen archives from 119.8.19. These include five native projects, five WASM projects, five dependent data modules and World Registrations 0.1.8. The ten pack overrides are byte-identical. The JEI change restores the original notice and changes its native approval digest. Jade remains the public 0.1.4. The five retagged WASM files keep their previous compiled payloads and older Cargo versions. The private 119.8.21 trial rebuilt those five projects. It keeps the same 119 versions and native sources. Only Chunk Map, Durability Viewer, Infinity Nexus Core, Infinity Nexus Miner and Refined Storage have new archives. The Core module now declares 632 uses and Miner’s link matches the rebuilt Core by SHA-512. All five passed Horizon’s package and compatibility checks. The project owners still need to release their own final builds.

**Blocky import.** A fresh automated Blocky window loaded all 119 archives from the private 119.8.21 catalog. Horizon had registered the pack by 100% and opened it on Home. A separate stock process still had it selected. This test left native consent untouched.

**Client checks.** The [119.8.21 results](../tests/max-aligned.json) cover a fresh import, separate QA approval, the game and the reopened save. The launcher reused the same approved 33-project native build from 119.8.20. Each save contained all 119 versions. At a crafting table, **R** on an AE2 Inscriber sample and the JEI transfer button filled the eight expected slots. Taking the result added one Inscriber. **R** on apple juice and **U** on a bottle also opened the expected views. Jade identified the Refined Storage controller and Nexus Miner. **Numpad 0** hid and restored the HUD. Test commands supplied the materials and placed the machines. This checks their interfaces and persistence. Production automation still needs testing.

**119.8.22 compatibility trial.** The Miner now reserves space for the status panel in both menus. It uses the existing screen exclusion hook that JEI reads. The Miner 1.0.5 build requires its matching Core binary. Although both Core builds are 1.0.3, their compiled modules differ. The first pairing check rejected the older Core. The matching pair passed Horizon’s archive and compatibility checks. The new lock keeps the 119 projects, 33 native sources and ten overrides.

The [launcher results](../tests/max-panels.json) cover two separate installs with all 119 mod files cached locally. A Glass window using the 0.2.151 harness retained the new instance at 100%. A separate stock 0.2.154 CLI install verified the 11 signed files and 98 world registration selectors. CLI users must select the new instance. After explicit QA approval, 0.2.154 reused the entire 33-project native build. With the default JEI background at 1280 × 720, toggling the ingredient list changed zero pixels inside either status area. The items below the panel still changed, and all inventory slots stayed intact. The long Component label can still touch the right edge. These checks used unpowered, unlinked machines. Optional opaque backgrounds and linked-coordinate text remain unverified. The .22 trial uses its own private shortcut. The public catalog remains unchanged.

**Server checks on 119.8.20.** Two AE2 requests shared an Iron Furnace. Both survived a restart with two ingots ready. The system delivered exactly one ingot to each chest. A second restart preserved the result. The test used the dedicated server subset of 104 projects. It did not repeat the [two-player XP test](../tests/max-shared-furnace-apiary.json).

**Nexus Miner.** In 119.8.21, JEI’s item list covers the status panel at 1280 × 720. Press **Ctrl+O** to hide the list and again to restore it. This setting applies to other screens too. Both shortcuts left all slots intact and the recipe view worked after restoring the list. Long labels can still clip at the right edge.

**Known limits.** On these test saves 68 Repurposed Structures placement references remained unresolved. The Regions Unexplored octave warning persists. The movement hint can overlap the HUD at 1280 × 720. The client logged a dropped leave notification on shutdown. The save data, clean exit codes and successful reloads were checked separately.

**Launcher.** An automated offscreen Glass window imported 119.8.20 from an empty profile with 93 official downloads and 26 local mods. At 100% the new instance was registered. A fresh stock process confirmed it was selected. Horizon verified all 11 signed releases, retrieved four original JARs and left the 33 native projects disabled for review. The separate signed control also installed in the stock CLI using Horizon’s generated index and 26 local delivery URLs including the pack. Type the full pack name to find this listing. The CLI test explicitly selected the new instance.

**Registry.** The 119.8.20 pack and review passed. The grouped archive check and index build refused the unsigned replacement for Chunk Map. Its current publisher key must verify the final archive. [Upstream PR 3](https://github.com/GearBox-MC/chunkmap/pull/3) covers paging map discovery over multiple ticks. It does not include the compact HUD. The older signed control lacks both fixes. The local tests used technical license placeholders for the twelve unlisted projects. A successful registry build grants no distribution rights. All 26 projects still need matching public releases, including independent clearance for Infinity assets and upstream data.

### Reproducing the release checks

Use the [trial lock](max-submission.json) and the original Apiary pack. Both Python 3.12 and 3.14 reproduced the exact pack. These commands are for maintainers. The pack contains its manifest and overrides. Keep the unpublished mod files local.

```powershell
python tools/max_registry_trial.py $apiaryPack --output $newPack
python tools/max_registry_trial.py $apiaryPack --aligned --output $newAlignedPack
python tools/max_registry_trial.py $apiaryPack --panels --output $newPanelPack
python tools/max_registry_plan.py $newPanelPack $verifiedIndex --index-sha256 $signedDigest --require-public
python tools/max_registry_plan.py $newAlignedPack $verifiedIndex --index-sha256 $signedDigest --require-public
python tools/max_registry_plan.py $newPack $verifiedIndex --index-sha256 $signedDigest --installed-home $freshHome
python tools/max_registry_plan.py $newPack $verifiedIndex --index-sha256 $signedDigest --require-public
```

Get the index and its SHA-256 from a verified Horizon registry snapshot. Use the fresh instance before starting the game because gameplay can change settings. The [release check](../tools/max_registry_plan.py) rejects local delivery URLs in place of public downloads. The last command returns a nonzero status while any exact public file or the pack listing is missing. A declared SDK must match the WASM usage table. For a linked guest without a usage table, Horizon can generate an empty WASM record. The importer verifies its payload and leaves cross-build compatibility unconfirmed.

## AE2 and plant compatibility trials

These separate experiments leave the player shortcut on 119.8.18. Public Max still requires 26 matching releases to install the 119-mod configuration.

### AE2 on a397cae

Horizon rejected the signed AE2 0.8.7-preview.13.2 on this Nightly because the WASM interface changed. A [local rebuild](../tests/max-ae2-rebuild.json) of that source as 0.8.7-preview.13.3 passed the package and SDK checks. All 4,257 paths matched. The only changes were the package manifest, Cargo version and SDK inputs, compiled WASM and generated usage data. Rust tests passed 129 cases and skipped two manual benchmarks. This trial version is private. An offline registry review and index build retained the 13.2 listing and generated a 13.3 record with the correct SDK. The owner has not published this build.

The 119.8.19 test pack changed AE2 and seven dependent Infinity manifests. Source, recipes and assets in those seven modules were identical. The first test catalog retained the previous SDK in the AE2 record. Horizon rejected the import. [The importer](../tools/max_import.py) now checks a listed WASM SDK against the embedded usage record and checks the module digest before the launcher starts. The corrected cached import passed with 119 files, four originals, 86 enabled and 33 native projects held for review. In a separate approved test, Horizon reused all 33 native projects.

Both Glass and Blocky registered the instance before reaching 100% in automated offscreen Modpacks windows. Each test used cached mod files, fetched all four original JARs and checked the ten overrides. The sidebar selected Max, and the stock launcher still had it selected in a new process. The stock launcher command line also installed the same pack into an empty profile from a mixed catalog, downloading 93 exact public releases and using 26 local mods. A second Glass run used that mixed catalog with no mod files or JARs in the profile. Horizon downloaded and registered the same 119 files, verified the 11 signed public releases and selected Max. All three Modpacks runs left native approval unchanged.

The client backed up a copy of a 119.8.18 kitchen save and reopened it with all 119 versions. JEI showed the apple juice recipe and bottle uses, and Jade identified the Juicer. The inventory matched after both sessions. Both solo sessions logged a dropped leave notification during shutdown and exited successfully. On a [dedicated server](../tests/max-ae2-foundry.json), two crafting CPUs requested one iron ingot each from a shared Iron Furnace. Both jobs persisted across the first restart. Each chest received one ingot. Both jobs stayed clear and both chest counts held through the second restart. Multiple providers, fluid combinations and remote multiplayer remain unverified for this build.

A follow-up at the crafting table used **R** on a supplied Inscriber sample and **+** on its recipe. JEI placed five iron ingots, two pistons and one copper ingot in the correct eight slots. Taking the result added one Inscriber. Commands placed a test machine and restored the original inventory. Jade identified the Inscriber and showed its energy and connection side. **Numpad 0** hid and restored the overlay before and after reopening. At 1280 × 720 the movement tutorial overlapped part of the tooltip. The second visit temporarily disabled that hint in the test profile.

### Repurposed Structures on Apiary

A separate [server trial](../tests/max-patch-plots.json) changed only World Registrations to 0.1.8. It restored eight placements for mushrooms, dead bushes, cactus, crimson roots, taiga grass and large fern. The server reported 68 missing feature references, down from 76. Sand fell through the first three unsupported beds. After adding supports, all eight positive plots succeeded, all four controls stayed empty and the results survived a restart. This covers commanded placements on prepared plots. Natural structure frequency still needs testing.

### Checking the trials

Use the original private archives and stopped test worlds. The AE2 comparison needs the exact signed source release, the local rebuild and the two installed profiles to check the dependent modules. The plant builder takes a vanilla archive with the seven reviewed 1.21.1 definition hashes, the signed Repurposed Structures package and the prepared game feature directory. The comparison tools publish no game files.

```powershell
python tools/max_ae2_rebuild.py $publicAE2 $rebuiltAE2 --baseline-home $apiaryHome --installed-home $trialHome --index $trialIndex
python tools/max_ae2_foundry.py --world $foundryWorld --waiting-chunk $pendingChunk --delivered-chunk $settledChunk
python tools/max_patch_features.py build --baseline $apiaryArchive --rs $structuresArchive --vanilla $vanillaArchive --prepared $features --output $patchArchive
python tools/max_patch_features.py verify --baseline $apiaryArchive --candidate $patchArchive
python tools/max_patch_plots.py --world $plotWorld
```

## What changed in 119.8.17

The [new test](../tests/max-orchard.json) retains the same 119 IDs. The launcher downloads 68 of the 86 content mods and 25 of the 33 native mods from Horizon. The other 26 files are local. The [signed registry check](../database/max-registry.json) found 12 unlisted IDs, 11 missing versions and three file mismatches. Seven version names are also incompatible with registry submission. The repository contains checks and metadata. It does not distribute the private archives.

- **Powah 0.2.78.** A low-priority pack in [119.8.15](../tests/max-garden.json) let the launcher finish even though all twelve Survival checks dropped nothing. World Registrations 0.1.6 gives six corrected tables a separate, required pack. On fresh worlds that pack loads above vanilla. Check the order if another datapack changes Uraninite drops. Poor, regular and dense ore should yield 1, 2 and 4 raw Uraninite respectively. Silk Touch should return the original block.
- **Regions Unexplored 0.5.12.** The original archive is paired with the same eight local corrections for two noises, four placement offsets, Hyacinth and tall flowers. The initial cache can still warn about legacy noise syntax. A separate test world resolved both noise references and rejected a deliberately missing one. All 22,929 Silent Gems ore positions matched across 501 shared seed-1 chunks in the terrain comparison. The flower checks used placed features on prepared beds.
- **Repurposed Structures.** Four missing definitions now supply cobblestone piles, large ferns, tall grass and lily of the valley. Both double plants failed to grow under a solid roof as expected. This version still has 78 unresolved placement warnings for this mod. A [separate server trial](../tests/max-bee-trees.json) with World Registrations 0.1.7 reduced that number to 76. Eight azalea and eight cherry trees grew on prepared grass beds. Both stone controls stayed empty. All eight bee nests retained their positions across a save and restart. [The verifier](../tools/max_bee_trees.py) checks those observations and can read the stopped test world. Natural village generation remains untested. The 119.8.17 download still uses 0.1.6.
- **JEI and Jade.** Hover an item and use R for recipes or U for uses. The transfer button fills a 2×2 player grid or a 3×3 crafting table when the recipe fits. Cooking Pot and Juicer recipes are display-only. Load those stations by hand. Point at a block and press Numpad 0 to toggle Jade.

In a [multiplayer test on 119.8.17](../tests/max-relay-orchard.json), two local guests joined a dedicated server one at a time. The first loaded eight raw iron and one coal in a Foundry iron furnace. The server saved and stopped 17 ticks into the first 160-tick smelt. After restarting, the second guest collected all eight ingots and gained 6 XP. Clicking the empty output again yielded nothing. Jade showed the furnace tooltip, hid it and restored it. The player opened uses and recipes in JEI, transferred four supplied planks into the player grid and used the eight ingots plus one supplied ingot at the crafting table. Both crafted items persisted in the player save. Both clients loaded the exact 119 mods and both server runs loaded the 104 server-side mods.

Two more guests then [opened the same furnace together](../tests/max-shared-furnace.json) on a copy of that save. Both saw eight ingots before sending overlapping shift-click commands. Only one player received the items and 6 XP. Both players saw the empty output, including after a second attempt and a menu reopen. The closed save confirmed the two inventories and no residual recipe credit. One player opened JEI recipes and uses while the other continued viewing the furnace. Toggling Jade on one client left the second client's tooltip unchanged.

To check a repeat of the same local trial, run `python tools/max_shared_furnace.py tests/max-shared-furnace.json --world PATH_TO_CLOSED_TEST_WORLD` with the matching report and stopped test copy. Omit `--world` to validate just the recorded observations. The command timings measure controller overlap. They do not establish that both packets arrived in the same server tick.

At 1280×720, movement tutorial prompts can temporarily cover part of JEI. Moving and looking around advances the tutorial. The pack retains the player's GUI scale and tutorial preferences.

The signed AE2 0.8.7-preview.13.2 release targets a different WASM layout. The 119.8.16 compatibility experiment stopped before launch. Keep the working AE2 archive until there is a compatible rebuild. No mod was removed.

## JEI, Jade and the Juicer in 119.8.14

[119.8.14](../tests/max-juicer.json) keeps all 119 mod archives from the previous test. Expanded Delight 0.6.2 omitted the panel that Farmer's Delight draws behind the Juicer slots. The fresh import includes an [original panel and progress arrow](../integrations/textures/juicer_gui.png) in the selected `infinity-layers.zip`. The pack still uses the three previous resource pack names. On this PC, building all 33 native mods with the existing toolchain took about 27 minutes. The next import reused that build.

- In Survival, hover over a stack and press **R** for recipes or **U** for uses. Click **+** on a supported recipe to fill the grid. Open a crafting table for 3×3 recipes.
- Select **Cooking Pot** or **Juicer** across the top to see ingredients and the serving container. Both are view-only in JEI. Load the station by hand. The pack indexes 59 cooking recipes and four juices. Server-added recipe overrides and cutting board recipes remain unverified.
- For Apple Juice, place an apple above sugar and put a glass bottle in the bottom input. For Cinnamon Apples, heat a pot over magma, add a water bucket, apple, ground cinnamon and sugar, and supply a bowl. The water bucket returns empty.
- Point at a block and press **Numpad 0** to toggle Jade. If nothing appears, check the Jade switch in Mods. The launcher retains the previous switch during updates.

**Upgrading an existing 119.8.13 instance** The [0.2.151 installer](https://github.com/horizon-rust/horizon/blob/ec103f73863e7c82b0de8d8499a990bf75b0d7a1/launcher/src/browser/horizon/pack.rs#L240) loads bundled defaults only when first registering a pack. The upgrade recorded 119.8.14 and all 119 exact files while retaining the previous `infinity-layers.zip`. A fresh profile avoids that problem. The optional `Infinity-Juicer.zip` in the private preview folder contains just the menu and its resource metadata. To repair an existing test profile, open **Options → Resource Packs**, drag the ZIP into that screen, confirm, move it to **Selected** above the existing packs and choose **Done**. We tested adding, enabling and disabling the ZIP through the stock launcher CLI. Disabling it restored the original options byte for byte. No extra ZIP is needed on a fresh install.

## Cooking recipes and structures in 119.8.13

[Max 119.8.13](../tests/max-kitchen.json) changes three files from 119.8.12.gems.2. The project IDs stay the same. Public Repurposed Structures 0.1.11 replaces the local package. World Registrations 0.1.3 adds the existing repair for 60 mineshaft pools and two fungus placements to the same required data pack as Silent Gems. The two original notice files accompany the changes. JEI 0.10.15 adds Cooking Pot and Juicer displays. Jade remains the public 0.1.4 build.

The stock 0.2.151 CLI found all three editions and downloaded the 91 official files, verifying 11 publisher signatures. The other 28 files came from the private test catalog. The launcher registered all 119 and initially held all 33 native mods. Both Glass and Blocky test windows selected the instance on Home after 100%. A separate stock launcher process confirmed the selection. This tested the GPUI install handlers without signing in.

An isolated upgrade from 119.8.12.gems.2 kept the selected instance, the save marker, options, a player file and all mod switches. We disabled Jade before the upgrade. It stayed disabled, so check Mods before trying Numpad 0. This test used a synthetic marker and no native approvals. The earlier [upgrade limitations](#upgrading-an-existing-instance) still matter for other versions and existing worlds.

The solo test recorded 119 exact mod versions and 31 loaded WebAssembly modules. Ground cinnamon Uses opened the Cooking Pot category and glass bottle Uses opened the Juicer category. The 2×2 oak-plank recipe and the 3×3 iron-ingot recipe both transferred and yielded one additional crafted item. Both survived a restart. Jade identified the Iron Furnace and Cooking Pot. We collected one Apple Juice and one Cinnamon Apples from actual stations, then confirmed the extra servings in the saved inventory. In 119.8.13 the Juicer slots worked even though the background was missing.

The dedicated 119.8.13 server saved all 104 server projects, including JEI 0.10.15. All 28 Silent Gems ore families appeared. Compared with the Structures candidate, ore positions matched across all 501 shared chunks. The server test covered registrations and terrain. The recipe screens were tested in solo.

In a separate seed 1 comparison using the previous JEI build, both packs located the same birch and basalt mineshafts. Forced placement succeeded in both cases. Crimson and warped fungi grew on their respective nylium and failed on stone. Both saves had the same 82 unresolved Repurposed Structures feature warnings. Shared gem positions matched in 196 of 196 Overworld chunks, 81 of 81 End chunks and 182 of 224 Nether chunks. The two runs used a different order of chunk loading. The candidate retained all counts and 44 sampled blocks when reopened.

The local JEI review reconstructed every source and asset member from public 0.10.12. The MIT license stayed intact. The private archive inherited an incomplete NOTICE. The preview includes the original credits beside the catalog and the review kit contains a separate notice fix. The maintainer needs to incorporate that notice and verify the resulting archive before any release. No upstream JEI or registry release was made.

## Silent Gems on the stock launcher

[119.8.12.gems.2](../tests/max-world-gems.json) keeps all 119 IDs, including the same JEI and Jade builds. Stock Horizon verified 90 public downloads, 11 publisher signatures and 29 local files. The new World Registrations 0.1.2 module includes a small WebAssembly component that registers a required server data pack. It supplies 28 ore definitions at the paths this Nightly reads. The files match the original Silent Gems 5.2.0 JSON byte for byte and carry the upstream MIT notice. The module still references the same four original downloads and all 98 world definitions.

In [ten stock search tests](../tests/max-world-gems.json) we compared the signed public registry with local test catalogs. When RC1 was absent, even a catalog supplying 28 of the 29 missing files hid Max. The last missing file was Chunk Map, which has a registered publisher key. The complete private catalog showed Max. Outlands and Plus stayed visible throughout. When RC1 was present, a search result by itself could not establish which release would install.

The Glass and Blocky launcher tests each found one installable Max result. At 100% the instance was readable. It opened on Home and remained selected when checked in a separate stock launcher process. These were GPUI test windows. A signed-in desktop click remains unverified.

In a separate solo world all 119 projects and 31 WebAssembly modules loaded. After reopening, 196 Overworld chunks retained all 11,821 sampled ore blocks across 18 block types. Jade toggled on the Iron Furnace in the first gameplay check. On reopening, JEI transferred four oak planks to the Survival grid and showed a crafting table in the result slot. The test closed the menu without collecting the table. A second Jade toggle was inconclusive.

A fresh dedicated world on seed 1 loaded all 104 server projects. For the dedicated check, run `datapack list enabled` at the server console before stopping. The verifier checks the final reply for the built-in pack. The base mod cache alone cannot establish that the world mounted it. We loaded chunks in each dimension without placing ore. After a clean restart all 35 sampled blocks were still at the same coordinates and the counts were unchanged. Counts cover the sampled chunks only.

| Dimension | Full chunks | Ore blocks | Example from MaxGemsRegistry |
| --- | ---: | ---: | --- |
| Overworld | 81 | 4,875 | Aquamarine at `73, 10, 44` |
| Nether | 64 | 2,180 | Alexandrite at `63, 18, 41` |
| End | 81 | 3,715 | Ammolite at `-53, 26, -51` |

The base loader still reports skipped legacy `configured_feature` paths. The game reads their equivalents from the required pack during generation. An **unknown Silent Gems feature reference**, a refused WebAssembly module or a missing required pack signals a broken installation. The [earlier Capstone attempt](#checking-world-generation) shows why the file count alone cannot establish compatibility.

## 119.8.12 with five more public releases

[Launcher and gameplay checks](../tests/max-official-five.json) cover a fresh CLI import with real downloads, both sidebar themes in GPUI test windows and an upgrade from 119.8.11 using a local cache. Each theme registered one Max instance by 100% and selected it on Home. Stock Horizon verified 11 publisher signatures on 89 public downloads. Another launcher process confirmed the selection. The upgrade preserved the save marker, options and the disabled Jade preference. The desktop capture was black, so signed-in clicks remain unverified.

**Install the Nightly first.** In an empty profile, Horizon 0.2.151 labeled Max “Works” and then rejected ClickThrough. Retrying the same failed profile after the version refresh registered one complete instance. The CLI kept the previous selection. On the selected Nightly, Horizon can check which of the older WebAssembly imports the mods actually use. All five declare the two retired clipboard imports unused. Clipboard access stays blocked. The five archives preserve their authors’ runtime source and use the official package bytes.

| Mod | Assisted Survival check in MaxFive |
| --- | --- |
| ClickThrough 0.3.1 | Clicking a wall sign opened the chest behind it. Sneaking kept the chest closed. |
| Clumps 26.3.2 | Two orbs worth 2 and 3 merged into one. Collecting it awarded 5 XP. |
| Item Scroller 0.5.1 | Enable gameplay shortcuts in its settings. One scroll moved one stone. With shortcuts off, nothing moved. |
| Nismo’s Better Double Doors 1.0.1 | One door opened with pairing disabled. Both opened after `/doubledoors on`. |
| Right-Click Crops 2.0.1 | Harvesting mature wheat replanted it and yielded one wheat and three seeds. |

The saved world retained the doors, wheat, chest contents, inventory and XP. All 119 projects loaded on the client, including the [same JEI and Jade files](#119811-with-jei-and-jade). The test reused the verified 33-project native build because no native files changed. The game loaded all 98 world definitions. The older 14-ZIP world setup is separate.

In a [dedicated multiplayer test](../tests/max-relay-five.json), a copy of the 119.8.11 world reopened on 119.8.12. The original 37 files and the earlier players’ data stayed intact. Two guests used the same server in succession. All 104 server projects and 119 guest projects loaded. The second guest collected eight iron ingots after a restart. The first click awarded 6 XP and an empty retry gave zero. The same guest toggled Jade, opened plank uses with **U**, and used **R** and **+** to fill both grids. Normal clicks collected a crafting table and an iron block.

### Checking world generation

The [119.8.12 client and dedicated checks](../tests/max-loader-control.json) confirmed all 28 Silent Gems definitions and their placements across 123 Overworld, 10 Nether and 5 End biomes. Both logs also identified 82 unresolved Repurposed Structures placements. Details such as supports, minecarts and plants can be missing from structures. These are separate from Silent Gems ore generation.

A private test called `119.8.12.gems.1` installed 90 official files and 29 local files. The game then refused the experimental Workshop Capstone module. On `a397cae`, a WebAssembly module can resolve its code dependencies against WebAssembly and native projects. Five of Capstone’s dependencies supply only data. The server loaded 103 of 104 expected projects and generated no Silent Gems ore in 209 sampled chunks. The Max checks now reject that dependency layout and explicit loader refusals. This test stays out of the preview.

## 119.8.11 with JEI and Jade

The [grid test](../tests/max-jei-grid.json) changes one of 119 files from 119.8.10. The local JEI 0.10.14 build checks the size of a crafting recipe before offering transfer in the player inventory. The public [Jade 0.1.4 release](https://github.com/Pierddev/jade-horizon/releases/tag/v0.1.4) is unchanged.

1. Hover over an item and press **R** for recipes or **U** for uses. For a crafting table, the **+** button moves four planks into the player’s 2×2 grid. Click the result to collect it.
2. The iron-block recipe still appears in JEI’s 3×3 diagram. The player inventory has no **+** for the nine-ingot recipe. Clicking the old position left the inventory and crafting slots unchanged. Open a crafting table and the button returns. It moved nine ingots and the normal result click collected the block.
3. Aim at the Iron Furnace to see Jade’s tooltip. **Numpad 0** turns it off and back on. Both the initial session and the reopened test copy showed the correct target. The saved inventory and 6 XP persisted.

The earlier 0.10.13 trial displayed the invalid button in the player inventory. We documented that visually without trying to transfer through it. The new trial changes only JEI’s render code and version metadata. Its offline registry test included the old public 0.10.12 archive. The two trial versions are local and require maintainer review. Their independent source patches both replayed against the public archive.

Both 0.2.151 theme tests found one installable result, registered it by 100% and kept it selected in a new stock launcher process. They used GPUI test windows. The signed-in desktop path remains unverified. The Windows build compiled all 33 native projects, checked 35 library hashes and loaded all 98 world definitions. The [dedicated restart test](../tests/max-relay.json) then loaded all 104 server projects and all 119 on each guest. One guest left eight raw iron smelting. After a clean restart, another took all eight ingots and received 5 XP. Reopening the empty result slot paid nothing. Both guests left cleanly.

A separate stock CLI upgrade from 119.8.10 to 119.8.11 retained 119 exact packages, the selected instance, a save marker, options, a user file in resourcepacks and disabled Jade. Native projects stayed off. For the gameplay test, we opened a copy of the real MaxIntake save on a clean profile. Use a fresh profile for general testing, particularly across changes to project IDs or resource packs.

## 119.8.10 and the public catalog

The [intake test](../tests/max-intake.json) keeps the same 119 project IDs. Glass and Blocky test windows registered Max by 100%, opened it on Home and retained the selection in separate stock launcher processes. After approval in an isolated Windows profile, all 33 native projects compiled with no exclusions. All 35 library hashes matched. The signed-in desktop flow remains untested.

In the MaxIntake Survival test, JEI filled the four crafting-table slots in the player inventory and all nine iron-block slots at a crafting table. Normal output clicks collected both results. The 3×3 click was issued live outside the recorded input trace. The saved slot checks cover both grids. Jade identified the Iron Furnace and Numpad 0 hid and restored the panel. The restart screenshots caught the terrain loading screen, so they do not verify Jade after reopening.

Foundry finished smelting eight raw iron across a restart. Collecting eight ingots gave **6 XP**. Another restart retained the inventory, the empty furnace and the same XP. This was an assisted local test. The multiplayer section below covers the previous build.

The registry’s [version rule](https://github.com/horizon-rust/horizon/blob/ee172b7b26ebc080a62d0914363e5e3c4de68c84/crates/horizon-mod-package/src/index/registry.rs) rejects `+` in release names. A private import can succeed with these names, and a staged archive can pass the individual file check. A full registry build still fails. Editing just the listing fails because the embedded version must agree.

Eight Infinity modules now use new versions and updated requirements. The other four retain the exact earlier bytes. All twelve kept their gameplay data, original download references and artwork. Foundry **0.3.5-dev.18** and Lootr **0.4.8** are local builds from the two owner repositories. The only changes in those two source archives are version fields in the manifest and Cargo files. The original Foundry dev.17 release already identifies a different build.

| Check | Result |
| --- | --- |
| Official launcher import | 119 exact files, including 84 public downloads. All eight signatures verified. The 33 native projects started disabled. |
| Offline owner review and file checks | All twelve Infinity projects passed. No new project was published. |
| Offline catalog build | Seven Infinity projects plus 16 providers passed. Five need Mekanism 0.4.0 or Occultism Horizon 0.14.0-alpha.1, directly or through a prerequisite. |
| Public catalog | Same 35 missing files. Release names that fail the registry rule fell from 27 to 17. JEI is one of the 17. Jade already matches. |

The seven passing projects are Core, Expedition, Expedition Core, Frontier, Harvest, Local World Registrations and Power. The offline catalog uses the two new owner builds and 14 public dependencies. Four of those public files satisfy version ranges but differ from the tested Max archives. They are AE2, Infinity Nexus Core, Powah and DimStorage. The Max pack still locks the tested files. Check `intake.invalid_registry_versions` in the [current comparison](../database/max-registry.json) before preparing owner submissions.

In a separate local experiment, adding the exact archive from [Occultism #4116](https://github.com/horizon-rust/horizon-mods/pull/4116) let the eighth module build. A distinct Mekanism Process project ID and four updated Infinity archives allowed all twelve modules to build in a 30-project offline catalog. This experiment uses additional unpublished dependencies. The private 119.8.10 pack still pins the original Mekanism ID. Never leave both providers enabled in the same profile.

A launcher search for the pack alone returned no Max result when its 35 files were missing. Supplying the 12 Infinity modules and two owner builds was also insufficient. Even with all but the four signed projects supplied, the incomplete release stayed hidden. In a separate test we left RC1 in the catalog alongside the new pack and both owner releases. Horizon returned one working result and installed **RC1 with 56 mods**. Check the actual version on the instance before starting a world.

## JEI release test

The `plain-jei` trial changes **one of 119 packages** from 119.8.10. Its local JEI 0.10.13 archive differs from the working 17.5 build only in the three version fields in Cargo.toml, Cargo.lock and horizon-mod.toml. The owner review replay reconstructed all 122 members and the archive digest from the [public JEI 0.10.12 release](https://github.com/horizon-rust/horizon-mods/releases/tag/jei_hzn-0.10.12) and the local patch. The full offline registry build accepted both releases together. This number is a test choice. Only the [JEI maintainer](https://github.com/HippedPainter68/hippeds-jei) can decide what to release under that project ID.

Jade remains the public 0.1.4 file. The trial still has 35 unresolved files, including JEI, and 16 names the public registry would reject. The 119.8.11 preview uses the subsequent grid fix.

## Process Edition test

Use a **fresh instance** for this separate test. The shortcut points to 119.8.18. The `process` target is a private candidate with 119 projects. It tests a distinct project ID for the owner's Mekanism port. `mekanism_process` replaces `mekanism` and retains the `mekanism` and `mekanismgenerators` content namespaces. Mechanical, Materials and Workshop require the new provider. Capstone pins the updated modules. The other **114 packages** match 119.8.10 exactly, including JEI and Jade.

A stock launcher upgrade reproduced a problem. Horizon reported 119 mods, kept both providers and stored **120 archives**. Both were disabled in the test. The [audit](../tools/max_upgrade.py) now flags this state explicitly. Removing the retired project with Horizon restored 119 exact files on a disposable profile. The save check in that experiment was a marker. Keep existing worlds on their original profiles. Never enable the two providers together.

Process 0.4.0 retained the placed machines, two iron dust and both item namespaces on reopen. The generator still rose from 772 to 965 FE in 120 ticks with generation set to zero. The config registration used the old project ID. Horizon also [checks the config path against the project ID](https://github.com/horizon-rust/horizon/blob/ee172b7b26ebc080a62d0914363e5e3c4de68c84/crates/horizon-mod-vocab/src/content/config_files.rs). Process 0.4.1 now registers and receives settings under `mekanism_process`. The relative settings path changed from `mekanism/heat-generator.json` to `mekanism_process/heat-generator.json`, both under the profile’s `config` directory and a world’s `serverconfig` directory. The launcher does not move custom values.

With 0.4.1, Glass and Blocky test windows both registered the pack at 100% and retained the selection. After all 33 native projects compiled, we opened a copy of MaxProcess with **Back Up and Open**. In 120 ticks the generator rose from 1,546 to 1,740 FE with defaults. After reopening with the same zero-output settings under the new world path, it stayed at 1,746 FE for 120 ticks. The profile defaults and the original save were unchanged. Both machine items and the two iron dust persisted. Jade showed the Heat Generator, its north face and 1.7k / 64k FE on the reopened copy.

The [separate registry test](../tests/max-process.json) built all twelve Infinity modules with 18 providers. Its inputs include four unpublished provider releases. The exact gameplay catalog still has 35 gaps, including the newly named project, and 16 version names that the registry rejects. This trial stays local. Use `--target process` in the maintainer commands with the corresponding private files and a clean profile.

## 119.8.9 in multiplayer

The [119.8.9 test](../tests/max-feedback.json) changed just JEI. The 118 other packages, including Jade 0.1.4, match 119.8.8 byte for byte. Both Modpacks test windows found a single Max entry, read its registration at 100% and opened the selected instance on Home. The signed launcher confirmed the selection in a fresh process. A separate CLI install in a 99-character Windows root verified all 119 packages and eight signatures. These runs used isolated profiles and left native approval to the player. A signed-in desktop test remains open.

After approval in a separate lab profile, Horizon compiled all 33 native projects and excluded none. The client loaded 119 mods and the dedicated server ran 104. Both sides registered all 98 definitions.

- **JEI** showed the Valor Core recipe with **R** and the Frontier Beacon Core’s use with **U**. At a crafting table, hover over **+** to let the server check a learned recipe. With the totem missing, JEI showed “Last check found missing ingredients” and left every slot alone. Supplying it filled all nine cells. The guest collected one Valor Core and recovered the bottle. A second test rejected five glass blocks and crafted 16 panes with six.
- **Shift +** placed two ingots in each of the nine cells. A Shift-click on the output through the test controller took one iron block. Closing returned nine ingots, which crafted the second block. The same limit applied to eight planks. In this multiplayer build, **Shift-click the output once per craft**. The first click took one crafting table and left four planks in the grid. A second click took the other table.
- **Smithing** left the template and diamond sword untouched while the netherite ingot was missing. The full transfer produced one netherite sword.
- **Jade** labeled the crafting and smithing tables and their Minecraft source. **Numpad 0** hid and restored the panel.

The crafting message refers to the last server check. An unlearned recipe, an ambiguous recipe or a click before the response can give a neutral reminder to check the menu. These were assisted Survival checks on a loopback server.

## 119.8.9 in solo Survival

The [solo test](../tests/max-solo.json) used the same 119 mods and all 33 native builds as the multiplayer client. Both runs bound 98 definitions. The test used commands for materials, recipe unlocks and a work area. It followed one world across a full client restart.

- **JEI and Iron Furnaces** · Open the Iron Furnace, press **R** over an iron ingot and choose the Foundry raw iron recipe. **+** moved one raw iron. **Shift +** filled the input with all eight. Both transfers survived closing and reopening the furnace. With one coal supplied separately, collecting eight ingots raised XP from 0 to 6. Reopening the empty output paid nothing.
- **Crafting** · **U** on the Frontier Beacon Core led to the Valor Core recipe. Trying it without the totem left the inventory untouched. With the totem, the grid, result and empty bottle matched multiplayer. Shift transfer filled two crafts, and **each Shift-click collected one iron block**. The second click completed the batch.
- **Save and reopen** · The world saved with four raw gold cooking. After restart the furnace finished all four. Collecting them raised XP from 39 to 43 and reopening the empty furnace paid nothing. Other progression rewards had raised XP between tests. The final save contained four gold ingots, the Valor Core, its bottle and two iron blocks. **Jade** showed the changing furnace contents. **Numpad 0** hid and restored the overlay in both sessions, and **R** still opened the Valor Core recipe after restart.

Both solo exits logged a dropped guest leave message. The second session reopened the first save successfully. The final saved inventory, XP, station locations and empty furnace were checked on disk.

## 119.8.8 in multiplayer

The [test record](../tests/max-valor.json) covers a fresh install through the stock CLI and the Modpacks workflow in GPUI test windows with both the original and shortened filenames. Glass and Blocky each found a single Max result. At 100% Horizon could read the new instance, selected it on Home and kept it selected after reopening. Both tests left native approval untouched. These checks used isolated profiles. The signed-in desktop walkthrough is still pending.

Max uses the public **Vast Star 0.1.1** archive. A [recipe filter](../integrations/recipes/valor_core.json) in Infinity Workshop Capstone replaces nine inputs on just the existing shaped Valor Core recipe. Its ID and output stay the same. The other 117 packages are unchanged. The test reused the verified a397cae build with all 33 native projects. All 119 client mods loaded, 104 shared mods ran on the dedicated server and all 98 definitions bound on both sides.

- **JEI** showed a single use for the Frontier Beacon Core with **U**. Pressing **+** without a totem left the inventory and crafting grid unchanged. It displayed “Transfer requested” without identifying the missing item. After the test supplied the totem, **+** filled all nine slots. Shift-clicking yielded one Valor Core and returned one glass bottle. **R** on the result showed one crafting recipe. Both items were present in the saved Survival inventory.
- **Jade 0.1.4** labeled the crafting table and its source. **Numpad 0** hid the panel and brought it back. The assisted guest connected over loopback with zero packet decode errors.

## 119.8.7 in three editions

In the private catalog, a fresh Max import registered one instance. We then installed Outlands RC4 and Plus RC1 and selected Max again. The stock launcher kept three separate game folders. Outlands had 49 verified files, Plus had 52 and Max had 119. All 138 files checked in the Max home, including a test marker, were unchanged after the switch. In separate GPUI window tests, both sidebar themes found **Max 119**, read its registration at 100% and selected it on Home. The stock CLI still showed the selected instance after the test window closed. A signed-in desktop session remains untested.

The [lock](max-tab.json) keeps the same 119 mod IDs. Official Crafting Pad, Easy Magic, Grind Enchantments, Radiant Gear, Things, Trinkets, Universal Bonemeal and YUNG’s Bridges archives now target `a397cae`. Expedition Harvest requires Crafting Pad 0.4.2. Foundry also targets this Nightly. Things supplies its own texture atlas declaration, so the resource pack keeps the corrected models and drops the duplicate declaration.

Of the 83 public downloads, 59 are content mods and 24 are native projects. Jade 0.1.4 is public. The JEI build with Foundry support and transfer fixes remains local. The reviewed registry snapshot lacks 12 project listings and 20 versions. Four more files have different hashes under the same version. Publishing a Max pack alone would leave those 36 requirements unresolved.

### What worked in game

The [119.8.7 test record](../tests/max-nightly.json) covers all 119 client mods, 33 native builds with zero exclusions and 104 shared mods on a dedicated server. All 98 structure and biome definitions bound on both sides. Two offscreen Survival guests connected in sequence using the native engine built from the registered Max profile.

- **Jade** identified an Expanded Delight cinnamon sapling and an Iron Furnaces iron furnace. Numpad 0 hid the tooltip and brought it back. The first-run movement tip can temporarily cover part of the panel at 1280×720.
- **JEI** filled all nine crafting slots for a Farmer’s Delight carrot crate. The reverse transfer moved one of two crates and previewed nine carrots. Closing the table returned the crate. This worked again after a restart.
- **Crafting Pad** opened a 3×3 grid. **Trinkets** kept a worn totem. **Easy Magic** kept a book and two lapis in the enchanting table and returned a plank held on the cursor. The saved state and reopened menus agreed.
- **Foundry** smelted eight raw iron with one coal. Collecting eight ingots awarded six XP, and clicking the empty output awarded nothing. After a restart the first player left another two ingots in the furnace. A second player joined, collected both and earned one XP. The empty slot paid nothing. Saved player data and an empty furnace with cleared recipe credit confirmed both payouts. Simultaneous withdrawals remain untested.

Horizon took 209 seconds to load the client WebAssembly modules on the first run and 47 seconds on the next run on this PC. Those times cover just the modules. The client’s 31 cached files exceeded the engine’s 1 GiB limit. The second client launch rebuilt eight active cache entries. The dedicated server went from 112 seconds to under one second. It skipped six client texture layer declarations. The client accepted all six and rendered the cinnamon sapling correctly.

Some terrain remains incomplete. The 169 configured-feature warnings for Regions Unexplored and 266 placement warnings for Regions Unexplored and Repurposed Structures were unchanged from 119.8.5. The 119 count measures loaded packages. Individual features still need testing.

## Combined 119.8.5 test

The [catalog lock](max-tab.json) keeps the same 119 IDs as 119.8.4. Only Regions Unexplored and three native archives changed. Farmer’s Delight 0.5.6, Expanded Delight 0.6.2 and Tom’s Storage 0.4.1 supply five texture atlas declarations in their original packages. The resource ZIP keeps the other model fixes and removes the duplicate declarations. All three native packages retained the same Rust code.

[119.8.5 results](../tests/max-unified.json) cover fresh installs using both sidebar themes in a GPUI test window. Searching for **Max 119** returned one installable pack. At 100% the launcher could read the pack record. It selected the new instance on Home and kept it selected after reopening. A separate short-path install and repeat import preserved one instance, its settings and a test save marker. These checks exercised the launcher's handlers without signing in or clicking through a desktop session.

The selected engine ran all 119 mods with 33 native builds, zero exclusions and 104 shared mods on the dedicated server. In a new assisted Survival world, Jade identified a tassel and cinnamon sapling with the supplied resource settings. At a crafting table, **R** and **+** moved nine carrots into the grid to make another carrot crate. **U** showed how to unpack one crate into nine carrots. **+** moved just one of the two crates. Closing the table without taking the carrots returned both crates to the player's inventory, verified in the saved player file.

In the [two-session Atlas trial](../tests/max-atlas.json), a guest loaded zero resource packs because the test used a separate player directory. The cinnamon sapling rendered as a missing-texture cube. Reopening the same save with the three supplied packs selected restored the plant and its Jade tooltip. The dedicated server ignored five client-only texture declarations at startup. The client logged none of those warnings.

The guest deposited seven emeralds and withdrew four through Tom’s Storage. Returning one left four in the chest and three on the player after a restart. JEI filled nine crafting slots for each of the carrot and apple crates. An Expanded Delight recipe cooked in a Farmer’s Delight pot above a lit stove. The player collected the cinnamon apples and the empty bucket. The server saved both sessions with zero guest decode errors.

A separate [Flower Fields trial](../tests/max-decoration.json) used a flat world with the biome fixed and decoration enabled. The 256 saved chunks contained 494 intact double plants and 124 single lilies across seven types without placement commands. This verifies decoration once the biome is selected. It does not establish that the default Overworld selects Flower Fields.

## Upgrading an existing instance

**Use a fresh 119.8.9 profile.** The stock 0.2.151 installer reported 119.8.8 for both of these CLI upgrades even though neither profile matched a clean install. The selected instance and a save marker survived both attempts. The tests used isolated profiles without native approvals.

| Starting version | Mod archives that matched | What the installer left behind |
| --- | ---: | --- |
| Public RC1, 56 mods, never played | 119/119 | No options file and none of the three required resource ZIPs |
| Private 119.8.7 | 118/119 | The earlier Vast Star 0.1.1 archive with the wrong hash |

The [stock CLI upgrade from 119.8.8 to 119.8.9](../tests/max-feedback.json) changed only JEI. It kept all 119 archives at the expected versions and hashes, preserved selection, options, an unrelated ZIP and a save marker, and left all 33 previously disabled native projects off. On upgrade, Horizon lists only projects it newly withheld. **An empty warning does not mean native mods are enabled.** The audit reports current flags separately from the last install. A native build from 119.8.8 lacks the revised JEI code. Rebuild the approved projects and verify the build before playing.

In a separate test of a local launcher patch, a Glass Modpacks window upgraded a copy of public RC1 with player settings to 119.8.8. It installed the three ZIPs, preserved the player’s selection and displayed a reminder to review the newly installed resource packs. The audit correctly flagged all three as inactive. Stock 0.2.151 does not include this patch.

For 119.8.8 and 119.8.9 check that **elevator-chunkmap.zip**, **infinity-xnet.zip** and **infinity-layers.zip** are present and enabled. The [upgrade audit](../tools/max_upgrade.py) checks both the ZIP contents and their selection in `options.txt`. It reads the saved settings without changing them. Additional player packs are allowed. The check cannot tell whether a player pack overrides an individual model or texture.

A [local launcher fix](../tests/max-valor.json) repeated both upgrades on clean copies. All 119 archives, all three active ZIPs and the previous selection passed verification in each case. The launcher retained the custom ZIP and save marker, preserved the existing options file where present and left native projects off. RC1 had never been played and had no options file. A played RC1 profile can keep previous preferences with the new ZIPs inactive. The fix remains outside the released launcher.

On 0.2.151, updating from 119.8.4 to the Atlas trial wrote the new pack record and retained three old same-version archives plus the previous `infinity-layers.zip`. Only **116 of 119** files matched. A local launcher prototype compared archive hashes and replaced a resource ZIP only after verifying that the installed file still matched its previous packaged copy. The [post-install audit](../tools/max_upgrade.py) counted 119 matches and verified the resource defaults. The replay separately checked that preferences, the custom ZIP, the save marker and 33 disabled native projects stayed intact. The prototype is separate from the stock launcher. A profile already marked as upgraded may lack the old record needed to verify ownership.

## Why the engine changed

A fresh native build on `0342a42` stopped when Horizon's release list no longer supplied its source pin. With the old package set on `0ee5716`, the launcher reported success and selected a build with only 24 compiled mods. We left that instance unopened. The [new lock](max-tab.json) updates the engine declarations for Crafting Pad, Easy Magic, Grind Enchantments, Iron Furnaces Foundry, Radiant Gear, Things, Trinkets, Universal Bonemeal and YUNG's Bridges. Their gameplay sources and resources are unchanged.

| Private candidate | Matching public packages at test time | Installed | Active before native review |
| --- | ---: | ---: | ---: |
| rc.119 on a prepared profile with eight prior approvals | 88/119 | 119 | 94 |
| rc.119.1 on a fresh profile | 83/119 | 119 | 86 |
| rc.119.2 targeting Nightly 0ee5716 | 76/119 | 119 | 86 |
| experimental.119.5 with three updated packages | 74/119 | 119 | 86 |
| experimental.119.6 with two further terrain fixes | 72/119 | 119 | 86 |
| experimental.119.7 with Lootr and Frontier | 72/119 | 119 | 86 |
| experimental.119.7.1 with six terrain repairs | 72/119 | 119 | 86 |
| experimental.119.8 with JEI station feedback | 72/119 | 119 | 86 |
| experimental.119.8.1 with embedded Infinity art | 72/119 | 119 | 86 |
| experimental.119.8.2 with the Hyacinth Flowers fix | 72/119 | 119 | 86 |
| experimental.119.8.3 with original world registrations | 72/119 | 119 | 86 |
| experimental.119.8.4 with JEI station checks | 72/119 | 119 | 86 |
| experimental.119.8.4.flowers.2 with a Regions Unexplored repair | 72/119 | 119 | 86 |
| experimental.119.8.4.atlas.1 with three more public archives | 75/119 | 119 | 86 |
| experimental.119.8.5 with both changes | 75/119 | 119 | 86 |
| experimental.119.8.7 on a397cae | 83/119 | 119 | 86 |
| experimental.119.8.8 on a397cae | 84/119 | 119 | 86 |
| experimental.119.8.9 on a397cae | 84/119 | 119 | 86 |
| experimental.119.8.10 on a397cae | 84/119 | 119 | 86 |
| experimental.119.8.11 on a397cae | 84/119 | 119 | 86 |
| experimental.119.8.12 on a397cae | 89/119 | 119 | 86 |
| experimental.119.8.12.gems.2 on a397cae | 90/119 | 119 | 86 |
| experimental.119.8.13 on a397cae | 91/119 | 119 | 86 |
| experimental.119.8.14 on a397cae | 91/119 | 119 | 86 |
| experimental.119.8.15 on a397cae (withheld, mining failed) | 93/119 | 119 | 86 |
| experimental.119.8.17 on a397cae | 93/119 | 119 | 86 |
| experimental.119.8.18 on a397cae | 93/119 | 119 | 86 |

Before testing a selected a397cae Nightly, the fresh installer rejected ClickThrough because its older SDK imported retired clipboard functions. Rebuilding ClickThrough, Clumps, Item Scroller, Nismo's Better Double Doors and Right-Click Crops against `0342a42` removed ten unused imports. Rust sources and capabilities stayed the same. The [two sets of archive hashes](max-tab.json) keep the variants separate. All 30 WASM modules in the revised build passed the import check.

## Playing with Jade and JEI

Aim at a block and press **Numpad 0** to toggle Jade. Open the inventory, hover over an item and press **R** for its recipe or **U** for uses. At a crafting table, use **+** to move available ingredients into the grid.

The full test uses Jade for Horizon 0.1.4 in the tooltip slot previously occupied by GearBox WAILA and native JEI `0.10.12+foundry.17.5` in 119.8.9. The other 118 project IDs stay the same. Loading two tooltip providers or two recipe viewers together fails the verification.

On the registered build, Jade correctly labeled a crafting table and toggled with Numpad 0. We supplied one apple crate and nine apples in a fresh Survival world. JEI displayed the recipe and filled the nine crafting slots. The player crafted a second crate and still had both after restarting. The test launched the selected client directly in the isolated pack home. The public Modpacks listing and signed-in graphical Play path remain separate checks.

The launcher built all 33 native mods directly from the registered instance and selected the resulting engine. Our verifier checked every archive, the installed source trees, 35 library hashes, seed drops and the quarry fix. The dedicated loopback server started with the matching 104 IDs, including 15 WASM modules. It saved the Overworld, Nether and End before exiting. This run had no players and no extra world ZIPs. It skipped ten structure pools.

With the proposed launcher override routine, a separate new world enabled all 14 ZIPs. JEI, Jade and the two-crate restart passed again. All 27 files in the first world stayed byte-identical. The [overlay audit](../tests/max-registered.json) verified 508 loot tables, 122 recipes and corrections for 62 template pools. Horizon still skipped 13 world-generation files and left the Storage Delight client command out of completion.

First launch loaded 30 WASM modules in 187 seconds of module processing on this Windows test PC. Reload took 50 seconds for that step. The observed cache reached 1,393,065,656 bytes, above the engine's 1 GiB retention target. These timings exclude game loading and the initial native build.

A separate assisted Survival save verified Crafting Pad's 3×3 grid, the Trinkets charm slot and Easy Magic's retained inputs. The second session confirmed that clicking a totem in the Trinkets inventory equips it immediately. Use an empty hand to interact with the enchanting table, since holding the pad opens its grid. On restart the totem was still worn, the table retained one book and two lapis, and an iron furnace retained two ingots. Collecting those ingots awarded 1 XP in this run. A separate test below covers a different player collecting the smelted items.

The [earlier tests](../tests/max-tab.json) used a separately built client on `0342a42`. Those runs verified both viewers on the original and clean-install variants. The [registered build record](../tests/max-registered.json) tracks the later launcher trial independently.

The smaller trial with public `jei_horizon` 0.5.0 and Jade kept the 56 existing pins. A first launch and reload passed. A later launch stopped JEI at the 100 ms WASM deadline. Hold that release. The private [batched JEI fix](../pack/jei-batches.json) passed the crafting and restart test in a copy. It is a separate WASM implementation.

## Smithing and crafting in 119.8.4

JEI now checks that it can find a separate inventory stack for every station ingredient before it moves the first stack. It can choose a different matching ingredient if another slot needs the first choice. Quick Move still transfers entire stacks. A full station or a server correction can interrupt later moves.

In the [recorded multiplayer test](../tests/max-smithing.json), one assisted Survival player joined a dedicated server with 104 shared mods. The client had all 119 active. Jade identified the smithing table and toggled off and on. In JEI, search for **netherite sword** and choose the **Smithing Table** tab. Press **+** to transfer the ingredients.

| Supplied items | What the server and open menu showed |
| --- | --- |
| Upgrade template and diamond sword | JEI reported the missing ingot. No clicks were sent and all 40 slots were unchanged. |
| Upgrade template and netherite ingot | JEI reported the missing sword. No clicks were sent and all 40 slots were unchanged. |
| All three ingredients | All three landed in the correct slots. Taking slot 650 consumed the inputs and produced one netherite sword. |

JEI also moved nine apples into the crafting grid and eight raw iron into a Foundry iron furnace. The server saved one netherite sword, two apple crates, nine ingots including the starter ingot, and 6 XP. An empty output click paid nothing. The client reported zero packet decoding errors.

The 0.2.149 build and 0.2.150 reuse check found the same 33 native projects and 35 libraries with zero exclusions. Gameplay used the launcher-built client directly in the isolated 0.2.149 profile. The 0.2.150 check covered search, installation, selection and build reuse.

## Tall flowers and the 0.2.150 client

A [separate 119.8.4.flowers.2 test](../tests/max-tall-flowers.json) changed only Regions Unexplored. Stock 0.2.150 installed the 119 packages and reused all 35 native libraries after review. We ran the selected client directly with a dedicated server, with 119 client mods, 104 shared mods and zero packet decoding errors. Horizon declined the manually staged WASM cache on Windows and compiled the modules again. Leave cache creation to Horizon.

In MaxFlowers we used `/place feature regions_unexplored:patch_tall_flowers` on two 31×31 beds. The open bed saved 144 matching double plants and 13 lilies across four chunks. Only 20 single lilies grew under glass. All seven plant types survived a restart. This tests deliberate placement. The frequency in naturally generated Flower Fields remains unknown. Rejected placed features fell from 267 to 266 and rejected configured features from 170 to 169.

Jade named both halves of a tassel and showed Regions Unexplored. JEI repeated all three smithing cases. **R** opened the apple crate recipe, **+** filled all nine slots and **U** on a crate showed nine apples. Leave the search field before using shortcuts. The saved player had one upgraded sword and two crates, including the supplied example.

## Testing repairs without world ZIPs

The [experimental.119.5 trial](../tests/max-repaired.json) uses a fresh instance and the same 119 IDs. Six Powah ore tables use the corrected Silk Touch condition. Sixty Repurposed Structures template pools split entries with weights over 150. A file comparison verifies unchanged totals for each distinct element and preserves every other pool field. The first-run Chunk Map configuration uses a smaller bottom-right map so the recipe notifications can appear. Existing player positions remain configurable. A rebuild of the previous map matched the source and API imports but produced different WASM bytes. The new package has its own version and checksum.

In MaxOreLab the smaller map left the recipe notifications and Jade visible together at 1280×720. JEI transferred nine apples into the crafting grid. Both crates survived a restart along with the results of 12 ore tests. With the supplied diamond pickaxe, poor, regular and dense ore dropped 1, 2 and 4 raw uraninite respectively for both stone types. With Silk Touch, each of the six blocks dropped itself. Both sessions loaded the corrected loot tables and pools without their earlier validation failures. Natural mineshaft frequency remains unmeasured.

The default catalog needs two further project updates for these changes. At the latest check 74 of the 119 packages matched. The remaining 45 comprise 12 unpublished projects, 26 missing versions and seven mismatched archives. Select `repaired` explicitly for this version when running the checks below.

## Two players on a dedicated server

The [saved multiplayer results](../tests/max-repaired.json) use the same 119.5 engine on both clients and a matching dedicated server with 104 shared mods. The server ran on loopback without world ZIPs. Two Survival players connected in sequence. OreMaker used JEI to transfer nine supplied apples and craft a second crate. Jade identified the crafting table and toggled off and on. The initial chat warning partly covered the tooltip until it cleared.

OreMaker smelted two raw iron in the Foundry iron furnace and two raw gold in a vanilla furnace, using one coal in each. After OreMaker left, OreTester collected both pairs of ingots. The iron yielded 1 XP and the gold yielded 2 XP in this run. Reopening and clicking each empty output yielded nothing. Jade also identified the modded iron furnace.

Both guests reported zero packet decode errors. After a clean save and shutdown we read the player and chunk files. OreMaker kept both crates and 0 XP. OreTester kept the four ingots and 3 XP. Both machines had empty inventories and no smelting credit. The vanilla furnace still had burn time. This run leaves simultaneous collection and automation untested.

## Finding Silent Gems ore in new terrain

The [experimental.119.6 test](../tests/max-terrain.json) used the stock launcher with a fresh local catalog. It kept the same 119 projects. The two changed packages are content mods. All 33 native project archives matched 119.5 byte for byte, so this test reused its verified engine. A separate blank-profile import registered all 119, left the previous instance selected and retained Max after manual selection.

The engine skipped 28 Silent Gems definitions under `configured_feature`. Moving them to `feature` preserved their contents. The repaired placements appeared in 123 Overworld, 10 Nether and 5 End biomes. Converting two Regions Unexplored noise definitions let the engine load both.

A Spectator scan of fresh terrain in MaxTerrain found every Silent Gems ore family expected in each dimension. We searched a cube of radius 56 at each location and placed no ore.

| Dimension | Scan center | Ore families | Ore blocks found |
| --- | --- | ---: | ---: |
| Overworld | 160, −16, 160 | 11 | 3,014 |
| Nether | 160, 55, 160 | 8 | 2,086 |
| End | 5, 43, 5 | 9 | 2,777 |

After switching back to Survival and restarting, the table, both JEI test crates and 17 sampled Overworld ore positions remained intact. These counts describe one seed. They do not establish ore balance. Other terrain limitations remain. Repurposed Structures still references 81 missing feature definitions across 82 placements. Its archive lacks those definitions. Regions Unexplored still has unsupported features and decorations. This build requires 47 public package updates or additions, including 12 unpublished modules, 28 missing versions and seven archive mismatches.

## Updating Lootr without losing the Max listing

The private 119.7 trial pairs Lootr `0.4.8+hz.0ee5716` with Infinity Expedition Frontier `0.1.1+hz.0ee5716`. Both the add-on manifest and the catalog version record need the exact new Lootr requirement. When only the archive had the change, Horizon's search returned no matches for Max. Updating the dependency row restored the result. The [catalog checker](../tools/max_tab.py) now flags this mismatch. The previous Frontier package and the other 117 Max pins remain reproducible.

The updated Lootr source passed 94 Rust tests and 83 tooling tests. The stock launcher installed all 119 projects from the corrected test index and compiled the 33 native projects. Our checker verified all 35 libraries and found no exclusions. The package remains a local compatibility preview.

The [MaxLoot Survival test](../tests/max-loot.json) checked Jade and used JEI to craft a second apple crate. We prepared a seeded dungeon chest and collected ten items from six slots. The initial controller looked for an inventory instead of the Personal Loot container. We continued from the open chest and corrected the check. The same player retained all ten items and both crates after a restart. The chest stayed empty, the claim count remained one, and both Lootr advancements and the Frontier milestone stayed unlocked. On a separate dedicated server, two Survival players visited the same prepared chest in succession. Jade identified the Personal Loot Chest. The first player took five of six stacks, leaving two gunpowder. The second received 11 stacks, including Farmer's Delight rope and tomato seeds, and emptied their own chest. After restart the first player found only the two gunpowder. Taking them left the total at two claims. Both saves were checked for separate inventories, one Lootr statistic per player and all three milestones. Simultaneous opens remain untested.

## Checking JEI and Jade on a server

The [paired furnace trials](../tests/max-stations.json) ran the same Survival setup on two isolated dedicated servers. Both loaded 104 shared mods. Each guest loaded all 119. Jade displayed the correct chest title in both directions. Only the stocked chest showed an emerald and the count seven.

In 119.7.1, JEI reported a successful transfer even when the furnace held a full stack. In 119.8, our private Hipped JEI adaptation checks that enough matching items actually leave the selected stack and enter the station in the client's prediction. With an empty input, the Smelting **+** button moved the whole stack of eight raw gold. With 64 already present, JEI warned the player and all eight stayed in their inventory. We reopened the menus and checked both world saves. Server data matched both results. This test covers vanilla furnaces. Other stations and network delays still need testing.

The same two trials checked six feature definitions in client and server caches. Two huge fungus predicates and four pool placements now decode. The dedicated server logged 268 distinct placement failures, down from 274 in 119.7. The six repaired entries account for the entire difference. Natural generation of those six features remains unverified.

## Fresh installations and upgrades on 0.2.149

A fresh Windows launcher profile with the default catalog returned Outlands, Plus and Max for **Horizon Infinity**. We installed public Max directly from that catalog and checked every downloaded file against the published pack and 56 mod hashes. The CLI reported exactly one new Max instance. It kept the old profile selected. After selecting Max we opened another launcher process and confirmed that the selection persisted. The [graphical launcher fix](https://github.com/horizon-rust/horizon/pull/30575) refreshes the list and selects a uniquely identified installed pack after a successful GUI install. The command line has a separate selection path. The graphical walkthrough is still open.

Switching that isolated profile to the 119.8.4 test catalog and installing Max again kept the same selected instance, a user ZIP and a save marker. Every package matched and all 15 Infinity item assets were present. The three resource ZIPs and `options.txt` were still missing. Use a fresh instance for complete defaults. The 119.8.4 native build took 341 seconds with the cached game and compiler. Horizon selected the build with all 33 projects and 35 libraries.

After any reinstall, check enabled mods and rebuild before playing. In an earlier 119.8.3 trial, the selected native engine stayed in place even after the launcher held 31 of its 33 native mods. The other two matched past approvals. Command-line trust covers a single build. The graphical launcher can remember reviewed packages.

The [Windows launcher checks](../tests/max-launcher.json) used fresh, separate profiles for 119.7, 119.7.1 and 119.8. Every import included 119 verified packages and 11 default files. Max appeared in the instance list. Horizon left the previous instance selected. Selecting Max twice and reading the list back after each selection worked in all three profiles. This launcher contains the [sidebar fix](https://github.com/horizon-rust/horizon/pull/30575). These checks used the CLI and did not exercise the graphical sidebar.

**Keep the public 56-mod instance separate.** A fourth test imported public Max, selected it and ran the registry install again with private 119.7 under the same ID. Horizon retained the selected instance, a marker inside its saves folder, and six HUD defaults. It updated all 119 packages but skipped all four resource packs and the options file that loads them. The generic mod update command did not recognize the pack. This upgrade does not pass the fresh installation check. No existing campaign was used.

The experimental.119.8.1 update carries the five Infinity sprites and their models and item definitions in four existing Infinity projects. A fifth project received an updated dependency. The test instance with missing defaults received all 15 art files through the next registry Install. Its 119 hashes, six HUD defaults, instance directory, selection and save marker all passed. We confirmed the upgrade created no options file and installed no ZIPs. The three third-party resource packs still depend on fresh installation or a launcher fix.

On a separate fresh 119.8.1 import, all 119 mods ran in Survival with no legacy Infinity item ZIP. All five sprites rendered in the inventory and hotbar. Jade identified the crafting table and toggled with Numpad 0. JEI moved nine supplied apples into the crafting grid. Both crates, all five items and their textures survived a restart. This test used the directly launched client and isolated registered home. The third-party resource packs were present in this fresh profile.

In a separate direct upgrade from public RC1 to 119.8.3, the launcher kept the same selected instance, a save marker and a player-added ZIP. It installed all 119 exact packages and four original downloads. It still skipped `options.txt`, `elevator-chunkmap.zip`, `infinity-layers.zip` and `infinity-xnet.zip`. Use a fresh test instance for the complete defaults.

## Two players using the same chest and furnace

In [MaxTogether](../tests/max-together.json), one 119.8.1 client came from a fresh installation and the other from an upgrade through 119.7. Both used the launcher-built engine with all 119 mods. We connected two local Survival players to the same dedicated server. A headless client could join but timed out reading the menu. We rejoined with offscreen rendering for the interactions.

The upgraded client had no separate resource ZIPs. Its hotbar showed all five Infinity item icons. Jade identified the personal chest and toggled off and on. At a crafting table we hovered over supplied apples, pressed **U** and clicked **+** in JEI. The nine apples filled the grid and produced one crate. At 1280×720 the map still partly covered the movement tutorial.

The two players opened a single Lootr chest. They saw six and eleven stacks. With the second menu still open, the first player took five stacks. The second menu kept all eleven. After both withdrawals and the final save, exactly one stack remained for the first player and none for the second. Both saved records had one claim and the Frontier milestone.

Both furnace menus showed the same eight gold ingots. We sent two shift-click requests within one millisecond on the test PC. The upgraded player gained eight ingots and went from 83 to 91 XP. The other gained neither items nor XP. Both reopened and clicked the empty output again without a second payout. The saved furnace had no items or recipe credit, and the saved player files matched both inventories. Neither client reported packet decode errors. This covers a single collision on loopback.

## World registrations in 119.8.3

[The new trial](../tests/max-references.json) keeps the same 119 IDs. The previous registration archive contained 98 copied files. Its replacement contains only the provider manifest. Horizon retrieved original files from Nullscape, Structory, Structory Towers and Towns and Towers. We checked all four SHA-512 digests, the 98 selected entries and the actual world generation tables. Both client runs and the dedicated server loaded the same 94 structure and four biome definitions byte for byte. The server used a separate copy of the four checked originals under its own `HORIZON_HOME/jars`. Without those inputs the server launcher stopped before startup. The client import handled its own downloads.

This covers registration only. The optional 14 world ZIPs remain outside the stock installation. Owner and registry review of selective loading and attribution are still needed before publication.

119.8.2 also moved the seven existing Hyacinth Flowers settings to the fields Horizon reads. The 119.8.3 client, reload and server no longer reported that rejection. The remaining warnings cover 170 configured features and 267 placed features. Natural flower generation is unverified. In the new Survival test Jade toggled, JEI transferred nine apples and the second crate and five Infinity items survived a restart. The dedicated test first covered startup and saving without players.

We then joined that server from the direct RC1 upgrade. Jade distinguished an empty chest from one holding seven emeralds and toggled off and on. In the Foundry iron furnace, **R** on an iron ingot opened JEI. Under **Iron Furnaces Smelting**, shift-clicking **+** on raw iron moved all eight supplied pieces. One coal smelted them. The guest collected eight ingots and six XP. A second click gave nothing. The saved player had nine ingots including the original sample. The saved furnace held no items or recipe credit. The guest reported zero packet decode errors.

For 119.8.1 and later, `max_registered.py` reports missing and changed defaults independently of the native engine and mod count. Add `--require-resources` to a clean baseline check to reject missing or changed resource ZIPs. Player edits to options stay visible in the report without failing that check. The tool reads the archive matching the current pack receipt, leaves edits intact and does not supply missed defaults. For a multiplayer guest on the references trial, pass the matching dedicated log and original file store so the check can verify which server loaded the generator.

## What still needs to ship

The [29 December 08:04 UTC snapshot](https://dl.playhorizon.dev/mods/objects/fe5fe6b4022373b86d99102db305d29f86caead0cf9515985ad483d0fb5fc509) matches **93 of 119** files in **119.8.18**, up from 91 in 119.8.14. Of the [26 remaining files](../database/max-registry.json), 12 are unlisted Infinity projects. The other 14 span nine owners. Eleven need a different version and three require an archive with a different hash. Seven version names also need changes before submission.

Before submitting a pack update, use a verified public index in the following check. It writes both reports even when the result is blocked. The owner plan includes the required file hashes, current releases, signing-key status and invalid version names. An empty owners list means the catalog supplied no owner. It grants no rights.

```powershell
python tools/watch-max.py --target apiary --index $verifiedPublicIndex --owner-plan $ownerReport --output $comparison --require-packages
```

This check can pass before the pack is listed. It checks catalog records and version syntax. It does not authenticate the input, download files or check gameplay. Verify the actual downloads and signatures separately. Once the pack is listed, also run the installed-home check under [Maintainer checks](#maintainer-checks).

- For 119.8.9, **84 of 119** packages match the reviewed public catalog, including 60 content mods and 24 native projects. The 35 remaining files cover 12 unlisted Infinity projects, 20 missing versions and three same-version archive differences. Those three protect DimStorage transactions, RFTools Builder output and Mystical Agriculture seed rules. Jade 0.1.4 matches the public release. JEI needs the tested `0.10.12+foundry.17.5` build. See the `feedback` section of the [comparison](../database/max-registry.json).

- On 119.8.3, 119.8.4 and the flower trial the public catalog matched 59 of 86 content packages and 13 of 33 native packages. The gaps are 12 unlisted projects, 28 missing versions and seven different archives. The [catalog comparison](../database/max-registry.json) tracks all 119 pins and summarizes changes for each later trial. For rc.119.2 at the last test, 12 projects had no public listing, 24 required versions were missing and seven files differed under the same version. The scheduled check reports changes without moving pins. In the `preflight` and `flowers` sections, `reasons` counts all current gaps. Apply `resolved_gaps` and then `changed_gaps` to the top-level list to see the current version requirements, including updates to projects already blocked. Publication requires the matching builds, owner review and permission to distribute their contents.
- The stock installer accepts resource packs and settings on a fresh install but rejects `overrides/new-world-datapacks/`. The separate rc.119.3 candidate adds [14 world ZIPs](max-world-packs.md) to the same 119 dependencies. Isolated tests of the proposed launcher change verified a 56-to-119 upgrade, rollback, preservation of existing saves and settings, and all 14 archive hashes. Public launcher and registry support are still pending.
- A proposed Play check detects partial native builds, changed archive contents and missing installed projects while preserving optional disables. The checks used isolated Rust tests. A full graphical build and clean approved walkthrough are still needed.
- Startup and crafting checks do not cover every machine or multiplayer interaction. Keep client and server builds matched.

## When Max shows up but installs the wrong version

Check the **installed version and mod count**. A search result can refer to an older release. In a [stock launcher test](../tests/max-fallback.json), the 119-mod entry came first but 35 required files were unavailable. With only that version present, Horizon hid Max. Leaving RC1 alongside it produced one Max result. Importing that result registered **0.1.0-rc.1 with 56 mods**. The public catalog itself currently lists only RC1. This fallback test used a separate local copy.

We also deliberately changed the game or API shown for Jade and the game shown for JEI in three copies of the working catalog. Each search still labeled Max as working. Installation rejected all three before registering the instance. Changing the pack’s own game version hid it in search. The unchanged 119-mod catalog installed successfully. These are separate from the earlier sidebar selection problem.

For Minecraft 26.4.1, stock 0.2.151 also accepts 26.3 and 26.4 content mods with API 0.2. This matters for Jade and 45 other Max packages. The public comparison checks the game target before counting a match. A native project still needs a working build.

## Earlier registry checks on 119.8.9

All 12 rebuilt archives [passed Horizon’s package checker](../tests/max-module-admission.json). The world registration archive references four originals and selects 98 definitions. Horizon removes build suffixes from seven dependency ranges. A fresh stock 0.2.151 CLI import with those normalized ranges verified the same 119 locked files, selected Max twice and left the 33 native projects off for review. This was a private catalog test.

The public check now tests ranges against the provider pinned in Max, including older listings that use `requires`. Supplying another edition’s version cannot clear a Max dependency. Each pack requirement still needs the exact version and SHA-256. The [module report](../tools/max_module_admission.py) separates public versions in range from the exact builds tested here, including prerequisites inherited from another Infinity project. Foundry, Lootr, Mekanism and Occultism still lack a public version in range for these modules. The proposed order assumes the necessary provider releases, rights and registry approvals.

## Maintainer checks

The Apiary [rebuild tool](../tools/max_bee_references.py) takes the exact 0.1.6 archive and six [hash-checked external inputs](../tools/max_references.py), including the license and provenance. Reproduce the 0.1.7 archive with CPython 3.14 and zlib-ng 2.2.4. The 3.12 test environment with zlib-ng 2.2.5 produced a different archive hash. Players use Horizon directly.

```powershell
python tools/max_bee_references.py build --baseline $orchardArchive --inputs $reviewedInputs --output $worldModule
python tools/max_bee_references.py verify --home $homeDir
python tools/max_shared_furnace.py tests/max-shared-furnace-apiary.json --world $closedApiaryTestWorld
python tools/max_bee_trees.py --world $closedApiaryTestWorld
```

The last three commands need the installed instance and the stopped two-player test world. Omit `--world` to check just the anonymous reports.

Start with the [reviewed registry snapshot](https://dl.playhorizon.dev/mods/objects/67278d76374d9bbc2ccda2aff8087569da51f65523e714c2fdb2cbf65207fa9f) and the private index containing local file URLs for Max and its 26 unresolved projects. Set `$nightly` to an installed Windows `nightly-2026-12-28-a397cae` directory. The QA import reuses release files in an isolated profile, refreshes the version list and checks selection before import. Use an unused path for the new index and a fresh, short folder for the CLI import. Set `$worldModule` to the reviewed World Registrations 0.1.7 archive. The command rebuilds eleven data modules, checks the supplied WebAssembly module and exports all twelve after verifying their hashes. The registration module includes [download references](../pack/world-originals.json) and two built-in data packs for loot, ore and structure repairs. It contains no original JARs. The catalog tool verifies the snapshot hash and keeps each public URL and signature. It also checks the ID, version, mod kind and API in each private archive against the listing. A correct SHA-256 alone missed a stale JEI SDK revision in the first trial. The check now rejects that input before the launcher creates an instance. In a graphical session, set `HORIZON_MOD_INDEX` to the resulting index in an isolated launcher profile. The import test below drives the stock CLI separately. Keep private files local. The last command fails until the public registry lists the exact pack and all its requirements.

```powershell
python tools/max_modules.py --target apiary --world-module $worldModule --output $newModuleFolder
python tools/max_catalog.py --public $snapshot --local $privateIndex --target apiary --compact --output $combinedIndex
python tools/max_import.py --launcher $launcher --index $combinedIndex --public-index $snapshot --target apiary --nightly $nightly --output $newShortFolder
python tools/max_upgrade.py $homeDir --target apiary
python tools/watch-max.py --target apiary --index $combinedIndex --installed-home $homeDir --output $importReport
python tools/max_registered.py $homeDir $versions $instances --target apiary --require-resources --log $clientLog --server $serverFolder $serverLog --server-jars $serverJars
python tools/watch-max.py --target apiary --require-listed
```

Use the registered instance’s `home` directory for `--installed-home`. This checks the version Horizon actually installed, the pack archive, the 119 files and the required resource packs against the supplied catalog and lock. Run the runtime check separately after native approval. `--require-listed` on its own checks catalog data only.

To check the 12 exports, use a new folder for the raw reports. Horizon’s checker can fetch the four originals to verify them. Use a separately verified public index for the readiness check. The commands below only read the archives and write local reports.

```powershell
New-Item -ItemType Directory -Path $checks -ErrorAction Stop | Out-Null
foreach ($mod in Get-ChildItem -LiteralPath $newModuleFolder -Filter *.hmod) {
    $report = & $checker horizon-mod check $mod.FullName --kind mod --json
    if ($LASTEXITCODE) { throw "Failed to check $($mod.Name)" }
    $report | Set-Content -LiteralPath (Join-Path $checks ($mod.BaseName + '.json')) -Encoding utf8NoBOM
}
python tools/max_module_admission.py --target apiary --modules $newModuleFolder --checks $checks --index $publicIndex
```

To count generated plants, use the stopped fixed-biome Flowers world and logs from both runs.

```powershell
python tools/max_decoration.py --decorated-world $flowerFields --profile $flowersHome --log $finalLog --prior-log $firstLog --jars $serverJars
```

To reproduce the [tall flower repair](../tools/max_tall_flowers.py), use CPython 3.14 with zlib-ng 2.2.4 for the exact archive build. A different compressor can produce different bytes. Use the stopped server's actual mod-content hash directory for the check. Omit `--world` unless you have the two prepared MaxFlowers beds.

```powershell
python tools/max_tall_flowers.py build --input $inputHmod --output $newHmod
python tools/max_tall_flowers.py check --input $installedHmod --cache $cacheDir --log $dedicatedLog --world $maxFlowers
python tools/max_import.py --launcher $launcher --index $flowersIndex --target flowers --output $newFlowersFolder
```

For the [smithing check](../tools/max_smithing.py), capture controller screen JSON immediately before and after pressing **+**. Copy the fresh JEI transfer log while retaining its timestamp. Keep the same menu open, since closing the menu returns the items. Repeat for `missing-third`, `missing-second` and `complete`.

```powershell
python tools/max_smithing.py --case missing-third --before before.json --after after.json --trace transfer-station.txt
```

To reproduce the eleven pack-owned content modules, run `python tools/max_modules.py --target art`. Their archive pins use zlib-ng. On a CPython 3.12 x64 release builder with standard zlib, first run `python -m pip install --only-binary=:all: --no-deps --require-hashes -r tools/requirements-max-build.txt` in an isolated build environment. The file pins the Linux and Windows wheels. Python builds with native zlib-ng can use the built-in encoder. The launcher never runs this build step.

For a repeatable import check, use `python tools/max_import.py --launcher PATH_TO_EXE --index LOCAL_INDEX --target art --output NEW_DIRECTORY`. This maintainer test drives the stock CLI in an isolated profile. It leaves native projects disabled. Players use Horizon directly.

Use an isolated registry profile and a [verified local Max source](../docs/max.md). Check the fresh profile immediately after import. Once the authorized native build finishes, export a fresh instance list and check the selected build. The checks do not enable mods or grant trust.

```powershell
python tools/watch-max.py
python tools/watch-max.py --target preflight --require-listed --index $preflightIndex
python tools/max_import.py --target preflight --index $preflightIndex --launcher $launcher --output $newShortFolder
python tools/max_registered.py $preflightHome $versions preflight-instances.json --target preflight --log $clientLog --server $serverFolder $serverLog --server-jars $serverJars --require-resources
python tools/max_modules.py
python tools/watch-max.py --target repaired
python tools/watch-max.py --target terrain
python tools/watch-max.py --target loot --require-listed --index $privateLootIndex --output $trialReport
python tools/max_modules.py --target loot
python tools/max_tab.py terrain --source $verifiedMaxProfile --index $terrainIndex --check-home $terrainHome
python tools/max_registered.py $terrainHome $versions terrain-instances.json --target terrain --log $terrainLog
python tools/max_terrain.py --home $terrainHome --cache $terrainModContentFolder --log $terrainLog
python tools/max_repaired.py $freshPackHome $experimentalHome
python tools/max_registered.py $experimentalHome $versions experimental-instances.json --target repaired --log $experimentalLog
python tools/max_tab.py registered --source $verifiedMaxProfile --index $registeredIndex --check-home $freshPackHome
horizon-launcher instance list --json | Set-Content -Encoding utf8 instances.json
python tools/max_registered.py $freshPackHome $versions instances.json --log $clientLog --server $serverFolder $serverLog
python tools/max_jade.py $freshPackHome $clientLog --toggle $shownPng $hiddenPng
python tools/max_overlays.py $freshPackHome $clientLog --world MaxFoundry --tab-build $nativeReceipt --registered
```

`watch-max.py --require-listed` checks the selected catalog, including private tests. Use `--require-public` for a public release. `max_modules.py --world-packs DIR` also verifies the separate registration companion from its five locked inputs. The last overlay check requires a world created with all 14 ZIPs. Use `registered` for rc.119.2, `seeded` for the proposed world ZIP integration, `repaired` for experimental.119.5, `terrain` for experimental.119.6, `loot` for experimental.119.7, `placement` for experimental.119.7.1, `station` for experimental.119.8, `art` for experimental.119.8.1, `hyacinth` for experimental.119.8.2, `references` for experimental.119.8.3 `preflight` for experimental.119.8.4 and `flowers` for experimental.119.8.4.flowers.2. The earlier tests use `full`, `cold` and `worlds`. Keep private archives, source trees and test catalogs local.


### Checking Powah drops

Use only a disposable world. The emitted console commands replace blocks and two chests in the Overworld at Y 202. Load the area with `forceload add 48 128 112 143` and let the chunks finish loading. Print the test commands with `python tools/max_powah.py`. Run them on the isolated server, stop it cleanly, then run `python tools/max_powah.py --world $savedWorld --target apiary` on the saved world folder. The check reads the mounted packs, saved versions, source blocks, both chest inventories and a stone control. Test real Survival pickup separately.
