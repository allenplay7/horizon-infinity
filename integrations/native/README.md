# Native and WebAssembly preflight

The checked-in [preflight report](preflight.json) covers the 15 locked WebAssembly packages and three native candidates. The native archives and their extracted files were compared byte for byte. The report records package pins, build targets, dependency metadata, resource overlaps, recipe IDs, and material tags.

| Native mod | Pinned version | Static findings |
| --- | --- | --- |
| Iron Furnaces Foundry | `0.3.5-dev.17` | 58 datapack recipes. Six recipes require the absent Allthemodium mod by their declared conditions. Silver recipes also reference a common ingot tag with no provider in the audited archives. Its optional integration targets `jei_hzn`, while the pack contains `jei_horizon`. The manifest explicitly rules out the alternate `ironfurnaces` port. |
| Lootr | `0.4.7+hz.0342a42` | Four Lootr block definitions, four loot tables, and nine advancements. Runtime verification should cover structure chest replacement and separate loot for two players. |
| Mekanism | `0.4.0+hz.0342a42` | 86 datapack recipes, 630 explicit machine recipe IDs, and 10 ore block variants. The bundle contains no ore world-generation JSON. Verify survival ore availability before depending on its ores in progression. |

The three candidates share Horizon commit `0342a42bd8279d6d5ba4b06ef6f3271b797f5667`, game `26.4.1`, and API `0.2`. Across 6,379 distinct asset and data paths, the preflight found 11 shared tag paths. They include common copper, gold, iron, and redstone materials and vanilla mining tags. The audited archives declared no replacements on those shared paths. No hard resource or namespace collision, required dependency failure, or conflicting result for the checked comparable recipe inputs was detected.

The miner references common ore tags that have no matching item-tag files in the audited archives, including fluorite, lead, osmium, tin, and uranium. The preflight inventories packaged tag providers. Game data, conditional content, runtime registration, and actual miner behavior require separate checks. Machine recipe counts are based on explicit IDs in packaged machine data, and recipe-input comparisons cover common declarative formats.

## Reproduce

Run from the repository root with Python 3.11 or newer. Replace the example input directories with the directories containing the locked artifacts. The optional source directory contains extracted native bundles under their manifest IDs.

```sh
python tools/audit-native.py native-artifacts wasm-artifacts --pins pack/native.lock.json --pins pack/pack.lock.json --source-dir native-sources --output integrations/native/preflight.json
```

The command runs offline and exits with code 1 when the report has preflight errors. It records warnings and informational findings for review. This static check runs no mod code.
