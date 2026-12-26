# Two players on Outlands

[Install or host](setup.md) · [Per-mod results](outlands-checks.md) · [Raw measurements](../tests/outlands-pair.json)

**Play with people you trust.** A map claim did not stop a visitor from taking items or changing blocks. An axe aimed at a zombie also hit a nearby player. For co-op play, [disable player damage](#protect-teammates) or leave room around nearby players.

## Powered storage on ten ZIPs

Two non-operator guests shared a Grid, 64k disk and Importer on a Windows loopback server. A [coal-fired Miner](outlands-power.md) powered the regular Controller. We used the default WASM viewer, supplied materials and a disposable world.

| Check | Server result |
| --- | --- |
| Before enabling the Core pair | Both guests tried to take one shell in 12 rounds. Each time exactly one player got it. We then ran the Miner with the Grid open, withdrew and returned crystals, and saved four crystals and one shell. |
| With the Core pair | All five items survived the restart. The guests [crafted and shared a Core](outlands-core.md). They tried to withdraw it together eight times, stored it on the disk, restarted and repeated eight more times. |
| After restart | Both guests loaded all 5,588 recipes and joined Chunk Map. The player totals stayed at 110 and 50 XP through all 16 withdrawals. The first guest later completed all 15 milestones. |

We counted items in both inventories and on the disk after each contested withdrawal. The same player won every contested round, so this checks item counts only. The second player withdrew the Core alone. Clicks came from two control sockets and may have landed on different ticks. [Test record](../tests/outlands-core.json)

## Block details after a disconnect

**If chest contents disappear from the tooltip**, check that GearBox WAILA is on. Its default toggle is **K**. Have the host check the server log with this command from the project folder.

```powershell
python tools/check-session.py "PATH_TO_SERVER/logs/latest.log" --kind trap
```

One server logged a WAILA callback failure with `Missing("host")` between two guests leaving. Horizon stopped the mod group. The log does not identify which player sent the request. Save and restart the server if the group stopped. Toggling the panel on the client cannot restart a failed server group.

**A precaution we tested** was to press **K** to hide the panel, wait one second and then leave. After a server restart, both guests could see 11 emeralds in the same chest. When one guest left this way and the host changed the count to 23, the remaining guest saw 23. The clients and server logged no traps on that retest. This one run cannot establish that the toggle prevents every fault.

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

### Seven axe swings

On two non-operator guests, we tested a new iron axe for each swing. We reset both players to 20 health, disabled natural regeneration and checked health on the server. The crosshair pointed at a stationary zombie 2.1 blocks ahead. The other guest stood 1.3 blocks to the side and 1.8 blocks ahead. For direct hits, the guest took the zombie's place.

| Rules | Guest after hitting the zombie | Zombie health | Axe wear | Guest after a direct hit |
| --- | ---: | ---: | ---: | ---: |
| PvP on, separate players | 11 | 11.144 | 4 | 11 |
| PvP on, shared team with friendly fire off | 20 | 11.144 | 2 | 20 |
| PvP off, no team | 20 | 11.144 | 2 | 20 |

The unprotected side hit repeated after both protected cases. Protected direct hits used zero durability. The server remembered PvP off, both team members and friendly fire off after a restart. We then restored the original test settings. These checks cover iron axe attacks in this setup. Other weapons, projectiles, explosions and environmental damage need separate tests. [Seven server measurements](../tests/outlands-coop.json)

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
