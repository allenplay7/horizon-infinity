# Do solo and server ores match?

**Yes, in the areas we checked.** On Windows, [Outlands with Workshop](workshop-full.md) generated the same ore IDs at the same 99,460 positions in two fresh worlds on seed **4242**. Biome IDs matched at all 12,845,056 sampled positions. The test covered seven vanilla biomes and 147 pairs of chunks across three dimensions.

| Dimension | Ore blocks per world | Silent’s Gems families found | Other block differences | After solo revisit |
| --- | ---: | ---: | ---: | ---: |
| Overworld | 84,211 | 11 of 11 | 212 | 91 |
| Nether | 12,377 | 8 of 8 | 1,488 | 909 |
| End | 2,872 | 9 of 9 | 63 | 0 |

We kept the dedicated save fixed and revisited all three sites in solo. All differences involved vanilla blocks. Most remaining changes were warped nylium versus netherrack and air versus lava. Bedrock and torches near the End exit appeared on both sides after visiting. Play time and tick counts differed. We did not isolate a cause for every change.

**Ore balance is still open.** Both Mekanism and Vast Ores generate versions of several metals. The sample contained 11,915 Mekanism and 32,939 Vast Ores blocks. [ATM10 settings](../integrations/materials/README.md#atm10-ore-settings) cover specific generators. These counts cannot establish ATM10-wide abundance or a shared processing route.

## What the log means

- **142 biomes differ at login.** Horizon [sends a reduced biome record](https://github.com/horizon-rust/horizon/blob/0342a42bd8279d6d5ba4b06ef6f3271b797f5667/crates/horizon-client/src/lan/data.rs#L789-L820) without features and carvers. The client [compares it to local files](https://github.com/horizon-rust/horizon/blob/0342a42bd8279d6d5ba4b06ef6f3271b797f5667/crates/horizon-client/src/lan/data.rs#L82-L105) and loads the differences. This message alone cannot tell you how many biomes are missing. We did not check every biome's client colors, particles or sound.
- **28 unread Silent’s Gems entries.** Keep `zzz_infinity_features.zip` enabled. It supplies all 28 ore definitions at the path Horizon reads. We found a target block from each definition in each save, including 6,466 Silent’s Gems ore blocks per world. This checks generation. [Outlands mining](outlands-mining.md) separately covers drops from three gems.
- **Regions Unexplored.** The `base_octave` warning refers to the original mod files. The bundled `zzz_infinity_features.zip` supplies converted versions of both legacy noise files. The port still lacks [natural region placement](../integrations/worldgen/README.md). None of the seven sampled biomes were Regions biomes. This run logged a missing Blue Crystalite model. [Fresh Workshop builds now include a fallback](workshop-reactor.md#blue-crystalite).

## Repeat the check

Use two fresh disposable Workshop worlds with seed 4242, the same native build and all 13 world ZIPs enabled before generation. Run these commands in both worlds with cheats or server console access.

```text
execute in minecraft:overworld run forceload add 48 544 159 655
execute in minecraft:the_nether run forceload add -656 912 -545 1023
execute in minecraft:the_end run forceload add -48 -48 63 63
```

A spectator on the dedicated server checked each ore through the joined client. We also checked each block after reopening solo.

| Dimension | Block position (X, Y, Z) | Ore | Server biome |
| --- | --- | --- | --- |
| Overworld | 79, −47, 545 | Deepslate ruby | Deep dark |
| Nether | −626, 59, 912 | Nether moldavite | Warped forest |
| End | −42, 43, −33 | End garnet | The End |

Close both worlds completely. Run from the repository root with paths to the world folders.

```text
python integrations/materials/compare_workshop.py SOLO_WORLD SERVER_WORLD
```

The tool requires matching seeds, 13 identical ZIPs in the same order, and all 49 full chunks per dimension in each save. It reads Horizon Anvil chunks and compares block IDs and biome IDs at every position. It counts IDs ending in `_ore` plus ancient debris. It skips properties such as water level, inventories, entities and lighting. Native storage and LZ4 region files are unsupported.

A nonzero exit flags **any** block or biome difference or a missing gem family. Our two runs flagged the vanilla changes above. The [recorded comparison](../tests/workshop-terrain.json) includes the first result and the three fields that changed after the solo visit. The [offline tests](../integrations/materials/test_compare_workshop.py) check the record and the comparison logic. They do not rerun Minecraft.
