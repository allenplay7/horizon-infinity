# Workshop terminal integration

[Installation and gameplay](../../docs/workshop-terminal.md) · [Locked inputs and outputs](../../pack/workshop-terminal.json)

## AE2

The upstream [AE2 Horizon release](https://github.com/gtlux34/ae2-horizon/releases/tag/v0.8.7-preview.12.1) includes Rust source and notices. The installer verifies the [registry archive](https://github.com/horizon-rust/horizon-mods/releases/tag/ae2_horizon-0.8.7-preview.12.1) before using it. The local variant retains the upstream filename, with its own manifest version and SHA-256. It is used on both sides of the full Workshop installation.

Two separate calls exceeded the default WASM hook budget during testing.

- On opening a crafting terminal, the client resolved registry IDs and display names for up to 3,000 items in one tick. The [source patch](ae2.patch) keeps the original limit and processes up to 48 entries per client tick with a four-millisecond time check. The server handles queries during indexing. Once ready, the client refreshes localized sorting. Resource reloads discard this cache.
- Transferring a recipe decoded the full crafting list in one server call. The patched server reads the same SDK payload and indexes up to 96 recipe records after each level tick. A transfer decodes only the requested record. Lookups return no recipe if the record has yet to be indexed. A data pack sync schedules a check of the backing data. Server shutdown clears the index.

Both paths use the original Horizon hook limits. The server still validates the recipe, inventory and network before moving ingredients. This patch does not change the crafting recipes.

### Reproduce the code changes

Start from a clean folder containing the extracted files of the pinned upstream archive. Omit the old `mod.wasm` and generated `uses.json`. Use the Horizon mod tools for `0342a42` and Rust 1.99.1.

```powershell
git -c core.autocrlf=false apply --whitespace=nowarn PATH_TO/ae2.patch
cargo horizon-mod build --wasm
```

The new archive contains the corresponding source and notices. [repack.py](repack.py) takes the original and built archives as bytes and reuses unmodified compressed members. The [ZIP delta tool](../wasm/delta.py) verifies that every upstream asset is borrowed from the original archive. The installer reconstructs the tested output from `ae2.delta` and the verified input. Run `python tools/verify-workshop.py` from the pack root to verify the reconstructed archive and the native sources.

The AE2 code and this change are licensed under [LGPL 3.0 or later](LICENSE), with the [GPL terms](COPYING.GPL-3.0). The original archive retains its separate asset license and attribution.

## Foundry JEI

The [Foundry repository](https://github.com/allenplay7/iron-furnaces-horizon/blob/a11a04d95a5de855abbd1ab2345c0a79b04df820/tools/stage_jei_ae2_transfer.py) maintains the JEI companion change under MIT. The Workshop installer applies [three exact substitutions](jei.json) to the verified dev.17 companion before compilation. The changes cover the crafting menu list, manifest version and notice. The full source must match the expected digest before and after patching. Recipe placement stays with AE2's existing server handler.
