# Known limitations

[Home](../README.md) · [Available ports](ports/available.md) · [Still to port](ports/missing.md) · [Port comparisons](port-choices.md)

These notes cover Minecraft 26.4.1 on Horizon nightly `0342a42`. An issue with one mod or build may have a different outcome on another version.

- **[Match Compact Blocks versions](compression.md#match-compact-blocks-on-every-computer) in Outlands and Workshop.** A guest running 0.1.0 cannot join a 0.1.1 host or vice versa. Both installers still use 0.1.0.

## Quarry output in Workshop

**Use the [quarry repair](workshop-full.md#prevent-duplicate-quarry-drops) before running RFTools Builder 0.2.39 on shared worlds.** If only part of a harvest fits, the output can increase while the source block remains. This can repeat without spending energy. Stop the quarry before changing storage. A full container or a restart does not undo previous extra items. Check stock against a known good save before moving it into a shared network.

On an isolated dedicated host, the Builder kept one extra book across restart. Once space opened it cleared the bookshelf and deposited the full three books. The result was **67 books instead of 66** and one 1,500 FE charge. With room for all three from the start, or room split between two barrels, the counts were correct. A ripe Mystical Agriculture Diamond crop also produced repeated essence while blocked. With enough space a single harvest yielded one seed and one essence for 600 FE.

The issue concerns collecting quarry drops. The [three-block placement check](harvest-results.md) exercises a different mode. [Test records](../tests/workshop-quarry.json)

## Workshop crafting

- **[Mining the 1k Crafting Storage cancels its job](workshop-terminal.md#moving-the-storage-block-during-an-order).** Reinstall the exact dropped item to recover its stock. With a full inventory, [another player can collect the block and its contents](workshop-terminal.md#if-your-inventory-is-full). Free a slot before mining.

- **Iron gives cable anchors instead of a Name Press on older installs.** [Update the world recipes](workshop-anchors.md) on both sides. [Silver storage and blackstone](workshop-silver.md) can still yield a different mod’s item than expected.

## Outlands

- **[Close crafting screens before disconnecting](outlands-multiplayer.md#before-disconnecting).** In full Outlands another guest picked up the departing player’s ingredients from a crafting table, a 2×2 grid and a stack on the cursor. An unexpected disconnect can still expose these items.

- **Keep the patched Infinity Nexus pair.** A Survival player breaking either size of Miner with the newer registry Core 1.0.2 and Miner 1.0.3 received duplicate contents. [Tested versions](outlands-drops.md#tested-update-to-avoid)

- **Keep Refined Storage `2.1.9+infinity.3` in full Outlands.** In [two dedicated server tests](outlands-power.md#why-full-outlands-keeps-its-patched-build), upstream 2.4.0 left a Controller unpowered above a Miner and moved blocked output into an upgrade slot. Installing 2.4.0 over an existing world is untested.

- [Full Outlands Survival](outlands.md#what-worked-in-survival) reached seven of 15 goals through Enchanter’s bench and Storage kit. The tester used terrain coordinates and seed calculations. Eight goals still need a playthrough with gathered items. Solo shutdowns can log a dropped leave notification even when the player inventory reloads correctly.

- **[Registry RC2](../registry/README.md#what-passed)** needs a prepared Horizon build. A launcher home with no installed engine refused ClickThrough. Two Survival shutdowns logged a dropped leave notification, though reopening preserved the inventory. The two-player restart and short performance sample used local guests. Authenticated joins over the internet remain unverified.

- [Two-player checks](outlands-multiplayer.md) confirmed that visitors could open chests and change blocks in a claimed chunk. A charged iron axe also hit a nearby guest for nine health points when aimed at a zombie. Play with a trusted group. [Turning off PvP or team friendly fire](outlands-multiplayer.md#protect-teammates) prevented the axe damage.

- [GearBox WAILA](outlands-multiplayer.md#block-details-after-a-disconnect) in the original registry build can stop as guests leave and block a rejoin. Fresh full installs defer replies until the server ticks the player. Details may take an extra tick to appear. If a server already logged a WAILA callback fault, save and restart it.
- Older top-left maps can cover the compass distance. Press **Ctrl+M** and close the map with **Esc**. The [current layout](outlands-hud.md) separates them. The stock Durability Viewer misses client equipment. Current full installs include a [low durability warning](outlands-hud.md#tool-wear-and-repair). Inventory HUD Next displays remaining uses.
- [Chunk Map recovery](map-recovery.md) helped after extensive exploration caused a disconnect on reopen. A large pending map journal can coincide with a 100 ms timeout. We also saw a timeout with no pending journal while another world was loading. The [new map scan](map-recovery.md#folder-scan-results) spreads directory checks over multiple ticks. Large individual files and folders remain a risk.
- [World checks](world-checks.md) found two usable End portals and one Better Strongholds site without detected frames. Forest village populations varied. [Skipped world files](world-checks.md#files-horizon-skips) include surface builders and structure tags.

- [Review all 62 packages](outlands-checks.md). The [JEI .5 patch](outlands-smoke.md) delayed the initial read and passed 15 recipe loads. Horizon still sends the whole list in one call. The older .3 patch hit the 100 ms hook limit on a [Survival reopen](outlands-viewer.md). Save and restart the client if the viewer disappears. The [native viewer option](outlands-viewer.md) passed six gameplay starts and [two fresh installer checks](outlands-smoke.md). Press Ctrl+O if JEI covers the Miner's status panel. [Check a session log](outlands.md#verify-your-installation) even when the launcher reports success.
- The Miner recipe fix restores Certus Quartz. Another 57 optional integrations remain unavailable. Kotost Gems registers items without a crafting route. A spawner with incomplete data lost its mob type after placement in a test world. A zombie spawner with a populated spawn list preserved its mob.
- With Librarian Filter, include a level on the sign, such as `mending 1`. A bare name can fail. The HUD layout was tested at 960 by 600 and 1280 by 720. Ping values can crowd long player names and the block tooltip can overlap larger player lists.
- The [three client extras and Small Structures](client-extras.md) are now defaults for fresh Outlands installs. Particle Rain reported rain and snow, and a captured shift-click showed the moving stack. The extra cost of these effects remains unmeasured. The Workshop native group still requires its own build and testing.

## Combined multiplayer trial

- **AE2 Preview 13.1** requires different versions of the two progression packages. The [solo migration trial](outlands-terminal.md#preview-131-trial) used private builds of both. Keep the pack pins. Check a [saved CPU job](outlands-terminal.md#check-a-saved-crafting-job) before attempting an upgrade.
- **Inferium** can return extra seeds on essence farmland in the standard Workshop build. Ordinary farmland avoids the extra roll. New and existing installs can [turn off extra seeds](workshop-field.md#match-atm10-seed-drops). Vein Miner uproots young plants too. [Two-player farm results](workshop-field.md#harvest-a-whole-plot)
- **ME terminals** could go blank on first use or stop accepting recipe transfers when AE2 exceeded Horizon’s 100 ms limit. [Update Workshop and try a craft](workshop-terminal.md). Let the recipe list load before transferring. A wired network finished a six-chest order across a solo restart. [Two guests shared a cell and rejoined](workshop-terminal.md#two-players-sharing-one-cell). [Two orders from a wireless terminal](workshop-wireless.md) survived a solo restart with the chunk loaded. [Update before opening a busy CPU](workshop-wireless.md#travel-during-a-crafting-job). The [shared CPU fix](workshop-terminal.md#keep-the-cpu-display-in-sync) passed with two local guests. If the CPU shows offline after travel, reopen the menu and check storage before ordering again.
- **DimStorage** can lose or duplicate items on older Workshop builds when a channel spans dimensions. [Repair the installed profile](workshop-dimensional.md) before linking across dimensions. An inventory write can only update chests in the active dimension. Remote copies refresh on their next tick. [Two vanilla hoppers passed the transfer test](workshop-dimensional.md#two-hoppers-on-the-same-channel) on the revised build. [Paired XNet controllers passed with both ends loaded](workshop-xnet.md#what-passed). Other modded extractors can bypass the hopper check and remain unverified.

[Workshop setup and results](combined.md) cover a separate Windows native build. The original WASM viewer timed out in that trial. The native viewer passed recipe search and crafting transfer after an initial delay. The [Workshop with Outlands stage](../integrations/textures/README.md) converts seven ElevatorID textures for ChunkMap. The 113-package guest reported zero missing map colours after restart. Earlier builds skipped six atlas sources. Fresh [full Workshop installs](workshop-full.md#startup-and-graphics) load them on the client. [Client samples](workshop-checks.md#textures) rendered correctly. Horizon rejects the nine original Lootr advancements. Fresh Workshop + Outlands stages use the repaired port. Frontier tracks personal claim totals separately. The ComputerCraft port has no full ROM. The seven additional Workshop ports need more survival and long-session testing.

For a black-and-magenta cinnamon sapling, [update the client models](workshop-checks.md#cinnamon-saplings-and-xnet-blocks). Older installs may report five XNet source models with unsupported properties. The updated [Workshop resource pack](../integrations/textures/README.md#xnet-antenna-and-redstone-proxies) filters those five definitions and supplies replacement visuals. The [placement test](workshop-checks.md#cinnamon-saplings-and-xnet-blocks) covered appearance only. Storage Delight's `/storagedelight client` registration also logs a name collision. The solo test still returned 169 catalog entries and a working oak drawer. In the [119-package client test](workshop-full.md#what-passed), the same client command returned 169 entries while connected to a dedicated server. An oak drawer retained 13 flint through six reconnects.

The [standalone late-game trial](late-crafts.md) logs a Vast Star recipe failure before the replacement loads. Full Workshop installs now stage the valid recipe before startup. The new recipe crafted successfully. Removing Vast Star from an initialized world can prevent reopening it.

The [extra structure test](structures.md) covered solo play and one guest on a loopback server. Stage the ZIPs in a fresh world. Illager Warship and Nether Trials come from ATM10 8.8. They use local data conversion without executing Java. Small Structures is enabled by default in full Outlands. Both sides can opt out. The dungeon checks used commands to clear mobs. Combat and loot balance are unverified.

### Which projects still need a port?

- [Dungeon Crawl](https://www.curseforge.com/minecraft/mc-mods/dungeon-crawl/files/7887320) uses a custom dungeon generator and 189 model files. Its loot tables alone cannot place a dungeon.
- [Formations Nether](https://www.curseforge.com/minecraft/mc-mods/formations-nether/files/8858626) depends on the custom `formations:simple` generator in all 21 reviewed definitions.
- [Villages & Pillages](https://www.curseforge.com/minecraft/mc-mods/villages-and-pillages/files/9028199) needs custom waterlogging, pillar and door processors.

## Public pack

| Issue | What it means for players |
| --- | --- |
| Mining side by side | [A two-player Workshop test](../integrations/autopickup/README.md#two-miners-in-the-same-area) sent both stacks to the same miner. Leave space between veins. Ground XP can also merge with mining rewards. The repair is experimental. |
| Block drops and XP | Disabling `minecraft:block_drops` still allowed mining XP in [Workshop tests](../integrations/veinminer/README.md#diamond-ore-and-experience). Turning off AutoPickup alone left the Vein Miner path open. The [optional mining trial](workshop-mining.md) requires three exact local builds. |
| Hoppers under crafting CPUs | Hoppers and hopper minecarts can collect a dropped CPU with its ingredients inside. Lock hoppers and move carts away before mining. The [automatic check](../integrations/terminal/README.md#checking-for-hoppers-before-mining) is experimental and only checks at break time. |
| Vein Miner and AE2 | [Mining several units](workshop-terminal.md#mining-several-units-at-once) can fill your last slot and leave a loaded unit where another player can collect it. Release the vein key, let the order finish and check that its materials are in storage before dismantling a CPU. |
| Cursor items on disconnect | In [two-player Workshop](workshop-pair.md), leaving with a stack on the cursor dropped it beside the chest. Another guest collected it. A [lost connection with one free slot](workshop-pair.md#full-inventories-and-lost-connections) dropped both the cursor stack and the crafting ingredient. Put valuables in inventory and close the menu before leaving. |
| Limited upgrade testing | One [additive test](trial-results.md#adding-mods-to-an-existing-world) passed on the same nightly. No certified upgrade path. Keep the original world and backups with their profile. |
| Incomplete survival route | A [Survival run](survival-tech.md#from-an-empty-inventory) reached an Iron Furnace and automatic hopper extraction with resource searches. A separate [Workshop run](survival-tech.md#automatic-iron-processing) generated power and processed iron automatically. A [full Outlands guest](outlands-power-cost.md#dedicated-survival-crafting-check) started empty and crafted and powered a normal digital storage network with supplied materials. Acquiring every ingredient in Survival remains unverified. |
| Experimental 4 coverage | [Outlands](outlands.md) with original JEI had intermittent timeouts. The patched viewer passed solo and guest crafting checks. Restart if the recipe list disappears. One guest joined the [eight-ZIP setup](outlands.md#local-atm10-structures). [Two guests](outlands-multiplayer.md) joined with all nine ZIPs, three client extras and native JEI. |
| Experimental 3 coverage | The 43-mod Windows solo profile opened and reopened one disposable world. Startup checks leave survival progression, recipe behavior, performance under load and E3 multiplayer unverified. [Frontier results](frontier.md) |
| Silent’s Gems ores | The original E3 setup skipped ore definitions. Keep the feature overlay enabled. [Three Survival mining checks](outlands-mining.md) passed in Outlands. [All 28 families appeared](workshop-terrain.md) in both Workshop worlds on seed 4242. Other seeds and overall balance remain open. |
| Repurposed Structures mineshafts | Horizon skipped ten mineshaft start pools with out-of-range placement weights. The smoke test did not check other variants. |
| Optional Harvest | This separate data and native trial has its own package set and evidence. [Harvest results](harvest-results.md) |
| Exploration and combat | The compass menu opened, a stronghold was located and one sword swing hit two mobs. The combat result may also be explained by vanilla sweeping. Compass target persistence, stronghold exploration and Papillon combo and animation checks remain open. [Expansion results](expansion.md#what-we-tested) |
| Missing transport recipes | Infinity Nexus Cables uses identical ingredients for gas and fluid cables at tiers 2 to 4. The pack excludes it. [Collision report](../database/rejected-cables.json) |
| Miner interface | Four runtime sprites already existed at load. Verify the two miner menus before relying on them. |
| Earlier multiplayer scope | Two local Windows clients finished a [one-hour stationary run](trial-results.md#one-hour-dedicated-test) on the 31-package server. Public servers, Linux gameplay, long active sessions and lag under load remain unverified. |
| Optional native trial | Horizon skipped the Things texture atlas source `things:layers`. The glove equipped and granted Haste II. Other visuals and equipment effects remain unverified. [Trial results](trial-results.md) |
| Field trial | Right-Click Crops and Mo’ Structures target 26.3. Their limited 26.4.1 checks passed. Wearable Lanterns requires an additional mod for dynamic light. [Results](trial-results.md#field-trial) |
| Quest coverage | Full Outlands includes 13 base goals and [two Infinity Core milestones](outlands-core.md). Later chapters use additional packages or manual checks. [Quest guide](../progression/README.md) |

## Horizon and launcher

- [End gateway travel](workshop-end.md) can leave the player behind after a pearl enters the gateway. A delayed pearl can still teleport you later. Crawling through with a trapdoor worked both ways in solo Workshop. [Check saved return coordinates](workshop-end.md#find-your-return-gateway) before searching below an island.

- **Installation.** The native pack installer resolves packs through Horizon’s registry. The Java pack importer accepts different formats. Until listing, use the [instance installer](setup.md).
- **Version matching.** Native packages declare a game version, Horizon source revision and mixin revision. Combining arbitrary releases can fail before play. A native mod runs with your account permissions. Review its source before granting trust.
- **Settings.** Pack overrides allow selected game settings, resource packs and scoped mod storage. The installer seeds the existing base defaults and an AutoPickup file for Experimental 2 and 3. Existing files are preserved.
- **Port availability.** A withdrawal can make a previously available version unsuitable. Daily scans exclude withdrawn projects and revoked file hashes. Missing means no confirmed match in the sources scanned.

[Launcher implementation](https://github.com/horizon-rust/horizon/blob/0342a42/launcher/src/browser/horizon/pack.rs) · [Archive rules](https://github.com/horizon-rust/horizon/blob/0342a42/crates/horizon-mod-package/src/modpack.rs)

## Mod API and integrations

| Area | Evidence and remaining work |
| --- | --- |
| Native preview setup | The separate native profile uses exact source archives and requires source review and explicit trust before building. [Mekanism archive](https://github.com/allenplay7/horizon-infinity/releases/tag/native-input-0342a42) · [Native setup](native-setup.md) |
| Lootr | Horizon rejected nine advancement files using five custom trigger IDs. Two players received independent loot and retained both claims on restart. New [Workshop + Outlands builds](workshop-full.md#personal-loot) restore all nine. Older builds still skip them. [Upstream QA](https://github.com/allenplay7/lootr-horizon/blob/cce461a/docs/QA-ADVANCEMENT-ADMISSION-0342A42.md) · [Technical diagnosis](../integrations/lootr/README.md) |
| Foundry | Foundry and the original Iron Furnaces share block and item IDs. Install one only. Foundry’s optional recipe transfer hook targets a different JEI port from the public pack. Six conditional recipes require Allthemodium. |
| Shared materials | Packing and unpacking can change silver and gem item IDs. [Update Workshop](workshop-silver.md) to use all three silver ingots in the affected Vast Ores recipes. Exact item filters still distinguish the IDs. |
| Power and inventories | The [coal-fed Miner link](outlands-power.md) supports a regular Refined Storage Controller directly above a standard Miner. It provides up to 100 FE per 20 ticks with a 200 FE reserve. Larger networks, cables and simultaneous mining need separate tests. |
| Java scripts | We have no verified KubeJS execution path on this build. Custom content uses original data and Horizon APIs. No ATM10 quests, rewards or scripts are redistributed. |

## What the automation can prove

The [preflight](../integrations/native/README.md) checks package hashes, declared dependencies, namespaces, tags and comparable recipe inputs. It cannot detect every dynamically registered ID, key collision, item duplication loop, side effect or balance issue. GitHub and GitLab searches are bounded. Maintainers still need to review source, licenses and gameplay before promoting a candidate.

The [Workshop audit](economy.md#full-workshop) checked 9,129 supported recipes and found 14 overlapping pairs. [Gameplay checks](workshop-silver.md) show the selected outputs. Machine processing and mixed-material loops still need separate checks.

Submit individual mod fixes to the relevant upstream port repository. [Upstream projects](port-choices.md#upstream-projects)

[Experimental 3 Windows evidence](../tests/windows-frontier.json) · [Dedicated restart](../tests/network.json) · [Release gates](../ROADMAP.md)
