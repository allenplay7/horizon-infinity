# Recipe economy audit

`tools/check-economy.py` compares the server's packaged recipe and material-tag data. It deduplicates identical client and server archives by mod ID and hash, reads the active native source packages, and checks the supplied data without running Horizon or compiling mods.

## Full Workshop

**[Getting cable anchors instead of a Name Press?](workshop-anchors.md)** Use the updated Workshop recipes to make a press with either knife and iron.

**[Silver stopped working after you unpacked it?](workshop-silver.md)** The current repair accepts silver from all three ingot providers in the affected recipes.

The [full scan](../tests/workshop-economy.json) covers the 119-package client, 104-package server and 13 enabled world ZIPs with Minecraft 26.4.1. It checks the installed files against their receipt and reads world packs in the order recorded in the solo save. It checks the dedicated save order when that world has started. The 29 world replacements take priority before testing load conditions. Vast Unify applied 260 rules and changed 34 recipe documents in the updated data.

| Check | Result |
| --- | --- |
| Supported recipes | 9,129 |
| Different outputs for identical normalized inputs | 0 |
| Different outputs possible through overlapping inputs | 14 pairs |
| Single-item conversions checked, including cooking | 9,160 offline and 9,174 with server-confirmed tags |
| Positive quantity cycles detected | 0 |
| Not modeled | 1,136 recipes with unsupported types and 8 unsupported shapes |

**[All 14 pairs received a gameplay check](workshop-silver.md#how-we-tested).** Eight involve silver smelting or blasting, five involve silver storage, and one involves blackstone. We observed the actual output for each pair in either a dedicated or solo world. A different load order or version may select a different recipe.

## What the dedicated server confirmed

The offline scan couldn't resolve 127 ingredient slots in 77 recipes from required entries alone. We collected optional entries separately and checked each proposed member on the server. The server recognized **7,044 distinct item IDs and 360 tag IDs**. It confirmed all **2,716 proposed memberships** across 2,290 different items. Each supported ingredient slot now has at least one candidate. Mods may register additional members at runtime.

Using these checks on the earlier silver update exposed two extra overlaps. An iron ingot and either quartz knife matched both the Name Press and cable anchor recipes. We got anchors with both knives. [After the repair](workshop-anchors.md), both knives made a press with iron and anchors with the other six ingots. The 14 remaining pairs are the same with or without the recorded checks.

[Server record](../tests/workshop-ingredients.json) · [Before and after](../tests/workshop-anchors.json)

### Repeat the checks

Run the command below with `--ingredient-plan` to print the item IDs and the candidates for each tag. The normal report only reuses recorded checks when both the profile and the plan match, including the world pack order and Horizon convention tags. When only the five [XNet client model filters](workshop-checks.md#cinnamon-saplings-and-xnet-blocks) differ, the report identifies that exception under `client_resource_difference` and keeps the original server evidence. Other mismatches leave `recorded_server_checks` empty.

For the live run we used an isolated local server with the same mod and world ZIP hashes. We put one item per slot in a temporary barrel and checked the stored ID and each proposed tag. These commands illustrate the test with a tomato at our test coordinates.

```text
execute if items block 446 229 302 container.0 farmersdelight:tomato
execute if items block 446 229 302 container.0 #c:crops/tomato
execute if items block 446 229 302 container.0 #c:crops/onion
```

The first two passed and the third failed. Unknown identifiers produced separate errors. We tested deliberately missing IDs as controls and cleared the barrel before removing it. The record contains counts and SHA-256 digests for the full set of checks. A working ingredient test alone cannot tell you which recipe wins at the crafting table.

The conversion check uses exact quantity ratios across cycles of any length where one ingredient can fill every input slot. It excludes mixed inputs, changing components, remainders and fuel costs. It does not prove the absence of duplication bugs.

### Recheck a stopped Workshop profile

Use the installed Workshop folder, the local 26.4.1 client JAR and the `crates/horizon-core/src/convention_tags.rs` file from Horizon `0342a42`. Open and save InfinityHarvest once before checking. From the project folder, run the following with your paths.

```powershell
python tools/check-workshop-economy.py PATH_TO_PROFILE --vanilla PATH_TO_JAR --horizon-tags PATH_TO_CONVENTION_TAGS
```

The `infusion_recipes` section checks both crystal recipes, each four-to-one upgrade and its reverse. A tier’s `all_output_recipes` lists every modeled source, including recipes that break down a higher tier. Empty `with_crystal` lists mean the audit could not match the upgrade with the known ingredients. [Current Workshop results](workshop-field.md#where-essence-progression-stops)

The recipe checker and [supplement audit](../tools/audit-exclusions.py) read the installed seed and quarry options automatically. They check the 33 project hashes against the reviewed combination. If `recorded_server_checks` is `null`, the saved live results do not cover this installation. The static checks still run.

We checked a staged build with [ATM10 seed drops](workshop-field.md#match-atm10-seed-drops) and the [quarry repair](workshop-full.md#prevent-duplicate-quarry-drops) together. Using the standard test world's saved pack order, it matched the static results for all 9,129 recipes, the 13 world ZIPs and three excluded supplements. Live ingredient evidence stayed with the original build.

[Input matching](../tools/check-workshop-economy.py) · [Recipe filters](../tools/recipe-filters.py) · [Conversion checks](../tools/check-conversions.py) · [Live results](../tests/workshop-silver.json)

## Earlier multiplayer trial

The [96-package audit](../tests/regions-economy.json) covers the Automation trial, including the retained VastStar archive. It found two exact collisions. Both came from Regions Unexplored. Add `--regions-recipes` when running the command below to model the world overrides. The corrected scan found zero exact input conflicts and zero single-material conversion gains in up to four steps. We crafted all four outputs in the running world. The scan excludes 1,158 recipes with unsupported types, six unsupported shapes and six gated recipes. [Live results](harvest-results.md#after-the-automation-update)

## Run the audit

Pass the two active archive directories and the parent folder containing only the native projects in the trial. Add your local Minecraft 26.4.1 Java archive and the pinned Horizon convention-tag source to include vanilla recipes and built-in material tags.

From the workspace root, the recorded run used these paths:

```powershell
$horizon = 'work/preview/lab/native/source/0342a42bd8279d6d5ba4b06ef6f3271b797f5667'
python outputs/horizon-infinity/tools/check-economy.py `
  --mods work/preview/wave/TestOne/horizon-mods `
  --mods work/preview/wave/server/horizon-mods `
  --native-source work/preview/src `
  --vanilla work/preview/lab/minecraft/versions/26.4.1/26.4.1.jar `
  --horizon-tags "$horizon/crates/horizon-core/src/convention_tags.rs"
```

The command prints JSON. It checks exact recipe ID collisions, equal input signatures at the same station, and positive quantity cycles of up to four single-material crafting or stonecutting steps. Exact signatures account for shaped mirroring and singleton tags in the supplied data. The material report lists tag replacement, overlapping material assignments and multi-namespace aliases with their recipe references. [Target Horizon convention tags](https://github.com/horizon-rust/horizon/blob/0342a42/crates/horizon-core/src/convention_tags.rs)

## Recorded 39-package trial

| Check | Result |
| --- | --- |
| Unique packages | 39 total, 31 included in the server catalog |
| Supported active recipes | 2,991 across the server catalog and vanilla fixture |
| Repeated recipe IDs with different active definitions | 0 |
| Identical supported recipe inputs with different outputs | 0 |
| Positive single-material cycles of up to four steps | 0 |
| Material tags | 180, including 33 merged singleton tags |
| Material-tag replacements or cross-material assignments | 0 in the supplied layers |
| Cross-namespace material aliases | Five sets for review |

The scan skipped six Foundry recipes gated on Allthemodium, five Mekanism recipes with component predicates, and 932 recipes using types outside the supported set. Custom machinery, multi-material loops, fuel and byproducts, recipe conditions registered by mod code, world or loot generation, and inventory transactions need separate checks. The cycle result covers the scanned recipe model for this snapshot. [Native trial context](../tests/native-trial.json)

## Material checks to follow up

| Tag | What the data shows | Focus for a runtime check |
| --- | --- | --- |
| `c:ingots/silver` | Infinity Materials and Occultism supply different silver item IDs. The scan found 28 recipes using the shared tag and no supported literal consumers of either item. | Try both ingots in the Foundry silver furnace recipe and check the Occultism block and nugget round trips when evaluating shared silver behavior. |
| `c:dusts/copper`, `c:dusts/gold`, `c:dusts/iron` | Mekanism and Occultism contribute separate IDs. Mekanism's three dust smelting recipes name its own item IDs directly. | Compare the same furnace recipe with each variant. Test any additional modded processing separately before replacing a literal with a shared tag. |
| `c:dusts/obsidian` | Both mods contribute an obsidian dust ID. The scan found one supported recipe consuming the shared tag. | Confirm both variants work where this recipe expects the shared tag. |

The alias notices describe interoperability questions. Equal rates, broader tag matches, conflicting registrations from code and inventory persistence still depend on the running profiles. To validate a new positive cycle finding, reproduce the reported recipe IDs in a disposable survival world and count the consumed and returned stacks.
