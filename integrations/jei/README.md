# JEI crafting recipe paging

This patch reproduces the source for Horizon JEI `0.5.0+infinity.3`. Original Just Enough Items is by mezz. The Horizon port is by ckris Gamer and Hark. The stock package carries the MIT license. Preparation retains its license, authors, assets, and documentation. [Published Horizon JEI 0.5.0](https://github.com/horizon-rust/horizon-mods/releases/tag/jei_horizon-0.5.0) · [Port source](https://github.com/redere1234/jei-horizon)

## Install the tested build

Run `python tools/jei-batches.py` to verify the same patch used by the full installer and compare its embedded source with the rebuild inputs. This check creates no launcher instance. The [lock](../../pack/jei-batches.json) pins the stock download, binary delta and reconstructed archive. The delta reuses the original compressed bytes for all 84 assets. The installer checks the archive manifest, SDK symbols, usage metadata and license. The reviewed binary passed `cargo horizon-mod fits` on the pinned nightly. A local rebuild with a different toolchain can produce different bytes.

## Prepare and rebuild

From the repository root, use the exact `.cache/jei_horizon-0.5.0.hmod` already downloaded by the pack tooling. The destination must be new, and its parent must exist. Pass `--stock PATH` to use the same archive at another location. The script checks SHA-256 before reading ZIP members or creating the destination.

```powershell
python integrations/jei/prepare.py .\jei-build
Set-Location .\jei-build
cargo horizon-mod build --wasm
```

Use the Horizon mod build tool with the SDK pinned in the generated `Cargo.toml`, `ee172b7b26ebc080a62d0914363e5e3c4de68c84`. The tested build records Rust `1.99.1 58cf8f9c35b355199727627d07ae34a4e2846d67`. The build regenerates the WASM and its manifest metadata. The output is `target/horizon-mod/jei_horizon.hmod`.

## What the patch changes

The crafting stage uses the existing signature-checked SDK import to capture the recipe reply. It decodes up to 256 recipes per slice using the standard typed reader, checking elapsed time every eight recipes and yielding at 4 ms. It retains recipe JSON for shaped layouts and ingredient tags. Other recipe categories take the regular SDK path.

The initial host serialization and reply transfer still happen in one call, with the same hook limits. In the reviewed Outlands run on `0342a42`, the host supplied 5,586 recipes. Logged host calls took 37–74 ms in the solo and dedicated gameplay tests, and decoding finished in 23 slices with a longest slice of 4 ms. The result can vary with the recipe set and machine. A paged host API would also bound the initial transfer.

## Experimental client-tick acquisition

Prepare `0.5.0+infinity.4` in a new directory with `python integrations/jei/prepare.py .\jei-candidate --experimental`. Build with the same pinned SDK and check the resulting WASM archive with `cargo horizon-mod fits target/horizon-mod/jei_horizon.hmod --build 0342a42bd8279d6d5ba4b06ef6f3271b797f5667`. The full installer and the default preparation command still use `0.5.0+infinity.3`.

The candidate waits 20 live client ticks after joining or receiving a recipe update. Another notification restarts the wait, and the wait also finishes when a server sends no notification. The client tick fetches crafting recipes once for that table and returns before other mod work. Subsequent ticks decode one slice each. Recipe lookups can queue while the crafting table loads. A recipe update discards any incomplete snapshot and retains queued lookups for the new table. Disconnect clears them. A malformed reply logs the failure and leaves the other recipe categories available.

This changes where and when the host call runs. An 8.7 MB response can still exceed the engine’s 100 ms hook budget. Compare repeated fresh joins, reopens, and dedicated rejoins on a disposable profile before using it. Check that early recipe and uses lookups complete, a reload replaces the recipe table, and an actual crafting transfer succeeds.
