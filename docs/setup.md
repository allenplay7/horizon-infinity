# Install and test Horizon Infinity

## Install on Windows

1. Prepare Horizon Nightly **2026-12-25 `0342a42`** for Minecraft 26.4.1 with your own Minecraft installation.
2. Download and extract the source ZIP from the [Experimental 3 release](https://github.com/allenplay7/horizon-infinity/releases/tag/v0.1.0-experimental.3). Open PowerShell in the extracted project directory with Python 3.11 or later and curl on your PATH.
3. Run the installer.

```powershell
python tools/install.py --frontier
```

Select **Horizon Infinity Experimental 3** in the launcher and start a fresh survival world. The installer verifies all 43 registry packages, creates a separate launcher profile and restores your previous selection. If that profile already exists, the installer stops and leaves it in place. [What’s installed](ports/included.md) · [Windows test results](frontier.md)

For earlier versions, use `python tools/install.py --expanded` for [Experimental 2](https://github.com/allenplay7/horizon-infinity/releases/tag/v0.1.0-experimental.2) or `python tools/install.py` for [Experimental 1](https://github.com/allenplay7/horizon-infinity/releases/tag/v0.1.0-experimental.1). Keep existing worlds with the profiles that created them.

## Host a server

Run this from the same checkout, using a new directory for the server.

```powershell
python tools/stage-server.py NEW_DIRECTORY --frontier
```

The script stages **35 server packages**. Initialize the server with the same pinned nightly and make your own EULA decision. Experimental 3’s published smoke test covers Windows single-player. Earlier dedicated tests used separate local profiles. [Dedicated test record for Experimental 2](../tests/expanded-network.json)

Use `--expanded` for the 12-package Experimental 2 server, or omit the flag for the seven-package Experimental 1 server. [Optional native preview setup](native-setup.md) · [Optional Harvest trial](harvest-results.md)

## Settings and downloads

Both installers reuse verified downloads in the checkout’s `.cache`. Set `INFINITY_CACHE` if you want several checkouts to share a cache. The launcher profiles can share the same pinned game installation.

The installer seeds missing config files. The pack caps vein mining at **64 blocks** and sets the client map size to **80 pixels**. AutoPickup defaults to block drops and block XP on the dedicated server or integrated host. Right-Click Crops uses the active host’s Horizon mod settings for its plant-family toggles. A remote guest’s value applies to their local game. [Settings reference](settings.md)

To seed missing config files in an existing Experimental 3 profile, use the config generator’s `--expanded` flag.

```powershell
python tools/generate-configs.py PATH_TO_PROFILE --expanded
```

## Build and review

```powershell
python tools/build-frontier.py
python -m unittest discover -s tests -v
```

Check the [Windows evidence](../tests/windows-frontier.json), [known limitations](limitations.md), and [candidate report](../database/candidates.json). A registry entry or verified archive establishes availability. Gameplay promotion requires its own test.
