# Next gameplay trials

[Harvest trial](harvest.md) · [Check 13 more native ports against the SDK](fit-candidates.md) · [See current multiplayer results](trial-results.md)

The [trial list](../pack/next-trials.json) records eight packages reviewed for Horizon `0342a42`, Minecraft 26.4.1 and Mod API 0.2. Papillon Compass has moved into [Experimental 2](expansion.md). The seven others ran together in a [two-player native trial](trial-results.md). Their archives were checked against release or registry metadata.

| Priority | Candidate | First local check |
| --- | --- | --- |
| 1 · Magic | **Occultism Horizon 0.14.0-alpha.1** is a native prerelease from Dawnforger, who reports KliKli's permission and about 52.5% parity. The registry still lists 0.9.0-alpha.4 for 26.3. The exact-pin author's release requires launcher 0.2.131 or newer, has no required mod dependencies, and conflicts with the other Occultism port. Its receipt records an exact-pin Linux client build. Both Windows targets compiled and passed initial item tests. [Author release and receipt](https://github.com/Dawnforger/occultism-horizon/releases/tag/v0.14.0-alpha.1) · [Registry](https://github.com/horizon-rust/horizon-mods/blob/main/mods/occultism_horizon.toml) | Craft ritual components, complete a basic spirit ritual, verify which player's offerings count, assign a spirit a job, then save and reconnect. |
| 2 · Exploration | **YUNG's Bridges 0.4.2** is lavoide's LGPL-3.0-only native port. Bridges appear after the surrounding river chunks load. [Bridges](https://github.com/horizon-rust/horizon-mods/blob/main/mods/yungsbridges.toml) | In a fresh world, explore rivers with two players and check bridge placement and persistence. |
| 3 · Farming | **Universal Bone Meal 0.4.2** is lavoide's MPL-2.0 native port of Fuzs's mod. It expands vanilla plant growth and has no required dependencies. Occultism's spirit farmer is an additional automation candidate. [Registry](https://github.com/horizon-rust/horizon-mods/blob/main/mods/universalbonemeal.toml) | Verify bone meal consumption and growth for cane, cactus, vines and chorus. Test crop collection, replanting and output for the spirit farmer separately. |
| 4 · Enchanting and equipment | **Easy Magic 0.4.3**, **Grind Enchantments 0.4.2**, and **Things 0.4.3** with optional **Trinkets 0.4.4** are native ports by lavoide. Their exact licenses and the optional Trinkets dependency are in the trial list. [Easy Magic](https://github.com/horizon-rust/horizon-mods/blob/main/mods/easymagic.toml) · [Grind Enchantments](https://github.com/horizon-rust/horizon-mods/blob/main/mods/grindenchantments.toml) · [Things](https://github.com/horizon-rust/horizon-mods/blob/main/mods/things.toml) · [Trinkets](https://github.com/horizon-rust/horizon-mods/blob/main/mods/trinkets.toml) | Check enchanting-table inventory persistence, enchantment transfer to a book and equipment effects after reconnect. Test Things' documented multiplayer Container Key behavior before using those locks on shared storage. |

## Promising packages on other builds

- **Farmer's Delight 0.5.6** is the leading full cooking and crop candidate. Its native manifest is stamped `ee172b7`, as are **Expanded Delight 0.6.2**, **Mystical Agriculture 0.2.46** and **Botany Pots 0.2.43**. The End's, Nether's and Ocean's Delight WASM add-ons require Farmer's Delight `^0.5`. Trial the base crops, meals and workstations before adding those companions. [Farmer's Delight](https://github.com/horizon-rust/horizon-mods/blob/main/mods/farmersdelight.toml) · [Mystical Agriculture](https://github.com/horizon-rust/horizon-mods/blob/main/mods/mysticalagriculture.toml) · [Botany Pots](https://github.com/horizon-rust/horizon-mods/blob/main/mods/botanypots.toml)
- **Extreme Reactors 0.2.38** (`bigreactors`) is the leading nuclear candidate. Its native manifest is stamped `ee172b7`. The publisher describes a basic reactor, power generation and fuel reprocessing. Verify fuel supply, formation, fuel and waste accounting, FE transfer and restart. The larger **Mekanism Horizon 0.6.0** with reactors is stamped `4d72ee1`. No inspected nuclear archive carried a native `0342a42` pin. [Extreme Reactors](https://github.com/horizon-rust/horizon-mods/blob/main/mods/bigreactors.toml) · [Mekanism comparison](port-choices.md)

## Experimental 2 follow-up

- Craft and use the Papillon Compass in survival, then check whether its target survives reconnect.
- Find and explore a Better Strongholds structure without commands. Test the Lootr conversion and loot separately.
- Try a Papillon combo with paired vanilla controls and check the animation on both clients.
- Run a powered Refined Storage grid through item insertion, extraction and restart, then check disk persistence and autocrafting. [Initial dedicated results](../tests/expanded-network.json)

## Local trial requirements

1. Reuse one isolated trial profile and a disposable world. Reuse the verified archive cache and keep the same packages on both clients and the server.
2. Review the seven native archives and their Rust build dependencies before enabling native-code trust. Build approved sources against the pinned SDK and mixins using a separate candidate stage. Check older native pins against the intended build before compiling. [Native setup workflow](native-setup.md)
3. Trial one feature group at a time. Record loading, survival gameplay, multiplayer behavior and persistence after restart. Keep trial worlds and receipts separate from release profiles.
