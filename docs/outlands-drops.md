# Moving machines and upgrading a Miner

Use the [full Outlands installer](setup.md) on the host and every client. Keep older saves on their original setup. These changes ship in the existing compatibility ZIP and a matched pair of Infinity Nexus packages. The six-ZIP option and original launcher pack do not include them.

## Recover AE2 machines with a pickaxe

**Before moving a Charger, Crank or Growth Accelerator, check your build.** The original combination of AE2 and Infinity Core lost all three machines with stone, iron and diamond pickaxes. Empty machines first. A stronger pick alone does not fix this.

New full Outlands installs with Expedition and new Workshop completions include the fix in Infinity Core `0.1.0+infinity.1`. The filename stays `infinity_core-0.1.0.hmod`. The [local build](../tools/ae2-harvest.py) adds four AE2 blocks to the pickaxe tag. All original recipes and assets stay identical. This repair does not change registry RC2 or old release downloads. It needs Infinity Core. The [separate AE2 port change](https://github.com/allenplay7/ae2-horizon/commit/ed390578f12144bb7bc412a542004fd4fbdfee55) adds the same four entries directly to the port. It is on a fork branch and has not been tested as a Preview 13 build.

### Upgrade an existing installation

1. Stop the game and server. Back up each profile and its world. Test the upgrade on a copy first.
2. For **Workshop**, use [Repair Workshop](workshop-terminal.md#update-workshop). For **full Outlands**, run the following from a current source checkout. Replace the example paths with the folders containing `horizon-mods`. Solo players need only one `--client` path.

```powershell
python tools/repair-outlands-core.py --apply --server .\Server --client .\West --client .\East
python tools/check-outlands-pair.py --server .\Server --client .\West --client .\East
```

3. Check a solo profile with `python tools/check-outlands.py .\West --files-only`. Look for **AE2 pickaxe repair verified**. If every named profile uses the native viewer, add `--native-jei` to the repair command, the pair check and any individual file checks. When a host is included, the repair stops before writing if [Compact Blocks versions differ](compression.md#match-compact-blocks-on-every-computer).
4. On first open, Horizon can report a change from Infinity Core `0.1.0` to `0.1.0+infinity.1`. Use **Back Up and Open** if this is the only expected change. Investigate unfamiliar changes before loading. The dedicated server logs the version change.
5. To revert the Outlands archive, stop every profile and rerun the repair command with `--restore` in place of `--apply`. This restores the original drop behavior. The tool leaves saves alone and cannot bring back lost blocks.

### What the tests covered

In the [solo comparison](../tests/ae2-harvest.json), adding the tag only to a world ZIP still lost the three machines. With the Core repair, stone, iron and diamond pickaxes each recovered one Charger, Crank, Growth Accelerator and Not So Mysterious Cube. All 12 blocks survived restart. A loaded Charger also returned its Certus crystal. On the older builds the cube tests timed out before the block broke. We did not count those as losses.

On a [local server with the optional AE2 terminal patch](../tests/ae2-harvest-pair.json), two Survival guests mined each block at the same time. One pickaxe took one point of wear per break. With both inventories full, both clients reported the same drops. The hopper below the second loaded Charger caught exactly one Charger and one crystal. The first pair stayed in a barrel. After restart, the guests took one pair each and both containers were empty. The server supplied materials, blocks, power and travel. This test used two clients on one PC.

## Tested update to avoid

Keep the full installer’s matched Core `1.0.1+infinity.1` and Miner `1.0.2+infinity.1`. The newer registry Core `1.0.2` and Miner `1.0.3` [built together](../database/candidates.json), but a [fresh server test](../tests/miner-update.json) reproduced duplicate inventory drops for both sizes of Miner. The server-command control returned the right amounts. Testing with a Survival guest caught the problem.

## Moving equipment

- **Wood Structure** needs an axe. An iron axe and a netherite axe each recovered one block. An iron pickaxe destroyed the wood without a drop.
- **Stone Structure** drops with an iron pickaxe. Place the recovered block in the Miner's structure slot and press **A** to fill a gap.
- **Disk Drive** drops separately from the disk. In our test the disk still held the two Processor Bindings after the guest broke the drive.
- **1k Storage Block** carries its internal disk when mined with a suitable tool. Place it again to access the stored items. In a separate server-command test the disk dropped loose and the block came back empty.
- **Miner and Compact Miner** return the machine and its inventory once. Empty machines first on older builds. The original port duplicated contents and could lose the machine itself.

## Upgrading from wood to stone

[Craft the starter setup](outlands-power-cost.md) and [run the wood tier](outlands-field.md#assemble-and-fuel-a-tier-one-miner). Save your amber. You need one Amber Crystal per Stone Structure block.

1. Pause the Miner with a redstone signal. Collect the output and remove the Redstone Component.
2. Use an axe to recover all 32 wooden frame blocks. Each can be reused with three smooth stone and one Amber Crystal. The alternative recipe uses four smooth stone, four polished deepslate and one Amber Crystal per block.
3. Upgrade the used Redstone Component to a Basic Component. Put it into the Miner, load the 32 Stone Structure blocks and press **A**. Remove the redstone signal.

Assembly now checks the whole frame first. A different tier in the way or too few blocks leaves the existing frame and supplied stack alone. If part of the correct frame is in place, supply just the missing pieces.

## What was verified

On Horizon `0342a42`, the original world data contained a loot condition that the engine could not interpret. The installer corrects **501 block drops** using files from the pinned downloads. The final server rolled every corrected table into a barrel in batches. Each produced exactly one matching item.

| Package | Corrected tables | Survival checks |
| --- | ---: | --- |
| Applied Energistics 2 | 90 | Black ME Covered Cable, Storage Bus, ME Chest with a 1k cell, empty Interface and Interface holding seven carrots |
| Refined Storage Horizon | 370 | Powered Disk Drive and filled 1k Storage Block, including replacement and a second harvest |
| Infinity Nexus Miner | 41 | Wooden and stone frame blocks, regular and compact machine inventories, partial and complete assembly |

A table roll checks the item and quantity. The Survival checks also exercised tool requirements, inventory handling and pickup for the listed samples. The administrator supplied test contents, including the full stone frame. The guest crafted two stone blocks from mined amber. Other machine inventories, fluid storage, explosions and long-running multiplayer worlds still need coverage.

Fresh installation and reopen passed with both the default and optional native recipe viewers. Both first sessions logged a late disconnect after saving. Both reopens joined the map and saved again without that warning.

[Measurements](../tests/outlands-drops.json) · [Build and verify](../integrations/miner/README.md) · [All Outlands checks](outlands-checks.md)
