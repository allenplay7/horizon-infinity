# Install Horizon Infinity

**For all 119 mods**, follow the [Max setup for Horizon Launcher](max.md) using the development snapshot. This option creates its own instance and includes the seed and quarry repairs.

## Install on Windows

For the 49-mod edition, use [Horizon Launcher’s Modpacks tab](https://github.com/allenplay7/horizon-infinity/tree/main/registry#install-with-horizon-launcher) or the [Windows shortcut](https://github.com/allenplay7/horizon-infinity/tree/main/registry#windows-shortcut). [Host an RC4 server](https://github.com/allenplay7/horizon-infinity/tree/main/registry#host-an-rc4-server) with the same versions. The steps below install the larger editions.

1. Prepare Horizon Nightly **2026-12-25 `0342a42`** for Minecraft **26.4.1** using your own Minecraft installation and sign in to the launcher.
2. Download and extract the [RC3 installer ZIP](https://github.com/allenplay7/horizon-infinity/releases/download/v0.1.0-rc.3/Horizon-Infinity-0.1.0-rc.3.zip). Open PowerShell in the extracted project folder with Python 3.11 or later and curl on your PATH.
3. Choose [Workshop with Outlands](#install-workshop-with-outlands) for the combined Windows pack or use the commands below for regular Outlands. Keep the project cache and launcher profile on the same drive for hard links.

```powershell
python tools/install.py --outlands
& "$env:LOCALAPPDATA/Programs/Horizon Launcher/horizon-launcher.exe" play --instance "Horizon Infinity Experimental 4" --world InfinityOutlandsPlus
```

Fresh installs include [Infinity item textures](rc3.md#five-new-item-textures). Existing clients can add them separately without changing the world or server.

Fresh full installs include [block drop and Miner fixes](outlands-drops.md). Use matching versions on both sides.

**Use InfinityOutlandsPlus.** Creating a different world through the menu skips the prepared world ZIPs. Keep the registration companion and ZIPs enabled for the life of this save. Removing Nullscape can prevent it from opening.

The installer checks 62 registry packages, three client extras, the registration companion, Infinity Core, [Expedition quests](outlands.md#expedition-quests), Compact Blocks and ten world ZIPs. It patches [WAILA multiplayer replies](outlands-multiplayer.md#block-details-after-a-disconnect), [Chunk Map loading](map-recovery.md), [JEI recipe loading](outlands-viewer.md), [Refined Storage](outlands-power.md), [Miner inventories](outlands-drops.md), [AE2 pickaxe drops](outlands-drops.md#recover-ae2-machines-with-a-pickaxe) and [tool wear](outlands-hud.md#tool-wear-and-repair). These fixes run without a native build. It restores the previous launcher selection. If you already have a profile with this name, the installer stops to protect it. Use a fresh, separate launcher environment for testing. Keep existing worlds on their original setup. The [original release](https://github.com/allenplay7/horizon-infinity/releases/tag/v0.1.0-experimental.4) and its registry-only `.hpack` predate this installer.

## Install Workshop with Outlands

**Before running a quarry**, use [`--safe-quarry`](workshop-full.md#prevent-duplicate-quarry-drops) to prevent repeated drops when storage fills up. For [ATM10 seed drops](workshop-field.md#match-atm10-seed-drops), include `--atm-seeds` when installing or repairing Workshop. Use matching options on every computer.

**Existing Workshop players** can [repair the installed profile](workshop-terminal.md#update-workshop) without creating a new world. This updates [silver recipes](workshop-silver.md), ME terminals and JEI. It includes the [DimStorage fix](workshop-dimensional.md) and [low durability warnings](outlands-hud.md#tool-wear-and-repair).

After steps 1 and 2 above, choose this command for [Workshop, Harvest, Automation and Outlands together](workshop-full.md). You only need one install. Keep the project and game on the same drive. **Native mods run with your Windows account permissions.** The launcher remembers this permission.

```powershell
python tools/install.py --workshop --trust-native-code
```

Wait for verification, then run the printed PowerShell play command. It selects **Horizon Infinity Workshop**, its native build and the **InfinityHarvest** world. This creates a fresh profile and a matching [local server folder](workshop-full.md#install-before-the-first-launch). Existing saves stay separate.

With the game and server closed, check the installation and print the play command again with

```powershell
python tools/install.py --check-workshop
```

<a id="add-the-tested-extras"></a>

## Customize a fresh install

**The ten world ZIPs and three client extras are included by default.** [Compact Blocks](compression.md) adds stonecutter exchanges. Small Structures adds camps and ruins beyond the ATM10 list. FPS Overlay, Particle Rain and Smooth Swapping run on clients only. These three packages target 26.3 and passed [combined checks](client-extras.md) on our 26.4.1 build.

Use these switches on the original install command. You can combine the first three. Match the world selection on the server and every client.

| Switch after `--outlands` | What changes |
| --- | --- |
| `--no-small-structures` | Skip the extra camps and ruins. |
| `--no-compression` | Skip Compact Blocks and its recipe ZIP together. Use this on both sides to keep the nine-ZIP layout. |
| `--no-expedition` | Omit the quest line, both Infinity Core recipes and the AE2 pickaxe repair. Use the same switch on client and server. |
| `--no-client-extras` | Skip all three client extras. Use this switch only on clients. |
| `--stock-waila` | Use the registry tooltip on both sides. A [disconnect can stop block details](outlands-multiplayer.md#block-details-after-a-disconnect) and prevent rejoining. |
| `--stock-map` | Use registry Chunk Map on both sides. It scans every saved map folder in one tick. |
| `--stock-storage` | Use the original Refined Storage on both sides. This removes the Miner power connection and [Importer overflow fix](outlands-power.md#importer-checks). The block-drop and Miner inventory fixes still apply. |
| `--ae2-terminal` | Apply the [AE2 terminal and CPU patch](outlands-terminal.md) to full Outlands. Use it on every client and the server. |
| `--stock-jei` | Use the original registry viewer on both client and server. It can time out on reopen. |
| `--native-jei --trust-native-code` | Choose the [native recipe viewer](outlands-viewer.md#fresh-install) on the full solo setup. Native code runs with your account permissions. |
| `--world-packs` | Use the earlier six ZIPs without the two ATM10 structures, Small Structures, compression, Expedition or the three client extras. |
| `--bare` | Install the original 62 registry packages. Create a new world in the launcher. |

Existing saves keep their original world packs. To change only the extras on a stopped client, use the [reversible client installer](client-extras.md#change-only-the-client-extras).

After installation, full Outlands testers can [try job-specific CPU controls](outlands-terminal.md#try-job-specific-controls) on stopped copies of all profiles.

## Excluded packs

| Option | Why it stays separate |
| --- | --- |
| Amplified Nether | Changes 23 vanilla world generation files. It doubles Nether noise height from 128 to 256 and doubles placement attempts for gold, quartz and small debris veins. Existing worlds could have abrupt terrain changes. |
| Better Bites | Changes four vanilla recipes and 18 loot tables. One beetroot and eight gold nuggets give Strength I and Resistance I for 90 seconds. It also includes 17 client assets. |
| Silly Eatables | Four sugar make a food that grants Speed V for 15 seconds. Four sugar and one string make a cobweb. Both change early progression. |

We checked all three against Minecraft 26.4.1, 13 Workshop world ZIPs, 119 client packages and three resource packs. We found no shared resource paths or conflicting exact recipe inputs with the Workshop files. The vanilla changes above are why they stay separate. The check reads files only. It cannot predict in-game balance, tag matches or recipes generated at runtime.

[Audit results](../tests/supplement-exclusions.json) · [Repeat the check](../tools/audit-exclusions.py) · [Review the three exclusions](../pack/supplements.json) · [See the structures included by default](structures.md)

<a id="add-world-packs"></a>

## World packs included by default

A fresh default world includes Explorify, Nullscape, Structory, Structory Towers, Towns and Towers, Illager Warship, Nether Trials, Small Structures, and the Compact Blocks exchanges. The tenth ZIP is the compatibility pack, which includes the [block-drop corrections](outlands-drops.md). The installer also builds one local registration companion. [Verify your installation](outlands.md#verify-your-installation)

<a id="add-the-two-atm10-structures"></a>

## Included ATM10 structures and download help

[Illager Warship](warship.md) and [Nether Trials & Chambers](nether-trials.md) are included by default. The installer verifies the original archives, extracts data locally and never runs Java. If the Nether Trials download fails, get [file 7445277](https://www.curseforge.com/minecraft/mc-mods/hellish-trials/files/7445277) and supply its path.

```powershell
python tools/install.py --outlands --atm-structures "C:\Downloads\HellishTrials-neoforge-1.0.5.jar"
```

## Host a server

**Use a trusted group.** [Close crafting screens before disconnecting](outlands-multiplayer.md#before-disconnecting) so nearby players cannot pick up your ingredients. Chunk Map claims leave containers and blocks accessible to other players. An axe swing can hit someone beside your target. For co-op, [disable PvP or turn off friendly fire for a team](outlands-multiplayer.md#protect-teammates).

Run this from the same checkout with a new directory on the cache drive. The `--share` flag reuses read-only archives through hard links. Omit it for a different drive.

```powershell
python tools/stage-server.py NEW_DIRECTORY --outlands --share
```

This stages 50 base packages with the same gameplay fixes, the registration companion, Expedition, Infinity Core, the two Core goals, Compact Blocks and the same ten ZIPs. Initialize the server with the pinned nightly, review the EULA and set the world name to **InfinityOutlandsPlus** before first start. Match the world options, Chunk Map, JEI, Refined Storage and both Infinity Nexus packages on the client and server. The three client extras stay off the server. [Compare the stopped host and clients](outlands-multiplayer.md#check-the-host-and-clients-before-joining) before joining. For `--bare`, choose your own new world. [Multiplayer results](outlands.md#local-atm10-structures)

Use `--frontier` for Experimental 3 with 35 server packages, `--expanded` for the 12-package Experimental 2 server, or omit the flag for the seven-package Experimental 1 server. [Optional native preview setup](native-setup.md) · [Optional Harvest trial](harvest-results.md)

## First launch

[Mining and pickaxe guide](outlands-mining.md) · [Coal-powered storage](outlands-power.md) · [Crafting and Miner tiers](outlands-field.md) · [Exploration results](world-checks.md) · [Help with a Chunk Map disconnect on reopen](map-recovery.md)

Use **M** for Chunk Map and **J** for Block Meter. If J was already assigned, select your preferred key under Controls. [More controls and test results](outlands-checks.md#controls)

After entering the world, close the game and run `python tools/check-outlands.py PATH_TO_PROFILE --defaults --last-session`. Replace `PATH_TO_PROFILE` with the instance directory. [How to read the results](outlands.md#verify-your-installation). [Check recipe loading or switch viewers](outlands-viewer.md).

## Settings and downloads

The .hpack contains registry pins only. Use the source installer to apply pack settings. Both installers reuse verified downloads in the checkout’s `.cache`. Set `INFINITY_CACHE` if you want several checkouts to share a cache. The client installer uses hard links where supported. Replace archives as whole files when upgrading. Editing linked files in place changes every linked copy.

The installer seeds missing config files. The pack caps vein mining at **64 blocks** and sets the [Outlands minimap](outlands-hud.md) to **64 pixels** at the bottom right. AutoPickup defaults to block drops and block XP on the dedicated server or integrated host. Right-Click Crops uses the active host’s Horizon mod settings for its plant-family toggles. A remote guest’s value applies to their local game. [Settings reference](settings.md)

To seed missing config files in an existing Experimental 4 profile, use the config generator’s `--outlands` flag.

```powershell
python tools/generate-configs.py PATH_TO_PROFILE --outlands
```

## Build and review

```powershell
python tools/build-frontier.py --outlands
python -m unittest discover -s tests -v
```

### Daily update checks

The [release watcher](../tools/watch.py) reads the edition locks and the listed pack manifest. The [candidate checker](../tools/check-updates.py) compares each distinct pin with the latest active registry file and inspects changed archives in temporary storage. It skips blocked catalog entries unless another profile uses them.

The original 20-package build gets a test rebuild for each change. When connected dependencies change together, the report keeps the single-package results and adds a `together` result for the group. For full Outlands, listed RC2 and Workshop, the checker matches each source pin to its edition. It checks the candidate's declared dependencies and conflicts against that edition's client and server roles separately. A client-only overlay cannot satisfy a required server dependency. The check also looks for installed mods that depend on the old version or declare a conflict with the proposed one. For example, a new AE2 build must still satisfy the Expedition and Core version requirements. Profiles without a matching role get archive and manifest inspection only.

The [Workshop manifest list](../pack/workshop-update-roles.json) covers 86 archives and 33 compiled projects. Two server-only archives ship in the client installation for integrated play, so the separate roles have 117 and 104 active entries. Updates must retain the native runtime for compiled projects. Offline review checks matching cached native archives against both the release digest and the original source tree before Workshop patches. If the exact original archive is missing, the checker uses lock metadata and reports that limit for native candidates. To compare a stopped, fully repaired Workshop installation with the recorded metadata, run the following from the source checkout. For a profile that differs only by the original Infinity Core, add `--legacy-core` to the comparison command. The check reads the mod files without starting the game.

```powershell
python tools/workshop-update-lock.py "C:\Games\WorkshopProfile"
```

To repeat the check without downloading files, put the exact registry archives in a local folder alongside the usual cache and run this from the source checkout. Missing files appear as incomplete reviews. Use a separate output path to preserve the published report.

```powershell
python tools/check-updates.py --offline --archive-cache .\Candidates --output .\offline-review.json
```

For an AE2 candidate the checker compares 45 Survival definitions with the pinned archive. They cover selected drops, the Certus tag, recipes for Workshop power, the [Storage kit](outlands.md#storage-kit-shopping-list) and [autocrafting](outlands-terminal.md), plus the item definitions used to print processors and encode patterns. A mismatch stops the candidate rebuild for review. Machine code and world pack overrides need separate checks.

Changes to Compact Blocks or VastCompressed also have to reproduce the Outlands and Workshop recipe ZIPs. A passing rebuild still needs gameplay tests on a disposable world. The job leaves installed mods, release archives and lock files alone.

Check the [Windows evidence](../tests/windows-outlands.json), [known limitations](limitations.md), and [candidate report](../database/candidates.json). A registry entry or verified archive establishes availability. Gameplay promotion requires its own test.
