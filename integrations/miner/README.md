# Infinity Nexus inventory and frame repair

[Player guide](../../docs/outlands-drops.md) · [Package hashes](../../pack/miner-inventory.json) · [Live test results](../../tests/outlands-drops.json)

The full Outlands installer rebuilds a matched WASM pair from Reavik’s [Infinity Nexus Core](https://github.com/horizon-rust/horizon-mods/blob/main/mods/infinity_nexus_core.toml) and [Infinity Nexus Miner](https://github.com/horizon-rust/horizon-mods/blob/main/mods/infinity_nexus_miner.toml) registry releases. Both are [MIT licensed](LICENSE). The original downloads, credits, recipes and assets stay intact.

## What changed

- The engine already drops the contents of registered machine inventories. [prepare.py](prepare.py) removes the second drop from the Miner’s player-break hook and keeps the Data Core logic. It applies to both machine sizes.
- The assembly check leaves other tiers in place. It checks for enough blocks to fill every vacancy before placing the first piece. This protects against a known shortage or an occupied position. A world write that fails during placement can still interrupt the build.
- Core is built together with Miner because Horizon links the exact WASM hashes. Core has no gameplay source changes. The group compiler omits a separate usage table for Core, so use the pinned Horizon build only.
- [Block drops](../features/self_drops.py) are a separate world-data fix. The pinned [loot reader](https://github.com/horizon-rust/horizon/blob/0342a42bd8279d6d5ba4b06ef6f3271b797f5667/crates/horizon-items/src/items.rs#L2706) looks for `type` on predicate objects. The generator corrects the explosion condition only on reviewed single-item, single-roll tables. The ten integrated storage blocks also receive the existing `rsh_vacio` marker. A normal player harvest replaces it with the internal disk when appropriate.

## Verification

Run from the repository root with Python 3.11 or newer. The first command downloads the pinned registry inputs. The second checks the paired archives, source differences, SDK, link and complete compatibility ZIP.

```powershell
python tools/build-frontier.py --outlands
python tools/miner-inventory.py
```

For a source build, start with a new destination. Use Horizon's mod toolchain and the pinned SDK. Both projects use the same Core SDK directory for compilation.

```powershell
python integrations/miner/prepare.py nexus-build
Set-Location nexus-build/infinity_nexus_core
cargo horizon-mod build --wasm
Set-Location ../infinity_nexus_miner
cargo horizon-mod build --wasm
```

The installer verifies the published binary deltas against the two source hashes before applying them. Another toolchain may produce different bytes.
