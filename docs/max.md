# Max 119 for Horizon Launcher

**Horizon Infinity Max 119** puts [all 119 Workshop and Outlands packages](workshop-coverage.md) in one Windows launcher instance. It includes 86 client archives and 33 native projects. The matching local server has 104 packages and stays stopped until you start it. The installer enables [the quarry fix](workshop-full.md#prevent-duplicate-quarry-drops) and [ATM10 seed drops](workshop-field.md#match-atm10-seed-drops).

**Looking for the Modpacks tab?** The [three public editions](../registry/README.md#launcher-editions) install inside Horizon. Public Max has 56 mods. The [119-mod registry test](../registry/max-tab.md) includes Jade and native JEI. Install and select Nightly `a397cae` first. The test uses a private catalog and a separate instance. Horizon handles the import. The Windows helper below applies only to the older build.

**Existing Windows builds on 0342a42** can still use the checks below. A fresh build failed when Horizon stopped supplying a signed source pin for this engine. The launcher may still list its game files. Keep working builds, prepared resources and saves together. Do not move a world to a partial build or select a different Nightly for the old package set.

## Install on Windows

1. Prepare Horizon Nightly **2026-12-25 (0342a42)** for Minecraft **26.4.1** with your own Minecraft installation. Sign in, then close Horizon.
2. Extract the [development snapshot](https://github.com/allenplay7/horizon-infinity/archive/refs/heads/main.zip) on the game drive. Install Python 3.11 or newer and make sure curl is on your PATH.
3. Double-click **Horizon Infinity Max.cmd** and choose **I** to install. Review the [native projects](workshop-coverage.md#native-projects). **They run with your Windows account permissions. Horizon remembers trust.** If you trust those projects, type `TRUST` at the prompt. Allow time for the first build. For command-line setup, open PowerShell in the extracted folder and run the following command.

```powershell
python tools/install.py --max --trust-native-code
```

4. Wait for verification. Choose **Y** in the helper or run the printed PowerShell launcher command to open **InfinityHarvest** in **Horizon Infinity Max 119**. Keep the version in that command. The installer restores your previous selection, so Home can still point at another pack.
5. To return, open the helper and choose **P** to check and play. Keep using the prepared **InfinityHarvest** world. Creating a different world from the menu skips its world packs. Keep your older worlds with their original edition and engine.

If the Nether Trials download fails, use the [original Nether Trials file](nether-trials.md) with `--atm-structures PATH_TO_JAR`. For Illager Warship, add `--warship-jar PATH_TO_JAR` with the original `illagerwarship-1.0.1-neoforge-1.21.1.jar`. If you have both converted ZIPs, use `--reuse-structures PATH_TO_DATAPACKS` by itself. The installer checks the hashes before reuse. A failed installation can resume from an empty pending instance. It refuses to replace an existing populated profile.

## Check an installation

Close the game and local server, then choose **C** in the helper or run

```powershell
python tools/install.py --check-max
```

The check verifies the native build, mod archives, resources, local server and 14 world ZIPs on each side. Max adds corrected crimson and warped fungus placements to the 13 Workshop packs. For a saved world, the check also reads the enabled packs from `level.dat`. The PowerShell check prints the play command again. Back up saves before making changes. Keep all clients and the host on the same build.

## Test scope

On Windows, Horizon Launcher 0.2.147 registered the new instance and pinned the existing trusted native build. The test launcher was signed out, so we ran its pinned game client directly offscreen. After closing it, the helper’s **C** check verified both sets of 14 world packs, the native sources and libraries, item textures and installed mods. The two structure downloads also passed conversion and checksum checks on their own.

- **119 enabled IDs.** The game recorded all expected IDs and sides, including 30 compiled WASM modules. The client loaded 8,164 item definitions. The matching dedicated server files were verified offline.
- **Survival and restart.** With supplied ingredients, we crafted an apple crate, two Resonance Relays and an Infinity Core. We checked a representative item from each of 60 mods, removed the temporary supplies and saved. The table at `161, 78, 160` and all five retained items matched after restart. The client saved both scoreboard objectives and an advancement from each of five Expedition modules.
- **World generation.** The saved world on seed 1 contained 10,275 Silent’s Gems ore blocks across 169 full Overworld chunks. The world packs supplied 28 gem features, 62 structure pool corrections and two corrected noise definitions. We verified the two fungus placement files in the active stack. We have yet to observe the fungi growing in a generated Nether structure.
- **Recipes and drops.** We checked references in 122 recipes and 508 block loot tables against the loaded content. Those checks verify identifiers. They do not simulate every craft and drop.

Horizon still skips 13 world generation files across four upstream packs. Natural placement of Regions Unexplored biomes remains [limited](../integrations/worldgen/README.md). Storage Delight loses a command completion, but typing `/storagedelight client` returned the expected catalog data. One shutdown reported a late disconnect. The next launch restored the world and inventory.

[Results for all 119 mods](../tests/max119.json) · [Previous Workshop gameplay checks](workshop-coverage.md) · [Multiplayer tests on Workshop](workshop-pair.md)

## Review a saved test world

For a local audit, capture the client console for one session, save and close the game, then run the following from the project folder.

```powershell
python tools/max_overlays.py "PATH_TO_INSTANCE" "PATH_TO_SESSION_LOG"
```

This compares the game’s enabled IDs, recipes, block drops and world fixes with the active ZIPs in the saved level. Run the normal installation check as well. Use a separate world for experiments with the [private catalog modules](../registry/max-content/README.md).
