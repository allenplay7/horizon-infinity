# Workshop checks

[Back to Workshop](combined.md) · [Quest setup](../progression/README.md) · [Known issues](limitations.md)

These checks used a disposable Windows server on Horizon Nightly `0342a42`, Minecraft 26.4.1, with 115 client packages, 104 server packages and 13 world ZIPs. Two non-operator players took turns using the same client installation. Commands supplied test blocks and inventory. Players interacted through the game.

## Personal loot

Both players opened the same dungeon chest. The first player's inventory had room for one more gunpowder. Shift-clicking an eight-item stack moved one, then zero on a second attempt. The second player found a separate stack of four gunpowder and took all four. A hopper below the chest stayed empty at each inspection.

| Player | Gunpowder in inventory | Gunpowder in private chest |
| --- | --- | --- |
| First | 63 → 64 | 8 → 7 |
| Second | 0 → 4 | 4 → 0 |

After a full server restart, both players retained the exact gunpowder counts in the table and the remaining private chest stacks. Each player had their own loot roll. The server reported two owners. An ordinary chest and reopening an existing claim left the personal counter unchanged.

## Frontier quests

Frontier 0.1.1 checks the player's saved claim count. It awards no XP. Existing players can earn milestones for earlier claims. The first player qualified for 1 and 10 on joining after the upgrade. The second started at zero and earned only the first milestone on opening that same chest.

On the updated server we checked the next goals at 24 and 25, 49 and 50, then 99 and 100. Each stayed locked until its exact threshold. At 100 the player had zero levels and zero XP. The two saved advancement files contained five and one completed claim milestones respectively. No operator awarded advancements.

This earlier run used the original archive. Fresh Workshop + Outlands builds [restore all nine Lootr advancements](workshop-full.md#personal-loot). The Expedition milestones cannot tell which kind of container a player opened. Shared Survey stays a manual multiplayer check.

[Check your saved progress](../progression/README.md#check-a-saved-player) · [Test record](../tests/expedition-gameplay.json)

## Textures

Fresh Workshop + Outlands stages move the six texture declarations from shared resources to **infinity-layers.zip** on the client. They keep the original sprite hooks and 56 masks so the client can combine game textures with mod artwork. Leave all three client resource packs enabled. Both recent dedicated starts and the matching client loaded without an atlas error.

![A guest sees salt ore, two gleaming ores, a crate, cinnamon log, stove and bamboo cabinet. Food and tool icons appear in the hotbar.](images/workshop-client-layers.png)

The original build logged six skipped layer sources on the dedicated server because it skips client sprite registration. The client log showed no skipped atlases. All 56 masked PNGs matched their declared checksums. We sampled each atlas in the game. Individual models outside this sample still need review.

![Two gleaming ores, an open crate, a cinnamon log and a stove. The hotbar shows cooked rice, mortar and pestle, cinnamon apples and apple pie.](images/workshop-layers.png)

| Source | Atlases | Checked files | Visible sample |
| --- | --- | ---: | --- |
| Farmer's Delight | Blocks and items | 36 | Stove, cooked rice and apple pie |
| Expanded Delight | Blocks and items | 16 | Cinnamon log, mortar and pestle, cinnamon apples |
| Tom's Simple Storage | Blocks | 2 | Open crate side |
| Things | Blocks | 2 | Gleaming ore in stone and deepslate |

For a fresh full install, use the staged files and one dedicated log that includes a guest login. Change the paths to match your installation. The session check requires a complete startup, active world recipes, a guest login and no server error lines.

```powershell
python tools/check-workshop-atlases.py .\trial\native-source --client-pack .\trial\client\resourcepacks\infinity-layers.zip --client-log .\trial\client\logs\latest.log --server-log .\trial\server\logs\latest.log --session
```

For an older stage with embedded atlas sources, use the command below. The checker flags unexpected skips, changed files and missing sprite diagnostics. It does not inspect gameplay images.

```powershell
python tools/check-workshop-atlases.py PATH_TO_NATIVE_SOURCE --client-log CLIENT_LOG --server-log SERVER_LOG
```

## Cinnamon saplings and XNet blocks

If a **Cinnamon Sapling** looks like a black-and-magenta cube, [update Workshop](workshop-terminal.md#update-workshop) and keep **infinity-layers.zip** enabled. The fix uses Expanded Delight’s own texture on two crossed planes. It changes only the placed block model.

| Before the update | Same sapling after reconnecting |
| --- | --- |
| ![Missing cinnamon sapling model](images/cinnamon-original.png) | ![Cinnamon sapling on the same dirt block](images/cinnamon-patched.png) |

A Survival guest tried both versions on the same local server. The first sapling grew into a cinnamon tree after the guest applied bone meal. The guest also planted a second sapling on dirt. The original client logged a missing `minecraft:builtin/generated` block model. That warning disappeared with the updated pack.

**Keep infinity-xnet.zip enabled.** Fresh installs filter the five incompatible XNet blockstates before loading their replacement models. Existing installs can keep the original pack. It shows the same models and may still log five warnings.

We restarted both sides of the [Workshop recipe trial](late-crafts.md#compact-blocks) after changing only the client resource ZIP. The first connection reached the host before it finished starting. Rejoining from the title screen restored the Valor Core and empty bottle after both processes restarted. This was an offline loopback test with Compact Blocks 0.1.1, 13 world ZIPs and the 119-package client. The XNet warning count dropped from five to zero. Both runs loaded 6,524 block sprite layers. The Storage Delight command and world generation warnings remained.

We placed all five blocks with server commands on a test platform. From left to right, the image shows the upgraded redstone proxy, redstone proxy, antenna dish, antenna and antenna base. This checks their appearance only.

![Five XNet models after filtering the original blockstates](images/workshop-xnet-filtered.png)

[Earlier model check](images/workshop-xnet-models.png)

These graphics checks used the combined 119-package client and 104-package server with 13 world packs. The cinnamon repair can update the layers ZIP without recompiling an up-to-date Workshop build. Keep the XNet ZIP that matches the installation receipt.
