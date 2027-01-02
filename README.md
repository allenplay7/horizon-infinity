# Horizon Infinity

An unofficial modpack for Horizon, inspired by All the Mods 10. Build a storage network, explore new structures or start a factory.

**[Open the Quest Atlas](https://allenplay7.github.io/horizon-infinity/atlas.html)** · [How to use it](registry/max-tab.md#max-119838-in-the-private-catalog)

Press **J** in private Max 119.8.38. Use **1–8** to jump between chapters and **↑ / ↓** to page through each guide. The item checklist updates as you gather materials. In chapter 6, pick **Arcane network** and press **↓** once for the Janitor circle or twice for the Crusher. A third press shows how to double an ore drop.

On a phone, tap **Start Camp kit** to see the first three items. Use **First light · Map** to return to the same spot. The chapter suggests your next open quest and shows your progress. Use **Journal → Browse open quests** to find another path before you pin your first quest.

The browser Atlas has **74 illustrated recipes across 24 quest groups**. Open [Infinity Core](https://allenplay7.github.io/horizon-infinity/atlas.html#quest/infinity_core) and choose **Crafting recipes**. Set **Crafts** to 3 and select the Resonance Relay. Its card plans all six relays. Follow each component down to its materials and use **Back** to return to your original batch. The [Frontier Beacon Core](https://allenplay7.github.io/horizon-infinity/atlas.html#quest/beacon_core) has its own route through the computer, storage terminal, elevator and pickaxe.

**Building a ritual site?** Open [Arcane network](https://allenplay7.github.io/horizon-infinity/atlas.html#quest/arcane_network) and pick **Foliot Janitor** for deliveries or **Foliot Crusher** to double ore. You can also press **/** and search for a spirit, an offering or a product such as **Mekanism gold dust**. Start at **Prepare** and use **Draw** to mark the floor as you build. Select **Set coordinates** and enter the golden bowl’s X, Y and Z. Each tile now shows its block coordinates. New journals track the two sites separately. If you built one circle, open the Crusher’s coordinate panel and select **Use Janitor circle**. Older shared journals keep that setting. Offerings stay separate. Under **Crusher → Summon**, select a metal and enter how many raw pieces you have. For example, eight raw copper yield 16 dust and 16 ingots when processed one at a time. The [Crusher test](tests/max-foliot-crusher.json) doubled raw iron, copper and gold into Mekanism dust, then smelted the dust in ordinary furnaces.

In our [saved test](tests/max-foliot.json), the Janitor delivered an amethyst shard and returned after a restart to collect an emerald. [Two guests](tests/max-foliot-guests.json) then tested it on a dedicated server. The Janitor delivered a third item while its summoner was offline. In the [Max .38 multiplayer test](tests/max-crusher-guests.json), one guest fed the Crusher one raw iron and another picked up both pieces of dust. The Janitor then collected a prismarine shard for the original chest. [Try the two stations together](progression/multiplayer-atlas.md#try-arcane-network-together) with a friend.

- Open [Item routing](https://allenplay7.github.io/horizon-infinity/atlas.html#quest/routing_test) and choose **XNet build guide**. Click a block for placement help. **Operator setup** calculates both connector commands from your controller coordinates.
- Open [Camp kit](https://allenplay7.github.io/horizon-infinity/atlas.html#quest/camp_kit) and choose **Crafting recipes**. Set **Crafts** to 5 on the torch recipe to plan 20 torches. Select the stick to see how two crafts supply all five sticks with three left over.
- Pin a quest and open **Journal → Packing list** to check what you need to carry.
- Open [The treasure trail](https://allenplay7.github.io/horizon-infinity/atlas.html#quest/lootr_claim_1) and [load saved player stats](progression/multiplayer-atlas.md#track-personal-loot) to see how many chests remain until your next award.
- Use **Share quest** to send a friend the same step. The link includes only the quest ID.

**[Install with Horizon Launcher](registry/README.md#install-with-horizon-launcher)** · [Choose a launcher edition](registry/README.md#launcher-editions) · [Outlands mod list](registry/README.md#included-mods)

Open **Mods → Horizon → Modpacks**, search for **Horizon Infinity**, and choose **Import as an instance** once. Check Home for your selected instance and its installed mods. If the catalog still offers Import, check the sidebar before importing again. On Launcher 0.2.147, use **Play** on the installed pack row because Home can still point at the previous instance.

![Infinity Core, Resonance Relay, silver ingot, refined glowstone ingot and Frontier Beacon Core](integrations/textures/infinity-items.png)

**[Max 119 through Modpacks](registry/max-tab.md)** · [Check all 119 package versions](https://allenplay7.github.io/horizon-infinity/max.html)

Public Max has 56 mods. For the 119-mod test, Horizon Launcher reads a private catalog on the test PC. Of the 119 files, 94 have exact public matches. The remaining 25 still require local copies. The public listing and the source archive cannot install the private test.

[Max 119.8.32](registry/max-tab.md#jei-and-me-terminals-in-max-119832) changes how AE2 looks up JEI recipes. In a powered ME Crafting Terminal or Pattern Encoding Terminal, select a recipe in JEI, click **+** and press **Esc** once. The [test](tests/max-terminal-transfer.json) checked actual ingredient counts, pattern encoding and a two-table order across a restart.

[Max 119.8.31](registry/max-tab.md#digital-storage-in-max-119831) repairs 90 AE2 block drops. The [storage test](tests/max-digital-storage.json) followed eight gold ingots from the furnace into the drive and turned 16 logs into 64 planks on request. The chapter gives 58 milestone XP. If a terminal opens blank, save and restart before moving items.

[Max 119.8.30](registry/max-tab.md#engines-and-power-in-max-119830) repairs 12 Mekanism block drops. The [workshop test](tests/max-engine-works.json) followed three raw iron through two powered machines to four ingots. All five Engines & power milestones stayed complete after restart. **In .29, leave your Infuser in place.** Mining it can destroy it. Start a new .30 profile to try the fix.

[Max 119.8.25](registry/max-tab.md#max-119825-on-stock-02158) adds a compact Jade default for new installs. On Launcher 0.2.158, importing .25 over .24 from Modpacks returned to Home with all 119 mods in one Max instance. Both JEI lookups and Jade’s tooltip passed an [in-game restart test](tests/max-jade-scale.json).

Max 119.8.24 passed a [fresh import and restart on 0.2.157 and an upgrade on 0.2.156](registry/max-tab.md#max-119824-on-stock-02156). For that test, pin Nightly `a397cae` and review the 33 native projects before building. [JEI, Jade and Zoom](tests/max-zoom.json) passed solo and multiplayer Inscriber checks after restart. The .23 dedicated server produced [all 15 fixed recipe outputs](registry/max-tab.md#all-15-powered-inscriber-recipes) and retained the results on restart.

[Launcher, JEI and Jade](tests/max-apiary.json) · [Uraninite drops](tests/max-orchard.json) · [Juicer and upgrade checks](tests/max-juicer.json) · [Furnace restart](tests/max-relay-orchard.json) · [Simultaneous pickup test](tests/max-shared-furnace-apiary.json) · [AE2 and plant trials](registry/max-tab.md#ae2-and-plant-compatibility-trials) · [119-mod registry tests](registry/max-tab.md#registry-tests-with-all-119-mods).

**[Download RC3 for full Outlands and Workshop](https://github.com/allenplay7/horizon-infinity/releases/download/v0.1.0-rc.3/Horizon-Infinity-0.1.0-rc.3.zip)** · [What changed and how to update](docs/rc3.md) · [Windows setup](docs/setup.md)

[Development snapshot](https://github.com/allenplay7/horizon-infinity/archive/refs/heads/main.zip) · [Browse the mod list](https://allenplay7.github.io/horizon-infinity/)

Use **Minecraft 26.4.1** and **Horizon Nightly `0342a42`**. Open **InfinityOutlandsPlus** for regular Outlands or **InfinityHarvest** for [Workshop](docs/setup.md#install-workshop-with-outlands). Keep existing saves on their original setup. [Recipe viewer fix and tests](docs/outlands-smoke.md) · [Map loading and recovery](docs/map-recovery.md)

**Already using Workshop?** [Update the installed profile](docs/workshop-terminal.md#update-workshop) for [AE2 Name Press crafting](docs/workshop-anchors.md), [silver recipes](docs/workshop-silver.md), [salt ore support](docs/workshop-salt.md), [shared crafting CPUs](docs/workshop-terminal.md#keep-the-cpu-display-in-sync) and [cinnamon saplings](docs/workshop-checks.md#cinnamon-saplings-and-xnet-blocks). The same repair [protects DimStorage chests](docs/workshop-dimensional.md) from item loss and duplication across dimensions.

**Running a Workshop quarry?** Apply the [Builder repair](docs/workshop-full.md#prevent-duplicate-quarry-drops) on the host and every client first. The standard build can duplicate drops when storage fills up.

**Using ME autocrafting?** In full Outlands, opening a busy crafting CPU can stop AE2. [Install the optional AE2 patch](docs/outlands-terminal.md) on both sides before testing a network. The [controls trial](docs/outlands-terminal.md#try-job-specific-controls) also checks which job each player is controlling.

**Moving machines?** [Check the drop and inventory fixes](docs/outlands-drops.md) before breaking equipment. Older [Importers](docs/outlands-power.md#send-mined-items-straight-to-the-disk) can lose items when storage fills up.

## Choose a setup

| Setup | What you get |
| --- | --- |
| [Outlands](docs/setup.md#install-on-windows) | The main installer stages 70 client and 55 server archives, with [batched recipe loading](docs/outlands-viewer.md), three client extras, [Compact Blocks](docs/compression.md), ten world ZIPs and [15 quests through the Infinity Core](docs/outlands.md#expedition-quests). Explore camps, villages, Illager Warships and Nether Trials. No native build required. |
| [Customize Outlands](docs/setup.md#add-the-tested-extras) | Skip Small Structures, Compact Blocks, the quest line or the three client extras. [See what each adds](docs/client-extras.md) |
| [Outlands without world packs](docs/setup.md#add-world-packs) | Use `--outlands --bare` for the original 62 mods and your own new world. |
| [Outlands with Workshop](docs/setup.md#install-workshop-with-outlands) | Run `python tools/install.py --workshop --trust-native-code` for Workshop, Harvest and Automation with the Outlands fixes, client extras, [late-game recipes](docs/late-crafts.md), [ATM10 ore settings](integrations/materials/README.md#atm10-ore-settings) with [three-dimension checks](docs/workshop-terrain.md) and 13 world ZIPs. Includes [reactor-powered construction](docs/workshop-reactor.md), [two-player storage and personal loot](docs/workshop-pair.md) and [startup fixes](docs/workshop-full.md#startup-and-graphics). Requires a trusted native build. [119 client and 104 server packages](docs/workshop-full.md#what-passed). |

[Compass and tool wear](docs/outlands-hud.md) · [Outlands mining guide](docs/outlands-mining.md) · [Power Refined Storage with coal](docs/outlands-power.md) · [Start Mekanism in Survival](docs/survival-tech.md#workshop-survival) · [Build an XNet smelter](docs/workshop-smelter.md) · [Grow Inferium](docs/workshop-field.md) · [Cook and make juice](docs/workshop-kitchen.md) · [End gateways and dragon](docs/workshop-end.md) · [Quest log](https://allenplay7.github.io/horizon-infinity/quests.html) · [Host a server](docs/setup.md#host-a-server)

**Hosting with friends?** [Two guests took the Nether and End portals](docs/outlands-multiplayer.md#taking-a-portal-with-a-friend) and [defeated the dragon together](docs/outlands-multiplayer.md#returning-after-the-dragon-fight). In full Outlands, [close crafting screens before leaving](docs/outlands-multiplayer.md#before-disconnecting) to keep your ingredients. Fresh full installs include a [fix for failed rejoins](docs/outlands-multiplayer.md#block-details-after-a-disconnect). [Two-player tests](docs/outlands-multiplayer.md) found that map claims leave chests and blocks accessible. [Prevent friendly axe hits](docs/outlands-multiplayer.md#protect-teammates) with a world or team setting.

## Compatibility

[Included extras and exclusions](docs/setup.md#add-the-tested-extras) · [Sharing an ME terminal network](docs/workshop-terminal.md#two-players-sharing-one-cell) · [Wireless terminals and parallel crafting](docs/workshop-wireless.md)

- [Workshop mining trial](docs/workshop-mining.md) · [Multiplayer furnace XP results](integrations/autopickup/README.md#results-with-and-without-clumps) · [Crafting jobs and hoppers](integrations/terminal/README.md#checking-for-hoppers-before-mining)
- [Outlands checks](docs/outlands-checks.md) · [All 119 Workshop packages](docs/workshop-coverage.md) · [World and portal checks](docs/world-checks.md) · [Installed mods](docs/ports/included.md) · [Available ports and alternatives](docs/ports/available.md) · [Still to port](docs/ports/missing.md) · [Data packs](docs/content.md)
- [Settings by mod](docs/workshop-config-index.md) · [ATM10 setting differences](docs/atm-settings.md) · [Mekanism upgrade trial](docs/workshop-full.md#mekanism-upgrade-settings) · [Known issues](docs/limitations.md) · [Horizon limits](docs/limitations.md#horizon-and-launcher) · [Mod API limits](docs/limitations.md#mod-api-and-integrations)
- [Roadmap](ROADMAP.md) · [Changelog](CHANGELOG.md) · [Report an issue](https://github.com/allenplay7/horizon-infinity/issues)

Independent project. All the Mods, Horizon and Minecraft belong to their respective owners.
