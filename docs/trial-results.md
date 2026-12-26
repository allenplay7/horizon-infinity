# Seven more mods in multiplayer

[Home](../README.md) · [Build guide](trial-build.md) · [Exact versions](../pack/next-trials.json) · [Known issues](limitations.md)

These are optional Windows trials on Horizon `0342a42`. **Experimental 2 stays at 20 mods.** The trial added seven native projects to the existing three, alongside the expansion and six original data packages. The server loaded 28 packages. Both guests loaded 35 each. AutoPickup ran only on the server.

Both players joined, saved and returned after a complete server and client restart. We supplied test items and used a spectator to find the river crossing. These checks cover specific features in one world on one computer.

| Mod | Observed before and after restart |
| --- | --- |
| Occultism | Spirit Fire converted a dropped diamond into a Spirit Attuned Gem. The gem persisted. The Dictionary of Spirits opened before restart. The [Janitor ritual](quests.html) still needs a playthrough. |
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
