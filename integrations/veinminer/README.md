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

## Reproduce the build

Use a separate checkout of [Vein Miner v0.1.3](https://github.com/GearBox-MC/veinminer/tree/8a5a9592666e6d3aa1e27ffd6d3849d226581c5c). The tested toolchain uses Rust 1.99.1 and the SDK pinned in the checkout. From that checkout, with the SDK present, run

```powershell
git -c core.autocrlf=false apply PATH_TO/crafting-job.patch
cargo test --locked --lib --offline
cargo horizon-mod build --wasm
cargo horizon-mod check target/horizon-mod/gearbox_veinminer.hmod
```

Use matching isolated test profiles on the host and guests. This test uses the [AE2 notice trial](../terminal/README.md#loaded-crafting-unit-and-mining-notices). The AE2 guard, private messages and pickup target come from that separate port.

## Attribution

Vein Miner © 2026 HerculeWu. Horizon Infinity modified the block drop handler and version metadata and added a regression test. The patch is distributed under [CC BY-NC-SA 4.0](LICENSE), the same terms as the original. Keep the [upstream notices](https://github.com/GearBox-MC/veinminer/blob/8a5a9592666e6d3aa1e27ffd6d3849d226581c5c/NOTICE.md) and component licenses with any local build.
