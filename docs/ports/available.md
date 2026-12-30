# Mods with Horizon ports or candidates

**196 of 498 ATM10 projects** have a known port, a registry candidate, a functional alternative or a local data adapter.
Inventory from the [ATM10 8.8 manifest](<https://www.curseforge.com/minecraft/modpacks/all-the-mods-10/files/10433859>). See [mods to port](missing.md) for the remaining projects.

- **11 partially tested**. Evidence covers the scenarios listed below.
- **166 candidate matches**. These need gameplay tests.
- **19 alternative-only matches**. These projects still lack a tracked direct port.

Candidate links show the declared game target. Archive pins refer to Experimental 4 · Outlands. The evidence column identifies the profile used in each test. [Current install profiles](included.md#tested-install-profiles) use their own pins.

## Partially tested

| ATM10 project | Horizon candidates | Evidence |
| --- | --- | --- |
| [Applied Energistics 2](<https://www.curseforge.com/minecraft/mc-mods/applied-energistics-2>) | [ae2\_horizon 0.8.7-preview.12.1](<https://github.com/horizon-rust/horizon-mods/releases/tag/ae2_horizon-0.8.7-preview.12.1>) (26.4.1, experimental archive pin) | Earlier build check. AE2 Horizon. A powered network imported two Foundry ingots, retained both through restart and exported both into a barrel. Autocrafting pending.<br>Workshop checked two-pattern autocrafting and resuming a shared CPU job after restart. [Later test](<../../docs/workshop-terminal.md>) |
| [Illager Warship](<https://www.curseforge.com/minecraft/mc-mods/illager-warship>) | [Illager Warship local data adapter](<../../docs/warship.md>) (1.0.1, 26.4.1, local only) | Natural ship generation, crew and saved container samples passed. Combat, loot balance and full parity remain unverified. Create the datapack locally from the pinned Java archive. |
| [Iron Furnaces](<https://www.curseforge.com/minecraft/mc-mods/iron-furnaces>) | [ironfurnaces\_foundry 0.3.5-dev.17](<https://github.com/allenplay7/iron-furnaces-horizon/releases/tag/foundry-v0.3.5-dev.17>) (26.4.1, native preview)<br>[ironfurnaces 0.2.30](<https://github.com/horizon-rust/horizon-mods/releases/tag/ironfurnaces-0.2.30>) (26.3) | Foundry native preview. Automatic input, copper smelting, output and silver furnace crafting passed. |
| [Just Enough Items (JEI)](<https://www.curseforge.com/minecraft/mc-mods/jei>) | [jei\_horizon 0.5.0](<https://github.com/horizon-rust/horizon-mods/releases/tag/jei_horizon-0.5.0>) (26.4.1, experimental archive pin)<br>[jei\_hzn 0.10.12](<https://github.com/horizon-rust/horizon-mods/releases/tag/jei_hzn-0.10.12>) (26.3) | Earlier build check. JEI Horizon. Searched and opened recipes for the Silver Furnace, Enrichment Chamber, ME Controller and Infinity Core. Transfer pending.<br>Workshop checked recipe transfer to an AE2 crafting terminal. [Later test](<../../docs/workshop-terminal.md>) |
| [Lootr (Forge & NeoForge)](<https://www.curseforge.com/minecraft/mc-mods/lootr>) | [lootr 0.4.7+hz.0342a42](<https://github.com/allenplay7/lootr-horizon/releases/tag/v0.4.7%2Bhz.0342a42>) (26.4.1, native preview) | Earlier build check. Native preview. Independent player inventories and two saved claims after restart. Nine upstream advancements failed.<br>Patched Workshop checked personal milestones with two guests, including after restart. [Later test](<../../docs/workshop-full.md#personal-loot>) |
| [Mekanism](<https://www.curseforge.com/minecraft/mc-mods/mekanism>) | [mekanism 0.4.0+hz.0342a42](<https://github.com/allenplay7/horizon-infinity/releases/tag/native-input-0342a42>) (26.4.1, native preview)<br>[mekanism\_horizon 0.7.0](<https://github.com/horizon-rust/horizon-mods/releases/tag/mekanism_horizon-0.7.0>) (26.4.1) | Native preview. Heat generation, enrichment, cable power, smelting and five natural ore types passed with the materials add-on. |
| [Mo' Structures (NeoForge/Fabric)](<https://www.curseforge.com/minecraft/mc-mods/mo-structures>) | [mostructures 0.1.1](<https://github.com/horizon-rust/horizon-mods/releases/tag/mostructures-0.1.1>) (26.3, experimental archive pin) | Optional trial of the 26.3 data package on 26.4.1. Located a new balloon and surveyed its wool and furnace. Other structures and loot untested. |
| [Nether Trials & Chambers](<https://www.curseforge.com/minecraft/mc-mods/hellish-trials>) | [Nether Trials local data adapter](<../../docs/nether-trials.md>) (1.0.5, 26.4.1, local only) | Generated on solo and dedicated. Both spawner and vault types passed controlled checks. Combat balance and full parity remain unverified. |
| [Occultism](<https://www.curseforge.com/minecraft/mc-mods/occultism>) | [occultism\_horizon 0.14.0-alpha.1](<https://github.com/Dawnforger/occultism-horizon/releases/tag/v0.14.0-alpha.1>) (26.4.1, native trial)<br>[occultism 0.2.28](<https://github.com/horizon-rust/horizon-mods/releases/tag/occultism-0.2.28>) (26.3) | Optional ten-mod native trial. Spirit Fire converted a diamond into a Spirit Attuned Gem and the Dictionary opened. Ritual progression untested. |
| [Refined Storage](<https://www.curseforge.com/minecraft/mc-mods/refined-storage>) | [refined\_storage\_horizon 2.1.9](<https://github.com/horizon-rust/horizon-mods/releases/tag/refined_storage_horizon-2.1.9>) (26.4.1, experimental archive pin)<br>[refinedstorage 0.2.50](<https://github.com/horizon-rust/horizon-mods/releases/tag/refinedstorage-0.2.50>) (26.3) | Earlier build check. Creative Controller placed and reopened after dedicated restart. Disk storage and autocrafting untested.<br>Full Outlands checked disk storage, full-disk Importer handling and restart with the pack patch. [Later test](<../../docs/outlands-power.md#importer-checks>) |
| [YUNG's Better Strongholds (NeoForge) \[1.20.4 - 1.21.1 ONLY\]](<https://www.curseforge.com/minecraft/mc-mods/yungs-better-strongholds-neoforge>) | [betterstrongholds 0.2.6](<https://github.com/horizon-rust/horizon-mods/releases/tag/betterstrongholds-0.2.6>) (26.4.1, experimental archive pin) | Fresh server located a custom stronghold. Interior and loot untested. |

## Functional alternatives only

| ATM10 project | Horizon candidates | Evidence |
| --- | --- | --- |
| [AE2 JEI Integration](<https://www.curseforge.com/minecraft/mc-mods/ae2-jei-integration>) | [ae2\_horizon 0.8.7-preview.12.1](<https://github.com/horizon-rust/horizon-mods/releases/tag/ae2_horizon-0.8.7-preview.12.1>) (26.4.1, experimental archive pin, alternative) | Built-in AE2 Horizon recipe transfer covers wired crafting and pattern-encoding terminals with a compatible JEI viewer. Workshop also tested transfer to wireless crafting terminals with its native JEI companion. |
| [AllTheCompressed](<https://www.curseforge.com/minecraft/mc-mods/allthecompressed>) | [vastcompressed 0.1.1](<https://github.com/horizon-rust/horizon-mods/releases/tag/vastcompressed-0.1.1>) (26.3, experimental archive pin, alternative)<br>[compact\_blocks 0.1.1](<https://github.com/horizon-rust/horizon-mods/releases/tag/compact_blocks-0.1.1>) (26.4.1, alternative) | Vast Compressed and Compact Blocks offer reversible block compression with distinct block lists, item IDs and recipes. Full Outlands and Workshop tested Compact Blocks stonecutter exchanges and matched-version multiplayer. |
| [Almost Unified](<https://www.curseforge.com/minecraft/mc-mods/almostunified>) | [vastunify 0.1.0](<https://github.com/horizon-rust/horizon-mods/releases/tag/vastunify-0.1.0>) (26.3, experimental archive pin, alternative) | Vast Unify supplies specific recipe and tag overrides for Vast Ores and selected mods. General recipe unification still needs a port. |
| [Applied Energistics 2 Wireless Terminals](<https://www.curseforge.com/minecraft/mc-mods/applied-energistics-2-wireless-terminals>) | [ae2\_horizon 0.8.7-preview.12.1](<https://github.com/horizon-rust/horizon-mods/releases/tag/ae2_horizon-0.8.7-preview.12.1>) (26.4.1, experimental archive pin, alternative) | AE2 Horizon includes handheld storage and crafting terminals. Workshop tested pairing, boosters, storage transfer and two-guest crafting. The Java add-on's other terminal features remain unverified. |
| [ATO - All the Ores](<https://www.curseforge.com/minecraft/mc-mods/ato>) | [vastores 0.4.1](<https://github.com/horizon-rust/horizon-mods/releases/tag/vastores-0.4.1>) (26.3, experimental archive pin, alternative) | Vast Ores supplies shared ores and components with its own generation rules, item IDs and material list. |
| [Colorful Hearts](<https://www.curseforge.com/minecraft/mc-mods/colorful-hearts>) | [colored\_bars 0.1.1](<https://github.com/horizon-rust/horizon-mods/releases/tag/colored_bars-0.1.1>) (26.4.1, alternative) | Colored Bars represents extra hearts by recoloring one row and also modifies the armor HUD. |
| [Corail Tombstone](<https://www.curseforge.com/minecraft/mc-mods/corail-tombstone>) | [universalgraves 0.4.5](<https://github.com/horizon-rust/horizon-mods/releases/tag/universalgraves-0.4.5>) (26.4.1, alternative) | Universal Graves covers grave-based item recovery. Corail's other survival, progression and magic features are outside this scope. |
| [Crafting on a stick](<https://www.curseforge.com/minecraft/mc-mods/crafting-on-a-stick>) | [craftingpad 0.4.2](<https://github.com/horizon-rust/horizon-mods/releases/tag/craftingpad-0.4.2>) (26.4.1, alternative)<br>[portable\_crafting 0.1.1](<https://github.com/horizon-rust/horizon-mods/releases/tag/portable_crafting-0.1.1>) (26.4.1, alternative) | Portable Crafting and Crafting Pad each provide a handheld 3×3 crafting grid. A Workshop guest used Crafting Pad to make a Valor Core and kept the bottle remainder after restart. Other portable stations and the Curios keybind are outside this coverage. |
| [Easy Villagers](<https://www.curseforge.com/minecraft/mc-mods/easy-villagers>) | [villagers\_in\_a\_box 0.20.4](<https://github.com/horizon-rust/horizon-mods/releases/tag/villagers_in_a_box-0.20.4>) (26.4.1, alternative) | Villager pickup, trading and compact farms. Version 0.20.3 targets SDK ee172b7, outside the 0342a42 installer compatibility list. No gameplay test. |
| [Explorer's Compass](<https://www.curseforge.com/minecraft/mc-mods/explorers-compass>) | [papillon\_compass 1.0.0](<https://github.com/horizon-rust/horizon-mods/releases/tag/papillon_compass-1.0.0>) (26.4.1, experimental archive pin, alternative) | Papillon Compass searches the current dimension for a selected structure through a different item and UI. |
| [FTB Chunks (NeoForge)](<https://www.curseforge.com/minecraft/mc-mods/ftb-chunks-forge>) | [chunkmap 0.3.0](<https://github.com/horizon-rust/horizon-mods/releases/tag/chunkmap-0.3.0>) (26.4.1, experimental archive pin, alternative) | Chunk Map offers maps, waypoints and force-loading. In the two-guest test, a visitor could take items from a chest and place or break blocks in a claimed chunk. |
| [FTB Ultimine (NeoForge)](<https://www.curseforge.com/minecraft/mc-mods/ftb-ultimine-forge>) | [gearbox\_veinminer 0.1.3](<https://github.com/horizon-rust/horizon-mods/releases/tag/gearbox_veinminer-0.1.3>) (26.4.1, experimental archive pin, alternative)<br>[horizon\_ultimine 1.0.0](<https://github.com/horizon-rust/horizon-mods/releases/tag/horizon_ultimine-1.0.0>) (26.3, alternative)<br>[veinsweep 0.6.9](<https://github.com/horizon-rust/horizon-mods/releases/tag/veinsweep-0.6.9>) (26.4.1, alternative) | Horizon Ultimine is an independent FTB Ultimine-inspired mining tool with six documented mining modes. |
| [JourneyMap](<https://www.curseforge.com/minecraft/mc-mods/journeymap>) | [chunkmap 0.3.0](<https://github.com/horizon-rust/horizon-mods/releases/tag/chunkmap-0.3.0>) (26.4.1, experimental archive pin, alternative)<br>[world\_map\_waypoints 0.3.0](<https://github.com/horizon-rust/horizon-mods/releases/tag/world_map_waypoints-0.3.0>) (26.4.1, alternative) | Candidate or functional alternative. Requires feature comparison. |
| [Just Zoom](<https://www.curseforge.com/minecraft/mc-mods/just-zoom>) | [zoomify\_port 2.17.2-horizon.2](<https://github.com/horizon-rust/horizon-mods/releases/tag/zoomify_port-2.17.2-horizon.2>) (26.4.1, alternative) | The Horizon port of Zoomify covers adjustable scroll zoom, a core use of Just Zoom. Spyglass behavior and other options differ. |
| [Nature's Compass](<https://www.curseforge.com/minecraft/mc-mods/natures-compass>) | [papillon\_compass 1.0.0](<https://github.com/horizon-rust/horizon-mods/releases/tag/papillon_compass-1.0.0>) (26.4.1, experimental archive pin, alternative) | Papillon Compass searches the current dimension for a selected biome through a different item and UI. |
| [Pipez](<https://www.curseforge.com/minecraft/mc-mods/pipez>) | [infinity\_nexus\_cables 1.0.2](<https://github.com/horizon-rust/horizon-mods/releases/tag/infinity_nexus_cables-1.0.2>) (26.4.1, alternative)<br>[pipes 1.0.0](<https://github.com/horizon-rust/horizon-mods/releases/tag/pipes-1.0.0>) (26.3, alternative) | Classic Pipes offers item and fluid routing through PlutoLib. Pipez energy and other routing features are outside this match. |
| [Simple Magnets](<https://www.curseforge.com/minecraft/mc-mods/simple-magnets>) | [magnet\_inventory 0.1.1](<https://github.com/horizon-rust/horizon-mods/releases/tag/magnet_inventory-0.1.1>) (26.4.1, alternative) | Inventory Magnet pulls nearby drops while held. Simple Magnets' filter and coil controls are outside this match. |
| [TrashSlot](<https://www.curseforge.com/minecraft/mc-mods/trashslot>) | [inventory\_trash 0.1.1](<https://github.com/horizon-rust/horizon-mods/releases/tag/inventory_trash-0.1.1>) (26.4.1, alternative) | Inventory Trash adds a persistent one-stack trash slot with recovery before it is overwritten. Its controls and screen integration differ. |
| [Waystones](<https://www.curseforge.com/minecraft/mc-mods/waystones>) | [wayfarer\_stones 0.6.1](<https://github.com/horizon-rust/horizon-mods/releases/tag/wayfarer_stones-0.6.1>) (26.3, alternative)<br>[wayfarer\_stones\_native 0.8.1](<https://github.com/horizon-rust/horizon-mods/releases/tag/wayfarer_stones_native-0.8.1>) (26.3, alternative) | Alternative travel system |

## Other registry candidates

[A](#a) · [B](#b) · [C](#c) · [D](#d) · [E](#e) · [F](#f) · [G](#g) · [H](#h) · [I](#i) · [J](#j) · [K](#k) · [L](#l) · [M](#m) · [N](#n) · [O](#o) · [P](#p) · [R](#r) · [S](#s) · [T](#t) · [U](#u) · [W](#w) · [X](#x) · [Y](#y)

### A

| ATM10 project | Horizon candidates |
| --- | --- |
| [Accelerated Decay](<https://www.curseforge.com/minecraft/mc-mods/accelerated-decay>) | [accelerateddecay 0.2.5](<https://github.com/horizon-rust/horizon-mods/releases/tag/accelerateddecay-0.2.5>) (26.4.1) |
| [Actually Additions](<https://www.curseforge.com/minecraft/mc-mods/actually-additions>) | [actuallyadditions 0.2.76](<https://github.com/horizon-rust/horizon-mods/releases/tag/actuallyadditions-0.2.76>) (26.4.1) |
| [Additional Enchanted Miner](<https://www.curseforge.com/minecraft/mc-mods/additional-enchanted-miner>) | [quarryplus 0.2.41](<https://github.com/horizon-rust/horizon-mods/releases/tag/quarryplus-0.2.41>) (26.3) |
| [Additional Lights](<https://www.curseforge.com/minecraft/mc-mods/additional-lights>) | [additional\_lights 3.1.5](<https://github.com/horizon-rust/horizon-mods/releases/tag/additional_lights-3.1.5>) (26.3, experimental archive pin) |
| [Advanced Peripherals](<https://www.curseforge.com/minecraft/mc-mods/advanced-peripherals>) | [advancedperipherals 0.1.0](<https://github.com/horizon-rust/horizon-mods/releases/tag/advancedperipherals-0.1.0>) (26.4.1) |
| [All The Arcanist Gear](<https://www.curseforge.com/minecraft/mc-mods/all-the-arcanist-gear>) | [allthearcanistgear 0.1.5](<https://github.com/horizon-rust/horizon-mods/releases/tag/allthearcanistgear-0.1.5>) (26.4.1) |
| [Apotheosis](<https://www.curseforge.com/minecraft/mc-mods/apotheosis>) | [apotheosis 1.0.1](<https://github.com/horizon-rust/horizon-mods/releases/tag/apotheosis-1.0.1>) (26.4.1) |
| [Apothic Enchanting](<https://www.curseforge.com/minecraft/mc-mods/apothic-enchanting>) | [apothic\_enchanting 0.1.2](<https://github.com/horizon-rust/horizon-mods/releases/tag/apothic_enchanting-0.1.2>) (26.4.1) |
| [Apothic Spawners](<https://www.curseforge.com/minecraft/mc-mods/apothic-spawners>) | [apothic\_spawners 0.2.18](<https://github.com/horizon-rust/horizon-mods/releases/tag/apothic_spawners-0.2.18>) (26.4.1) |
| [AppleSkin](<https://www.curseforge.com/minecraft/mc-mods/appleskin>) | [appleskin\_plus 2.0.1](<https://github.com/horizon-rust/horizon-mods/releases/tag/appleskin_plus-2.0.1>) (26.4.1, experimental archive pin)<br>[appleskin\_hzn 0.2.1](<https://github.com/horizon-rust/horizon-mods/releases/tag/appleskin_hzn-0.2.1>) (26.3) |
| [Artifacts](<https://www.curseforge.com/minecraft/mc-mods/artifacts>) | [artifacts 0.2.62](<https://github.com/horizon-rust/horizon-mods/releases/tag/artifacts-0.2.62>) (26.4.1) |

### B

| ATM10 project | Horizon candidates |
| --- | --- |
| [Bad Wither No Cookie - Reloaded](<https://www.curseforge.com/minecraft/mc-mods/bad-wither-no-cookie-reloaded>) | [bwncr 0.2.6](<https://github.com/horizon-rust/horizon-mods/releases/tag/bwncr-0.2.6>) (26.4.1) |
| [Baubley Heart Canisters](<https://www.curseforge.com/minecraft/mc-mods/baubley-heart-canisters>) | [bhc 0.2.12](<https://github.com/horizon-rust/horizon-mods/releases/tag/bhc-0.2.12>) (26.4.1) |
| [Better Advanced Tooltips](<https://www.curseforge.com/minecraft/mc-mods/better-advanced-tooltips>) | [betteradvancedtooltips 0.1.5](<https://github.com/horizon-rust/horizon-mods/releases/tag/betteradvancedtooltips-0.1.5>) (26.3) |
| [Bibliocraft Legacy](<https://www.curseforge.com/minecraft/mc-mods/bibliocraft-legacy>) | [bibliocraft 0.2.28](<https://github.com/horizon-rust/horizon-mods/releases/tag/bibliocraft-0.2.28>) (26.4.1) |
| [Botany Pots](<https://www.curseforge.com/minecraft/mc-mods/botany-pots>) | [botanypots 0.2.43](<https://github.com/horizon-rust/horizon-mods/releases/tag/botanypots-0.2.43>) (26.4.1)<br>[botanypots\_wasm 0.2.9](<https://github.com/horizon-rust/horizon-mods/releases/tag/botanypots_wasm-0.2.9>) (26.4.1) |
| [Bridging Mod](<https://www.curseforge.com/minecraft/mc-mods/bridging-mod>) | [bridgingmod 0.2.9](<https://github.com/horizon-rust/horizon-mods/releases/tag/bridgingmod-0.2.9>) (26.4.1) |
| [Building Gadgets](<https://www.curseforge.com/minecraft/mc-mods/building-gadgets>) | [buildinggadgets2 0.2.29](<https://github.com/horizon-rust/horizon-mods/releases/tag/buildinggadgets2-0.2.29>) (26.4.1) |

### C

| ATM10 project | Horizon candidates |
| --- | --- |
| [CC: Tweaked](<https://www.curseforge.com/minecraft/mc-mods/cc-tweaked>) | [computercraft 0.2.88](<https://github.com/horizon-rust/horizon-mods/releases/tag/computercraft-0.2.88>) (26.4.1) |
| [Charging Gadgets](<https://www.curseforge.com/minecraft/mc-mods/charging-gadgets>) | [charginggadgets 0.2.15](<https://github.com/horizon-rust/horizon-mods/releases/tag/charginggadgets-0.2.15>) (26.3) |
| [Chisel Reborn \[Forge/Fabric/NeoForge\]](<https://www.curseforge.com/minecraft/mc-mods/chisel-reborn>) | [chisel 0.2.76](<https://github.com/horizon-rust/horizon-mods/releases/tag/chisel-0.2.76>) (26.4.1) |
| [Cloud Glass](<https://www.curseforge.com/minecraft/mc-mods/cloud-glass>) | [cloudglass 0.2.6](<https://github.com/horizon-rust/horizon-mods/releases/tag/cloudglass-0.2.6>) (26.4.1) |
| [Clumps](<https://www.curseforge.com/minecraft/mc-mods/clumps>) | [clumps 26.3.2](<https://github.com/horizon-rust/horizon-mods/releases/tag/clumps-26.3.2>) (26.3, experimental archive pin) |
| [Comforts](<https://www.curseforge.com/minecraft/mc-mods/comforts>) | [comforts 0.2.15](<https://github.com/horizon-rust/horizon-mods/releases/tag/comforts-0.2.15>) (26.4.1) |
| [Compact Machines](<https://www.curseforge.com/minecraft/mc-mods/compact-machines>) | [compactmachines 0.2.34](<https://github.com/horizon-rust/horizon-mods/releases/tag/compactmachines-0.2.34>) (26.4.1) |
| [Construction Sticks](<https://www.curseforge.com/minecraft/mc-mods/construction-sticks>) | [constructionstick 0.2.34](<https://github.com/horizon-rust/horizon-mods/releases/tag/constructionstick-0.2.34>) (26.4.1) |
| [Controlling](<https://www.curseforge.com/minecraft/mc-mods/controlling>) | [controlling 26.3.4-h1](<https://github.com/horizon-rust/horizon-mods/releases/tag/controlling-26.3.4-h1>) (26.4.1) |
| [Crash Utilities](<https://www.curseforge.com/minecraft/mc-mods/crash-utilities>) | [crashutilities 0.2.15](<https://github.com/horizon-rust/horizon-mods/releases/tag/crashutilities-0.2.15>) (26.4.1) |
| [Create](<https://www.curseforge.com/minecraft/mc-mods/create>) | [create\_reborn 0.1.42](<https://github.com/horizon-rust/horizon-mods/releases/tag/create_reborn-0.1.42>) (26.4.1, alternative)<br>[create\_rs 0.1.10](<https://github.com/horizon-rust/horizon-mods/releases/tag/create_rs-0.1.10>) (26.4.1) |
| [Create Crafts & Additions](<https://www.curseforge.com/minecraft/mc-mods/createaddition>) | [createaddition 0.2.20](<https://github.com/horizon-rust/horizon-mods/releases/tag/createaddition-0.2.20>) (26.4.1) |
| [Create: Bells & Whistles](<https://www.curseforge.com/minecraft/mc-mods/bellsandwhistles>) | [bellsandwhistles 0.3.15](<https://github.com/horizon-rust/horizon-mods/releases/tag/bellsandwhistles-0.3.15>) (26.3) |
| [Create: Enchantment Industry](<https://www.curseforge.com/minecraft/mc-mods/create-enchantment-industry>) | [createenchantmentindustry 0.1.4](<https://github.com/horizon-rust/horizon-mods/releases/tag/createenchantmentindustry-0.1.4>) (26.3) |
| [Create: Hypertubes](<https://www.curseforge.com/minecraft/mc-mods/hypertubes>) | [create\_hypertube 0.2.20](<https://github.com/horizon-rust/horizon-mods/releases/tag/create_hypertube-0.2.20>) (26.4.1) |
| [Crystalix](<https://www.curseforge.com/minecraft/mc-mods/crystalix>) | [crystalix 0.2.3](<https://github.com/horizon-rust/horizon-mods/releases/tag/crystalix-0.2.3>) (26.3, experimental archive pin) |

### D

| ATM10 project | Horizon candidates |
| --- | --- |
| [Dark Mode Everywhere](<https://www.curseforge.com/minecraft/mc-mods/dark-mode-everywhere>) | [darkmodeeverywhere 0.1.1](<https://github.com/horizon-rust/horizon-mods/releases/tag/darkmodeeverywhere-0.1.1>) (26.4.1) |
| [Deeper and Darker](<https://www.curseforge.com/minecraft/mc-mods/deeperdarker>) | [deeperdarker 0.1.33](<https://github.com/horizon-rust/horizon-mods/releases/tag/deeperdarker-0.1.33>) (26.4.1) |
| [DimStorage](<https://www.curseforge.com/minecraft/mc-mods/dimstorage>) | [dimstorage 0.2.37](<https://github.com/horizon-rust/horizon-mods/releases/tag/dimstorage-0.2.37>) (26.4.1) |
| [Dis-Enchanting Table](<https://www.curseforge.com/minecraft/mc-mods/dis-enchanting-table>) | [disenchanting\_table 0.2.12](<https://github.com/horizon-rust/horizon-mods/releases/tag/disenchanting_table-0.2.12>) (26.3) |
| [Dyson Cube Project](<https://www.curseforge.com/minecraft/mc-mods/dyson-cube-project>) | [dysoncubeproject 0.2.7](<https://github.com/horizon-rust/horizon-mods/releases/tag/dysoncubeproject-0.2.7>) (26.3) |

### E

| ATM10 project | Horizon candidates |
| --- | --- |
| [Enchantment Descriptions](<https://www.curseforge.com/minecraft/mc-mods/enchantment-descriptions>) | [ench\_desc 1.0.5](<https://github.com/horizon-rust/horizon-mods/releases/tag/ench_desc-1.0.5>) (26.4.1, experimental archive pin) |
| [Ender IO](<https://www.curseforge.com/minecraft/mc-mods/ender-io>) | [enderio 0.2.42](<https://github.com/horizon-rust/horizon-mods/releases/tag/enderio-0.2.42>) (26.4.1) |
| [Ender Storage 1.8.+](<https://www.curseforge.com/minecraft/mc-mods/ender-storage-1-8>) | [enderstorage 0.2.26](<https://github.com/horizon-rust/horizon-mods/releases/tag/enderstorage-0.2.26>) (26.4.1) |
| [Eternal Starlight](<https://www.curseforge.com/minecraft/mc-mods/eternal-starlight>) | [eternal\_starlight 0.2.27](<https://github.com/horizon-rust/horizon-mods/releases/tag/eternal_starlight-0.2.27>) (26.3) |
| [EvilCraft](<https://www.curseforge.com/minecraft/mc-mods/evilcraft>) | [evilcraft 0.2.38](<https://github.com/horizon-rust/horizon-mods/releases/tag/evilcraft-0.2.38>) (26.4.1) |
| [Explorify – Dungeons & Structures](<https://www.curseforge.com/minecraft/mc-mods/explorify>) | [Explorify v1.6.6](<https://modrinth.com/datapack/explorify/version/aQ2oh7MS>) (world data pack, format only) |
| [Extended Industrialization](<https://www.curseforge.com/minecraft/mc-mods/extended-industrialization>) | [extended\_industrialization 0.1.63](<https://github.com/horizon-rust/horizon-mods/releases/tag/extended_industrialization-0.1.63>) (26.4.1) |
| [Extra Disks](<https://www.curseforge.com/minecraft/mc-mods/extra-disks>) | [extradisks 0.2.33](<https://github.com/horizon-rust/horizon-mods/releases/tag/extradisks-0.2.33>) (26.3) |
| [Extreme Reactors](<https://www.curseforge.com/minecraft/mc-mods/extreme-reactors>) | [bigreactors 0.2.38](<https://github.com/horizon-rust/horizon-mods/releases/tag/bigreactors-0.2.38>) (26.4.1) |
| [Extreme sound muffler - (Neo)Forge](<https://www.curseforge.com/minecraft/mc-mods/extreme-sound-muffler>) | [extremesoundmuffler 4.6.0-horizon.5](<https://github.com/horizon-rust/horizon-mods/releases/tag/extremesoundmuffler-4.6.0-horizon.5>) (26.4.1) |

### F

| ATM10 project | Horizon candidates |
| --- | --- |
| [Factory Blocks \[Forge/Fabric/NeoForge\]](<https://www.curseforge.com/minecraft/mc-mods/factory-blocks>) | [factory\_blocks 1.4.2](<https://github.com/horizon-rust/horizon-mods/releases/tag/factory_blocks-1.4.2>) (26.3, experimental archive pin) |
| [Farmer's Delight](<https://www.curseforge.com/minecraft/mc-mods/farmers-delight>) | [farmersdelight 0.5.6](<https://github.com/horizon-rust/horizon-mods/releases/tag/farmersdelight-0.5.6>) (26.4.1) |
| [Flux Networks](<https://www.curseforge.com/minecraft/mc-mods/flux-networks>) | [fluxnetworks 0.2.40](<https://github.com/horizon-rust/horizon-mods/releases/tag/fluxnetworks-0.2.40>) (26.4.1) |
| [FramedBlocks](<https://www.curseforge.com/minecraft/mc-mods/framedblocks>) | [framedblocks 0.2.46](<https://github.com/horizon-rust/horizon-mods/releases/tag/framedblocks-0.2.46>) (26.4.1) |
| [Functional Storage](<https://www.curseforge.com/minecraft/mc-mods/functional-storage>) | [functionalstorage 0.2.31](<https://github.com/horizon-rust/horizon-mods/releases/tag/functionalstorage-0.2.31>) (26.4.1) |

### G

| ATM10 project | Horizon candidates |
| --- | --- |
| [Gateways to Eternity](<https://www.curseforge.com/minecraft/mc-mods/gateways-to-eternity>) | [gateways 0.2.37](<https://github.com/horizon-rust/horizon-mods/releases/tag/gateways-0.2.37>) (26.4.1) |
| [Glassential Renewed](<https://www.curseforge.com/minecraft/mc-mods/glassential-renewed>) | [glassential 0.2.34](<https://github.com/horizon-rust/horizon-mods/releases/tag/glassential-0.2.34>) (26.4.1) |
| [Gravitational Modulating Additional Unit](<https://www.curseforge.com/minecraft/mc-mods/gravitational-modulating-additional-unit>) | [gmut 0.2.3](<https://github.com/horizon-rust/horizon-mods/releases/tag/gmut-0.2.3>) (26.3) |

### H

| ATM10 project | Horizon candidates |
| --- | --- |
| [Handcrafted](<https://www.curseforge.com/minecraft/mc-mods/handcrafted>) | [handcrafted 0.1.23](<https://github.com/horizon-rust/horizon-mods/releases/tag/handcrafted-0.1.23>) (26.4.1) |
| [Hostile Neural Networks](<https://www.curseforge.com/minecraft/mc-mods/hostile-neural-networks>) | [hostilenetworks 0.2.67](<https://github.com/horizon-rust/horizon-mods/releases/tag/hostilenetworks-0.2.67>) (26.4.1) |

### I

| ATM10 project | Horizon candidates |
| --- | --- |
| [I'm Fast](<https://www.curseforge.com/minecraft/mc-mods/im-fast>) | [imfast 0.2.3](<https://github.com/horizon-rust/horizon-mods/releases/tag/imfast-0.2.3>) (26.3) |
| [IceAndFire Community Edition](<https://www.curseforge.com/minecraft/mc-mods/iceandfire-ce>) | [iceandfire 0.2.17](<https://github.com/horizon-rust/horizon-mods/releases/tag/iceandfire-0.2.17>) (26.3) |
| [In Control!](<https://www.curseforge.com/minecraft/mc-mods/in-control>) | [incontrol 0.2.45](<https://github.com/horizon-rust/horizon-mods/releases/tag/incontrol-0.2.45>) (26.3) |
| [Industrial Foregoing](<https://www.curseforge.com/minecraft/mc-mods/industrial-foregoing>) | [industrialforegoing 0.2.52](<https://github.com/horizon-rust/horizon-mods/releases/tag/industrialforegoing-0.2.52>) (26.3) |
| [Industrial Foregoing Souls](<https://www.curseforge.com/minecraft/mc-mods/industrial-foregoing-souls>) | [industrialforegoingsouls 0.2.11](<https://github.com/horizon-rust/horizon-mods/releases/tag/industrialforegoingsouls-0.2.11>) (26.3) |
| [Industrialization Overdrive](<https://www.curseforge.com/minecraft/mc-mods/industrialization-overdrive>) | [industrialization\_overdrive 0.1.7](<https://github.com/horizon-rust/horizon-mods/releases/tag/industrialization_overdrive-0.1.7>) (26.3) |
| [Integrated Crafting](<https://www.curseforge.com/minecraft/mc-mods/integrated-crafting>) | [integratedcrafting 0.2.24](<https://github.com/horizon-rust/horizon-mods/releases/tag/integratedcrafting-0.2.24>) (26.4.1) |
| [Integrated Dynamics](<https://www.curseforge.com/minecraft/mc-mods/integrated-dynamics>) | [integrateddynamics 0.2.49](<https://github.com/horizon-rust/horizon-mods/releases/tag/integrateddynamics-0.2.49>) (26.4.1) |
| [Integrated Tunnels](<https://www.curseforge.com/minecraft/mc-mods/integrated-tunnels>) | [integratedtunnels 0.2.34](<https://github.com/horizon-rust/horizon-mods/releases/tag/integratedtunnels-0.2.34>) (26.4.1) |
| [Inventory Tweaks - ReFoxed](<https://www.curseforge.com/minecraft/mc-mods/inventory-tweaks-refoxed>) | [invtweaks 0.1.10](<https://github.com/horizon-rust/horizon-mods/releases/tag/invtweaks-0.1.10>) (26.4.1) |
| [Iron Jetpacks](<https://www.curseforge.com/minecraft/mc-mods/iron-jetpacks>) | [ironjetpacks 0.2.13](<https://github.com/horizon-rust/horizon-mods/releases/tag/ironjetpacks-0.2.13>) (26.3) |

### J

| ATM10 project | Horizon candidates |
| --- | --- |
| [Jade 🔍](<https://www.curseforge.com/minecraft/mc-mods/jade>) | [gearbox\_waila 0.1.2](<https://github.com/horizon-rust/horizon-mods/releases/tag/gearbox_waila-0.1.2>) (26.4.1, experimental archive pin, alternative)<br>[jade\_horizon 0.1.4](<https://github.com/horizon-rust/horizon-mods/releases/tag/jade_horizon-0.1.4>) (26.3)<br>[jade\_port 26.3.5-h2](<https://github.com/horizon-rust/horizon-mods/releases/tag/jade_port-26.3.5-h2>) (26.4.1) |
| [Just Dire Things](<https://www.curseforge.com/minecraft/mc-mods/just-dire-things>) | [justdirethings 0.2.27](<https://github.com/horizon-rust/horizon-mods/releases/tag/justdirethings-0.2.27>) (26.3) |

### K

| ATM10 project | Horizon candidates |
| --- | --- |
| [KeyBind Bundles](<https://www.curseforge.com/minecraft/mc-mods/keybind-bundles>) | [keybindbundles 0.1.21](<https://github.com/horizon-rust/horizon-mods/releases/tag/keybindbundles-0.1.21>) (26.3) |
| [KeybindsPurger](<https://www.curseforge.com/minecraft/mc-mods/keybindspurger>) | [keybindspurger 0.1.11](<https://github.com/horizon-rust/horizon-mods/releases/tag/keybindspurger-0.1.11>) (26.4.1) |

### L

| ATM10 project | Horizon candidates |
| --- | --- |
| [Laser Bridges & Doors ](<https://www.curseforge.com/minecraft/mc-mods/laser-bridges-doors>) | [laserbridges 0.2.6](<https://github.com/horizon-rust/horizon-mods/releases/tag/laserbridges-0.2.6>) (26.3) |
| [LaserIO](<https://www.curseforge.com/minecraft/mc-mods/laserio>) | [laserio 0.2.37](<https://github.com/horizon-rust/horizon-mods/releases/tag/laserio-0.2.37>) (26.4.1) |
| [Little Big Redstone](<https://www.curseforge.com/minecraft/mc-mods/little-big-redstone>) | [little\_big\_redstone 0.2.26](<https://github.com/horizon-rust/horizon-mods/releases/tag/little_big_redstone-0.2.26>) (26.4.1) |

### M

| ATM10 project | Horizon candidates |
| --- | --- |
| [Macaw's Doors](<https://www.curseforge.com/minecraft/mc-mods/macaws-doors>) | [mcwdoors 0.1.0](<https://github.com/horizon-rust/horizon-mods/releases/tag/mcwdoors-0.1.0>) (26.3, experimental archive pin) |
| [Macaw's Fences and Walls](<https://www.curseforge.com/minecraft/mc-mods/macaws-fences-and-walls>) | [mcwfences 1.0.1](<https://github.com/horizon-rust/horizon-mods/releases/tag/mcwfences-1.0.1>) (26.3, experimental archive pin) |
| [Macaw's Paths and Pavings](<https://www.curseforge.com/minecraft/mc-mods/macaws-paths-and-pavings>) | [mcwpaths 0.1.0](<https://github.com/horizon-rust/horizon-mods/releases/tag/mcwpaths-0.1.0>) (26.3, experimental archive pin) |
| [Macaw's Trapdoors](<https://www.curseforge.com/minecraft/mc-mods/macaws-trapdoors>) | [mcwtrpdoors 1.1.5](<https://github.com/horizon-rust/horizon-mods/releases/tag/mcwtrpdoors-1.1.5>) (26.3, experimental archive pin) |
| [Measurements](<https://www.curseforge.com/minecraft/mc-mods/measurements>) | [measurements 0.2.9](<https://github.com/horizon-rust/horizon-mods/releases/tag/measurements-0.2.9>) (26.3) |
| [Mekanism Covers](<https://www.curseforge.com/minecraft/mc-mods/mekanism-covers>) | [mekanismcovers 0.2.7](<https://github.com/horizon-rust/horizon-mods/releases/tag/mekanismcovers-0.2.7>) (26.3) |
| [Mekanism Generators](<https://www.curseforge.com/minecraft/mc-mods/mekanism-generators>) | [mekanismgenerators 0.2.29](<https://github.com/horizon-rust/horizon-mods/releases/tag/mekanismgenerators-0.2.29>) (26.4.1) |
| [Mekanism Tools](<https://www.curseforge.com/minecraft/mc-mods/mekanism-tools>) | [mekanismtools 0.2.9](<https://github.com/horizon-rust/horizon-mods/releases/tag/mekanismtools-0.2.9>) (26.4.1) |
| [Mekanism:More Machine](<https://www.curseforge.com/minecraft/mc-mods/mekanism-more-machine>) | [mekmm 0.2.7](<https://github.com/horizon-rust/horizon-mods/releases/tag/mekmm-0.2.7>) (26.3) |
| [MES - Moog's End Structures](<https://www.curseforge.com/minecraft/mc-mods/moogs-end-structures>) | [mes 0.1.4](<https://github.com/horizon-rust/horizon-mods/releases/tag/mes-0.1.4>) (26.3) |
| [MineColonies](<https://www.curseforge.com/minecraft/mc-mods/minecolonies>) | [minecolonies 0.2.33](<https://github.com/horizon-rust/horizon-mods/releases/tag/minecolonies-0.2.33>) (26.4.1) |
| [Mining Gadgets](<https://www.curseforge.com/minecraft/mc-mods/mining-gadgets>) | [mininggadgets 0.2.25](<https://github.com/horizon-rust/horizon-mods/releases/tag/mininggadgets-0.2.25>) (26.4.1) |
| [MNS - Moog's Nether Structures](<https://www.curseforge.com/minecraft/mc-mods/mns-moogs-nether-structures>) | [mns 0.1.5](<https://github.com/horizon-rust/horizon-mods/releases/tag/mns-0.1.5>) (26.3) |
| [Modern Dynamics](<https://www.curseforge.com/minecraft/mc-mods/modern-dynamics>) | [moderndynamics 0.2.24](<https://github.com/horizon-rust/horizon-mods/releases/tag/moderndynamics-0.2.24>) (26.4.1) |
| [Modern Industrialization](<https://www.curseforge.com/minecraft/mc-mods/modern-industrialization>) | [modern\_industrialization 0.2.62](<https://github.com/horizon-rust/horizon-mods/releases/tag/modern_industrialization-0.2.62>) (26.3) |
| [Modular Routers](<https://www.curseforge.com/minecraft/mc-mods/modular-routers>) | [modularrouters 0.2.44](<https://github.com/horizon-rust/horizon-mods/releases/tag/modularrouters-0.2.44>) (26.3) |
| [More Dragon Eggs](<https://www.curseforge.com/minecraft/mc-mods/more-dragon-eggs>) | [moredragoneggs 0.2.5](<https://github.com/horizon-rust/horizon-mods/releases/tag/moredragoneggs-0.2.5>) (26.3) |
| [More Industrial Foregoing Addons (MIFA)](<https://www.curseforge.com/minecraft/mc-mods/mifa>) | [mifa 0.2.4](<https://github.com/horizon-rust/horizon-mods/releases/tag/mifa-0.2.4>) (26.3) |
| [More Overlays Updated](<https://www.curseforge.com/minecraft/mc-mods/more-overlays-updated>) | [moreoverlays 0.1.29](<https://github.com/horizon-rust/horizon-mods/releases/tag/moreoverlays-0.1.29>) (26.4.1) |
| [More Red](<https://www.curseforge.com/minecraft/mc-mods/more-red>) | [morered 0.2.15](<https://github.com/horizon-rust/horizon-mods/releases/tag/morered-0.2.15>) (26.4.1) |
| [Mouse Tweaks](<https://www.curseforge.com/minecraft/mc-mods/mouse-tweaks>) | [mouse\_tweaks 2.31.1](<https://github.com/horizon-rust/horizon-mods/releases/tag/mouse_tweaks-2.31.1>) (26.3)<br>[mousewheelie 0.5.1](<https://github.com/horizon-rust/horizon-mods/releases/tag/mousewheelie-0.5.1>) (26.4.1, alternative) |
| [MSS - Moog's Soaring Structures](<https://www.curseforge.com/minecraft/mc-mods/mss-moogs-soaring-structures>) | [mss 0.1.0](<https://github.com/horizon-rust/horizon-mods/releases/tag/mss-0.1.0>) (26.3) |
| [MVS - Moog's Voyager Structures](<https://www.curseforge.com/minecraft/mc-mods/moogs-voyager-structures>) | [mvs 0.1.0](<https://github.com/horizon-rust/horizon-mods/releases/tag/mvs-0.1.0>) (26.3, experimental archive pin) |
| [Mystical Agradditions](<https://www.curseforge.com/minecraft/mc-mods/mystical-agradditions>) | [mysticalagradditions 0.2.13](<https://github.com/horizon-rust/horizon-mods/releases/tag/mysticalagradditions-0.2.13>) (26.3) |
| [Mystical Agriculture](<https://www.curseforge.com/minecraft/mc-mods/mystical-agriculture>) | [mysticalagriculture 0.2.46](<https://github.com/horizon-rust/horizon-mods/releases/tag/mysticalagriculture-0.2.46>) (26.4.1) |

### N

| ATM10 project | Horizon candidates |
| --- | --- |
| [Nature's Aura](<https://www.curseforge.com/minecraft/mc-mods/natures-aura>) | [naturesaura 0.2.43](<https://github.com/horizon-rust/horizon-mods/releases/tag/naturesaura-0.2.43>) (26.4.1) |
| [Neo Vitae](<https://www.curseforge.com/minecraft/mc-mods/neovitae>) | [neovitae 0.2.41](<https://github.com/horizon-rust/horizon-mods/releases/tag/neovitae-0.2.41>) (26.4.1) |
| [Nullscape](<https://www.curseforge.com/minecraft/mc-mods/nullscape>) | [Nullscape 2.0.1+26.4](<https://modrinth.com/datapack/nullscape/version/kH65SjXk>) (world data pack, 26.4.1) |

### O

| ATM10 project | Horizon candidates |
| --- | --- |
| [OpenBlocks Elevator](<https://www.curseforge.com/minecraft/mc-mods/openblocks-elevator>) | [elevatorid 0.2.19](<https://github.com/horizon-rust/horizon-mods/releases/tag/elevatorid-0.2.19>) (26.4.1) |
| [Oritech](<https://www.curseforge.com/minecraft/mc-mods/oritech>) | [oritech 0.2.67](<https://github.com/horizon-rust/horizon-mods/releases/tag/oritech-0.2.67>) (26.4.1) |
| [Overloaded Armor Bar](<https://www.curseforge.com/minecraft/mc-mods/overloaded-armor-bar>) | [overloadedarmorbar 0.1.4](<https://github.com/horizon-rust/horizon-mods/releases/tag/overloadedarmorbar-0.1.4>) (26.4.1) |

### P

| ATM10 project | Horizon candidates |
| --- | --- |
| [PneumaticCraft: Repressurized](<https://www.curseforge.com/minecraft/mc-mods/pneumaticcraft-repressurized>) | [pneumaticcraft 0.2.22](<https://github.com/horizon-rust/horizon-mods/releases/tag/pneumaticcraft-0.2.22>) (26.4.1) |
| [Pocket Storage](<https://www.curseforge.com/minecraft/mc-mods/pocket-storage>) | [pocketstorage 0.2.21](<https://github.com/horizon-rust/horizon-mods/releases/tag/pocketstorage-0.2.21>) (26.3) |
| [Powah! (Rearchitected)](<https://www.curseforge.com/minecraft/mc-mods/powah-rearchitected>) | [powah 0.2.78](<https://github.com/horizon-rust/horizon-mods/releases/tag/powah-0.2.78>) (26.4.1)<br>[powah\_horizon 0.1.0](<https://github.com/horizon-rust/horizon-mods/releases/tag/powah_horizon-0.1.0>) (26.4.1) |

### R

| ATM10 project | Horizon candidates |
| --- | --- |
| [Ranged Pumps](<https://www.curseforge.com/minecraft/mc-mods/ranged-pumps>) | [rangedpumps 0.2.10](<https://github.com/horizon-rust/horizon-mods/releases/tag/rangedpumps-0.2.10>) (26.3) |
| [Redstone Pen](<https://www.curseforge.com/minecraft/mc-mods/redstone-pen>) | [redstonepen 0.2.27](<https://github.com/horizon-rust/horizon-mods/releases/tag/redstonepen-0.2.27>) (26.4.1) |
| [Refined Storage - Quartz Arsenal](<https://www.curseforge.com/minecraft/mc-mods/refined-storage-quartz-arsenal>) | [refinedstorage\_quartz\_arsenal 0.2.2](<https://github.com/horizon-rust/horizon-mods/releases/tag/refinedstorage_quartz_arsenal-0.2.2>) (26.3) |
| [Refined Types](<https://www.curseforge.com/minecraft/mc-mods/refined-types>) | [refinedtypes 0.1.11](<https://github.com/horizon-rust/horizon-mods/releases/tag/refinedtypes-0.1.11>) (26.3) |
| [Regions Unexplored](<https://www.curseforge.com/minecraft/mc-mods/regions-unexplored>) | [regions\_unexplored 0.5.12](<https://github.com/horizon-rust/horizon-mods/releases/tag/regions_unexplored-0.5.12>) (26.3) |
| [Repeatable Trial Vaults](<https://www.curseforge.com/minecraft/mc-mods/repeatable-trial-vaults>) | [repeatable\_trial\_vaults 0.2.5](<https://github.com/horizon-rust/horizon-mods/releases/tag/repeatable_trial_vaults-0.2.5>) (26.3) |
| [Repurposed Structures (Neoforge/Forge)](<https://www.curseforge.com/minecraft/mc-mods/repurposed-structures>) | [repurposed\_structures 0.1.11](<https://github.com/horizon-rust/horizon-mods/releases/tag/repurposed_structures-0.1.11>) (26.3, experimental archive pin) |
| [Restrictions](<https://www.curseforge.com/minecraft/mc-mods/restrictions>) | [restrictions 0.2.7](<https://github.com/horizon-rust/horizon-mods/releases/tag/restrictions-0.2.7>) (26.3) |
| [RFTools Base](<https://www.curseforge.com/minecraft/mc-mods/rftools-base>) | [rftoolsbase 0.2.34](<https://github.com/horizon-rust/horizon-mods/releases/tag/rftoolsbase-0.2.34>) (26.4.1) |
| [RFTools Builder](<https://www.curseforge.com/minecraft/mc-mods/rftools-builder>) | [rftoolsbuilder 0.2.39](<https://github.com/horizon-rust/horizon-mods/releases/tag/rftoolsbuilder-0.2.39>) (26.4.1) |
| [RFTools Power](<https://www.curseforge.com/minecraft/mc-mods/rftools-power>) | [rftoolspower 0.1.43](<https://github.com/horizon-rust/horizon-mods/releases/tag/rftoolspower-0.1.43>) (26.3) |
| [RFTools Storage](<https://www.curseforge.com/minecraft/mc-mods/rftools-storage>) | [rftoolsstorage 0.2.29](<https://github.com/horizon-rust/horizon-mods/releases/tag/rftoolsstorage-0.2.29>) (26.3) |
| [RFTools Utility](<https://www.curseforge.com/minecraft/mc-mods/rftools-utility>) | [rftoolsutility 0.2.71](<https://github.com/horizon-rust/horizon-mods/releases/tag/rftoolsutility-0.2.71>) (26.3) |
| [Roots Classic](<https://www.curseforge.com/minecraft/mc-mods/roots-classic>) | [rootsclassic 0.2.25](<https://github.com/horizon-rust/horizon-mods/releases/tag/rootsclassic-0.2.25>) (26.3) |

### S

| ATM10 project | Horizon candidates |
| --- | --- |
| [Security Craft](<https://www.curseforge.com/minecraft/mc-mods/security-craft>) | [securitycraft 0.3.43](<https://github.com/horizon-rust/horizon-mods/releases/tag/securitycraft-0.3.43>) (26.3) |
| [Silent Gear](<https://www.curseforge.com/minecraft/mc-mods/silent-gear>) | [silentgear 0.2.48](<https://github.com/horizon-rust/horizon-mods/releases/tag/silentgear-0.2.48>) (26.4.1) |
| [Silent's Gems](<https://www.curseforge.com/minecraft/mc-mods/silents-gems>) | [silentgems 5.2.0](<https://github.com/horizon-rust/horizon-mods/releases/tag/silentgems-5.2.0>) (26.3, experimental archive pin) |
| [Simple Backups](<https://www.curseforge.com/minecraft/mc-mods/simple-backups>) | [simplebackups 0.2.13](<https://github.com/horizon-rust/horizon-mods/releases/tag/simplebackups-0.2.13>) (26.3) |
| [Simply Light](<https://www.curseforge.com/minecraft/mc-mods/simply-light>) | [simplylight 0.2.3](<https://github.com/horizon-rust/horizon-mods/releases/tag/simplylight-0.2.3>) (26.3, experimental archive pin) |
| [Smithing Template Viewer for JEI/EMI](<https://www.curseforge.com/minecraft/mc-mods/smithing-template-viewer>) | [smithingtemplateviewer 0.1.8](<https://github.com/horizon-rust/horizon-mods/releases/tag/smithingtemplateviewer-0.1.8>) (26.3) |
| [Sophisticated Backpacks](<https://www.curseforge.com/minecraft/mc-mods/sophisticated-backpacks>) | [sophisticatedcore 0.5.2](<https://github.com/horizon-rust/horizon-mods/releases/tag/sophisticatedcore-0.5.2>) (26.4.1) |
| [Sophisticated Core](<https://www.curseforge.com/minecraft/mc-mods/sophisticated-core>) | [sophisticatedcore 0.5.2](<https://github.com/horizon-rust/horizon-mods/releases/tag/sophisticatedcore-0.5.2>) (26.4.1) |
| [Sophisticated Storage](<https://www.curseforge.com/minecraft/mc-mods/sophisticated-storage>) | [sophisticatedcore 0.5.2](<https://github.com/horizon-rust/horizon-mods/releases/tag/sophisticatedcore-0.5.2>) (26.4.1) |
| [Spice of Life: Carrot Edition](<https://www.curseforge.com/minecraft/mc-mods/spice-of-life-carrot-edition>) | [solcarrot 0.2.9](<https://github.com/horizon-rust/horizon-mods/releases/tag/solcarrot-0.2.9>) (26.3) |
| [Step Crafter](<https://www.curseforge.com/minecraft/mc-mods/step-crafter>) | [stepcrafter 0.2.12](<https://github.com/horizon-rust/horizon-mods/releases/tag/stepcrafter-0.2.12>) (26.3) |
| [Storage Delight (Forge & Neoforge)](<https://www.curseforge.com/minecraft/mc-mods/storage-delight-forge>) | [storagedelight 0.2.7](<https://github.com/horizon-rust/horizon-mods/releases/tag/storagedelight-0.2.7>) (26.4.1) |
| [Structory](<https://www.curseforge.com/minecraft/mc-mods/structory>) | [Structory 1.3.18+26.4](<https://modrinth.com/datapack/structory/version/8LQhE2PU>) (world data pack, 26.4.1) |
| [Structory: Towers](<https://www.curseforge.com/minecraft/mc-mods/structory-towers>) | [Structory: Towers 1.0.20+26.4](<https://modrinth.com/datapack/structory-towers/version/ZlHUPsT8>) (world data pack, 26.4.1) |
| [Super Factory Manager ( SFM )](<https://www.curseforge.com/minecraft/mc-mods/super-factory-manager>) | [sfm 0.2.30](<https://github.com/horizon-rust/horizon-mods/releases/tag/sfm-0.2.30>) (26.4.1) |
| [Sushi Go Crafting](<https://www.curseforge.com/minecraft/mc-mods/sushigocrafting>) | [sushigocrafting 0.2.31](<https://github.com/horizon-rust/horizon-mods/releases/tag/sushigocrafting-0.2.31>) (26.3) |

### T

| ATM10 project | Horizon candidates |
| --- | --- |
| [The Bumblezone (NeoForge/Forge)](<https://www.curseforge.com/minecraft/mc-mods/the-bumblezone-forge>) | [the\_bumblezone 0.1.21](<https://github.com/horizon-rust/horizon-mods/releases/tag/the_bumblezone-0.1.21>) (26.4.1) |
| [The Undergarden](<https://www.curseforge.com/minecraft/mc-mods/the-undergarden>) | [undergarden 0.2.26](<https://github.com/horizon-rust/horizon-mods/releases/tag/undergarden-0.2.26>) (26.3) |
| [Theurgy](<https://www.curseforge.com/minecraft/mc-mods/theurgy>) | [theurgy 0.2.35](<https://github.com/horizon-rust/horizon-mods/releases/tag/theurgy-0.2.35>) (26.3) |
| [Time in a Bottle](<https://www.curseforge.com/minecraft/mc-mods/time-in-a-bottle>) | [tiab 0.2.18](<https://github.com/horizon-rust/horizon-mods/releases/tag/tiab-0.2.18>) (26.3) |
| [Toast Control](<https://www.curseforge.com/minecraft/mc-mods/toast-control>) | [toastcontrol 0.1.0](<https://github.com/horizon-rust/horizon-mods/releases/tag/toastcontrol-0.1.0>) (26.3) |
| [Tool Belt](<https://www.curseforge.com/minecraft/mc-mods/tool-belt>) | [toolbelt 0.2.16](<https://github.com/horizon-rust/horizon-mods/releases/tag/toolbelt-0.2.16>) (26.4.1) |
| [Torchmaster](<https://www.curseforge.com/minecraft/mc-mods/torchmaster>) | [torchmaster 0.2.18](<https://github.com/horizon-rust/horizon-mods/releases/tag/torchmaster-0.2.18>) (26.3)<br>[torchmaster\_wasm 0.1.0](<https://github.com/horizon-rust/horizon-mods/releases/tag/torchmaster_wasm-0.1.0>) (26.4.1) |
| [Towns and Towers](<https://www.curseforge.com/minecraft/mc-mods/towns-and-towers>) | [Towns and Towers 26.3-datapack](<https://modrinth.com/datapack/towns-and-towers/version/pQmAWlaS>) (world data pack, format only)<br>[towns\_and\_towers\_horizon 1.13.13](<https://github.com/horizon-rust/horizon-mods/releases/tag/towns_and_towers_horizon-1.13.13>) (26.3) |
| [Transfer Labels](<https://www.curseforge.com/minecraft/mc-mods/transfer-labels>) | [transfer\_labels 0.2.29](<https://github.com/horizon-rust/horizon-mods/releases/tag/transfer_labels-0.2.29>) (26.3) |
| [Trash Cans](<https://www.curseforge.com/minecraft/mc-mods/trash-cans>) | [trashcans 0.1.0](<https://github.com/horizon-rust/horizon-mods/releases/tag/trashcans-0.1.0>) (26.4.1) |

### U

| ATM10 project | Horizon candidates |
| --- | --- |
| [Underground Villages](<https://www.curseforge.com/minecraft/mc-mods/underground-villages>) | [underground\_villages 0.1.2](<https://github.com/horizon-rust/horizon-mods/releases/tag/underground_villages-0.1.2>) (26.3, experimental archive pin) |
| [Universal Grid](<https://www.curseforge.com/minecraft/mc-mods/universal-grid>) | [universalgrid 0.2.7](<https://github.com/horizon-rust/horizon-mods/releases/tag/universalgrid-0.2.7>) (26.3) |
| [Utility Vest](<https://www.curseforge.com/minecraft/mc-mods/utility-vest>) | [utilityvest 0.1.18](<https://github.com/horizon-rust/horizon-mods/releases/tag/utilityvest-0.1.18>) (26.3) |

### W

| ATM10 project | Horizon candidates |
| --- | --- |
| [Wither Skeleton Tweaks](<https://www.curseforge.com/minecraft/mc-mods/wither-skeleton-tweaks>) | [wstweaks 0.2.9](<https://github.com/horizon-rust/horizon-mods/releases/tag/wstweaks-0.2.9>) (26.3) |

### X

| ATM10 project | Horizon candidates |
| --- | --- |
| [XNet](<https://www.curseforge.com/minecraft/mc-mods/xnet>) | [xnet 0.2.51](<https://github.com/horizon-rust/horizon-mods/releases/tag/xnet-0.2.51>) (26.4.1) |
| [Xtones Reworked](<https://www.curseforge.com/minecraft/mc-mods/xtones-reworked>) | [xtonesreworked 1.1.1-1.21.1](<https://github.com/horizon-rust/horizon-mods/releases/tag/xtonesreworked-1.1.1-1.21.1>) (26.3, experimental archive pin) |

### Y

| ATM10 project | Horizon candidates |
| --- | --- |
| [YUNG's Better Desert Temples (NeoForge) \[1.20.4 - 1.21.1 ONLY\]](<https://www.curseforge.com/minecraft/mc-mods/yungs-better-desert-temples-neoforge>) | [betterdeserttemples 0.2.4](<https://github.com/horizon-rust/horizon-mods/releases/tag/betterdeserttemples-0.2.4>) (26.3, experimental archive pin) |
| [YUNG's Better Dungeons (NeoForge) \[1.20.4 - 1.21.1 ONLY\]](<https://www.curseforge.com/minecraft/mc-mods/yungs-better-dungeons-neoforge>) | [betterdungeons 0.2.11](<https://github.com/horizon-rust/horizon-mods/releases/tag/betterdungeons-0.2.11>) (26.4.1) |
| [YUNG's Better End Island (NeoForge) \[1.20.4 - 1.21.1 ONLY\]](<https://www.curseforge.com/minecraft/mc-mods/yungs-better-end-island-neoforge>) | [betterendisland 0.2.2](<https://github.com/horizon-rust/horizon-mods/releases/tag/betterendisland-0.2.2>) (26.3) |
| [YUNG's Better Jungle Temples (NeoForge) \[1.20.4 - 1.21.1 ONLY\]](<https://www.curseforge.com/minecraft/mc-mods/yungs-better-jungle-temples-neoforge>) | [betterjungletemples 0.2.0](<https://github.com/horizon-rust/horizon-mods/releases/tag/betterjungletemples-0.2.0>) (26.3, experimental archive pin) |
| [YUNG's Better Mineshafts (NeoForge) \[1.20.4 - 1.21.1 ONLY\]](<https://www.curseforge.com/minecraft/mc-mods/yungs-better-mineshafts-neoforge>) | [bettermineshafts 0.2.18](<https://github.com/horizon-rust/horizon-mods/releases/tag/bettermineshafts-0.2.18>) (26.3) |
| [YUNG's Better Nether Fortresses (NeoForge) \[1.20.4 - 1.21.1 ONLY\]](<https://www.curseforge.com/minecraft/mc-mods/yungs-better-nether-fortresses-neoforge>) | [betterfortresses 0.2.4](<https://github.com/horizon-rust/horizon-mods/releases/tag/betterfortresses-0.2.4>) (26.3, experimental archive pin) |
| [YUNG's Better Ocean Monuments (NeoForge) \[1.20.4 - 1.21.1 ONLY\]](<https://www.curseforge.com/minecraft/mc-mods/yungs-better-ocean-monuments-neoforge>) | [betteroceanmonuments 0.2.2](<https://github.com/horizon-rust/horizon-mods/releases/tag/betteroceanmonuments-0.2.2>) (26.3, experimental archive pin) |
| [YUNG's Better Witch Huts (NeoForge) \[1.20.4 - 1.21.1 ONLY\]](<https://www.curseforge.com/minecraft/mc-mods/yungs-better-witch-huts-neoforge>) | [betterwitchhuts 0.2.0](<https://github.com/horizon-rust/horizon-mods/releases/tag/betterwitchhuts-0.2.0>) (26.3, experimental archive pin) |
| [YUNG's Extras (NeoForge) \[1.20.4 - 1.21.1 ONLY\]](<https://www.curseforge.com/minecraft/mc-mods/yungs-extras-neoforge>) | [yungsextras 0.2.10](<https://github.com/horizon-rust/horizon-mods/releases/tag/yungsextras-0.2.10>) (26.3) |

## Other packages in the Infinity profiles (35)

These package pins have no ATM10 project match in the current snapshot.

- [autopickup 1.4.21](<https://github.com/horizon-rust/horizon-mods/releases/tag/autopickup-1.4.21>) (26.4.1, experimental archive pin)
- [betterpingdisplay 1.0.2](<https://github.com/horizon-rust/horizon-mods/releases/tag/betterpingdisplay-1.0.2>) (26.4.1, experimental archive pin)
- [blockmeter 0.1.0](<https://github.com/horizon-rust/horizon-mods/releases/tag/blockmeter-0.1.0>) (26.3, experimental archive pin)
- [boatiview 1.0.3](<https://github.com/horizon-rust/horizon-mods/releases/tag/boatiview-1.0.3>) (26.4.1, experimental archive pin)
- [clickthrough 0.3.1](<https://github.com/horizon-rust/horizon-mods/releases/tag/clickthrough-0.3.1>) (26.3, experimental archive pin)
- [day\_counter 1.0.0](<https://github.com/horizon-rust/horizon-mods/releases/tag/day_counter-1.0.0>) (26.3, experimental archive pin)
- [durabilityviewer 1.13.1](<https://github.com/horizon-rust/horizon-mods/releases/tag/durabilityviewer-1.13.1>) (26.3, experimental archive pin)
- [easymagic 0.4.3](<https://github.com/horizon-rust/horizon-mods/releases/tag/easymagic-0.4.3>) (26.4.1, native trial)
- [flesh\_to\_leather 1.0.0](<https://github.com/horizon-rust/horizon-mods/releases/tag/flesh_to_leather-1.0.0>) (26.3, experimental archive pin)
- [grindenchantments 0.4.2](<https://github.com/horizon-rust/horizon-mods/releases/tag/grindenchantments-0.4.2>) (26.4.1, native trial)
- [infinity\_nexus\_core 1.0.1](<https://github.com/horizon-rust/horizon-mods/releases/tag/infinity_nexus_core-1.0.1>) (26.4.1, experimental archive pin)
- [infinity\_nexus\_miner 1.0.2](<https://github.com/horizon-rust/horizon-mods/releases/tag/infinity_nexus_miner-1.0.2>) (26.4.1, experimental archive pin)
- [inventory\_hud\_next 1.0.0](<https://github.com/horizon-rust/horizon-mods/releases/tag/inventory_hud_next-1.0.0>) (26.4.1, experimental archive pin)
- [item\_scroller 0.5.1](<https://github.com/horizon-rust/horizon-mods/releases/tag/item_scroller-0.5.1>) (26.3, experimental archive pin)
- [karak\_house 0.2.0](<https://github.com/horizon-rust/horizon-mods/releases/tag/karak_house-0.2.0>) (26.3, experimental archive pin)
- [kotost\_gems 0.2.0](<https://github.com/horizon-rust/horizon-mods/releases/tag/kotost_gems-0.2.0>) (26.3, experimental archive pin)
- [kotost\_mage\_items 0.6.2](<https://github.com/horizon-rust/horizon-mods/releases/tag/kotost_mage_items-0.6.2>) (26.3, experimental archive pin)
- [librarian\_filter 0.1.0](<https://github.com/horizon-rust/horizon-mods/releases/tag/librarian_filter-0.1.0>) (26.3, experimental archive pin)
- [nismos\_better\_double\_doors 1.0.1](<https://github.com/horizon-rust/horizon-mods/releases/tag/nismos_better_double_doors-1.0.1>) (26.3, experimental archive pin)
- [papillon\_combat 1.1.0](<https://github.com/horizon-rust/horizon-mods/releases/tag/papillon_combat-1.1.0>) (26.4.1, experimental archive pin)
- [right\_click\_crops 2.0.1](<https://github.com/horizon-rust/horizon-mods/releases/tag/right_click_crops-2.0.1>) (26.3, experimental archive pin)
- [salvage 1.2.0](<https://github.com/horizon-rust/horizon-mods/releases/tag/salvage-1.2.0>) (26.3, experimental archive pin)
- [shulkerboxtooltip\_hzn 1.0.3](<https://github.com/horizon-rust/horizon-mods/releases/tag/shulkerboxtooltip_hzn-1.0.3>) (26.4.1, experimental archive pin)
- [silk\_spawners 1.3.0](<https://github.com/horizon-rust/horizon-mods/releases/tag/silk_spawners-1.3.0>) (26.3, experimental archive pin)
- [snaplook 0.1.1](<https://github.com/horizon-rust/horizon-mods/releases/tag/snaplook-0.1.1>) (26.4.1, experimental archive pin)
- [things 0.4.3](<https://github.com/horizon-rust/horizon-mods/releases/tag/things-0.4.3>) (26.4.1, native trial)
- [totemcounter 1.1.8](<https://github.com/horizon-rust/horizon-mods/releases/tag/totemcounter-1.1.8>) (26.4.1, experimental archive pin)
- [trinkets 0.4.4](<https://github.com/horizon-rust/horizon-mods/releases/tag/trinkets-0.4.4>) (26.4.1, native trial)
- [universalbonemeal 0.4.2](<https://github.com/horizon-rust/horizon-mods/releases/tag/universalbonemeal-0.4.2>) (26.4.1, native trial)
- [useful\_armory 0.1.6](<https://github.com/horizon-rust/horizon-mods/releases/tag/useful_armory-0.1.6>) (26.3, experimental archive pin)
- [vastdepths 0.4.2](<https://github.com/horizon-rust/horizon-mods/releases/tag/vastdepths-0.4.2>) (26.3, experimental archive pin)
- [villages 1.0.0](<https://github.com/horizon-rust/horizon-mods/releases/tag/villages-1.0.0>) (26.3, experimental archive pin)
- [wildruins 1.0.0](<https://github.com/horizon-rust/horizon-mods/releases/tag/wildruins-1.0.0>) (26.3, experimental archive pin)
- [yungsbridges 0.4.2](<https://github.com/horizon-rust/horizon-mods/releases/tag/yungsbridges-0.4.2>) (26.4.1, native trial)
- [zoom 3.0.5](<https://github.com/horizon-rust/horizon-mods/releases/tag/zoom-3.0.5>) (26.3, experimental archive pin)
