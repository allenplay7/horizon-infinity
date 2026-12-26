# Harvest multiplayer results

**Optional Windows trial.** Start with [Frontier](frontier.md) if you want the smaller registry release. This trial uses a custom native build and an isolated world on Horizon `0342a42`.

## What worked together

Two players joined the same dedicated loopback server. The first run used **93 enabled packages per guest and 86 on the host**, including 23 native projects. The server enabled five world packs and a local desert compatibility pack. The launcher built one Windows client executable and the dedicated supervisor ran it with graphics and audio off. We verified 25 native libraries against the build receipt. We have no separate server-only build result for this group.

- **Power and storage.** Feed one coal into the second slot of a Starter Furnator. Place a Starter Energy Cable between the Furnator and a Starter Energy Cell. Put a regular Refined Storage controller directly against the cell. It reached **32,000 FE**. A second controller connected to the same cell through another cable stayed unpowered. [Crafting guide](../integrations/energy/README.md)
- **Metal processing.** Separate furnaces each converted one Occultism copper, iron or gold dust into one matching ingot. All three recorded the intended Infinity recipe. [Machine readings](../tests/harvest-machines.json)
- **Exploration.** The server found 17 structures, including one from each of Explorify, Structory, Structory Towers, Towns and Towers and Nullscape. It located Nullscape’s Crystal Peaks in the End. The results establish searchable locations. Block generation, loot and boss encounters need separate checks.

The [registry report](../tests/harvest-registry.json) covers 71 checks. It includes 43 successful item, block or tag lookups, 17 locations, two scoreboard objectives and nine cases requiring manual testing. The checks used a disposable world, operator commands and supplied fuel. For play from an empty inventory, see the earlier [command-free furnace journey](survival-tech.md).

## After the automation update

We added RFTools Base 0.2.34 and Builder 0.2.39 to the existing build. Both players rejoined the same world with all 25 native projects and 27 verified libraries. All three furnaces still held their ingots, and the controller next to the cell retained its full 32,000 FE. The controller one cable away was still off. The previous registry checks all resolved again. [After restart](../tests/harvest-reopened.json) · [Repeated registry checks](../tests/automation-registry.json)

The larger recipe scan found two collisions in 8,779 supported active recipes. After the [local recipe fix](../integrations/recipes/resolve-regions.py), we crafted all four results on a multiplayer crafting table. Use a 2×2 square for polished blackstone or four blocks around an empty center for blackstone clusters. One tall yellow bioshroom gives two small mushrooms. Two tall mushrooms together give two yellow dye. [Audit scope and test results](../tests/regions-economy.json)

The new RFTools machine frame resolved the four skipped XNet recipes. Both the Powah casing and XNet recipes could be unlocked in the game. The recipe check used supplied materials and server commands.

## Combined data fixes

The final two-player restart enabled **96 guest packages, 89 server packages and nine world data packs**. The client and server counts include 25 native projects and a local registration companion. These counts include the retained VastStar instance. Fresh installations without it have one fewer package per side.

| Change | Observed result |
| --- | --- |
| [World registrations](world-registrations.md) | All 23 missing-tag errors cleared. The host loaded 143 biomes. Nullscape Crystal Peaks still resolved in the End. |
| [World features](../integrations/features/README.md) | Overweight template-pool and skipped-placement warnings stopped during the repeat checks. The engine still warns about the original mod files. |
| [Powah loot](../integrations/loot/README.md) | All six types of uraninite passed normal and Silk Touch loot checks. The regular ore passed again after a full restart. |

### Performance and restart

After the final restart, both players stayed connected for a [two-minute stationary check](../tests/automation-performance.json). Across 25 samples the median was 20.002 TPS, the highest reported 95th-percentile tick time was 13.92 ms and peak sampled server resident memory was 2,050.9 MiB. Both clients were on the same Windows host. This short check is separate from the [one-hour result for the smaller build](trial-results.md#one-hour-dedicated-test).

All 17 structure queries located targets again. The repeated checks confirmed 46 block, tag or item registrations and two scoreboard objectives. Nine other entries still need manual gameplay checks. The three furnaces retained their output and the regular controller against the cell still held 32,000 FE. [Final package hashes and startup errors](../tests/combined-trial.json) · [Machine evidence](../tests/harvest-world-fixes.json)

## What to watch for

| Area | Observed behavior |
| --- | --- |
| Crafting | Install RFTools Base for XNet. VastStar’s Valor Core requires Vast Adventures materials. The current content selection holds VastStar back. |
| Loot | Use the local world pack for Powah uraninite drops. The nine known Lootr advancements remain unavailable. |
| Art and commands | The engine skipped layered sprites from Farmer’s Delight, Expanded Delight and Things. Powah and XNet info commands showed DimStorage usage during this run. |
| Terrain | Use the registration companion for the five-pack world. Regions Unexplored lacks natural biome placement. [World generation details](../integrations/worldgen/README.md) |

## Reproduce the group

1. [Stage Harvest and both recipe additions](harvest.md). Keep the E2 Papillon Combat pin in this profile. The separate Frontier release tests version 1.1.0.
2. [Add the content group and five world packs](content.md#test-together). Review the rejection list and set the server world name to match.
3. For the automation follow-up, run `python tools/stage-automation.py --source .\trial\native-source --sdk $sdk --apply` on the stopped trial. Review the two new native sources and compile the full set together. Verify using `python tools/check-trial.py .\trial\native-source $clientBuild --automation`.
4. Keep VastStar enabled if an existing world already used it. Horizon refused to open our saved world when we disabled it. New trials omit it.
5. Keep the same game resources on both sides. For the shared executable setup use the verified client executable as the dedicated supervisor’s `engine.path` with the prepared game directory in `engine.resources`. Always use a separate server world. [Feature overlay instructions](../integrations/features/README.md)
6. Before the first start, include the [world registry companion](world-registrations.md), [Powah loot ZIP](../integrations/loot/README.md) and the Harvest [feature ZIP](../integrations/features/README.md) built with `--all-pools`. Only the registration companion belongs on both guests and the server. Both ZIPs belong in the server world’s datapacks folder.
