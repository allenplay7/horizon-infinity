# ATM10 8.8 settings comparison

[Browse all configurations by package](workshop-config-index.md) · [Apply settings](settings.md)

The profile checker covers six settings used to seed new profiles. Workshop also seeds a [Menril group](#mine-mixed-menril-logs) outside this field count. Five other fields checked from profile files already match the port defaults.

| Horizon package | Setting | ATM10 8.8 value | Result |
| --- | --- | --- | --- |
| Enchantment Descriptions | `only_on_books.value` | `true` | New Outlands profiles show descriptions on enchanted books only. Existing files keep their values. |
| Enchantment Descriptions | `enabled.value` | `true` | Matches the pinned file default. The in-game display toggle can also disable descriptions. |
| JEI (Outlands WASM) | Ingredient list maximum rows and columns | 99 and 18 | Seed missing keys individually. Screen size limits the visible list. [Default and optional viewers](outlands-viewer.md) |
| Gearbox Veinminer | Maximum blocks per activation | 64 | Set the new-profile limit to 64. |
| Iron Furnaces Foundry | `misc.lightupdates` | `true` | Set for new profiles. This value suppresses furnace light emission while lit. |
| Mekanism | `heatGeneration` | 800 J input | Set for new profiles. This is the generator's base heat input. |
| Mekanism | Lava, Nether and fluid heat settings | 30, 100, 10 | Match the pinned port defaults. |
| Applied Energistics 2 | Channels | `DEFAULT` | Matches the pinned port default. |

The ATM10 8.8 client distribution for Java 1.21.1 and NeoForge 21.1.268 lists 498 projects. The comparison inventories 117 Horizon package IDs, including all seven Workshop ports. The full Workshop installer includes the native viewer and capstone. Regular Outlands uses the WASM viewer by default and offers a native viewer option. The original Outlands registry release supplies 62 of the inventoried packages. Each record identifies the pinned layer, observed override status and available Horizon settings documentation. [ATM10 distribution](https://www.curseforge.com/minecraft/modpacks/all-the-mods-10/files/10433859) · [Comparison database](../database/atm-settings.json)

## Mine mixed Menril logs

Fresh **Workshop with Outlands** stages add `integrateddynamics:menril_logs` to Vein Miner on both the solo profile and the dedicated host. This matches the group in ATM10 8.8's `ftbultimine-server.snbt`. Standard Outlands keeps its own settings.

On an existing Workshop profile, stop the game or server and back up `config/gearbox_veinminer-common.toml`. To opt in, append `, "integrateddynamics:menril_logs"` before the closing bracket of `group_tags` if the list already contains other tags. Keep the array on **one line** and keep the other tags. For an empty list, use `group_tags = ["integrateddynamics:menril_logs"]`. Restart the host. The installer preserves existing files.

**Watch nearby builds.** The group includes regular, filled and stripped logs as well as Menril wood and stripped wood. Release the grave accent key when removing a single block. On a private server with two Survival guests we placed those five variants in a row next to oak. The original settings removed just the first log. Two identical logs came down together in a separate check. With only the host setting changed, both guests saw all five Menril blocks disappear together. The guest recovered one of each type for five points of iron axe wear. The oak stayed in place.

## Mystical Agriculture

ATM10 8.8 disables `secondarySeedDrops`. The pinned native port compiles this setting into the game. New and existing Workshop installs can [choose the ATM10 behavior](workshop-field.md#match-atm10-seed-drops) with `--atm-seeds`. The Workshop checker verifies the selected native build. This switch is outside the file comparison below.

## Check your profile

Run from the source folder and replace `PATH_TO_PROFILE` with the guest game folder that contains `config`. The checker reads files without changing them.

```powershell
python tools/check-atm-defaults.py PATH_TO_PROFILE
python tools/check-atm-defaults.py PATH_TO_PROFILE --workshop
python tools/check-atm-defaults.py PATH_TO_SERVER --server
python tools/check-atm-defaults.py PATH_TO_SERVER --server --workshop
```

Use the first two commands for clients. For a dedicated host, use one of the last two commands with the folder containing `server.toml`. Add `--workshop` for Workshop with Outlands.

The Windows Outlands profile matched **6 of 6** fields, including both JEI files. The check verifies stored values even if the viewer has stopped. The installed Windows Workshop profile matched **9 of 9** fields in a read-only check. The two stock JEI fields are skipped when the native viewer replaces it.

The dedicated Outlands host matched **2 of 2** fields, AE2 channels and the Vein Miner block limit. The Workshop host matched **7 of 7**. Both skip four client-only fields for JEI and Enchantment Descriptions. For server-scoped Foundry and Mekanism settings the checker looks first in the active world's `serverconfig` folder, then in the host's `config` folder. An unreadable override needs investigation. These comparisons cover the listed files only. When the Workshop receipt and installed Mekanism sources match the optional build, the checker also compares the effective upgrade multiplier with 16. Run `python tools/install.py --check-workshop` to check the engine and package pair.

## Differences you may notice

| Area | ATM 8.8 compared with Horizon |
| --- | --- |
| Powah | The starter furnator generates 80 FE/t and transfers up to 240 FE/t in ATM. Horizon compiles 20 FE/t and 80 FE/t for those limits. The 20,000 FE buffer, 1,000,000 FE starter cell, 1,000 FE/t cell limit and 500 FE/t cable limit match. |
| Refined Storage | The ATM controller buffer is 50,000 FE. Horizon compiles 32,000 FE. Full Outlands keeps energy enabled and adds a [local Miner connection](outlands-power.md). The ATM disk and grid power draws are recorded without a verified Horizon setting for those fields. |
| Mekanism upgrades | Workshop uses a multiplier of 10. ATM10 uses 16. A [dedicated server trial](#enrichment-chamber-test) tested both with the same four machines. |
| Mekanism ore placement | The full Workshop installer uses ten placement bands from ATM10 8.8. The original Materials build used five. Mekanism lacks a matching salt ore block. Workshop uses [Expanded Delight salt](workshop-salt.md). [Workshop ore settings](../integrations/materials/README.md#atm10-ore-settings) · [675-chunk comparison](../tests/workshop-ore-survey.json) |
| Iron Furnaces | The sampled furnace storage tiers, speeds and generation values match. The port emits a recipe XP-cap field that this native pin does not read. |
| Extreme Reactors and Integrated Dynamics | ATM exposes reactor production multipliers and wider network tuning. The pinned Horizon packages have no verified setting for those fields. The sampled Fluidizer draw of 25 and Integrated Dynamics battery capacity of 1,000,000 match. |
| Mystical Agriculture | The ATM crop and ore settings are recorded. The Harvest pin has fixed behavior and no registered config hook for them. |
| Explorer and Nature compasses | Papillon Compass is an alternative. Search-radius and sampling settings use different algorithms, and a matching cap was not established. |
| FTB Ultimine | The 64-block limit carries over. The implementations apply exhaustion differently, so the two numbers use different scales. |
| JEI, Lootr, EnderStorage and DimStorage | JEI row and column limits have a stock mapping. The item blacklist still needs a separate review. The pinned DimStorage and EnderStorage archives register their own config files. No corresponding ATM override was observed for either package or for Lootr. |

## Enrichment Chamber test

With one Speed Upgrade, an iron ore finished eight ticks sooner in the trial and drew 335 more whole FE from the buffer. Each machine made two iron dust per ore. These are active server ticks, excluding time spent waiting for power.

| Speed / Energy upgrades | Workshop ticks | Trial ticks | Workshop cost | Trial cost |
| --- | ---: | ---: | ---: | ---: |
| 0 / 0 | 200 | 200 | 4,000 FE | 4,000 FE |
| 1 / 0 | 149 | 141 | 5,304.4 FE | 5,640 FE |
| 1 / 1 | 149 | 141 | 3,993.2 FE | 4,004.4 FE |
| 8 / 8 | 20 | 12 | 4,000 FE | 3,840 FE |

The table converts joules at 2.5 J per FE. The machine draws whole FE and keeps fractional credit for the next tick. In the first row with a Speed Upgrade, the stock run drew 5,305 FE and kept 0.6 FE of credit. The second run started with the saved credits. With eight Energy Upgrades, the buffer grew from 80,000 to 128,000 FE.

We supplied ore, upgrades and power by command. Both runs included an empty buffer and a dedicated server restart mid-cycle. The [recorded cases](../tests/workshop-mekanism-upgrades.json) and [timing checks](../tests/test_workshop_mekanism_upgrades.py) compare the installed port with a development build using [ATM10 8.8](https://www.curseforge.com/minecraft/modpacks/all-the-mods-10/files/10433859)’s `maxUpgradeMultiplier` and the [Mekanism formulas](https://github.com/mekanism/Mekanism/blob/v1.21.1-10.7.19.85/src/main/java/mekanism/common/util/MekanismUtils.java#L326-L405). The installed Workshop build still uses 10. Finish jobs and drain upgraded buffers before switching to a smaller multiplier.

### Packaged build and restart

A [third test](../tests/test_workshop_mekanism_package.py) used the packaged port on the same dedicated server. We cut power after seven ticks and restarted all six machines. The four chambers repeated the trial times above. After 141 powered ticks, all three lanes of a Basic Enriching Factory finished together, turning three iron ore into six dust for 12,014 whole FE with 0.8 FE left in credit. A Chemical Crystallizer turned 15 units of supplied brine into one salt in 141 ticks for 45,120 FE. We supplied brine directly for this first crystallizer test.

Redstone charging stopped at 64,000 FE with one dust unused. Writing 150,000 FE directly into the idle crystallizer bypassed that limit. We emptied the buffers, restored stock Workshop and checked the save again. All six machines kept their products, upgrades and credits. The packaged run had no guests.

### Two players using the same crystallizer

For the [multiplayer run](../tests/workshop-mekanism-pair.json), we filled a Basic Chemical Tank with 30 units of brine. Two Basic Pressurized Tubes carried it into the crystallizer in one tick. We supplied 2,240 FE, waited five ticks after the power ran out, then inserted 22 redstone. The machine produced one salt after 141 powered ticks and another at 282. Both players saw the output change. When they tried to take the full stack together, one received all three salt, including the one from the previous run. Both players then saw three in the barrel. The tank, both tubes, crystallizer and barrel matched after a stock restart. The [checks](../tests/test_workshop_mekanism_pair.py) cover that handoff. A [follow-up with a Chemical Oxidizer](workshop-salt.md) turned a mined Expanded Delight rock into 30 mB of brine and then two salt.

See [Workshop upgrade settings](workshop-full.md#mekanism-upgrade-settings) for the optional local build.

## Additional verified defaults

- **Native JEI** starts with the search box off-center, adds bookmarks at the end, and draws no ingredient or bookmark background. Its mod-name and tag search require a prefix, tooltip search is enabled, and item ID and creative-tab searches are disabled. These nine ATM settings already match the port's defaults. Those matches cover the individual toggles and search modes. ATM's sort chain and blacklist lack a verified mapping.
- **Mekanism** uses the same 2.5 J per FE conversion. Basic through Ultimate energy cube capacity and output match at 1.6, 6.4, 25.6 and 102.4 million FE, with corresponding limits of 1,600, 6,400, 25,600 and 102,400 FE/t. The basic fluid tank matches at 32,000 mB and 1,000 mB/t. The heat generator matches at 64,000 FE of energy storage and 24,000 mB of lava storage. These are source-level capacity and rate comparisons.

## Workshop

| Package | ATM10 8.8 and pinned Horizon behavior |
| --- | --- |
| ComputerCraft | The ATM terminal is 51 × 19. Horizon uses a fixed 16 × 10 block terminal. Sampled ATM limits and client settings have no verified config equivalents in the port. |
| Mekanism Tools | The sampled iron and osmium paxel durability values of 500 and 2,048 match the port's recipe components. The port has no registered settings for ATM's material values, mob gear chances or durability tooltips. |
| OpenBlocks Elevator | The port registers `elevatorid-server.toml`, with matching colors enabled and a default travel range of 384 blocks. The ATM ZIP supplies no matching override. |
| Mining Gadgets | ATM's KubeJS changes the empty upgrade recipe to require Allthemodium nuggets. The Horizon recipe has no such requirement, and a config seed cannot reproduce this recipe change. |
| Gateways, Carry On and Tom's Simple Storage | No corresponding pack config override was identified. These three Workshop pins register no config hooks. |

Workshop needs no new config seed. Elevator retains its native defaults, and the sampled differences in ComputerCraft and Mining Gadgets concern compiled behavior or recipes.

## Data packs and desert pyramids

The inventory includes the 41 data-only projects that passed initial checks, plus Regions Unexplored, Compact Blocks and Vast Star. Compact Blocks ships in both default profiles. Full Workshop also includes the Regions Unexplored and Vast Star integrations. Both default profiles include the five pinned world packs Explorify, Nullscape, Structory, Structory Towers, and Towns and Towers. These use data definitions in Horizon. The comparison found no Java settings to import for these entries. Explorify and Towns and Towers are pinned by pack format compatibility. [Registry data catalog](../database/content-catalog.json) · [World pack lockfile](../pack/world-packs.json)

ATM10 8.8 ships YUNG's Better Desert Temples 4.1.5 with Java mixins that disable vanilla pyramids by default and handle vanilla pyramid locate commands. Its Java archive has no vanilla pyramid biome-tag replacement. Towns and Towers 1.13.11 replaces that tag with a list that includes the vanilla desert, as does the pinned Horizon data pack. The Horizon Better Desert Temples port uses an empty replacement of the same tag to suppress vanilla pyramids. With both Horizon packs loaded, their order determines which replacement takes effect. [ATM YUNG's file](https://www.curseforge.com/minecraft/mc-mods/yungs-better-desert-temples-neoforge/files/6276955) · [ATM Towns and Towers file](https://www.curseforge.com/minecraft/mc-mods/towns-and-towers/files/8657120)

Explorify's Badlands Pyramid and Desert Shrine use separate IDs. The checked Java and Horizon Explorify archives leave the vanilla desert pyramid biome tag alone. The ATM client ZIP scan found no matching worldgen override in KubeJS data or scripts, normal config or default configs. Its direct config hit references the pyramid loot table as a source for backpack loot. The archive findings establish how the definitions interact. They do not establish observed placement in an ATM save or a Horizon world. [ATM Explorify file](https://www.curseforge.com/minecraft/mc-mods/explorify/files/9509145)

## Reproduce

Download file 10433859 using the CurseForge link and run from the Horizon Infinity repository root with Python 3.11 or newer.

```powershell
python tools/compare-atm-settings.py PATH_TO_ATM10_8_8_ZIP --check
```

Pass `--write` to regenerate the comparison database. The tool validates the release ZIP's SHA-256, reads the manifest and selected config entries in place, and records factual setting values. The separately audited Java and Horizon archive findings are recorded with the exact release references. The command leaves Horizon profiles untouched.

The coverage report assigns a row to every locked package or selected original overlay. It inventories observed pack overrides for relevant areas and uses the repository's project mappings, which include independent alternatives. Absence of a reviewed override leaves Java mod defaults, save-specific settings and scripted changes uncertain. A compiled value or matching field is source-level evidence for that field. Whole-mod behavior, generated worlds, recipes and progression can still differ.

The RFTools Base port registers `rftoolsbase-server.toml`. No matching RFTools file appeared in the ATM10 client overrides. Both RFTools packages therefore retain their defaults.
