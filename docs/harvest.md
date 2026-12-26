# Harvest trial

**For testers only.** These additions passed package inspection on Horizon 26.4.1 build `0342a42`. The shared Windows build ran in a [two-player trial](harvest-results.md). Only the reported interactions were tested. Keep your regular world on its current version.

| Gameplay | Additions |
| --- | --- |
| Farming and cooking | [Farmer’s Delight 0.5.6](https://github.com/lavoide/horizon-ports/tree/main/farmersdelight), [Expanded Delight 0.6.2](https://github.com/lavoide/horizon-ports/tree/main/expandeddelight), [Storage Delight 0.2.7](https://github.com/AdLf0208/storage_delight), [End’s Delight 2.5-horizon.5](https://github.com/lavoide/horizon-ports/tree/main/ends_delight), [Nether’s Delight 4.1.1-horizon.5](https://github.com/lavoide/horizon-ports/tree/main/nethersdelight), [Ocean’s Delight 1.0.2-horizon.4](https://github.com/lavoide/horizon-ports/tree/main/oceansdelight), [Mystical Agriculture 0.2.46](https://github.com/AdLf0208/mystical_agriculture) |
| Power | [Powah 0.2.78](https://github.com/AdLf0208/powah_rearchitected), [Extreme Reactors 0.2.38](https://github.com/AdLf0208/extreme_reactors) |
| Storage and automation | [Functional Storage 0.2.31](https://github.com/AdLf0208/functional_storage), [Ender Storage 0.2.26](https://github.com/AdLf0208/ender_storage_1_8), [DimStorage 0.2.37](https://github.com/AdLf0208/dimstorage), [Integrated Dynamics 0.2.49](https://github.com/AdLf0208/integrated_dynamics), [XNet 0.2.51](https://github.com/AdLf0208/xnet) |
| Equipment and crafting | [Radiant Gear 0.4.2](https://github.com/lavoide/horizon-ports/tree/main/radiantgear), [Crafting Pad 0.4.1](https://github.com/lavoide/horizon-ports/tree/main/craftingpad) |

## What changed?

Thirteen native projects join the ten from the [field trial](trial-results.md). Radiant Gear and Crafting Pad target this exact engine build. Eleven target an earlier commit of the same game version and passed a [comparison of their recorded API usage](fit-candidates.md). The three dimension and ocean food add-ons contain no native code. The [lock file](../pack/harvest.json) records versions, licenses and checksums.

Two optional pack additions supply a [Powah casing recipe](../integrations/energy/README.md) and [three furnace recipes for Occultism dusts](../integrations/materials/occultism-dust-smelting/README.md). The original ports stay unchanged. With both additions the expected totals are 56 packages on a guest and 49 on the server. AutoPickup runs only on the server.

## Stage once

Use one stopped [disposable field trial](trial-build.md#stage-the-full-trial-once) and its existing SDK directory containing `sdk.json` and `surface.json`. Set `$sdk` to that directory. Run from the pack root. Check each command's result before continuing. The first command only inspects the proposed changes.

```powershell
python tools/stage-harvest.py --sdk $sdk --stage .\trial
python tools/stage-harvest.py --sdk $sdk --stage .\trial --apply
python tools/stage-recipes.py .\trial\native-source .\trial\client .\trial\server --apply
```

All profiles must be on the same drive. Shared files use hard links. Replace archives as whole files when updating. Review all native sources and build dependencies before granting trust. The next step is a [client and server build](trial-build.md) from the same source directory. Verify the resulting files before starting either side.

```powershell
python tools/check-trial.py .\trial\native-source $clientBuild --server .\trial-engine --harvest
```

Use a new world. Removing the added mods can lose blocks and items. For rollback, start the earlier build with its original mod list and a world last saved by that build.
