# Outlands Refined Storage integration

[Player guide](../../../docs/outlands-power.md) · [Lock](../../../pack/miner-power.json) · [Refined Storage Horizon](https://github.com/redere1234/refined-storage-horizon) · [MIT license](LICENSE) · [Original credits](LICENSE_REFINED_STORAGE.md)

The installer obtains the registry archive for Refined Storage Horizon 2.1.9 by Dinorap (redere1234), based on Refined Storage 2 by Refined Mods. A binary delta reconstructs the exact WASM build tested on Horizon `0342a42`. Original data, recipes, assets, credits and license files are unchanged. Neither the registry archive nor Infinity Nexus Miner is edited in place.

## Power connection

[feed.rs](feed.rs) adds a server-side post-tick hook to the existing Controller. The engine has restored the ticking block entity by this point. The code uses Horizon's energy capability on the two touching faces and asks the engine to move energy in one transaction. It never writes energy values into saved block data directly.

The hook checks the regular Controller, the energy setting, the position below it and both energy handlers. It requests at most 100 FE every 20 ticks, stopping at a 200 FE reserve. Only the standard `infinity_nexus_miner:miner` is eligible. The buffer is shared with the Miner's own operations. Timing and the reserve are Outlands compatibility choices.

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
