# Install and test Horizon Infinity

## Install on Windows

1. Prepare Horizon Nightly **2026-12-25 `0342a42`** for Minecraft 26.4.1 with your own Minecraft installation.
2. Download and extract the source ZIP from the [Experimental 4 release](https://github.com/allenplay7/horizon-infinity/releases/tag/v0.1.0-experimental.4). Open PowerShell in the extracted project directory with Python 3.11 or later and curl on your PATH.
3. Run the installer.

```powershell
python tools/install.py --outlands
```

Select **Horizon Infinity Experimental 4** in the launcher and start a fresh survival world. The installer verifies all 62 registry packages, creates a separate launcher profile and restores your previous selection. If that profile already exists, the installer stops and leaves it in place. [What’s installed](ports/included.md) · [Windows test results](outlands.md)

For earlier versions, use `python tools/install.py --frontier` for [Experimental 3](https://github.com/allenplay7/horizon-infinity/releases/tag/v0.1.0-experimental.3), `python tools/install.py --expanded` for [Experimental 2](https://github.com/allenplay7/horizon-infinity/releases/tag/v0.1.0-experimental.2) or `python tools/install.py` for [Experimental 1](https://github.com/allenplay7/horizon-infinity/releases/tag/v0.1.0-experimental.1). Keep existing worlds with the profiles that created them.

## Add world packs

For a new Outlands profile with Explorify, Nullscape, Structory, Structory Towers and Towns and Towers, replace step 3 with these commands. The second command starts the prepared world through the Windows launcher. Sign in first. Keep the checkout cache and instance on the same drive for hard links.

```powershell
python tools/install.py --outlands --world-packs
& "$env:LOCALAPPDATA/Programs/Horizon Launcher/horizon-launcher.exe" play --instance "Horizon Infinity Experimental 4" --world InfinityOutlandsPlus
```

Keep this profile dedicated to **InfinityOutlandsPlus**. The installer generates a local companion and an extra compatibility ZIP. Keep the companion and all six ZIPs enabled. Removing Nullscape can break the save. [World test and screenshots](outlands.md#optional-world-packs)

## Add the two ATM10 structures

This option uses the [current source ZIP](https://github.com/allenplay7/horizon-infinity/archive/refs/heads/main.zip) and a **fresh Outlands profile**. It adds [Illager Warship](warship.md) and [Nether Trials & Chambers](nether-trials.md) without compiling any native mods. Keep the eight world ZIPs and the registration companion enabled together.

1. Download [Nether Trials 1.0.5 from CurseForge](https://www.curseforge.com/minecraft/mc-mods/hellish-trials/files/7445277). Keep the file outside the source folder.
2. In place of the regular install command, run the following from the extracted current source. Adjust the JAR path as needed. The installer checks the original file, downloads the pinned Warship archive and converts both locally. Keep the converted ZIPs private.

```powershell
$jar = "D:\Downloads\HellishTrials-neoforge-1.0.5.jar"
python tools/install.py --outlands --world-packs --atm-structures $jar
& "$env:LOCALAPPDATA/Programs/Horizon Launcher/horizon-launcher.exe" play --instance "Horizon Infinity Experimental 4" --world InfinityOutlandsPlus
```

For a dedicated server, stage the same option before the first server start. Follow the hosting instructions below with the world name `InfinityOutlandsPlus`.

```powershell
python tools/stage-server.py NEW_DIRECTORY --outlands --world-packs --atm-structures $jar
```

## Host a server

Run this from the same checkout, using a new directory for the server.

```powershell
python tools/stage-server.py NEW_DIRECTORY --outlands
```

The script stages **50 server packages**. Initialize the server with the same pinned nightly and make your own EULA decision. One Windows guest joined the standard server over loopback. For the additional world packs, add `--world-packs` on both server and guest installers, then set the server world name to `InfinityOutlandsPlus`. The two-structure option with all eight ZIPs also passed a solo and a dedicated guest test. [Results](outlands.md#local-atm10-structures)

Use `--frontier` for Experimental 3 with 35 server packages, `--expanded` for the 12-package Experimental 2 server, or omit the flag for the seven-package Experimental 1 server. [Optional native preview setup](native-setup.md) · [Optional Harvest trial](harvest-results.md)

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
