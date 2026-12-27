# Workshop terminal integration

[Installation and gameplay](../../docs/workshop-terminal.md) · [Locked inputs and outputs](../../pack/workshop-terminal.json)

## AE2

The upstream [AE2 Horizon release](https://github.com/gtlux34/ae2-horizon/releases/tag/v0.8.7-preview.12.1) includes Rust source and notices. The installer verifies the [registry archive](https://github.com/horizon-rust/horizon-mods/releases/tag/ae2_horizon-0.8.7-preview.12.1) before using it. The local variant retains the upstream filename, with its own manifest version and SHA-256. It is used on both sides of the full Workshop installation.

Four calls exceeded the default WASM hook budget in different test runs.

- On opening a crafting terminal, the client resolved registry IDs and display names for up to 3,000 items in one tick. The [source patch](ae2.patch) keeps the original limit and processes up to 48 entries per client tick with a four-millisecond time check. The server handles queries during indexing. Once ready, the client refreshes localized sorting. Resource reloads discard this cache.
- Transferring a recipe decoded the full crafting list in one server call. The server now decodes only the requested entry during a transfer. Lookups return no recipe until that entry has been indexed.
- The first fix, `+infinity.1`, fetched the crafting list during level startup. On one solo reopen the host call ran past the limit while receiving its response. Version `+infinity.2` waits for a crafting or pattern terminal to open. It uses a separate end-of-server-tick hook, waits up to 12 busy ticks for time to spare, then fetches the list. Subsequent end ticks decode at most 128 records, checking for spare time every 32. Data pack sync invalidates the index. Server shutdown clears it. The SDK still returns the list in one call, which can exceed the limit under load.
- Opening a busy crafting CPU in `+infinity.2` exceeded the 100 ms hook deadline in `screen_draw` while looking up registry IDs. In `+infinity.3` the CPU and Level Emitter request missing icons from one cache. A client tick gets the key list on first demand, then looks up at most 48 keys per tick with a four-millisecond time check. Lookups pause when all requested icons are known. Connecting, leaving or reloading resources clears the cache.

These changes use the original Horizon hook limits. The server still validates the recipe, inventory and network before moving ingredients. This patch does not change the crafting recipes.

### Reproduce the code changes

Start from a clean folder containing the extracted files of the pinned upstream archive. Omit the old `mod.wasm` and generated `uses.json`. Use the Horizon mod tools for `0342a42` and Rust 1.99.1.

```powershell
git -c core.autocrlf=false apply --whitespace=nowarn PATH_TO/ae2.patch
cargo horizon-mod build --wasm
```

The new archive contains the corresponding source and notices. [repack.py](repack.py) takes the original and built archives as bytes and reuses unmodified compressed members. The [ZIP delta tool](../wasm/delta.py) verifies that every upstream asset is borrowed from the original archive. The installer reconstructs the tested output from `ae2.delta` and the verified input. Run `python tools/verify-workshop.py` from the pack root to verify the reconstructed archive and the native sources.

The AE2 code and this change are licensed under [LGPL 3.0 or later](LICENSE), with the [GPL terms](COPYING.GPL-3.0). The original archive retains its separate asset license and attribution.

## Foundry JEI

The [Foundry repository](https://github.com/allenplay7/iron-furnaces-horizon/blob/ffb64b0eb97d6df365501d387eaa6bff9b5b77c4/tools/stage_jei_ae2_transfer.py) maintains the JEI companion change under MIT. The Workshop installer applies [three exact substitutions](jei.json) to the verified dev.17 companion or the previous .17.1 companion before compilation. The .17.2 viewer adds the standard, compact and tall wireless crafting menus. Storage-only menus stay excluded. The changes cover the crafting menu list, manifest version and notice. The full source must match the expected digest before and after patching. Recipe placement stays with AE2's existing server handler.
