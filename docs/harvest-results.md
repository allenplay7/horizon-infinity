# Harvest multiplayer results

**Optional Windows trial.** Start with [Frontier](frontier.md) if you want the smaller registry release. This trial uses a custom native build and an isolated world on Horizon `0342a42`.

## What worked together

Two players joined the same dedicated loopback server. The first run used **93 enabled packages per guest and 86 on the host**, including 23 native projects. The server enabled five world packs and a local desert compatibility pack. The launcher built one Windows client executable and the dedicated supervisor ran it with graphics and audio off. We verified 25 native libraries against the build receipt. We have no separate server-only build result for this group.

- **Power and storage.** Feed one coal into the second slot of a Starter Furnator. Place a Starter Energy Cable between the Furnator and a Starter Energy Cell. Put a regular Refined Storage controller directly against the cell. It reached **32,000 FE**. A second controller connected to the same cell through another cable stayed unpowered. [Crafting guide](../integrations/energy/README.md)
- **Metal processing.** Separate furnaces each converted one Occultism copper, iron or gold dust into one matching ingot. All three recorded the intended Infinity recipe. [Machine readings](../tests/harvest-machines.json)
- **Exploration.** The server found 17 structures, including one from each of Explorify, Structory, Structory Towers, Towns and Towers and Nullscape. It located Nullscape’s Crystal Peaks in the End. The results establish searchable locations. Block generation, loot and boss encounters need separate checks.

The [registry report](../tests/harvest-registry.json) covers 71 checks. It includes 43 successful item, block or tag lookups, 17 locations, two scoreboard objectives and nine cases requiring manual testing. The checks used a disposable world, operator commands and supplied fuel. For play from an empty inventory, see the earlier [command-free furnace journey](survival-tech.md).

## What to watch for

| Area | Observed behavior |
| --- | --- |
| Crafting | Four XNet recipes need the RFTools machine frame. VastStar’s Valor Core requires Vast Adventures materials. The current content selection holds VastStar back. |
| Loot | Horizon skipped six Powah uraninite loot tables using an unknown silk-touch condition. The nine known Lootr advancements remain unavailable. |
| Art and commands | The engine skipped layered sprites from Farmer’s Delight, Expanded Delight and Things. Powah and XNet info commands showed DimStorage usage during this run. |
| Terrain | Several world-pack tags failed to bind even though individual structure locations resolved. Regions Unexplored lacks natural biome placement. [World generation details](../integrations/worldgen/README.md) |

## Reproduce the group

1. [Stage Harvest and both recipe additions](harvest.md). Keep the E2 Papillon Combat pin in this profile. The separate Frontier release tests version 1.1.0.
2. [Add the content group and five world packs](content.md#test-together). Review the rejection list and set the server world name to match.
3. For the automation follow-up, run `python tools/stage-automation.py --source .\trial\native-source --sdk $sdk --apply` on the stopped trial. Review the two new native sources and compile the full set together. Verify using `python tools/check-trial.py .\trial\native-source $clientBuild --automation`.
4. Keep the same game resources on both sides. For the shared executable setup use the verified client executable as the dedicated supervisor’s `engine.path` with the prepared game directory in `engine.resources`. Always use a separate server world. [Feature overlay instructions](../integrations/features/README.md)
