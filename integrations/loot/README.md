# Optional Powah uraninite loot repair

Harvest's Powah 0.2.78 includes six ore loot tables that Horizon 0342a42 skips. The tables put the named `minecraft:tool/can_silk_touch` predicate into an inline condition's `type` field. The pinned engine resolves that predicate when supplied as a string. Its diamond ore loot test exercises both Silk Touch and Fortune through the same representation. [Pinned condition reader](https://github.com/horizon-rust/horizon/blob/0342a42bd8279d6d5ba4b06ef6f3271b797f5667/crates/horizon-items/src/items/loot_conditions.rs) · [Pinned loot test](https://github.com/horizon-rust/horizon/blob/0342a42bd8279d6d5ba4b06ef6f3271b797f5667/crates/horizon-items/src/items.rs#L6305)

| Ore grade | Normal base drop | Silk Touch |
| --- | --- | --- |
| Poor | 1 raw uraninite | One matching ore block |
| Regular | 2 raw uraninite | One matching ore block |
| Dense | 4 raw uraninite | One matching ore block |

The numbers apply to both stone and deepslate variants. The generator changes one predicate representation per table and keeps the input counts, Fortune formula, explosion decay and random sequence. This supplies the existing raw-uraninite route for Powah fuels in the starter power integration. It also lets players recover ore blocks for existing ore-processing recipes. [Starter power walkthrough](../energy/README.md)

## Generate locally

With the [pinned Powah archive](https://github.com/horizon-rust/horizon-mods/releases/download/powah-0.2.78/powah.hmod) available locally, run this command from the repository root. Use a new output path in a scratch directory that already exists.

```powershell
python integrations/loot/build-powah-loot.py PATH_TO_POWAH_HMOD --output PATH_TO_SCRATCH/infinity_powah_loot-0.1.0.zip
```

The tool verifies the exact archive and produces a **world data pack**. Keep the generated ZIP local because it contains derived loot tables and their source notices. While the test server is stopped, place the ZIP in its world's `datapacks` directory. Keep the original Powah mod installed. Leave the ZIP intact and enable it after any pack that supplies the same tables.

We initially tried a mod overlay, which the engine rejected because those loot tables use Powah's namespace. The world data pack loaded successfully. On the local dedicated server, the `loot give … mine` command evaluated all six placed blocks with an ordinary diamond pickaxe, Silk Touch I and Fortune III. Ordinary yields were 1, 2 and 4 for each family. Silk Touch returned one matching ore. The single Fortune sample per variant checks execution only. Ordinary and Silk Touch drops for the regular ore passed again after restart. [Loot results](../../tests/powah-loot.json)

These checks cover loot evaluation. They do not establish natural ore placement, XP, durability or Fortune probabilities.

```powershell
python -m unittest discover -s integrations/loot
```
