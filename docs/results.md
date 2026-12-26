# What worked in multiplayer

[Home](../README.md) · [Known issues](limitations.md) · [Test record](../tests/native-network.json)

We ran a Windows dedicated server and two clients on one computer. Both used Minecraft 26.4.1 and Horizon nightly `0342a42`. The [native build](../pack/native.lock.json) combined 15 base mods, three native previews and six original content add-ons. The server ran the seven shared base mods and all nine additions.

## Results after a server restart

| Test | Observed result |
| --- | --- |
| Mekanism power | A coal-fired heat generator powered an enrichment chamber through a cable. Three raw iron became four iron dust in the output barrel. |
| Electric smelting | A separate creative energy cube powered an energized smelter through a cable. The smelter retained two iron ingots. |
| Iron Furnaces Foundry | The furnace pulled two raw copper from the input barrel, burned coal and sent two copper ingots to the lower barrel. |
| Materials | A player crafted a silver ingot from two iron ingots and one gold ingot. Four silver, four glass and an iron furnace produced a silver furnace. It remained in inventory. |
| Lootr | Outside spawn protection, the first player emptied seven occupied slots. The second player still saw eight occupied slots. Both claims remained after restart. |
| Quest rewards | Camp Kit gave five XP. Obtaining an iron furnace gave twelve more. A second torch gave no extra XP. The player retained seventeen XP. |

The first Lootr fixture was inside spawn protection. An ordinary user could not open it. We repeated the interaction outside the protected area after removing the second player's temporary operator status. Nine original Lootr advancement files still fail validation.

## From the furnace to digital storage

A Foundry furnace delivered two iron ingots through a hopper into a chest. An AE2 Import Bus moved both to an empty 1k ME cell. We saved, stopped and restarted the dedicated server, then reconnected both players. The cell retained exactly two ingots. A filtered Export Bus delivered both to a barrel and emptied the cell. [Storage record](../tests/storage.json)

## Recipe lookup and endgame

We used JEI in the inventory to search for the Silver Furnace, Enrichment Chamber, ME Controller and Infinity Core. Each result opened a crafting recipe. This does not establish complete coverage of machine recipes or automatic recipe transfer.

A player crafted two Resonance Relays separately, then combined them with four echo shards, two AE2 engineering processors and a nether star in a crafting table. The Infinity Core survived the restart. Both corresponding quest completions were recorded in the player save. We supplied the ingredients with commands.

## World generation

A loaded-block survey centered at **178, 0, 172** in fresh terrain found fluorite, lead, osmium, tin and uranium within a 48-block radius. Uranium appeared only in deepslate in that sample. This checks placement in one seed. It does not establish balance across seeds or prove the miner can extract each material.

## Scope

We used console commands to place machines, position players and supply ingredients. Players used the actual chest inventories and crafting grids. A complete command-free survival run, large factories, remote play and save migration still need testing. The [fixture tool](../tools/probe-native.py) requires a marked disposable world. Never point it at a real save.
