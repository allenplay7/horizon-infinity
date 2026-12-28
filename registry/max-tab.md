# Max 119 in Horizon Modpacks

**29 December 2026.** The public [Max listing](https://playhorizon.dev/mods/horizon_infinity_max) still installs the [56-mod edition](editions.md). The private 119-mod test keeps the same Max ID in an isolated catalog. Horizon Launcher 0.2.147 found Max through its Modpacks search, installed all 119 archives and registered a new instance. We used the stock launcher commands. The full graphical walkthrough remains open.

## Installing the private test

1. Open the test catalog in Horizon Launcher. In **Mods → Modpacks**, choose **Horizon Infinity: Max**. Check for **0.1.0-rc.119.2** before installing. A listing for **0.1.0-rc.1** is the public 56-mod pack.
2. Use Minecraft **26.4.1** and Nightly **2026-12-28** (`0ee5716`). Use a short game directory on Windows. A deeply nested folder failed while staging the world registration archive.
3. Select **Max** in the instance list. The launcher left the previous instance selected after installation. Review the 33 native projects in **Mods**. They run with your account's permissions. Only enable and build them if you trust them. The other 86 mods start enabled.
4. Check for **33 compiled and zero left out**. Horizon can select a partially successful build. Stop if the engine, counts or version differ. Use a fresh test world and keep previous saves on the build that created them.

## Why the engine changed

A fresh native build on `0342a42` stopped when Horizon's release list no longer supplied its source pin. With the old package set on `0ee5716`, the launcher reported success and selected a build with only 24 compiled mods. We left that instance unopened. The [new lock](max-tab.json) updates the engine declarations for Crafting Pad, Easy Magic, Grind Enchantments, Iron Furnaces Foundry, Radiant Gear, Things, Trinkets, Universal Bonemeal and YUNG's Bridges. Their gameplay sources and resources are unchanged.

| Private candidate | Matching public packages at test time | Installed | Active before native review |
| --- | ---: | ---: | ---: |
| rc.119 on a prepared profile with eight prior approvals | 88/119 | 119 | 94 |
| rc.119.1 on a fresh profile | 83/119 | 119 | 86 |
| rc.119.2 targeting Nightly 0ee5716 | 76/119 | 119 | 86 |

The fresh installer used to reject ClickThrough because its older SDK imported retired clipboard functions. Rebuilding ClickThrough, Clumps, Item Scroller, Nismo's Better Double Doors and Right-Click Crops against `0342a42` removed ten unused imports. Rust sources and capabilities stayed the same. The [two sets of archive hashes](max-tab.json) keep the variants separate. All 30 WASM modules in the revised build passed the import check.

## Playing with Jade and JEI

Aim at a block and press **Numpad 0** to toggle Jade. Open the inventory, hover over an item and press **R** to see its recipe. At a crafting table, use **+** to move available ingredients into the grid.

The full test uses Jade for Horizon 0.1.4 in the tooltip slot previously occupied by GearBox WAILA and the existing native JEI `0.10.12+foundry.17.2`. The other 118 project IDs stay the same. Loading two tooltip providers or two recipe viewers together fails the verification.

On the registered build, Jade correctly labeled a crafting table and toggled with Numpad 0. We supplied one apple crate and nine apples in a fresh Survival world. JEI displayed the recipe and filled the nine crafting slots. The player crafted a second crate and still had both after restarting. The test launched the selected client directly in the isolated pack home. The public Modpacks listing and signed-in graphical Play path remain separate checks.

The launcher built all 33 native mods directly from the registered instance and selected the resulting engine. Our verifier checked every archive, the installed source trees, 35 library hashes, seed drops and the quarry fix. The dedicated loopback server started with the matching 104 IDs, including 15 WASM modules. It saved the Overworld, Nether and End before exiting. This run had no players and no extra world ZIPs. It skipped ten structure pools.

With the proposed launcher override routine, a separate new world enabled all 14 ZIPs. JEI, Jade and the two-crate restart passed again. All 27 files in the first world stayed byte-identical. The [overlay audit](../tests/max-registered.json) verified 508 loot tables, 122 recipes and corrections for 62 template pools. Horizon still skipped 13 world-generation files and left the Storage Delight client command out of completion.

First launch loaded 30 WASM modules in 187 seconds of module processing on this Windows test PC. Reload took 50 seconds for that step. The observed cache reached 1,393,065,656 bytes, above the engine's 1 GiB retention target. These timings exclude game loading and the initial native build.

The [earlier tests](../tests/max-tab.json) used a separately built client on `0342a42`. Those runs verified both viewers on the original and clean-install variants. The [registered build record](../tests/max-registered.json) tracks the later launcher trial independently.

The smaller trial with public `jei_horizon` 0.5.0 and Jade kept the 56 existing pins. A first launch and reload passed. A later launch stopped JEI at the 100 ms WASM deadline. Hold that release. The private [batched JEI fix](../pack/jei-batches.json) passed the crafting and restart test in a copy. It is a separate WASM implementation.

## What still needs to ship

- The [catalog comparison](../database/max-registry.json) tracks all 119 pins. At the last test, 12 projects had no public listing, 24 required versions were missing and seven files differed under the same version. A scheduled check reports changes without moving pins. Publication requires the matching builds, owner review and permission to distribute their contents.
- The stock installer accepts four resource packs and settings but rejects `overrides/new-world-datapacks/`. The separate rc.119.3 candidate adds [14 world ZIPs](max-world-packs.md) to the same 119 dependencies. Isolated tests of the proposed launcher change verified a 56-to-119 upgrade, rollback, preservation of existing saves and settings, and all 14 archive hashes. Public launcher and registry support are still pending.
- A proposed Play check detects partial native builds, changed archive contents and missing installed projects while preserving optional disables. The checks used isolated Rust tests. A full graphical build and clean approved walkthrough are still needed.
- Startup and crafting checks do not cover every machine or multiplayer interaction. Keep client and server builds matched.

## Maintainer checks

Use an isolated registry profile and a [verified local Max source](../docs/max.md). Check the fresh profile immediately after import. Once the authorized native build finishes, export a fresh instance list and check the selected build. The checks do not enable mods or grant trust.

```powershell
python tools/watch-max.py
python tools/max_modules.py
python tools/max_tab.py registered --source $verifiedMaxProfile --index $privateIndex --check-home $freshPackHome
horizon-launcher instance list --json | Set-Content -Encoding utf8 instances.json
python tools/max_registered.py $freshPackHome $versions instances.json --log $clientLog --server $serverFolder $serverLog
python tools/max_jade.py $freshPackHome $clientLog --toggle $shownPng $hiddenPng
python tools/max_overlays.py $freshPackHome $clientLog --world MaxFoundry --tab-build $nativeReceipt --registered
```

`watch-max.py --require-listed` fails until every exact archive and the pack are listed. `max_modules.py --world-packs DIR` also verifies the separate registration companion from its five locked inputs. The last overlay check requires a world created with all 14 ZIPs. Use `registered` and `seeded` for the current candidates, or `full`, `cold` and `worlds` to reproduce previous tests. Keep private archives, source trees and test catalogs local.
