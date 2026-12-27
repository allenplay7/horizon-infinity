# Two players on Outlands

[Install or host](setup.md) · [Per-mod results](outlands-checks.md) · [Raw measurements](../tests/outlands-pair.json)

**Play with people you trust.** A map claim did not stop a visitor from taking items or changing blocks. An axe aimed at a zombie also hit a nearby player. For co-op play, [disable player damage](#protect-teammates) or leave room around nearby players.

## Check the host and clients before joining

Stop the host and clients. From the extracted source folder, give the checker the paths to their full Outlands profiles. Each folder should contain `horizon-mods`. Use one `--client` per guest.

```powershell
python tools/check-outlands-pair.py --server .\Server --client .\West --client .\East --defaults
```

The checker works offline and makes no changes. It checks each installation first, then compares shared mod IDs, versions and full file hashes plus the names and hashes of the world pack ZIPs. Client-only mods are excluded from the comparison. Matching filenames alone missed a real difference between registry AE2 and the terminal patch in our test. The check failed on that pair and passed after we applied the patch on both sides.

The default world folder is `InfinityOutlandsPlus`. Set `--world` for a different name or `--client-world` for a different folder on the clients. If the clients use different names, repeat `--client-world` once per guest in the same order as `--client`. Omit `--defaults` for other reviewed setups, including the [Compact Blocks 0.1.1 trial](compression.md#check-an-existing-installation). With native JEI on every profile, replace `--defaults` with `--native-jei` to compare the parked WASM viewers and shared files. Also run the [separate viewer check](outlands-viewer.md) to verify the native build. A match does not verify settings, runtime behavior or network quality.

## Taking a portal with a friend

In [full Outlands on Windows](../tests/outlands-travel.json), two Survival guests walked through the camp portal, mined quartz and collected blaze rods from a fortress spawner. Each earned **Nether Samples** independently. One player returned through the portal. Both closed their menus and disconnected before we stopped the server.

| After restart | Fortress player | Camp player |
| --- | --- | --- |
| Stored samples | 1 quartz and 2 rods | 1 quartz and 1 rod |
| Occupied inventory slots | 16 | 8 |
| Total XP | 37 | 39 |
| Block tooltip | Spawner, showing Blaze | Nether Portal |

Both inventories matched slot by slot, including tool damage. Both players kept their exact positions, dimensions, health and XP. The fortress player then walked through the same portal to reunite with the other player. The host fell about two seconds behind as the guests rejoined.

This was an assisted loopback test with the [AE2 controls trial](outlands-terminal.md#try-job-specific-controls). We supplied gear and protective effects, teleported within each dimension and moved nearby spawned blazes into reach. Combat ran at a target of 48 ticks per second. The players gathered both ingredients in-game.

### Collecting dragon’s breath together

**Use a glass bottle while the dragon is perched and breathing onto the ground.** Collect some before finishing the fight. A similar-looking cloud after a fireball impact left our bottle unchanged. On this build [direct breath](https://github.com/horizon-rust/horizon/blob/0342a42/crates/horizon-client/src/game/mobs/dragon.rs#L3303-L3316) lasts up to 200 ticks. The [600-tick impact cloud](https://github.com/horizon-rust/horizon/blob/0342a42/crates/horizon-client/src/game/mobs/dragon.rs#L3923-L3938) lacks the flag required by the [bottle check](https://github.com/horizon-rust/horizon/blob/0342a42/crates/horizon-client/src/game/items/potions.rs#L943-L961). Each successful fill shrank the cloud radius from 5 to 4.5.

On seed 1 the two players shared a stronghold at `-1115, 13, 912`. One filled the 12 frames with supplied Eyes. Both saw nine portal blocks, walked in and arrived on the obsidian platform at `100, 49, 0`. Each collected one bottle of breath. One guest needed one shulker kill and the other needed two. Both collected a shell and earned **End Expedition**. After a host restart at the city, both players kept their precise positions, all inventory slots and 67 and 74 XP respectively.

We used teleports to the portal room, the clouds and the city, supplied bottles, protective effects, Strength and Looting III. We temporarily increased the tick target to 40–50. The two successful fills and the city trial ran at 20. The dragon was alive at the city restart. [End trip results](../tests/outlands-end-trip.json)

### Returning after the dragon fight

Both guests came back from the city and defeated the same dragon. We supplied bows and arrows, used Strength and resistance, and teleported between pillars and to the center. One player shot the eight exposed crystals. The other opened both cages with an iron pickaxe. We verified the two remaining crystals disappeared on the server after close-range attacks. The control tool reported misses for those swings. We waited for landings at up to 54 ticks per second and fought with swords at 20.

- Both players saw the credits on their first exit. They gained 7,200 and 4,800 XP, including one 960 XP orb collected separately. Only the player who finished the dragon earned the dragon kill advancement.
- After restarting, both players kept their inventory slots, tool damage and total XP. The same stronghold portal sent them to the End again. The dragon stayed gone. This time both returned directly to the Overworld.
- Both closed saves contained 20 active exit blocks, one egg above the center and a gateway at `-1, 75, 96`. The city trip used teleports. We tested the [gateway separately](#using-an-end-gateway).

Across the four host sessions both guests completed all eight recipe loads, each with 5,588 entries. The slowest host read took 75 ms. No mod group stopped. This test used two local clients on the same Windows computer. Authenticated play across separate computers still needs a test.

### Using an End gateway

**Crawl through one player at a time.** A pearl can stall if nobody is at the other end. If you already threw one, stay put and ask a teammate to crawl through. When the destination loads, the first pearl can still teleport you. Avoid throwing more.

1. Bring building blocks and two wooden trapdoors. Build a guarded platform to one side of the bedrock structure. Make its floor level with the bedrock just below the gateway.
2. Stand two blocks from the center, facing the one-block opening. Set an open wooden trapdoor behind your head, hinged in the lower half of the block above your feet. The [Workshop guide](workshop-end.md#get-through-an-end-gateway) shows another placement against bedrock. Close it to start crawling.
3. Tap forward into the opening. Stop moving as you arrive and give the next player room. Save the other trapdoor for the return.

[Two guests on full Outlands](../tests/outlands-gateways.json) used the link between `-1, 75, 96` and `-5, 142, 1168`. A pearl worked immediately with a teammate waiting at the exit. Three throws toward an empty destination stalled. We temporarily loaded the destination chunks for the first one. For the other two the teammate crawled through, once in each direction. Both times the waiting player arrived too.

The links, both inventories and XP survived a host restart with one player at each end. The crawling player shifted about 0.37 blocks within the same block. We supplied pearls, used Resistance and positioned guests on test platforms with commands. The last two returns used short forward taps without effects. Both guests had full health. This workaround was tested on the pinned Windows nightly with the AE2 controls trial.

## Shared crafting

[Two guests paused and resumed an AE2 order across restart](outlands-terminal.md#shared-crafting-and-blocked-returns). Use the same AE2 build on both clients and the host. If the CPU still shows items after cancellation, restore a writable cell and wait for the returns. For job-specific buttons and recipe changes during play, see the [optional full Outlands trial](outlands-terminal.md#try-job-specific-controls).

## Check both guests in one run

**[32 paired rounds](../tests/outlands-rejoins.json) passed on Windows loopback.** Both guests used full Outlands with the optional AE2 patch. Across 64 reconnects, the chest and barrel tooltips matched, each player kept their items and each JEI index contained 5,588 recipes. Host reads took 35–45 ms. The server logged one 42-tick delay before the first player joined. Both guests were stationary for this check. It does not measure remote latency or exploration performance.

A second run filled all 36 inventory and hotbar slots on both guests, then equipped each with an iron helmet and shield. In [16 more paired rounds](../tests/outlands-full-rejoins.json) on the AE2 controls trial, both players kept every stack in its slot. Their Looting III swords still showed 7 and 24 damage, and XP stayed at 7,267 and 4,874. All 32 recipe loads contained 5,588 entries. Host reads took 34 to 45 ms.

Use this only on a disposable loopback host with the two named guests and their private control sockets. Have the first guest look at a chest containing one stack of emeralds, the second at a barrel containing one stack of diamonds. Stay still, close all menus and clear both cursors. Give each player a different inventory. Use separate unrotated client logs containing the initial WAILA replies. Run the following from the repository with your own test paths.

```powershell
python tools/test-waila-reconnect.py $game $server --chest West $westSocket $westLog --barrel East $eastSocket $eastLog --rounds 20 --jei-report .\rejoins.json
```

Both clients stay open. Each round reconnects both guests and checks both tooltips. It compares all 41 slots per guest, including armor, offhand, damage and item components. It also checks the held stack against the current selection and totals against the slot contents. The optional report requires exactly one complete WASM JEI index per guest per round in full Outlands. It writes counts and timings to a new file. Omit `--jei-report` to run just the tooltip and inventory checks on other compatible setups. A simultaneous reload interrupts the measurement.

## Before disconnecting

**Close the crafting screen and check that everything returned to your inventory.** Put away the cursor stack and every ingredient first. If space is tight, check nearby hoppers as well as the floor. Disconnecting with the menu open can drop items at your feet. Anyone nearby can pick them up. After a connection failure, have a teammate check the floor where you left.

We closed a 2x2 inventory screen with 64 cobblestone on the cursor and 64 sandstone in the grid. Server commands filled spare slots with other materials while the screen was open.

| Space before closing | Result |
| --- | --- |
| Two empty slots | Both stacks returned. |
| One empty slot | The cursor stack returned. The other guest [picked up all 64 sandstone](../tests/outlands-full-rejoins.json). In another trial, a hopper collected it instead. |
| No empty slots | Hoppers collected both stacks. |

With the earlier hopper collection included, the [stopped server save](../tests/outlands-overflow.json) held 121 items in hoppers and 71 in barrels. After restart the barrels held 128 sandstone and 64 cobblestone. We used a target of up to 60 ticks per second during transfers. The players recovered every item and matched their original inventories and XP after we removed the test supplies.

We tested [two Survival guests](../tests/jei-pair.json) standing one block apart on a disposable full Outlands server. Guest A had nine cobblestone and guest B had 18. A barrel let us split the same 27 items again between tests.

| Action | What happened |
| --- | --- |
| Both guests disconnected with nine items each in their crafting tables | On rejoin, A had 15 and B had nine. Three more were on the ground. A picked those up and finished with 18. |
| One guest left with nine items in a manually filled table, a 2×2 grid or on the cursor | In each of the three tests the other guest picked up all nine. The returning guest had none. |
| Both closed filled tables, checked their inventories and then disconnected | All five paired reconnects preserved nine and 18 respectively. Closing the 2×2 grid and the other player's cursor stack also worked. |
| The host stopped normally while one guest still had a filled table | The guest got the inputs back. The other player kept a compressed block. Unpacking it restored the original nine and 18. |

Horizon nightly `0342a42` handles [guest disconnection](https://github.com/horizon-rust/horizon/blob/0342a42bd8279d6d5ba4b06ef6f3271b797f5667/crates/horizon-client/src/game/network/lan_actions/menus.rs#L549-L591) separately from [closing a crafting table](https://github.com/horizon-rust/horizon/blob/0342a42bd8279d6d5ba4b06ef6f3271b797f5667/crates/horizon-client/src/game/network/lan_crafting.rs#L1939-L2005). The [paired reconnect tool](../tools/test-waila-reconnect.py) now refuses open menus and occupied cursors, and checks slots per player each round. It cannot protect a player who loses their connection.

## Powered storage on ten ZIPs

Two non-operator guests shared a Grid, 64k disk and Importer on a Windows loopback server. A [coal-fired Miner](outlands-power.md) powered the regular Controller. We used the default WASM viewer, supplied materials and a disposable world.

| Check | Server result |
| --- | --- |
| Before enabling the Core pair | Both guests tried to take one shell in 12 rounds. Each time exactly one player got it. We then ran the Miner with the Grid open, withdrew and returned crystals, and saved four crystals and one shell. |
| With the Core pair | All five items survived the restart. The guests [crafted and shared a Core](outlands-core.md). They tried to withdraw it together eight times, stored it on the disk, restarted and repeated eight more times. |
| After restart | Both guests loaded all 5,588 recipes and joined Chunk Map. The player totals stayed at 110 and 50 XP through all 16 withdrawals. The first guest later completed all 15 milestones. |

We counted items in both inventories and on the disk after each contested withdrawal. The same player won every contested round, so this checks item counts only. The second player withdrew the Core alone. Clicks came from two control sockets and may have landed on different ticks. [Test record](../tests/outlands-core.json)

## Block details after a disconnect

**Fresh full Outlands installs include GearBox WAILA `0.1.2+infinity.1` on both sides.** Leave the tooltip on when you exit. The [pack patch](../integrations/waila/README.md) saves the latest target for each player and answers on the next available server player tick. This can add a tick of delay.

| Windows loopback test | Result |
| --- | --- |
| Original registry build | One guest rejoined 20 times. With two guests the second paired disconnect stopped the WAILA group. A guest then failed to rejoin. |
| Full installer | Both guests rejoined together 30 times, then another 10 times after a Nether round trip. All 80 rejoined sessions received the correct item type from their own target. Neither client nor the server logged a mod trap. |
| Live changes | A chest updated from 11 to 23 emeralds. A locked barrel hid its contents. After unlocking and returning from the Nether, the guest saw seven diamonds. The count changed to 17 after the other guest quit. The panel also showed zombie health. |

Across this session the server logged `NotNegotiated` for one tooltip reply and 16 Chunk Map tiles. One tile and the tooltip warning appeared between the same two departures. Both guests got fresh details after reconnecting. This test used local clients and does not measure internet latency or larger groups. [Test record](../tests/waila-replies.json)

**If a tooltip is missing**, press **K** to check whether it is enabled. If a guest sees a failed payload handler, have the host scan the server log from the project folder.

```powershell
python tools/check-session.py "PATH_TO_SERVER/logs/latest.log" --kind trap
```

Save and restart the server if the group stopped. Toggling the panel cannot restart a failed server group. Use matching pack versions. The `--stock-waila` comparison option brings back the original behavior.

<details>
<summary>What the server log and Horizon API tell us</summary>

On Horizon `0342a42`, the first guest disconnected, the server logged a failed `gearbox_waila:request` with `Missing("host")`, then the second guest left. The [payload handler](https://github.com/horizon-rust/horizon/blob/0342a42bd8279d6d5ba4b06ef6f3271b797f5667/crates/horizon-client/src/game/modding/payload_transport.rs#L392-L399) can report a disconnected host if the connection closes. The [WASM bridge](https://github.com/horizon-rust/horizon/blob/0342a42bd8279d6d5ba4b06ef6f3271b797f5667/crates/horizon-mod-api-gen/src/wire/host.rs#L143-L161) can turn an unavailable host into a missing-host error. This makes an in-flight request a possible explanation. The log alone cannot prove the cause or identify the sender.

</details>

## Earlier nine-ZIP tests

Two non-operator guests joined the same disposable Windows server over loopback. This run used Minecraft 26.4.1, Horizon `0342a42`, all nine world ZIPs, the local registration companion and all three client extras. Both guests and the server used the [native JEI option](outlands-viewer.md). The [current installer](outlands.md#recipe-viewer) includes a fix for the registry viewer. The tests used commands and supplied items.

## Protect teammates

For a co-op world, run this as an operator in game. Omit the leading slash in the server console. Check the original value first. The second command disables PvP for everyone in this world.

```text
/gamerule minecraft:pvp
/gamerule minecraft:pvp false
```

If the original value was true, restore it with `/gamerule minecraft:pvp true`. This leaves chest and building permissions unchanged.

**For a single team** keep PvP on and disable friendly fire for that team. Here is an example for a fresh team on a private server where everyone online should join. Check `/team list` before using it. Joining a new team replaces a player's previous membership. Use a player's name in place of `@a` to add just that player. New arrivals need to join too.

```text
/team add Friends
/team modify Friends friendlyFire false
/team join Friends @a
/team list Friends
```

Use `/team remove Friends` to remove the example team. Restore any previous memberships separately.

### Check the saved PvP rule

Stop the host cleanly first. From the pack source directory, run the [read-only checker](../tools/check-pvp.py) on the world directory that contains `level.dat`. For example, use this for a full Outlands server.

```powershell
python tools/check-pvp.py .\Server\InfinityOutlandsPlus
```

| Exit code | Meaning |
| --- | --- |
| 0 | The save explicitly disables global PvP. |
| 1 | The save explicitly enables global PvP. |
| 2 | The checker could not verify the rule. Check it in game before inviting players. The pinned build defaults to PvP on. |

On a private Outlands server the checker reported enabled, then disabled after we changed the rule and stopped the server. The server still reported disabled on restart. After we restored the original value and stopped again, the checker reported enabled. Both checks left the file hash and modification time unchanged.

This reads only the global rule in Horizon `0342a42` saves. It cannot verify a running server, team settings, container permissions or protection from explosives. Chunk Map claims do not secure shared storage.

### Seven axe swings

On two non-operator guests, we tested a new iron axe for each swing. We reset both players to 20 health, disabled natural regeneration and checked health on the server. The crosshair pointed at a stationary zombie 2.1 blocks ahead. The other guest stood 1.3 blocks to the side and 1.8 blocks ahead. For direct hits, the guest took the zombie's place.

| Rules | Guest after hitting the zombie | Zombie health | Axe wear | Guest after a direct hit |
| --- | ---: | ---: | ---: | ---: |
| PvP on, separate players | 11 | 11.144 | 4 | 11 |
| PvP on, shared team with friendly fire off | 20 | 11.144 | 2 | 20 |
| PvP off, no team | 20 | 11.144 | 2 | 20 |

The unprotected side hit repeated after both protected cases. Protected direct hits used zero durability. The server remembered PvP off, both team members and friendly fire off after a restart. We then restored the original test settings. These checks cover iron axe attacks in this setup. Other weapons, projectiles, explosions and environmental damage need separate tests. [Seven server measurements](../tests/outlands-coop.json)

**Workshop with Outlands.** Two Survival guests repeated the seven swings using Papillon Combat 1.0.0 on the repaired Core server. Server health and axe wear matched every entry above, including the repeat after re-enabling PvP. The client sometimes showed the guest's previous health after healing, so use the server's health reading when testing. We removed the test team and restored PvP, regeneration and the original difficulty.

## What persisted

| Check | Result |
| --- | --- |
| Claim ownership | A claimed chunk 5,4. B could not remove it [even after restarting](images/outlands-claim.png). A released it, then B claimed and released it. |
| Access inside the claim | B took and returned five gold ingots from A’s claimed chunk. B also placed and broke oak planks there. Treat claims as map markers for ownership. |
| Shared Refined Storage | Both players opened one Grid backed by a 1k disk and a Creative Controller. In 24 trials they tried to shift-click the same single nautilus shell. Each time A received one shell, B received none and the disk ended empty. |
| Server restart | B could withdraw the shell alone and put it back. After restarting, [both Grids showed one](images/outlands-pair-grid.png). B took it again. The server confirmed B had one, A had none and the disk was empty. |

Each trial checked the disk and both inventories. We sent the clicks together from two control sockets. Delivery on the same server tick was not guaranteed. Neither guest tested a normally powered network under load.

## Combat and the HUD

With Papillon Combat Animations 1.1.0 installed, A aimed a charged iron axe at a stationary zombie. B stood off the crosshair, 1.3 blocks to one side and 1.8 blocks forward from A. The [other guest saw the swing](images/outlands-pair-swing.png). We repeated the same positions with and without a three-block-high stone column between the players.

| Line of sight to B | Zombie health | B’s health | Axe durability spent |
| --- | --- | --- | --- |
| Open | 20 → 11.144 | 20 → 11 | 4 |
| Blocked | 11.144 → 2.288 | 20 → 20 | 2 |
| Open again | 20 → 11.144 | 20 → 11 | 4 |

These observations describe this combination of mods. We did not isolate the combat mod against a vanilla control.

A lethal hit consumed the offhand totem and left one in the hotbar. After reconnecting with the revised layout the counter showed one beside the minimap. Two effect icons fit in the upper right. The block tooltip cleared the two player rows. Ping numbers are still close to the signal bars. Other resolutions and longer player lists remain untested.

![Two guests in the player list above the Factory Block tooltip, with a totem beside the map and two active effects](images/outlands-pair-hud.png)

## Five minutes with two guests

The dedicated server reported two players on all 61 samples at five-second intervals. Median TPS was **20.001** with a range of 19.862–20.031. The highest sampled rolling 95th-percentile tick time was 22.572 ms. Individual ticks can be longer. Sampled server memory rose from 1,055.8 to 1,332.4 MiB and peaked at 1,356.9 MiB while loading terrain. This short run cannot establish long-term memory behavior.

Both clients ran on the same RTX 4060 Laptop GPU at 960 × 600 with VSync, a 120 FPS cap and render distance 4. Server view and simulation distance were 3. Each row covers a simultaneous 15-second window.

| Activity | A average FPS | A 1% low | B average FPS | B 1% low |
| --- | ---: | ---: | ---: | ---: |
| Still | 119.97 | 110.94 | 119.99 | 111.44 |
| Three spectator teleports each | 119.32 | 78.51 | 119.52 | 86.79 |

The cap limits what averages can tell us. The lower frame rates during travel show the cost of loading terrain. Separately, one guest visited a Nether trial spawner while the other explored the End. Both returned to the Overworld. Internet latency and larger groups remain untested.

To repeat the sampling step, join with exactly two guests, then run the following with the server executable, server directory and a new report path.

```powershell
python tools/sample-server.py PATH_TO_SERVER_EXE SERVER_DIRECTORY report.json --players 2 --seconds 300 --interval 5
```

The sampler omits player names and stops if the server pauses, restarts or reports a different player count.
