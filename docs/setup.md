# Install Horizon Infinity

## Install on Windows

1. Prepare Horizon Nightly **2026-12-25 `0342a42`** for Minecraft **26.4.1** using your own Minecraft installation and sign in to the launcher.
2. Download and extract the [current installer ZIP](https://github.com/allenplay7/horizon-infinity/archive/refs/heads/main.zip). Open PowerShell in the extracted project folder with Python 3.11 or later and curl on your PATH.
3. Install Outlands and start its prepared world. Keep the project cache and launcher profile on the same drive for hard links.

```powershell
python tools/install.py --outlands
& "$env:LOCALAPPDATA/Programs/Horizon Launcher/horizon-launcher.exe" play --instance "Horizon Infinity Experimental 4" --world InfinityOutlandsPlus
```

**Use InfinityOutlandsPlus.** Creating a different world through the menu skips the prepared world ZIPs. Keep the registration companion and ZIPs enabled for the life of this save. Removing Nullscape can prevent it from opening.

The installer checks 62 registry packages and the world downloads. It restores the previous launcher selection. If you already have a profile with this name, the installer stops to protect it. Use a fresh, separate launcher environment for testing. Keep existing worlds on their original setup. The [original release](https://github.com/allenplay7/horizon-infinity/releases/tag/v0.1.0-experimental.4) and its registry-only `.hpack` predate this installer.

## Add the tested extras

Choose this command **instead of the install command in step 3** for a fresh profile with all nine world ZIPs and all three client extras. Launch the same InfinityOutlandsPlus world.

```powershell
python tools/install.py --outlands --small-structures --client-extras
```

Use either option separately if you prefer. `--small-structures` adds camps and ruins beyond the ATM10 list. It must match on the host and guests. `--client-extras` adds FPS Overlay, Particle Rain and Smooth Swapping on the client only. [Test results and removal](client-extras.md)

For the matching dedicated server use `python tools/stage-server.py NEW_DIRECTORY --outlands --small-structures --share` and follow the [hosting steps](#host-a-server). The share flag reuses cached archives through hard links on the same drive. Treat them as read-only.

To check this setup use `python tools/check-outlands.py PATH_TO_PROFILE --small-structures`. Add `--server` when checking the host. The checker recognizes tracked client extras automatically.

## Add world packs

The default now includes Explorify, Nullscape, Structory, Structory Towers, Towns and Towers, a compatibility fix, Illager Warship and Nether Trials. The installer builds one local registration companion alongside those eight ZIPs. [World test results](outlands.md#local-atm10-structures)

| Install option | Prepared world |
| --- | --- |
| `--outlands` | Eight ZIPs in InfinityOutlandsPlus |
| `--outlands --world-packs` | Earlier six-ZIP version without the two ATM10 structures |
| `--outlands --bare` | Original 62 registry packages only. Create a new world in the launcher. |

## Add the two ATM10 structures

[Illager Warship](warship.md) and [Nether Trials & Chambers](nether-trials.md) are included by default. The installer verifies the original archives, extracts data locally and never runs Java. If the Nether Trials download fails, get [file 7445277](https://www.curseforge.com/minecraft/mc-mods/hellish-trials/files/7445277) and supply its path.

```powershell
python tools/install.py --outlands --atm-structures "C:\Downloads\HellishTrials-neoforge-1.0.5.jar"
```

## Host a server

Run this from the same checkout with a new directory.

```powershell
python tools/stage-server.py NEW_DIRECTORY --outlands
```

This stages 50 server packages, the local registration companion and the same eight ZIPs. Initialize the server with the pinned nightly, review the EULA and set the world name to **InfinityOutlandsPlus** before first start. Use the same install options on both sides. For `--bare`, choose your own new world. [Multiplayer results](outlands.md#local-atm10-structures)

Use `--frontier` for Experimental 3 with 35 server packages, `--expanded` for the 12-package Experimental 2 server, or omit the flag for the seven-package Experimental 1 server. [Optional native preview setup](native-setup.md) · [Optional Harvest trial](harvest-results.md)

## First launch

[Exploration results](world-checks.md) and [help for a Chunk Map disconnect on reopen](map-recovery.md).

Use **M** for Chunk Map and **J** for Block Meter. If J was already assigned, select your preferred key under Controls. [More controls and test results](outlands-checks.md#controls)

If JEI is missing, [check the game log](outlands.md#verify-your-installation). The stock recipe viewer can time out on startup even when the rest of the game loads. [Switch viewers or restore stock JEI](outlands-viewer.md).

## Settings and downloads

The .hpack contains registry pins only. Use the source installer to apply pack settings. Both installers reuse verified downloads in the checkout’s `.cache`. Set `INFINITY_CACHE` if you want several checkouts to share a cache. The client installer uses hard links where supported. Replace archives as whole files when upgrading. Editing linked files in place changes every linked copy.

The installer seeds missing config files. The pack caps vein mining at **64 blocks** and sets the client map size to **80 pixels**. AutoPickup defaults to block drops and block XP on the dedicated server or integrated host. Right-Click Crops uses the active host’s Horizon mod settings for its plant-family toggles. A remote guest’s value applies to their local game. [Settings reference](settings.md)

To seed missing config files in an existing Experimental 4 profile, use the config generator’s `--outlands` flag.

```powershell
python tools/generate-configs.py PATH_TO_PROFILE --outlands
```

## Build and review

```powershell
python tools/build-frontier.py --outlands
python -m unittest discover -s tests -v
```

Check the [Windows evidence](../tests/windows-outlands.json), [known limitations](limitations.md), and [candidate report](../database/candidates.json). A registry entry or verified archive establishes availability. Gameplay promotion requires its own test.
