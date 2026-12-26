# Install and test Horizon Infinity

## Install on Windows

Prepare Horizon Nightly **2026-12-25 `0342a42`** with your own Minecraft installation. Download and extract the release source, then run the installer from the project root with Python 3.11 or later and curl on your PATH.

```powershell
python tools/install.py --expanded
```

Select **Horizon Infinity Experimental 2** in the launcher and start a fresh survival world. The installer verifies all 20 registry downloads, creates a separate launcher profile and restores your previous selection. It leaves an existing profile with the same name in place.

To install the original 15-mod release, run `python tools/install.py` and select **Horizon Infinity Experimental 1**. Keep worlds with the profile that created them. The local `.hpack` is a registry-format manifest. Use the script to install it on a standalone launcher. [Experimental 2 release](https://github.com/allenplay7/horizon-infinity/releases/tag/v0.1.0-experimental.2) · [Experimental 1 release](https://github.com/allenplay7/horizon-infinity/releases/tag/v0.1.0-experimental.1)

## Host a server

```powershell
python tools/stage-server.py NEW_DIRECTORY --expanded
```

The expanded server stage contains **12 packages**. Omit `--expanded` to stage the **seven** shared Experimental 1 packages. Initialize the server with the same pinned nightly and make your own EULA decision. Use online authentication for public play. The recorded multiplayer test used a local, offline whitelist and the separate expanded native preview. [Dedicated test record](../tests/expanded-network.json) · [Native preview setup](native-setup.md)

## Reuse downloads and keep profiles small

Run both installers from one checkout to reuse its `.cache`. To share the cache across checkouts or put it on another drive, set `INFINITY_CACHE` to the same directory in each PowerShell session. Staging reuses verified archives from that cache and copies the needed packages into each profile. The launcher profiles can use the same pinned game installation. Keep a single test profile for each release you actively use.

Base configs cap vein mining at 64 blocks and set the map size to 80 pixels. Experimental 2 also seeds AutoPickup's packaged defaults. `python tools/generate-configs.py PATH_TO_PROFILE --expanded` seeds missing files while preserving existing settings. The separately staged native preview can use a mod-only overlay and an existing verified archive cache. [Expansion setup](expansion.md#stage-on-a-native-preview)

## Play and verify

Try the map, recipe viewer and vein mining. Fuel an AE2 Vibration Chamber, connect it to an ME Controller and Drive, and insert a storage cell. The [expedition log](https://allenplay7.github.io/horizon-infinity/quests.html) tracks 34 milestones. The [optional quest add-ons](../progression/README.md) add XP rewards and can be used with the browser's save import.

The separate [Infinity Core prototype](../mods/infinity-core) adds the Resonance Relay and Infinity Core. Enable its `.hmod` on both sides in a fresh native test profile. The recipes passed a [crafting and restart trial](results.md) with supplied ingredients.

```powershell
python tools/build-pack.py
python tools/build-expanded.py
python -m unittest discover -s tests -v
```

Use `python tools/smoke.py PATH_TO_NIGHTLY_DIRECTORY --expanded` on Windows to generate and reopen a disposable solo world. [Solo test record](../tests/windows-expanded.json) · [Known limitations](limitations.md)

The compatibility lists use the ATM10 8.8 manifest, Horizon's historical mod-ID CSV and published registry metadata. The scheduled workflow searches for updates and opens review proposals. Gameplay promotion requires a separate test. [Match review](match-review.md)

## Reviewing updates

The [candidate report](../database/candidates.json) compares all external pins with the registry, including the optional trials. A registry difference can be an older build. Each changed public package is evaluated in a temporary candidate manifest. Unchanged packages reuse the verified cache. Temporary candidate files are discarded and the current locks stay intact.

Trial candidates get an archive, target and dependency check. They still need a native build when applicable and gameplay checks before promotion. If a download reuses an existing filename, the cache verifies its replacement first, preserving the previous bytes for linked stages.
