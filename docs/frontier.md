# Experimental 3 · Frontier

[Download Experimental 3](https://github.com/allenplay7/horizon-infinity/releases/tag/v0.1.0-experimental.3) · [Install on Windows](setup.md) · [See all 43 packages](ports/included.md)

Frontier expands the public registry profile to **43 packages** for Minecraft **26.4.1** on Horizon Nightly **2026-12-25 `0342a42`**. The dedicated server stages 35 packages.

- **Building.** Additional Lights, Simply Light, Factory Blocks, Crystalix, Xtones Reworked and Macaw’s doors, trapdoors, fences and paths.
- **Exploration.** Mo’ Structures, Moog’s Voyager Structures, Repurposed Structures, Underground Villages and YUNG’s desert temples, jungle temples, ocean monuments, witch huts and Nether fortresses.
- **Materials and gameplay.** Silent’s Gems, Vast Ores, Vast Unify, Vast Compressed, Right-Click Crops and Papillon Combat 1.1.0.

The pack retains the other Experimental 2 pins. Crate Delight is available through the separate [Harvest data and native trial](harvest-results.md), which includes its companion food mods. [Exact Frontier pins](../pack/frontier.json)

## What was tested

The 43-package Windows client generated **81 chunks** in a fresh solo world and streamed **69 chunks** when reopening the same save. Both smoke runs completed without a reported engine error. The trial used seed 4242 and a 400-world-frame target in each run. It covered startup, chunk streaming and reopening. [Exact archive and smoke results](../tests/windows-frontier.json)

The logs also reported:

- **Silent’s Gems.** The generator skipped 28 worldgen inputs and reported 11 unavailable placed features. Do not depend on finding all of its ores in survival.
- **Repurposed Structures.** Ten mineshaft start pools were skipped because their weight of 1000 falls outside the accepted 1–150 range. Other structure variants still need generation and exploration checks.
- **Infinity Nexus Miner.** Four runtime sprite registrations were skipped because those textures already existed. The miner menus still need a gameplay check.

Start a new world for Frontier. Quest progression, all recipes, survival automation, multiplayer and upgrades from earlier profiles are outside the recorded smoke test. [Known limitations](limitations.md)

For the defaults shipped by the installer, see [mod settings](settings.md). Right-Click Crops reads its plant toggles from the active world host.

## Optional local world generation fixes

The [feature generator](../integrations/features/README.md) builds a local data pack from the checked downloads. A third launch with this pack reported 81 chunks. The 11 skipped placements and ten mineshaft weight warnings did not recur. Warnings about the original ore files remained. Actual ore distribution and mineshaft generation still need surveys in new terrain.
