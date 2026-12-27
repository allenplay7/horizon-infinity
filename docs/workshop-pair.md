# Two players on Workshop

[Setup](workshop-full.md) · [Mod list](workshop-coverage.md) · [Recorded slots and counts](../tests/workshop-pair.json)

**Put items in your inventory before disconnecting.** In our test, a stack held on the cursor dropped into the world when the player left. The other player picked it up. This happened with both an EnderStorage chest and a vanilla chest. Closing the EnderStorage menu first with room in the inventory returned the stack to the owner. All 37 shards survived reconnect. [Full Outlands tests](outlands-multiplayer.md#before-disconnecting) also exposed ingredients in open crafting grids.

Two non-operator Survival guests joined the same Windows loopback server with [Outlands and Workshop](workshop-full.md). We used 119 client packages, 104 server packages, 13 world ZIPs and the revised Lootr build. An operator supplied the test area, chests and materials. The guests used separate clients, control sockets and map data.

Using handhelds? [Two wireless grids kept separate recipes through reconnect](workshop-wireless.md#share-a-wireless-network-with-a-friend).

Sharing an ME cell? [Two guests crafted from the same stock](workshop-terminal.md#two-players-sharing-one-cell). Use the up arrow to return spare ingredients after a craft.

For XNet transfers between the Overworld and Nether, [check the DimStorage repair](workshop-dimensional.md) first.

## Full inventories and lost connections

**Clear the crafting grid and put away the cursor stack before leaving.** One free slot can save one of two different stacks on a normal close. It did not protect either stack when the client process ended. A hopper or another player can take the items before you return.

We tested two Survival guests on a local Windows Workshop server with AE2 +infinity.4. The guest held 64 cobblestone on the cursor and 64 sandstone in the personal crafting grid. All other occupied inventory slots contained full stacks of granite. The observer stayed outside pickup range. [Test record](../tests/workshop-overflow.json)

| Action | Free slots | Returned to player | Seen on the floor |
| --- | --- | --- | --- |
| Close the inventory | 1 | 64 cobblestone | 64 sandstone |
| End the client process | 1 | None | Both stacks |
| End the client process | 0 | None | Both stacks |

We supplied the blocks and used a glass enclosure over four locked hoppers. The host removed the disconnected player while the observer stayed online. With no free slots, we unlocked the hoppers briefly, locked them again and stopped the server. One hopper held 61 cobblestone and all 64 sandstone. Its barrel held three cobblestone. The same counts appeared in the stopped world and after restart. The returning guest had all 36 granite stacks, an empty cursor and an empty grid.

We ran the drains at up to 60 ticks per second and restored 20 afterward. Each disconnect trial finished with 64 of each item in its own barrel. That verifies the counts inside the enclosure. Dropped items in an ordinary world remain exposed. The restarted server logged one 47-tick delay as the first guest joined. A client started before the server was ready needed a second connection attempt.

## Shared EnderStorage

The players opened two different chests on the same public **cyan / purple / orange** frequency. A deposit through either chest appeared in the other open menu. Both players then tried to take the same stack of 37 amethyst shards.

| Connection order | Attempts | Amber got 37 | Violet got 37 | Lost or doubled stacks |
| --- | ---: | ---: | ---: | ---: |
| Amber first | 8 | 8 | 0 | 0 |
| Violet first, after restart | 8 | 1 | 7 | 0 |

After every withdrawal, we checked both menus, both server inventories and both chest records. Exactly one guest held 37 and the other held zero. Both mirrors emptied. We put the stack back between attempts. The 37 shards in the two chests at restart represented **one shared stack**.

The clients issued shift-clicks concurrently. We did not measure which server tick processed each click. The results say nothing about fairness, larger groups, cross-dimension access or private frequencies.

## Personal Lootr chest

Both players opened the same fresh dungeon chest at once. Amber saw eight occupied slots. Violet saw eleven. Amber took golden horse armor while Violet's menu stayed open. Violet's slots remained unchanged.

Both players took their Farmer’s Delight tomato seeds, two for Amber and three for Violet. Reopening the chest and restarting the server preserved all remaining slots. Each player's Lootr statistic stayed at one. Here are their views of the same chest after restart.

| Amber | Violet |
| --- | --- |
| [![Six remaining stacks and the withdrawn armor and seeds](images/workshop-loot-client.png)](images/workshop-loot-client.png) | [![Ten remaining stacks and the withdrawn seeds](images/workshop-loot-east.png)](images/workshop-loot-east.png) |

We moved those three withdrawn stacks to separate barrels before continuing the storage tests. The closed save matched both menus, barrels, personal claim owners and statistics. Both server sessions logged zero errors, with 56 and 53 warnings respectively. This was a short local test. Internet latency, unexpected crashes and a full Survival playthrough remain untested.

## Repeat the checks

Use a disposable server with two non-operator guests and clear space in a loaded chunk. Our guests used the local test names `pairamber` and `pairviolet`. Keep normal authentication on for real servers.

1. Put two EnderStorage chests on the same public frequency. Confirm different block UIDs, empty inventories and no items on either cursor. Open both menus before depositing 37 shards.
2. Shift-click the shared stack from both clients together. Check both player inventories and both mirrors on the server. Return the stack and repeat eight times. Leave it in shared storage.
3. Prepare an unopened dungeon chest. We used these console commands with air above the chest.

```text
setblock 295 206 292 minecraft:chest[facing=south,type=single]{LootTable:"minecraft:chests/simple_dungeon",LootTableSeed:41L} keep
lootr prepare 295 206 292
lootr status 295 206 292
```

4. Open the chest from both clients, compare occupied slots and take items. Check the untouched menu after the other player withdraws. Reopen both. Use `lootr openers 295 206 292` to confirm two owners.
5. Close both menus and save. Restart the server, reverse the join order and check each personal inventory and the shared stack. Repeat the eight shared withdrawals.
6. For a disconnect test, use expendable materials. In separate trials, disconnect with a stack on the cursor and after closing the menu. Count items on the ground as well as both inventories and chest contents.

The [save checker](../integrations/materials/check_workshop_pair.py) targets this specific offline test world and its recorded final inventory. It reads the two claims, player saves, statistics, barrels, chests and dropped items in chunk 18,18. It cannot replay the simultaneous clicks. The matching locations were EnderStorage at (293,206,297) and (297,206,297), barrels at (292,206,295) and (298,206,295), and a vanilla chest at (295,206,298).

```text
python integrations/materials/check_workshop_pair.py CLOSED_TEST_WORLD
```
