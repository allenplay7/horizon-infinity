# Horizon Infinity

An unofficial modpack for Horizon, inspired by All the Mods 10. Build a storage network, explore new structures or start a factory.

**[Install with Horizon Launcher](registry/README.md#install-with-horizon-launcher)** · [Choose a launcher edition](registry/README.md#launcher-editions) · [Outlands mod list](registry/README.md#included-mods)

Open **Mods → Horizon → Modpacks**, search for **Horizon Infinity**, and choose **Import as an instance** once. Scroll down to the installed packs and use **Play** beside your edition. Launcher 0.2.147 can leave Home on the previous instance.

![Infinity Core, Resonance Relay, silver ingot, refined glowstone ingot and Frontier Beacon Core](integrations/textures/infinity-items.png)

**[Max 119 through Modpacks](registry/max-tab.md)** · Public Max still installs 56 mods. The [private 119.8.10 test](registry/max-tab.md#119810-and-the-public-catalog) installs 119 in stock Horizon Launcher 0.2.151 using 84 public releases and 35 local files. The launcher also downloads four originals for 98 structure and biome definitions. JEI filled both 2×2 and 3×3 crafting grids. Jade identified the Iron Furnace. The [solo test](tests/max-intake.json) kept the ingots and 6 XP through a restart. See the previous [multiplayer and smithing tests](registry/max-tab.md#11989-in-multiplayer). Shift-click crafting outputs once per craft. Use a fresh profile and keep older worlds on their original versions.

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
