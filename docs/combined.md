# Combined multiplayer trial

**[Install the full Workshop option](workshop-full.md)** for 119 client and 104 server packages. The main installer handles staging, native builds and both profiles. Use the steps below for a manual installation. The tables below describe the smaller groups and earlier tests.

[Home](../README.md) · [Windows release](setup.md) · [Earlier multiplayer results](harvest-results.md) · [ATM10 settings](atm-settings.md)

Use **[Outlands](setup.md)** for the regular launcher install, including the [WASM viewer](outlands-viewer.md), [coal-powered storage](outlands-power.md), and [machine and block-drop fixes](outlands-drops.md). This page covers separate Windows native builds on Horizon Nightly `0342a42` for Minecraft 26.4.1. Use a fresh world. [Workshop checks](workshop-checks.md) cover Lootr, Frontier quests and texture warnings.

## Certus Quartz

The Workshop Outlands installer now prepares the same repaired feature ZIP on the host and solo client. It checks both installed mods before changing the miner's AE2 condition. Use a fresh world. Older trial records refer to the original ZIP.

In a 13-ZIP Workshop test, a Basic Component and 32 Stone Structure blocks assembled a working Infinity Nexus Miner above 18 supported AE2 Quartz Clusters. Two coal supplied 16,000 energy. Six cycles used 3,600 energy and produced three Certus Quartz Crystals, one Amber Crystal and one Marine Crystal. After removing the component and restarting the game, all three stacks were still in the machine. Shift-clicking moved all three Certus crystals into the player's inventory and cleared that output slot.

Press **Ctrl+O** to hide native JEI if it covers the Miner status panel. Press it again to bring the recipe list back. [Output after restart](images/workshop-certus.png)

## Choose a base group

| Group | Guest | Server | Native projects | World packs |
| --- | ---: | ---: | ---: | ---: |
| Harvest with Automation and six new quests | 96 | 89 | 25 | 9 |
| Workshop with WASM JEI | 104 | 97 | 32 | 9 |
| Workshop with native JEI | 104 | 97 | 33 | 9 |
| **Workshop with Outlands** | **113** | **102** | **33** | **9** |

The guest and server counts include the native projects. All groups include the [Harvest quest chapter](../progression/README.md#harvest-quartermaster). The base groups omit Vast Star because its recipes require Vast Adventures. The [optional late-game recipes](late-crafts.md) add it after binding, alongside Compact Blocks. This brings Workshop to 115 guest packages, 104 server packages and ten world ZIPs. The [structure options](structures.md) bring that to 13 ZIPs. Both setups support the [ATM10 ore variant](../integrations/materials/README.md#atm10-ore-settings) before first launch. **Keep existing worlds on their original mod list.** A previous save refused to open when VastStar was removed.

Workshop adds [Carry On, ComputerCraft, Elevator, Gateways, Mekanism Tools, Mining Gadgets and Tom’s Simple Storage](../pack/workshop.json). Mekanism Generators duplicates the heat generator supplied by Mekanism and stays out.

## Workshop with Outlands

The `stage-combined.py --outlands` option selects the native viewer, the eight [Outlands WASM mods](../pack/outlands.json) and the Frontier Beacon Core add-on. All eleven registry data archives from Experimental 4 were already in Workshop. It uses the Workshop world ZIPs, [revised Lootr source](workshop-full.md#personal-loot) and [client texture pack](workshop-full.md#startup-and-graphics). The regular Outlands installer’s WASM replacements and updated block-drop and Miner fixes apply to the separate [full Outlands profile](setup.md). Workshop with Outlands also seeds the ATM10 books-only tooltip setting and generates local [ElevatorID and XNet resource packs](../integrations/textures/README.md).

One guest connected to a local Windows server, crafted the trophy from five supplied ingredients and earned 34 XP. The trophy, three milestones and XP persisted through a full restart. Searching for `frontier beacon` in native JEI showed the recipe. The first inventory opening took longer than six seconds. [Test record](../tests/workshop-outlands.json)

A single oak door opened by default. An operator used `/doubledoors on` and both doors then opened together. The operator permission and test setting were restored. ChunkMap reported 60 block colours with none missing on rejoin. The server still logged six atlas errors and nine Lootr advancement errors. Survival acquisition and multiplayer load testing remain open.

![The new trophy recipe in native JEI after restart](images/workshop-capstone.png)

## Earlier Workshop results

Two guests joined a dedicated server on the same Windows computer. The 32-project build passed 34 library checks. After a save and restart, the server resolved 52 registry checks, two scoreboard objectives and all 17 structure searches. Nine probes still need gameplay checks. The quest trial used supplied items. All six milestones completed and remained complete on rejoin, with 33 XP total. [Trial evidence](../tests/workshop-results.json)

**Refined glowstone.** Combine one Mekanism osmium ingot and one glowstone block anywhere in the crafting grid. Three ingots and two sticks make a refined glowstone pickaxe. This original Infinity recipe fills a gap in the available Mekanism port. It differs from compressor processing. The add-on removed all 100 logged ingredient errors, and a guest crafted the pickaxe. Its icon reuses the vanilla gold ingot model. Keep the add-on installed on both sides for saves with these items.

**Known limits.** The WASM JEI viewer exceeded Horizon’s 100 ms hook budget on both Workshop guests after joining. Six layered atlas errors and nine Lootr advancement errors remained. Avoid using this build with a valuable world. The [static recipe audit](economy.md) covered 8,932 recipes with no conflicting inputs or short single-material gain loops detected. Custom machines, survival balance and full client feature parity remain unverified.

## Native recipe viewer

The [Foundry companion release](https://github.com/allenplay7/iron-furnaces-horizon/releases/tag/foundry-v0.3.5-dev.17) provides the alternative `jei_hzn 0.10.12+foundry.17`. It is an unsigned source release outside the registry. The installer checks the exact publisher URL, archive digest, SDK and notices. It removes the WASM viewer from the new stage before publication.

In the native trial, a guest searched for refined glowstone, opened the pickaxe recipe and followed the ingot ingredient to its crafting recipe. The **+** button transferred osmium and glowstone into the inventory crafting grid. The server confirmed the crafted ingot. The first opening took over six seconds to respond. The [updated Workshop installation](workshop-terminal.md) later passed transfer checks with a Foundry furnace and both wired ME terminals.

### Multiplayer gameplay checks

- Jumping and sneaking moved a player between two black elevators seven blocks apart.
- Carry On moved a barrel with three iron ingots. Tom’s storage terminal then extracted all three through an inventory connector, leaving the barrel empty.
- ComputerCraft ran `print(7*6)` and stored `42` on the computer. This port starts without a full ROM.
- The gold paxel names an older repair tag. Infinity Workshop maps it to the current vanilla gold tool material tag. A server check matched a gold ingot through both names. The anvil repair itself still needs testing.

The [native viewer trial](../tests/native-viewer.json) found a separate command conflict. DimStorage 0.2.37 answered commands owned by other mods. The [local integration](../integrations/automation/README.md) restricts its handler to its own commands. This changes the locally compiled source digest. Only the native JEI option includes the change.

After the fix, [two guests rejoined](../tests/workshop-routing.json). The Gateways command listed six entries. DimStorage and DimTablet each listed ten items. A player used an operator-supplied charge to mine stone with a Mining Gadget. The isolated stone test consumed 200 FE. ComputerCraft still showed `42` and all six quest milestones remained complete. Full gateway battles, normal charging and automated machine transfers need separate tests.

## Prepare the files

Use Python 3.11 or later and curl. Open PowerShell in the current main branch’s source folder. Set `$sdk` to the directory containing `sdk.json` and `surface.json` for the pinned Nightly. Keep your destination, repository and download cache on one drive that supports hard links.

```powershell
$sdk = "C:\path\to\sdk\0342a42bd8279d6d5ba4b06ef6f3271b797f5667"
python -B tools/stage-combined.py .\trial --sdk $sdk --outlands
```

Use `--outlands` for the largest group. Substitute `--foundry-jei` for the previous 104-package native viewer group or `--workshop` for the 32-project comparison. Omit these flags for the 25-project group. To reuse local inputs, add `--archives PATH_TO_HMOD_FOLDER`. Missing files download from their pinned publishers. If the output folder already exists, the command stops. Keep the one completed stage for future builds.

| Output | What to do with it |
| --- | --- |
| `trial/native-source` | Review these native projects and their Rust dependencies before compiling. |
| `trial/client` | Use as the isolated guest game directory with the matching native client. |
| `trial/server` | Use as the server directory. It starts with loopback binding and account verification enabled. |
| `trial/server/InfinityHarvest/datapacks` | Leave all nine baseline ZIPs enabled. Add the optional world packs only after binding and before first startup. |
| `trial/combined.json` | Keep the generated hashes with your build for comparison. |

Staging does not compile code, grant trust, accept the EULA, change the selected launcher profile or start the game. It verifies the [world registrations](world-registrations.md), [loot and generation fixes](world-fixes.md) and package sets before publishing the folder. Shared archives are hard links. Replace whole files when updating to avoid changing other profiles through a shared link.

## Build and verify

Follow the [native build instructions](trial-build.md#build-the-client-and-export-the-server) with `$source = (Resolve-Path .\trial\native-source).Path`. Native mods and build scripts run with your Windows account permissions. Once compiled, check the build receipt against that source tree.

```powershell
python tools/check-trial.py .\trial\native-source $clientBuild --foundry-jei
```

Use `--automation` for the smaller group with `check-trial.py`. For a single Windows machine, share the verified client engine with the dedicated server to avoid an extra build. Set `$resources` to the prepared 26.4.1 folder containing `assets`, `data` and `worldgen`. The staged server has a placeholder engine path to guard against accidentally launching the stock game.

```powershell
python tools/bind-combined.py .\trial --client $clientBuild --resources $resources --outlands --apply
```

**For the [complete Workshop option](workshop-full.md)**, run `python tools/complete-workshop.py .\trial --apply` after binding with `--outlands`. This handles the optional recipes, ore settings, structures, shared fixes and extra client mods together. Skip the individual add-on steps.

Use the same group flag for staging and binding. For `check-trial.py`, both Outlands and the original native JEI group use `--foundry-jei` to check the 33 project IDs. The Lootr source and four native resource trees differ. Build from the staged directory for the chosen group. Omit `--apply` to preview. Run this before the first server startup. It checks the source and library receipts, the guest and server packages, and all nine world ZIPs. Use the pinned Horizon server supervisor with the `trial/server` directory. See [hosting](https://github.com/horizon-rust/horizon/blob/0342a42/docs/hosting.md) for the EULA and startup commands. Start on loopback and check that all players can rejoin after saving and restarting.
