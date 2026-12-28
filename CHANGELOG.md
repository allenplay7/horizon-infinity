# Unreleased

- [Max 119](docs/max.md) installs all 86 client archives and 33 native projects into a new Horizon Launcher instance. The installer enables the quarry and ATM seed fixes and preserves existing launcher saves.
- Plus and Max are now available alongside Outlands in [Horizon’s public catalog](registry/README.md#launcher-editions). The catalog editions contain 49, 52 and 56 mods.

## Outlands registry RC4 · 28 December 2026

- RC4 is live in Horizon’s catalog. The [Windows shortcut](registry/README.md#windows-shortcut) installs or checks it and selects the verified instance for Play. The verifier now names missing, extra, disabled and changed packages together.
- Fixed installation in an empty Horizon Launcher 0.2.146 profile. Five packages imported removed clipboard functions. The new archive keeps 49 packages, including 36 for servers, and all six display settings.
- [Find the installed instance and upgrade from RC2](registry/README.md#install-with-horizon-launcher). The optional verifier can now select an installed, verified profile for Play.
- Tested clean installation, reinstall, RC2 upgrade, save preservation and Survival crafting. Full Outlands and Workshop remain on RC3.

- Existing Workshop pairs can [enable or restore job-specific AE2 controls](docs/workshop-terminal.md#try-job-specific-controls). The repair keeps the seed and quarry choices and checks both archive hashes.

- [Find a dropped AE2 Crafting Storage](docs/outlands-terminal.md#check-a-saved-crafting-job) in a stopped world with `--loose-item`. In [Workshop testing](docs/workshop-terminal.md#if-your-inventory-is-full), another guest could collect the loaded block when the miner had no free slots.

- The Workshop recipe report now checks [essence progression](docs/workshop-field.md#where-essence-progression-stops). The current build has the four reverse recipes and lacks the crystal upgrades.

- Existing Workshop installations can now [match ATM10 seed drops](docs/workshop-field.md#match-atm10-seed-drops) with `--atm-seeds` during repair. It works with the optional quarry repair.
- The [tracker](docs/ports/available.md) now labels functional alternatives for JEI transfers, wireless terminals, compression and handheld crafting. The dashboard can filter them. Chunk Map claims still allow other players to change blocks and take items.

- [Check a stored AE2 crafting CPU](docs/outlands-terminal.md#check-a-saved-crafting-job) in a stopped world with `--container-slot`. The checker can read a single item inside a barrel, chest or hopper.

- Faster checks of Workshop source files. The verifier still reads every source file on each pass and rejects links and junctions.

- [Check Workshop recipes](docs/economy.md#recheck-a-stopped-workshop-profile) and excluded packs with either or both of the seed and quarry options installed.

- [Checked the Workshop quarry repair](docs/workshop-full.md#prevent-duplicate-quarry-drops) with Silk Touch, Fortune, a draining hopper and a chunk unload. Both shelves paid out once.

- [Automate the Infinity Core with AE2](docs/outlands-core.md#automate-the-core-with-ae2). An assisted solo run completed all 15 goals and retained the Core after restart. The crafting test helper can now combine split inventory stacks.

- [Prevent duplicate quarry drops](docs/workshop-full.md#prevent-duplicate-quarry-drops) with `--safe-quarry` on new or existing Workshop installations. A dedicated host tested limited storage and restart.
- [Build a protected blaze farm](docs/outlands.md#a-blaze-farm-for-seed-1) at the seed 1 fortress. An assisted copy earned Nether samples with six dropped rods and quartz from camp.

- Use [`--atm-seeds`](docs/workshop-field.md#match-atm10-seed-drops) on a fresh Workshop installation to disable extra seed drops. Two guests tested 250 ripe plants, replanting and a server restart.

- [Check an AE2 job in a stopped world](docs/outlands-terminal.md#check-a-saved-crafting-job) and review the [Preview 13.1 trial](docs/outlands-terminal.md#preview-131-trial). Both orders survived on a disposable solo copy. Current AE2 pins are unchanged.

- New Workshop with Outlands profiles [group Menril logs and wood](docs/atm-settings.md#mine-mixed-menril-logs) like ATM10. Custom settings are preserved.
- [Workshop multiplayer checks](docs/workshop-play.md#two-player-checks) cover seven axe swings and four simultaneous harvests. Vein Miner also removes young Inferium plants.

- [Gather food for a longer trip](docs/outlands.md#what-worked-in-survival). The Survival player harvested 21 mature crops, made nine bread and cooked seven portions with five planks. The field and supplies survived a restart before the butcher visit.
- [Check global PvP in a stopped world](docs/outlands-multiplayer.md#check-the-saved-pvp-rule). The read-only check recognized both settings on a dedicated Outlands server.

- [Recover an interrupted Workshop order](docs/workshop-terminal.md#moving-the-storage-block-during-an-order) by placing the original 1k Crafting Storage block back on the network. Two guests passed it through a barrel and recovered the materials after two restarts.
- [Check existing Outlands and Workshop installations](docs/compression.md#check-an-existing-installation) on either reviewed Compact Blocks version. The Outlands viewer now compares shared archives and world ZIPs. Native JEI users can add `--native-jei` to the pair checker. Core repair now checks the native viewer on the host too.

- [Match Compact Blocks versions](docs/compression.md#match-compact-blocks-on-every-computer) before joining. Both editions refused mismatched guests. All 51 blocks and both players’ stacks survived rollback. The offline migration checker now supports Workshop with `--workshop`.

- [Recover AE2 machines with a pickaxe](docs/outlands-drops.md#recover-ae2-machines-with-a-pickaxe) using the repaired Infinity Core. Two Workshop guests mined a loaded Charger at once and recovered its contents once. [Restoring the shape of a crafting CPU](docs/workshop-terminal.md#when-the-cpu-shape-changes) also resumed a stalled order after a restart.

- [Grow Certus and build the next storage tiers](docs/outlands.md#grow-more-certus). A powered meteorite farm yielded 128 crystals. Using 100 of them, the player crafted all 13 new 1k components and held the five Pattern workshop and Bulk grid items together. The guide lists supplied materials and fuel.

- [Workshop disconnect tests](docs/workshop-pair.md#full-inventories-and-lost-connections) showed that one spare slot only helped on normal close. After an abrupt exit the hopper catch recovered both stacks, including 125 items still in transit at restart.
- The [Survival route](docs/outlands.md#what-worked-in-survival) reached seven Expedition goals without item grants or teleports. The new Storage kit held 185 items through a restart. A village anvil applied Sharpness I to a stone sword. The sword kept its enchantment after death, recovery and restart.

- The [update checker](docs/setup.md#daily-update-checks) now checks dependencies separately for clients and servers in full Outlands, RC2 and Workshop. It also checks whether installed add-ons require the old version. Compiled Workshop projects must stay native. Offline checks also compare exact cached archives with their original source trees.
- [Cancelled items in a paused CPU](docs/workshop-terminal.md#when-cancelled-items-stay-in-the-cpu) can be recovered manually on Workshop. The optional [full Outlands controls](docs/outlands-terminal.md#try-job-specific-controls) address the old paused return state in `+infinity.7`.

- The [Expedition log](docs/quests.html) shows how to collect dragon's breath and [crawl through an End gateway](docs/outlands-multiplayer.md#using-an-end-gateway). In paired tests a pearl could teleport its owner long after the throw.

- The [reconnect test](docs/outlands-multiplayer.md#check-both-guests-in-one-run) now compares all 41 inventory slots per player. Two full inventories survived 16 paired rounds. [Overflow tests](docs/outlands-multiplayer.md#before-disconnecting) show where spare crafting stacks go when space runs out.

- [Two guests earned Nether Samples and End Expedition](docs/outlands-multiplayer.md#taking-a-portal-with-a-friend). The host saved them in different dimensions, then together in an End city. Use the perched dragon’s breath to fill glass bottles.

- [Moving an AE2 crafting CPU](docs/outlands-terminal.md#moving-a-cpu-during-a-job) in the controls trial returned the contents of paused and active orders. Another order finished after the chunk unloaded and reloaded.

- The optional [full Outlands AE2 trial](docs/outlands-terminal.md#try-job-specific-controls) ties controls to the displayed job. Solo recovery finished with 64 planks. Two guests tested cancellation, replacement orders and 12 recipe transfers through nine reconnects.

- [Filtered ME cells](docs/outlands-terminal.md#when-a-filter-blocks-the-return) held up both cancelled inputs and finished outputs. The two-guest test recovered all items after two restarts.

- The [Outlands multiplayer checker](docs/outlands-multiplayer.md#check-the-host-and-clients-before-joining) catches mismatched builds even when their filenames match. A [Survival test with commands](docs/outlands.md#finding-the-rare-ingredients) made a second Core from Ancient City shards and a Wither drop.

- [32 paired reconnects](docs/outlands-multiplayer.md#check-both-guests-in-one-run) checked JEI, block tooltips and inventories together. A [full 1k cell](docs/outlands-terminal.md#when-only-one-item-type-fits) accepted a cancelled order one item type at a time across two restarts. The manual Windows workflow now includes both full Outlands AE2 builds.

- Full Outlands can use the [AE2 terminal patch](docs/outlands-terminal.md) with `--ae2-terminal`. Two copies recovered a 64-plank order after registry AE2 stopped. An [assisted solo run](docs/outlands.md#assisted-playthrough) reached all 15 milestones and kept the Infinity Core through a restart.

- [Two Workshop guests cancelled the same AE2 job](docs/workshop-terminal.md#when-both-players-press-cancel) while paused and again during assembly. All materials were accounted for across restart and a new order.

- Daily AE2 candidate checks compare 45 recipe, item, tag and loot files with the tested archive. The [Storage kit shopping list](docs/outlands.md#storage-kit-shopping-list) counts shared batches and leftovers. Check the staged recipes with `outlands-survival.py --storage-kit`.

- [Two guests](docs/outlands-smoke.md#two-simultaneous-guests) loaded 25 recipe indexes. [Disconnecting with a crafting screen open](docs/outlands-multiplayer.md#before-disconnecting) exposed ingredients to other players. The reconnect test checks menus, cursors and each guest’s item counts.

- Fresh Workshop installs filter [five incompatible XNet blockstates](docs/workshop-checks.md#cinnamon-saplings-and-xnet-blocks). All five replacement models rendered without the original warnings. Existing Workshop receipts remain valid.

- New full Outlands installs use [JEI .5](docs/outlands-smoke.md#current-full-outlands-viewer). Seven solo launches, six dedicated connections and two reloads each loaded the full list once. The installer leaves existing profiles alone.

- [Compact Blocks 0.1.1](docs/compression.md#tested-versions) passed 51 round trips and a chest restart on a fresh Outlands server. A stopped Outlands save retained all 51 placements across the upgrade. A [Workshop guest](docs/late-crafts.md#compact-blocks) passed 102 stonecutter exchanges and a Valor Core craft. Daily checks match the corresponding archives and recipe ZIPs before crediting those runs.

- [Daily update checks](docs/setup.md#daily-update-checks) now cover the listed pack and additional edition locks. Related updates get a combined rebuild in the original 20-package profile. The [latest tested Miner pair](docs/outlands-drops.md#tested-update-to-avoid) failed the guest inventory check and remains excluded.
- [Compared Refined Storage 2.4.0 with the pack build](docs/outlands-power.md#why-full-outlands-keeps-its-patched-build). Keep the pack build for Miner power and automatic retries. The optional Importer test now checks drops when a full disk blocks the Miner.
- [Five Expedition goals and all four AE2 presses](docs/outlands.md#what-worked-in-survival) passed in full Outlands Survival from an empty inventory. The same player mined obsidian, returned from the Nether and made six Fluix crystals. Workshop power awarded 12 XP once. The Inscriber retained a finished Engineering Processor and resumed a four-ingot Logic batch across separate restarts. All fourteen inventory and XP comparisons matched. [Check a saved Energy Cell](progression/README.md#check-a-saved-player) with `--energy-cell X Y Z`. `check-expedition.py --checklist` now shows saved progress and the item IDs for open goals.
- [Trace the 15 Expedition milestones](docs/outlands.md#survival-route-to-the-infinity-core) through the staged full Outlands recipes, loot and AE2 operations. The save checker now verifies each completed milestone’s actual criterion.
- Full Outlands checks with `--defaults` reject the [older Importer build](docs/outlands-power.md#importer-checks) that can lose items on a full disk.
- [RC2 Survival and multiplayer](registry/README.md#what-passed) passed an empty-inventory compression round trip and a two-guest item transfer across a server restart on the published pack.

- [Prepare an RC2 server](registry/README.md#host-an-rc2-server) from a verified launcher install. Two players tested shared storage through a restart and 12 simultaneous withdrawals.

- [Install Outlands RC2 on Windows](registry/README.md#install-rc2-on-windows) from the [official Horizon listing](https://github.com/horizon-rust/horizon-mods/pull/4196). Daily checks now compare the registry download and dependency list with the tested build.

- [Outlands 0.1.0-rc.2](registry/README.md) removes JEI after a guest join timeout in RC1. The 54-mod release passed solo and dedicated save and reconnect tests.

- [Outlands 0.1.0-rc.1](https://github.com/allenplay7/horizon-infinity/releases/tag/v0.1.0-rc.1) was a standalone registry candidate with 55 pinned packages, eight settings and a separate profile. The full Workshop and Outlands installers remain available.

- [Both AE2 knives now make a Name Press with iron](docs/workshop-anchors.md). Six other ingots still make four cable anchors. The Workshop repair upgrades both earlier recipe packs.

- [Repair Workshop](docs/workshop-terminal.md#update-workshop) to keep [seven silver recipes](docs/workshop-silver.md) working after storage conversions. The [full recipe audit](docs/economy.md#full-workshop) now checks the installed ZIPs, recipe filters, overlapping inputs and longer conversion cycles.

- [Tool wear warnings](docs/outlands-hud.md#tool-wear-and-repair) appear at ten uses or fewer on updated full clients. Inventory HUD Next still shows the regular counts beside the hotbar.

- [Update Workshop](docs/workshop-terminal.md#update-workshop) to fix false offline messages and repeated clicks on a shared AE2 crafting CPU. [Two players finished the same paused order](docs/workshop-terminal.md#keep-the-cpu-display-in-sync) after updating the server and both clients.

- [Update Workshop](docs/workshop-terminal.md#update-workshop) to fix [cinnamon saplings](docs/workshop-checks.md#cinnamon-saplings-and-xnet-blocks). We also checked all five XNet replacement models and [two players sharing one crafting CPU](docs/workshop-terminal.md#two-players-using-one-crafting-cpu).

- [Repair Workshop](docs/workshop-terminal.md#update-workshop) before inspecting a busy AE2 crafting CPU. The new version loads its icons in batches. [A 24-chest job](docs/workshop-wireless.md#travel-during-a-crafting-job) survived travel, the update and a pause. The Level Emitter tracked wireless withdrawals after restart.

- [Update Workshop](docs/workshop-terminal.md#update-workshop) to keep AE2 recipe loading out of world startup and enable JEI transfer on wireless crafting terminals. [Two wireless orders](docs/workshop-wireless.md) finished after a restart. [Two guests](docs/workshop-wireless.md#share-a-wireless-network-with-a-friend) kept separate wireless crafting grids through reconnect.

- [Tested two guests sharing an ME cell](docs/workshop-terminal.md#two-players-sharing-one-cell). Three logs made one chest and four spare planks. Both guests rejoined with every item accounted for. Clarified [which extras ship by default](docs/setup.md#excluded-packs).

- [Repair ME crafting and JEI transfer](docs/workshop-terminal.md). Fixed two AE2 timeouts in Workshop. A six-chest order resumed after a restart. Run the repair even if you already have the DimStorage update.

- [Checked 11 kitchen recipes](docs/workshop-kitchen.md) across five food mods in the combined Workshop pack. Cooking resumed after a restart and unserved portions waited for bowls and bottles.

- [Tested paired XNet lines across dimensions](docs/workshop-xnet.md). Four channels delivered 200 ingots through controllers and hoppers. In a separate full-barrel test all 94 waiting ingots arrived after we freed space. No new build is needed if you have the hopper repair.

- [Fixed competing vanilla hoppers across dimensions](docs/workshop-dimensional.md#two-hoppers-on-the-same-channel). Run the Workshop repair again if you installed the earlier player-click fix. All 138 nuggets survived the four-channel test and server restart.

- [Repair DimStorage in your existing Workshop profile](docs/workshop-dimensional.md). Older builds can lose deposits or repeat withdrawals across dimensions. New Workshop installations include the patch.

- [Build an automatic iron smelter](docs/workshop-smelter.md) with a coordinate planner for XNet and DimStorage. Two batches produced 16 ingots across a full chest and restart. A separate channel transferred 48,000 FE.

- [Defeated the Ender Dragon and confirmed the return trip after a restart](docs/workshop-end.md). Added a read-only gateway finder and a tested trapdoor route for stalled Ender Pearls.

- [Tested Inferium growth and seed crafting](docs/workshop-field.md) alongside a [reactor with a blocked waste slot](docs/workshop-reactor.md#collect-cyanite-from-a-solid-access-port). Two Cyanite ingots, a full Powah cell and the replanted crop survived a restart.

- [Install Workshop, Harvest, Automation and Outlands together](docs/setup.md#install-workshop-with-outlands) from the main Windows installer. It reuses a matching native build, prepares a separate server and checks both sides. Regular Outlands still works without native code.

- [Two guests tested Workshop together](docs/workshop-pair.md). Sixteen contested withdrawals preserved all 37 shards. Personal loot survived a restart. Close your inventory before disconnecting to avoid dropping items held on the cursor.

- [Ran a Builder and charged a Powah cell](docs/workshop-reactor.md) with a basic reactor. Verified inventory and energy across a full restart. Fresh Workshop with Outlands stages also include a model for Blue Crystalite.

- [Compared Workshop terrain](docs/workshop-terrain.md) across 147 pairs of chunks in solo and on a dedicated server. All 28 Silent's Gems ore families appeared. Biome IDs and ore locations matched on seed 4242. Some vanilla blocks differed.

- [Outlands with Workshop](docs/workshop-full.md) now assembles 119 client and 104 server packages using the same native build. The installer checks 13 world ZIPs on both sides, includes AutoPickup in solo play and fixes the late-game recipe installer for the updated Certus Quartz overlay.

- Fixed a [multiplayer disconnect](docs/outlands-multiplayer.md#block-details-after-a-disconnect) that could stop GearBox WAILA and prevent guests from rejoining. Fresh full installs include the patch on both sides.

- Restored [501 block drops](docs/outlands-drops.md) in full Outlands. Both Miner sizes now return inventory once. Assembly checks for other tiers and missing blocks before placing a frame.
- Verified the [20 starter recipes](docs/outlands-power-cost.md) with supplied vanilla ingredients. Added furnace fuel to the shopping list and checked [wooden frames, hopper feeding, AutoPickup and XP](docs/outlands-field.md).

- Fixed [lost machine output](docs/outlands-power.md#send-mined-items-straight-to-the-disk) when a Refined Storage Importer encounters a missing, full or read-only disk in full Outlands. Both client and server use the updated storage build.

- [Power a normal Refined Storage Controller with coal](docs/outlands-power.md) by placing it directly on a standard Infinity Nexus Miner. The full Outlands installer patches the existing storage port on both sides. Use `--stock-storage` to keep the registry build. [Shopping list](docs/outlands-power-cost.md)

- Fixed the [JEI timeout reproduced on reopen](docs/outlands-smoke.md) by decoding crafting recipes in batches. Fresh full Outlands installs use the fix on both sides. Use `--stock-jei` for the original registry build. Existing profiles keep their viewer.
- Enabled [Compact Blocks](docs/compression.md) on fresh full Outlands installs. All 51 exchanges passed in both directions. Use `--no-compression` on the client and server to keep the previous nine ZIPs.

- Included [13 Expedition quests](docs/outlands.md#expedition-quests) in the full Outlands installer for clients and hosts.
- Updated [Workshop Frontier](docs/workshop-checks.md) to track five personal loot milestones. Checked separate loot inventories after restart and sampled the six texture atlases flagged by the dedicated server.

- [Moved the map clear of the compass](docs/outlands-hud.md), enabled remaining durability on multiplayer guests and verified hot camp loot after a restart. [ATM10 checks](docs/atm-settings.md#check-your-profile) now distinguish dedicated hosts from clients.

- Verified [two ways to prevent friendly axe damage](docs/outlands-multiplayer.md#protect-teammates) and checked the settings after restarting the server.

- Added [native JEI as a fresh install option](docs/outlands-viewer.md#fresh-install) and a [Windows check](docs/outlands-smoke.md) for startup and reopening with either viewer.

- [Tested mining across all three dimensions](docs/outlands-mining.md), the three Vast Depths pickaxe recipes and a mixed ruby conversion. Added an offline Outlands ore survey.

- The [installed profile checker](docs/outlands.md#verify-your-installation) also checks the last log for stopped mods and errors. Verified [compass targeting, crop harvesting and pickup with a full inventory](docs/outlands-checks.md), plus [rain, snow and inventory animation](docs/client-extras.md).

- Fresh Outlands installs now include nine world ZIPs and three client extras. [Choose a lighter setup](docs/setup.md#add-the-tested-extras) or check the full install with `--defaults`. Existing worlds stay on their original selection.
- [Two-player tests](docs/outlands-multiplayer.md) covered shared storage, combat and claim ownership. Adjusted fresh HUD settings to keep the totem count, active effects and tooltip clear of other controls.

- [Checked 13 locations, twelve loot containers and two working End portals](docs/world-checks.md). Added [Chunk Map recovery](docs/map-recovery.md) for a disconnect after extensive exploration.

- [Install all nine Outlands world ZIPs and three client extras together](docs/setup.md#add-the-tested-extras). Verified both camps, the Warship and Nether Trials on a local server.

- [Switch recipe viewers](docs/outlands-viewer.md) in one Outlands profile. Native JEI passed solo and multiplayer crafting checks.
- [Workshop Certus Quartz](docs/combined.md#certus-quartz) now works in the Miner. Tested production, restart and extraction.

- [Workshop XNet models](integrations/textures/README.md#xnet-antenna-and-redstone-proxies) cover five antenna and proxy blocks, including their item icons.

- [Checked all 62 Outlands packages](docs/outlands-checks.md) and restored the Certus Quartz recipe for Infinity Nexus Miner in the default world. Adjusted the minimap, inventory panel, block tooltip and ping label. Block Meter now defaults to J to leave M for Chunk Map.

- [Outlands](docs/setup.md) now prepares the tested eight-ZIP world on both client and server by default. Use `--bare` for the original registry edition. The existing release files are unchanged.
- [Check the installed files and session log](docs/outlands.md#verify-your-installation) for missing packages, duplicates and startup failures.
- [Settings by mod](docs/workshop-config-index.md) covers all reviewed profiles. Stock JEI gets the ATM10 ingredient list size limits.

- [Apply ATM10 ore settings](integrations/materials/README.md#atm10-ore-settings) before starting Workshop. A paired dependency fix keeps the Frontier Beacon Core and Valor Core available.

- [Outlands installers](docs/setup.md#add-the-two-atm10-structures) can now add Illager Warship and Nether Trials locally with a single option. Solo and a dedicated guest saw both structures without a native build.

- [Two local ATM10 conversions and optional camps](docs/structures.md) ran alongside the ten Workshop world packs. The guest rejoined in the Nether after a server restart.
- A [Survival production line](docs/survival-tech.md#automatic-iron-processing) turned three raw iron into four ingots through a generator, chamber, furnace and hoppers.
- [Settings checks](docs/atm-settings.md) cover nine profile values and 22 more JEI and Mekanism defaults. The public Experimental 4 archive is unchanged.

- Add [optional Compact Blocks and Vast Star integration](docs/late-crafts.md). Test a 115-package guest, 104-package server and ten world ZIPs. Confirm a nine-block compression round trip and a crafted Vast Star after restart.

- Combine Workshop with Outlands in a [113-package guest and 102-package server trial](docs/combined.md). Keep the existing 33 native projects and nine world packs.
- Verify manual trophy crafting, three milestones and 34 XP through restart. Confirm paired doors and the ElevatorID map fix.

# 0.1.0-experimental.4

- Add 19 registry packages for a total of 62, with 50 on the dedicated server. [Outlands results](docs/outlands.md)
- Add a five-pack world option with a local registration companion and 88 worldgen fixes. [Windows setup](docs/setup.md)
- Match the ATM10 enchanted-book tooltip setting on new Outlands profiles. Preserve existing settings.
- Catch stopped WASM groups in the smoke test. JEI timed out on one fresh run. Recipe search worked in the next fresh world and on a local server.
- Add an optional [Workshop capstone](progression/endgame/README.md) and [map texture generator](integrations/textures/README.md).

# 0.1.0-experimental.3

- Expand the public profile to 43 registry packages. Add building, exploration, materials and crop-harvesting content, and pin Papillon Combat 1.1.0. [Frontier package list](docs/ports/included.md)
- Add `--frontier` to the Windows profile installer and the 35-package dedicated server stage. [Setup and settings](docs/setup.md)
- Complete fresh-world and reopen smoke runs on Windows. The logs identify skipped Silent’s Gems worldgen entries, ten invalid Repurposed Structures mineshaft pools and four duplicate miner sprites. [Evidence and scope](docs/frontier.md)
- Keep Crate Delight with its food companions in the optional [Harvest trial](docs/harvest-results.md).

# 0.1.0-experimental.2

- Add AutoPickup, YUNG's Better Strongholds, Papillon Compass, Papillon Combat Animations and Refined Storage Horizon to the 20-mod registry profile.
- Add `--expanded` to the Windows installer and the 12-package server stage. The same scripts still support Experimental 1 without the flag.
- Open and reopen a solo world with 81 chunks loaded in each run. [Solo test record](tests/windows-expanded.json)
- Verify two guests rejoin the expanded 21-package native server. The trial also checked controller reopening, AutoPickup inventory persistence, the compass menu, stronghold location and a two-target sweep. [Dedicated test record](tests/expanded-network.json)

# 0.1.0-experimental.1

- Track 498 ATM10 8.8 projects and publish a searchable port inventory.
- Lock 15 API 0.2 mods and stage seven on the server.
- Add settings seeding, recipe checks and disposable client tests.
- Verify local two-client restart, AE2 power, storage-cell persistence and hopper smelting.
- Offer a separate two-recipe Infinity Core experiment and a browser expedition log.
