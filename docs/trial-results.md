# Seven more mods in multiplayer

[Home](../README.md) · [Build guide](trial-build.md) · [Exact versions](../pack/next-trials.json) · [Known issues](limitations.md)

These are optional Windows trials on Horizon `0342a42`. **Experimental 2 stays at 20 mods.** The trial added seven native projects to the existing three, alongside the expansion and six original data packages. The server loaded 28 packages. Both guests loaded 35 each. AutoPickup ran only on the server.

Both players joined, saved and returned after a complete server and client restart. We supplied test items and used a spectator to find the river crossing. These checks cover specific features in one world on one computer.

| Mod | Observed before and after restart |
| --- | --- |
| Occultism | Spirit Fire converted a dropped diamond into a Spirit Attuned Gem. The gem persisted. The Dictionary of Spirits opened before restart. The Janitor ritual was outside this multiplayer trial. Later [Max tests](../registry/max-tab.md#build-a-foliot-circle) confirmed delivery before and after a restart, then with a guest while the summoner stayed offline. |
| Universal Bone Meal | Using one of four bone meal on sand-supported cactus grew the next block. The taller cactus and three remaining bone meal persisted. |
| Easy Magic | An enchanting table retained an iron sword and six lapis through closing, reopening and a server restart. |
| Grind Enchantments | The grindstone transferred Sharpness I from a second sword to a book. The plain sword and enchanted book remained in the player's inventory. |
| Trinkets | Equipping a Mining Glove put it in slot 306. Reopening the equipment screen after restart showed it there again. |
| Things | The glove granted Haste II in Survival before and after restart. Horizon rejected the `things:layers` texture atlas source. Visual coverage remains incomplete. |
| YUNG’s Bridges | A new river chunk generated a wooden crossing. The same survey after restart found all eight block counts unchanged, including 127 oak slabs, 53 oak logs and 36 oak fences. |

## Reproduce the checks

Follow the [trial build guide](trial-build.md). Use a disposable loopback world with TestOne and TestTwo. The [fixture helper](../tools/probe-trial.py) uses the [local server marker](../tools/probe-native.py), replaces two hotbar slots and places a platform and stations around (49, 105, 40). Use it only in a test world. Run it once while both players are connected.

```powershell
python tools/probe-trial.py --dir $serverDirectory --server $serverExecutable
```

Use bone meal on the cactus, equip the glove while facing open sky, and inspect the equipment screen with G. Use separate swords for the enchanting table and grindstone. For bridges, set `YUNGSBRIDGES_LOG=1` before starting the server and explore fresh river terrain. Record the generated template and compare its blocks after reconnecting.

The [test record](../tests/native-trial.json) includes build identities and observations. Longer sessions, full survival progression, visual fidelity and migration from other profiles remain unverified.

## Short performance check

Two stationary clients and a dedicated server shared one Windows laptop. During a minute with 172 loaded chunks, the median was **20.0 TPS** and the highest sampled server memory use was **873 MiB**. The largest reported 95th-percentile tick time was 23 ms. One client averaged 120 FPS over seven seconds at 800 × 540 and render distance 3. These measurements do not predict performance at normal settings or after extended play. [Samples and hardware](../tests/short-performance.json)

Run `python tools/sample-server.py SERVER_EXECUTABLE SERVER_DIRECTORY NEW_REPORT.json --seconds 60` to repeat the server measurement. Use `horizon-ctl bench 7` on the connected client for the frame benchmark.

## Field trial

Three more packages joined the same test world, bringing the totals to **31 on the server and 38 per guest**. Both players rejoined after another shutdown and restart. Two of the three packages were published for Minecraft 26.3. Keep this combination separate from release worlds.

| Package | Result on 26.4.1 |
| --- | --- |
| [Right-Click Crops 2.0.1](https://github.com/AyanoKaito/horizon-right-click-crops) | An empty-hand right click on mature wheat yielded one wheat and replanted at age zero. Both the harvested item and the crop persisted. Other plant families remain untested. |
| [Mo’ Structures 0.1.1](https://github.com/AdLf0208/mostructures) | The server located an air balloon in new terrain. Both surveys found 119 pink wool, 82 lime wool, one furnace and the same seven other block counts. Loot tables remain untested. |
| [Wearable Lanterns 1.0.1-horizon.3](https://github.com/lavoide/horizon-ports/tree/main/trinketlantern) | The lantern equipped in Trinkets slot 310 and stayed there. Emitted light requires Radiant Gear, which was absent. |

Use `python tools/field-trial.py NEW_OVERLAY` to stage the [three pinned packages](../pack/field-trial.json) once. Only use this overlay on the ten-native-project trial with Trinkets installed. Add the three files to each trial profile’s `horizon-mods` and enable their IDs. The overlay is outside the public download.

## Adding mods to an existing world

The same disposable dedicated world ran with 21, then 28, then 31 packages on Horizon `0342a42`. Both players joined on all eight recorded boots. After adding the last three packages, we reopened the original Refined Storage Creative Controller. The enchanting table still held the sword and six lapis, both trinket slots were filled, and Sharpness I remained on the book. The cactus remained two blocks tall. [Upgrade evidence](../tests/additive-upgrade.json)

The [upgrade check](../tools/check-upgrade.py) reads the earlier server logs and revisits those specific blocks and menus. It requires the marked loopback fixture and both players in their test positions. This covers one sequence of additions. It does not establish that removing a mod, upgrading an engine or changing an existing block ID is safe.

## One-hour dedicated test

Two Windows players stayed connected on the 31-package field server for **60 minutes**. The [121 samples](../tests/endurance-60m.json) show 172 loaded chunks throughout. Both players stayed in place and finished at full health. Median TPS was 20.000, the lowest reading was 19.993 and the highest reported 95th-percentile tick time was 4.126 ms. Server resident memory started at 961.0 MiB, peaked at the same value and finished at 950.7 MiB.

The ten known startup errors and six warnings preceded the measurement. No additional warning or error appeared in the server log during sampling. This covers idle stability on loopback. Exploring, fighting, active factories, larger player counts and longer sessions still need measurement. The [sampler](../tools/sample-server.py) checks the engine process, player count and pause state at each reading.
