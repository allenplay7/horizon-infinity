# Outlands Refined Storage integration

[Player guide](../../../docs/outlands-power.md) · [Lock](../../../pack/miner-power.json) · [Refined Storage Horizon](https://github.com/redere1234/refined-storage-horizon) · [MIT license](LICENSE) · [Original credits](LICENSE_REFINED_STORAGE.md)

The installer obtains the registry archive for Refined Storage Horizon 2.1.9 by Dinorap (redere1234), based on Refined Storage 2 by Refined Mods. A binary delta reconstructs the exact WASM build tested on Horizon `0342a42`. Original data, recipes, assets, credits and license files are unchanged. Neither the registry archive nor Infinity Nexus Miner is edited in place.

## Power connection

[feed.rs](feed.rs) adds a server-side post-tick hook to the existing Controller. The engine has restored the ticking block entity by this point. The code uses Horizon's energy capability on the two touching faces and asks the engine to move energy in one transaction. It never writes energy values into saved block data directly.

The hook checks the regular Controller, the energy setting, the position below it and both energy handlers. It requests at most 100 FE every 20 ticks, stopping at a 200 FE reserve. Only the standard `infinity_nexus_miner:miner` is eligible. The buffer is shared with the Miner's own operations. Timing and the reserve are Outlands compatibility choices.

## Import safety

[import.rs](import.rs) replaces the two import loops in `red.rs` and `almacen.rs` with one transfer routine. The Grid interface loop in `almacen.rs` is disabled upstream and remains disabled. The old code committed extraction before checking storage. When a disk refused part of a stack, a machine with an output-only slot could reject the return.

Each attempt now uses one host transaction for extraction and storage. Nested disk writes join that transaction. A partial insert rolls back both inventories, then retries once with the amount that fit. A second refusal rolls back again. Only committed items count toward the transfer budget. Explicit excess voiding still consumes items. Third-party external inventories need to honor Horizon's transaction journal.

## Reproduce

From the repository root with Python 3.11 or later, run the following to verify the download, delta, output hash, SDK usage and all rebuild inputs. The independent recipe audit also needs the pinned Miner archive in the cache.

```powershell
python tools/miner-power.py
python tools/outlands-power-cost.py --check
```

For a source rebuild, use the Horizon mod toolchain with a new destination. Pass `--stock PATH` if the registry download is outside the default cache.

```powershell
python integrations/energy/controller/prepare.py .\controller-build
Set-Location .\controller-build
cargo horizon-mod build --wasm
cargo horizon-mod fits target/horizon-mod/refined_storage_horizon.hmod --build 0342a42bd8279d6d5ba4b06ef6f3271b797f5667
```

The registry build uses SDK `c666da0`. Its package loaded in the test world, but the compatibility checker flagged the container layout. The integration targets the pack's exact SDK and adapts the screen slot positions and neighbor callback. The reviewed archive passed the package check and the build checker reported **made for**. A different toolchain can produce different bytes.

## Run the full-disk regression

Use a disposable full Outlands server bound to `127.0.0.1` with world name `InfinityPress`. The [probe](../../../tools/probe-importer.py) changes the test inventories, advances frozen ticks and leaves its test disk behind. Use a fresh, clear area with no other connected devices. Keep voiding off and the Importer filter empty.

| Position | Block |
| --- | --- |
| 273 195 259 | Standard Miner with no frame or component. Burn one coal and leave its slots empty. |
| 273 196 259 | Normal Controller |
| 273 196 260 | Grid |
| 273 196 261 | Empty Disk Drive |
| 273 195 260 | `refined_storage_horizon:importador[facing=south]` |

Connect a guest in the chunk. Once the Controller has at least 100 FE, run `tick freeze` in the server console. From the repository root, run the first command. Restart the server and client, return to the chunk and freeze ticks again before running the second command.

```powershell
python tools/probe-importer.py PATH_TO_SERVER_EXE PATH_TO_DISPOSABLE_SERVER start
python tools/probe-importer.py PATH_TO_SERVER_EXE PATH_TO_DISPOSABLE_SERVER resume
```

The first run leaves 15 cobblestone in the Miner and 1,024 on the disk. The second checks both values, frees exactly 15 spaces and verifies that the Miner empties and the disk fills again. Optionally run the following stage **before unfreezing**. It destroys the test Miner. Put a solid floor under the network, keep the chunk ticking and move guests and loose items more than six blocks away. Leave the empty Miner and full disk from `resume` in place.

```powershell
python tools/probe-importer.py PATH_TO_SERVER_EXE PATH_TO_DISPOSABLE_SERVER break-full
```

This loads 37 cobblestone in the output slot, checks the blocked queue after 40 ticks, breaks the Miner and counts the dropped stacks after eight ticks. It requires exactly one Miner, 37 cobblestone and an unchanged 1,024 on disk. Run `tick unfreeze` when finished. [Comparison with upstream 2.4.0](../../../docs/outlands-power.md#why-full-outlands-keeps-its-patched-build)
