# Native candidate fit on Horizon 0342a42

This report compares the packaged `uses.json` tables against the local SDK for Horizon `0342a42bd8279d6d5ba4b06ef6f3271b797f5667`. Its game version is 26.4.1, content API is 0.2, SDK package format is 6, Rust is 1.99.1, and the mixin revision is `4b21053b491513f3991272cca1898e39889de06c`. The SDK index lists the supported OS, architecture and client or server slices. Two runs against the same SDK and [registry snapshot](https://github.com/horizon-rust/horizon-mods/tree/c2c4ea5b6296a2014bf7b9417cb08d3fb9012c62/mods) gave identical reports. All 13 release downloads matched their registry SHA-256.

| Candidate | Source pin | Static result on 0342a42 |
| --- | --- | --- |
| Farmer's Delight 0.5.6 | `ee172b7` | Surface match across 961 entries |
| Functional Storage 0.2.31 | `ee172b7` | Surface match across 940 entries |
| Ender Storage 0.2.26 | `ee172b7` | Surface match across 856 entries |
| Ender IO 0.2.42 | `ee172b7` | API untested. One constructibility finding for `Item`. |
| LaserIO 0.2.37 | `ee172b7` | API untested. Constructibility findings for `GlobalPos` and `Item`. |
| Create (Rust) 0.1.10 | `fe2aeab` | API untested. 17 findings. The manifest requires the SHA-512-pinned Create Java 6.0.10 jar for `assets/create`. |
| Crafting Pad 0.4.1 | `0342a42` | Exact package pin. Two native mixins. |
| Radiant Gear 0.4.2 | `0342a42` | Exact package pin. One mixin, two modules and required Trinkets `^0.4`. |
| Expanded Delight 0.6.2 | `ee172b7` | Surface match across 59 entries. Requires Farmer's Delight `^0.5`. |
| Mystical Agriculture 0.2.46 | `ee172b7` | Surface match across 236 entries |
| Botany Pots 0.2.43 | `ee172b7` | API untested. One constructibility finding for `Item`. |
| Extreme Reactors 0.2.38 | `ee172b7` | Surface match across 531 entries |
| Mekanism Horizon 0.6.0 | `4d72ee1` | API untested. Eight constructibility findings. Evaluate it in a separate profile from the current Mekanism port. |

The report neither tested compilation nor ran any candidate. “Exact pin” identifies the archive's target and still requires a build. “Surface match” means the named records, hashes, paths, trait implementations, construction shape, hook versions and routes match the target data. An API-only package can remain untested when entries differ or the table is missing, invalid or stamped for another build. The pinned launcher can attempt compilation in that case. Same-game mixins, loops and declared internals can require target game-code fingerprints. Modules, bridges, states and raw internals stay exact-build work. The pinned loader checks the compiled library's exact game commit, Rust compiler identity and SHA-256. [Launcher fit implementation](https://github.com/horizon-rust/horizon/blob/0342a42bd8279d6d5ba4b06ef6f3271b797f5667/launcher/src/native_mods/fit.rs) · [Native loader](https://github.com/horizon-rust/horizon/blob/0342a42bd8279d6d5ba4b06ef6f3271b797f5667/crates/horizon-mod-host/src/native_libraries.rs)

The scanner is conservative with type names. A recorded literal can refer to a mod's own type with the same name as an API type. Review the reported source location before editing a port, and use an authorized compiler check to resolve ambiguity. Archive metadata supplies game and mixin pins, dependency rules, external jar declarations and Cargo SDK paths. Launcher versions mentioned in release notes describe author-tested setups. The report does not infer a minimum launcher release, resolve the full mod or Cargo dependency graph, download asset jars, verify SDK signatures, or certify multiplayer, saves, worldgen, asset loading or WASM compatibility. [Horizon SDK fit reference](https://github.com/horizon-rust/horizon/blob/0342a42bd8279d6d5ba4b06ef6f3271b797f5667/docs/modding/src/reference/sdk/04-fit.md) · [Source scanner and caveats](https://github.com/horizon-rust/horizon/blob/0342a42bd8279d6d5ba4b06ef6f3271b797f5667/docs/modding/src/how-to/native-mods/14-checking-a-mod-against-a-build.md)

## Reproduce

Run from the pack root with Python 3.11 or later. Pass an existing SDK directory containing `sdk.json` and `surface.json`. An explicit local archive scan stays offline. Registry mode verifies the pinned archives against the source registry. Add `--fetch` to read missing release archives into memory, or pass `--cache` to read an existing archive directory. Output is JSON on standard output. Exit code 1 marks unavailable or invalid candidate inputs. A reported decision does not grant native-code trust.

```powershell
python tools/fit-candidates.py --sdk SDK_DIRECTORY LOCAL_PACKAGE.hmod
python tools/fit-candidates.py --sdk SDK_DIRECTORY --registry REGISTRY_MODS_DIRECTORY --fetch
```

Use repeated `--candidate ID@VERSION` to select other exact registry entries. Where game-code fingerprints are needed, pass an independently verified target-build map of `game:*` IDs to hashes with `--game-fingerprints`. Without that map the report preserves uncertainty. Official author tooling is `cargo horizon-mod fits PACKAGE --build BUILD` or `horizon-stage fits USES_JSON TARGET_SURFACE`. This read-only report avoids invoking either command or staging sources. [SDK command reference](https://github.com/horizon-rust/horizon/blob/0342a42bd8279d6d5ba4b06ef6f3271b797f5667/docs/modding/src/reference/sdk/05-commands.md) · [Trial build workflow](trial-build.md)
