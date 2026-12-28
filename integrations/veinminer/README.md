# Vein Miner and loaded AE2 crafting units

This is an experimental integration for Horizon 0342a42. The standard profiles still use Vein Miner 0.1.3.

## Why change the drops

Vein Miner batches each block's item stacks and drops them at the first block mined. The AE2 pickup trial recognizes a job by its exact stack, dimension and original drop position. Moving the stack to the first block prevents that match.

In the [unmodified Vein Miner test](../../tests/workshop-cpu-notice.json), a player mined three Crafting Units with one free slot. Two ordinary units filled the slot. A second player collected the unit holding 14 logs and eight planks. Both players were in Survival on a private Workshop server.

The [patch](crafting-job.patch) checks the original block entity for `ae2_crafting_job` before draining its drops. It leaves that event alone so the normal drop handlers can process the job at its original position. Idle units still use Vein Miner's ordinary merge logic. The patch adds no inventory writes or replacement items.

## Two-player results

The private test used the same server, CPU shape, players and 35 occupied slots. Each player saw the same three blocks break. We reused the materials from the interrupted order in each run.

| Automatic pickup for miner | Loaded unit | Result after replacement |
| --- | --- | --- |
| On | Entered the last free slot before the ordinary pair. | 13 logs and 12 planks returned to the drive. |
| Off | Landed with a pickup target matching the miner. The visitor stood on the item after its delay expired and could not take it. | The miner picked it up and recovered 12 logs and 16 planks. |

With both players back on default settings, the restored CPU crafted eight chests. The original 85 and the eight new chests survived a restart with the original mods. Hoppers and hopper minecarts can still collect targeted drops. This is a player pickup check on one CPU shape. It does not protect shared storage or reserve items against automation.

[Recorded inputs and results](../../tests/workshop-vein-miner.json) · [Checks against the two clients and saved world](../../tests/test_workshop_vein_miner.py)

## Diamond ore and experience

With `minecraft:block_drops` off, no items dropped. XP still reached the miner in three of the four [baseline runs](../../tests/workshop-ore-baseline.json). Turning off AutoPickup blocked XP for a single block. Vein Miner could still award it for a group.

Horizon calls the drop listeners before applying the rule in `block_drops_ready`. Vein Miner collects the XP during that callback and then awards it directly. The [second patch](block-xp.patch) checks the level rule before the merged award. A missing or unreadable rule skips that award. The [paired AutoPickup change](../autopickup/README.md) addresses single blocks.

The fixture used a private dedicated Workshop world and two Survival players. Commands supplied the tools, enchantments and ore. The miner held the vein key in Shapeless mode for groups and released it for single blocks. In manual runs the host disabled both Blocks and Block XP for the miner. The observer retained the defaults.

### Two-player XP results

The [patched trial](../../tests/workshop-ore-xp.json) used Vein Miner `0.1.3+infinity.2` and AutoPickup `1.4.21+infinity.1`. Each row below used the same ore and settings before and after the changes. Item drops stayed at zero throughout these four disabled-drop tests.

| Mining action | Automatic pickup | XP before | XP after |
| --- | --- | ---: | ---: |
| One deepslate ore | On | 6 | 0 |
| One deepslate ore | Off | 0 | 0 |
| Mixed vein of 12 | On | 64 | 0 |
| Mixed vein of 12 | Off | 54 | 0 |

With drops enabled, the mixed vein contained six stone diamond ores and six deepslate diamond ores. A plain pick collected 12 diamonds and 55 XP, Fortune III collected 31 diamonds and 61 XP, and Silk Touch returned exactly six of each block with zero XP. Each pick used 12 durability. These are individual rolls. With automatic pickup off, the 12 diamonds landed together and the miner picked up the stack. The observer kept the same inventory and XP.

A pick with one use left broke one block. A replacement mined the other 11. Mending reduced the damage on a separate pick from 100 to 93 on a single ore. Mining a fresh vein fully repaired it and left 19 XP. Both players returned to their starting positions with their original inventories. The saved AE2 drive still held 93 chests.

The [baseline checks](../../tests/test_workshop_ore_baseline.py) and [patch checks](../../tests/test_workshop_ore_xp.py) compare the observations and replay both clients when their private captures are available. These XP tests used one active miner. The [next AutoPickup build](../autopickup/README.md#two-miners-in-the-same-area) covers two active miners, nearby orbs and two loaded units. All three patches remain experimental.

## Reproduce the build

Use a separate checkout of [Vein Miner v0.1.3](https://github.com/GearBox-MC/veinminer/tree/8a5a9592666e6d3aa1e27ffd6d3849d226581c5c). The tested toolchain uses Rust 1.99.1 and the SDK pinned in the checkout. From that checkout, with the SDK present, run

```powershell
git -c core.autocrlf=false apply PATH_TO/crafting-job.patch
# For the XP trial only, also run the following line.
git -c core.autocrlf=false apply PATH_TO/block-xp.patch
cargo test --locked --lib --offline
cargo horizon-mod build --wasm
cargo horizon-mod check target/horizon-mod/gearbox_veinminer.hmod
```

Use matching isolated test profiles on the host and guests. This test uses the [AE2 notice trial](../terminal/README.md#loaded-crafting-unit-and-mining-notices). The AE2 guard, private messages and pickup target come from that separate port.

## Attribution

Vein Miner © 2026 HerculeWu. Horizon Infinity modified the block drop handler and version metadata and added a regression test. The XP trial also changes the merged experience award. Both patches are distributed under [CC BY-NC-SA 4.0](LICENSE), the same terms as the original. Keep the [upstream notices](https://github.com/GearBox-MC/veinminer/blob/8a5a9592666e6d3aa1e27ffd6d3849d226581c5c/NOTICE.md) and component licenses with any local build.
