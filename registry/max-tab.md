# Max 119 in Horizon Modpacks

**29 December 2026.** The public [Max listing](https://playhorizon.dev/mods/horizon_infinity_max) still installs the [56-mod edition](editions.md). The private 119-mod test keeps the same Max ID in an isolated catalog. Horizon Launcher 0.2.147 found Max through its Modpacks search, installed all 119 archives and registered a new instance. We used the stock launcher commands. The full graphical walkthrough remains open.

## Installing the private test

1. Open the test catalog in Horizon Launcher. In **Mods → Modpacks**, choose **Horizon Infinity: Max**. Check for **0.1.0-experimental.119.7** before installing. This version includes the terrain fixes and the Lootr update. A listing for **0.1.0-rc.1** is the public 56-mod pack.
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
| experimental.119.5 with three updated packages | 74/119 | 119 | 86 |
| experimental.119.6 with two further terrain fixes | 72/119 | 119 | 86 |
| experimental.119.7 with Lootr and Frontier | 72/119 | 119 | 86 |

The fresh installer used to reject ClickThrough because its older SDK imported retired clipboard functions. Rebuilding ClickThrough, Clumps, Item Scroller, Nismo's Better Double Doors and Right-Click Crops against `0342a42` removed ten unused imports. Rust sources and capabilities stayed the same. The [two sets of archive hashes](max-tab.json) keep the variants separate. All 30 WASM modules in the revised build passed the import check.

## Playing with Jade and JEI

Aim at a block and press **Numpad 0** to toggle Jade. Open the inventory, hover over an item and press **R** to see its recipe. At a crafting table, use **+** to move available ingredients into the grid.

The full test uses Jade for Horizon 0.1.4 in the tooltip slot previously occupied by GearBox WAILA and the existing native JEI `0.10.12+foundry.17.2`. The other 118 project IDs stay the same. Loading two tooltip providers or two recipe viewers together fails the verification.

On the registered build, Jade correctly labeled a crafting table and toggled with Numpad 0. We supplied one apple crate and nine apples in a fresh Survival world. JEI displayed the recipe and filled the nine crafting slots. The player crafted a second crate and still had both after restarting. The test launched the selected client directly in the isolated pack home. The public Modpacks listing and signed-in graphical Play path remain separate checks.

The launcher built all 33 native mods directly from the registered instance and selected the resulting engine. Our verifier checked every archive, the installed source trees, 35 library hashes, seed drops and the quarry fix. The dedicated loopback server started with the matching 104 IDs, including 15 WASM modules. It saved the Overworld, Nether and End before exiting. This run had no players and no extra world ZIPs. It skipped ten structure pools.

With the proposed launcher override routine, a separate new world enabled all 14 ZIPs. JEI, Jade and the two-crate restart passed again. All 27 files in the first world stayed byte-identical. The [overlay audit](../tests/max-registered.json) verified 508 loot tables, 122 recipes and corrections for 62 template pools. Horizon still skipped 13 world-generation files and left the Storage Delight client command out of completion.

First launch loaded 30 WASM modules in 187 seconds of module processing on this Windows test PC. Reload took 50 seconds for that step. The observed cache reached 1,393,065,656 bytes, above the engine's 1 GiB retention target. These timings exclude game loading and the initial native build.

A separate assisted Survival save verified Crafting Pad's 3×3 grid, the Trinkets charm slot and Easy Magic's retained inputs. The second session confirmed that clicking a totem in the Trinkets inventory equips it immediately. Use an empty hand to interact with the enchanting table, since holding the pad opens its grid. On restart the totem was still worn, the table retained one book and two lapis, and an iron furnace retained two ingots. Collecting those ingots awarded 1 XP in this run. A separate test below covers a different player collecting the smelted items.

The [earlier tests](../tests/max-tab.json) used a separately built client on `0342a42`. Those runs verified both viewers on the original and clean-install variants. The [registered build record](../tests/max-registered.json) tracks the later launcher trial independently.

The smaller trial with public `jei_horizon` 0.5.0 and Jade kept the 56 existing pins. A first launch and reload passed. A later launch stopped JEI at the 100 ms WASM deadline. Hold that release. The private [batched JEI fix](../pack/jei-batches.json) passed the crafting and restart test in a copy. It is a separate WASM implementation.

## Testing repairs without world ZIPs

The [experimental.119.5 trial](../tests/max-repaired.json) uses a fresh instance and the same 119 IDs. Six Powah ore tables use the corrected Silk Touch condition. Sixty Repurposed Structures template pools split entries with weights over 150. A file comparison verifies unchanged totals for each distinct element and preserves every other pool field. The first-run Chunk Map configuration uses a smaller bottom-right map so the recipe notifications can appear. Existing player positions remain configurable. A rebuild of the previous map matched the source and API imports but produced different WASM bytes. The new package has its own version and checksum.

In MaxOreLab the smaller map left the recipe notifications and Jade visible together at 1280×720. JEI transferred nine apples into the crafting grid. Both crates survived a restart along with the results of 12 ore tests. With the supplied diamond pickaxe, poor, regular and dense ore dropped 1, 2 and 4 raw uraninite respectively for both stone types. With Silk Touch, each of the six blocks dropped itself. Both sessions loaded the corrected loot tables and pools without their earlier validation failures. Natural mineshaft frequency remains unmeasured.

The default catalog needs two further project updates for these changes. At the latest check 74 of the 119 packages matched. The remaining 45 comprise 12 unpublished projects, 26 missing versions and seven mismatched archives. Select `repaired` explicitly for this version when running the checks below.

## Two players on a dedicated server

The [saved multiplayer results](../tests/max-repaired.json) use the same 119.5 engine on both clients and a matching dedicated server with 104 shared mods. The server ran on loopback without world ZIPs. Two Survival players connected in sequence. OreMaker used JEI to transfer nine supplied apples and craft a second crate. Jade identified the crafting table and toggled off and on. The initial chat warning partly covered the tooltip until it cleared.

OreMaker smelted two raw iron in the Foundry iron furnace and two raw gold in a vanilla furnace, using one coal in each. After OreMaker left, OreTester collected both pairs of ingots. The iron yielded 1 XP and the gold yielded 2 XP in this run. Reopening and clicking each empty output yielded nothing. Jade also identified the modded iron furnace.

Both guests reported zero packet decode errors. After a clean save and shutdown we read the player and chunk files. OreMaker kept both crates and 0 XP. OreTester kept the four ingots and 3 XP. Both machines had empty inventories and no smelting credit. The vanilla furnace still had burn time. This run leaves simultaneous collection and automation untested.

## Finding Silent Gems ore in new terrain

The [experimental.119.6 test](../tests/max-terrain.json) used the stock launcher with a fresh local catalog. It kept the same 119 projects. The two changed packages are content mods. All 33 native project archives matched 119.5 byte for byte, so this test reused its verified engine. A separate blank-profile import registered all 119, left the previous instance selected and retained Max after manual selection.

The engine skipped 28 Silent Gems definitions under `configured_feature`. Moving them to `feature` preserved their contents. The repaired placements appeared in 123 Overworld, 10 Nether and 5 End biomes. Converting two Regions Unexplored noise definitions let the engine load both.

A Spectator scan of fresh terrain in MaxTerrain found every Silent Gems ore family expected in each dimension. We searched a cube of radius 56 at each location and placed no ore.

| Dimension | Scan center | Ore families | Ore blocks found |
| --- | --- | ---: | ---: |
| Overworld | 160, −16, 160 | 11 | 3,014 |
| Nether | 160, 55, 160 | 8 | 2,086 |
| End | 5, 43, 5 | 9 | 2,777 |

After switching back to Survival and restarting, the table, both JEI test crates and 17 sampled Overworld ore positions remained intact. These counts describe one seed. They do not establish ore balance. Other terrain limitations remain. Repurposed Structures still references 81 missing feature definitions across 82 placements. Its archive lacks those definitions. Regions Unexplored still has unsupported features and decorations. This build requires 47 public package updates or additions, including 12 unpublished modules, 28 missing versions and seven archive mismatches.

## Updating Lootr without losing the Max listing

The private 119.7 trial pairs Lootr `0.4.8+hz.0ee5716` with Infinity Expedition Frontier `0.1.1+hz.0ee5716`. Both the add-on manifest and the catalog version record need the exact new Lootr requirement. When only the archive had the change, Horizon's search returned no matches for Max. Updating the dependency row restored the result. The [catalog checker](../tools/max_tab.py) now flags this mismatch. The previous Frontier package and the other 117 Max pins remain reproducible.

The updated Lootr source passed 94 Rust tests and 83 tooling tests. The stock launcher installed all 119 projects from the corrected test index and compiled the 33 native projects. Our checker verified all 35 libraries and found no exclusions. The package remains a local compatibility preview.

The [MaxLoot Survival test](../tests/max-loot.json) checked Jade and used JEI to craft a second apple crate. We prepared a seeded dungeon chest and collected ten items from six slots. The initial controller looked for an inventory instead of the Personal Loot container. We continued from the open chest and corrected the check. The same player retained all ten items and both crates after a restart. The chest stayed empty, the claim count remained one, and both Lootr advancements and the Frontier milestone stayed unlocked. Another player's personal claim in the same chest remains untested on this build.

## What still needs to ship

- The [catalog comparison](../database/max-registry.json) tracks all 119 pins. For rc.119.2 at the last test, 12 projects had no public listing, 24 required versions were missing and seven files differed under the same version. A scheduled check reports changes without moving pins. Publication requires the matching builds, owner review and permission to distribute their contents.
- The stock installer accepts four resource packs and settings but rejects `overrides/new-world-datapacks/`. The separate rc.119.3 candidate adds [14 world ZIPs](max-world-packs.md) to the same 119 dependencies. Isolated tests of the proposed launcher change verified a 56-to-119 upgrade, rollback, preservation of existing saves and settings, and all 14 archive hashes. Public launcher and registry support are still pending.
- A proposed Play check detects partial native builds, changed archive contents and missing installed projects while preserving optional disables. The checks used isolated Rust tests. A full graphical build and clean approved walkthrough are still needed.
- Startup and crafting checks do not cover every machine or multiplayer interaction. Keep client and server builds matched.

## Maintainer checks

Use an isolated registry profile and a [verified local Max source](../docs/max.md). Check the fresh profile immediately after import. Once the authorized native build finishes, export a fresh instance list and check the selected build. The checks do not enable mods or grant trust.

```powershell
python tools/watch-max.py
python tools/max_modules.py
python tools/watch-max.py --target repaired
python tools/watch-max.py --target terrain
python tools/watch-max.py --target loot --require-listed --index $privateLootIndex --output $trialReport
python tools/max_modules.py --target loot
python tools/max_tab.py terrain --source $verifiedMaxProfile --index $terrainIndex --check-home $terrainHome
python tools/max_registered.py $terrainHome $versions terrain-instances.json --target terrain --log $terrainLog
python tools/max_terrain.py --home $terrainHome --cache $terrainModContentFolder --log $terrainLog
python tools/max_repaired.py $freshPackHome $experimentalHome
python tools/max_registered.py $experimentalHome $versions experimental-instances.json --target repaired --log $experimentalLog
python tools/max_tab.py registered --source $verifiedMaxProfile --index $privateIndex --check-home $freshPackHome
horizon-launcher instance list --json | Set-Content -Encoding utf8 instances.json
python tools/max_registered.py $freshPackHome $versions instances.json --log $clientLog --server $serverFolder $serverLog
python tools/max_jade.py $freshPackHome $clientLog --toggle $shownPng $hiddenPng
python tools/max_overlays.py $freshPackHome $clientLog --world MaxFoundry --tab-build $nativeReceipt --registered
```

`watch-max.py --require-listed` fails until every exact archive and the pack are listed. `max_modules.py --world-packs DIR` also verifies the separate registration companion from its five locked inputs. The last overlay check requires a world created with all 14 ZIPs. Use `registered` for rc.119.2, `seeded` for the proposed world ZIP integration, `repaired` for experimental.119.5 `terrain` for experimental.119.6 and `loot` for experimental.119.7. The earlier tests use `full`, `cold` and `worlds`. Keep private archives, source trees and test catalogs local.
