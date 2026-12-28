# Max 119 in Horizon Modpacks

**Status on 28 December 2026** — The public [Max listing](https://playhorizon.dev/mods/horizon_infinity_max) is still the [56-mod edition](editions.md). The 119-mod trials below use the same Max ID in isolated test folders. They are private registry previews. Players cannot yet download these versions from the default catalog.

## What works

Horizon Launcher 0.2.147 found Max using its own Horizon Modpacks search and installed the candidate through its normal registry installer. We checked the launcher's instance list, every archive on disk, the pack receipt, the display settings and the activation flags. All 119 files came from registry references. The test used the launcher's command line with a local test catalog. First-run privacy choices stopped the graphical walkthrough.

| Max build | Matching public archives | Fresh installation | Native approvals pending |
| --- | ---: | --- | ---: |
| Prepared Nightly 0342a42, rc.119 | 88/119 | 119 downloaded, 94 enabled | 25 in a lab with eight prior approvals |
| Empty launcher profile, rc.119.1 | 83/119 | 119 downloaded, 86 enabled | All 33 |

On Windows, use a short game directory. In a deeply nested test path the launcher failed to stage the local world registration mod. A shorter directory installed the same 119 archives and registered the pack.

The fresh installer used to reject ClickThrough because its older SDK imported retired clipboard functions. Rebuilding ClickThrough, Clumps, Item Scroller, Nismo's Better Double Doors and Right-Click Crops against `0342a42` removed ten unused imports. Rust sources and capabilities stayed the same. The [two sets of archive hashes](max-tab.json) keep the variants separate. All 30 WASM modules in the revised build passed the import check.

**Before playing a registry preview**, review the 33 native projects. They run with your account's permissions. Use the published Nightly `0342a42` for Minecraft 26.4.1. Horizon requires the approved mods to be enabled and built in Mods. Confirm that the build includes all 33 and excludes none. Play can otherwise start a partial game. Keep existing worlds on their original profiles.

## Playing with Jade and JEI

Aim at a block and press **Numpad 0** to toggle Jade. Open the inventory, hover over an item and press **R** to see its recipe. At a crafting table, use **+** to move available ingredients into the grid.

The full test uses Jade for Horizon 0.1.4 in the tooltip slot previously occupied by GearBox WAILA and the existing native JEI `0.10.12+foundry.17.2`. The other 118 project IDs stay the same. Loading two tooltip providers or two recipe viewers together fails the verification.

We used a separate, previously built native client and checked its source hashes against all 33 packages. The client and saved world checks are independent of the launcher's native approval process. On both 119-mod sets the game loaded 119 IDs, including 104 shared with the server. The test supplied one apple crate and nine apples. Jade identified the crafting table. JEI showed the nine-apple recipe, filled every slot and produced one new crate. The saved player was at `160, 78, 160`, facing the table at `162, 79, 160`. [Test record](../tests/max-tab.json)

The smaller trial with public `jei_horizon` 0.5.0 and Jade kept the 56 existing pins. A first launch and reload passed. A later launch stopped JEI at the 100 ms WASM deadline. Hold that release. The private [batched JEI fix](../pack/jei-batches.json) passed the crafting and restart test in a copy. It is a separate WASM implementation.

## What still needs to ship

- In the fresh-profile build, 12 Infinity modules have no public project record, 16 versions are missing and eight archive hashes differ from the versions on record. Each must pass ownership, license and registry review. Iron Furnaces, Mekanism and Occultism have matching release files outside the registry. Replacing a missing fix with an older listing can break dependencies or gameplay.
- The stock installer accepts the settings and all four resource packs. It rejects `overrides/new-world-datapacks/`. The full game trial supplied 14 ZIPs in the engine's new-world folder before world creation. The engine copied and enabled them in the new worlds. A proposed launcher change passed a separate Rust check with the 119 references, 14 ZIPs and an unchanged existing save. The public launcher and registry checker still need that support.
- A second proposed launcher change checks enabled and pending native projects before Play. The isolated checks reject a partial build and retain deliberate optional disables. Full launcher integration and an approved clean native build through the player UI still need verification.
- The overlays supply two replacement noise definitions and correct 62 template pools. The game still ignores 13 world generation files across four upstream packs. Storage Delight's client command is absent from completion. These startup and crafting checks do not cover every machine or multiplayer interaction.

## Maintainer checks

These commands are for validating pack changes. The player installation path is Horizon's Modpacks tab. The tools never grant native trust.

```powershell
python tools/max_tab.py cold --index index.json
python tools/max_tab.py full --index index.json
python tools/max_tab.py cold --source $verifiedMaxProfile --output $privateDirectory
python tools/max_tab.py cold --source $verifiedMaxProfile --index $privateIndex --check-home $freshPackHome
python tools/max_overlays.py $gameHome $clientLog --world InfinityGuideCold --tab-build $nativeReceipt --cold
python tools/max_jade.py $gameHome $clientLog --toggle $shownPng $hiddenPng
```

The public catalog checks deliberately fail until all pin mismatches are resolved. Use a separate output directory for each draft. `full` reproduces the prepared-engine test, `cold` the fresh profile, and `worlds` the prepared build with the proposed world override. Use a verified [Max profile](../docs/max.md) for local assets. The pack archives, private registry and source trees stay local. The catalog comparison checks exact IDs, kinds, versions, hashes and revocations. Horizon's checker must also validate the archives and dependencies.
