# Harvest world registration companion

The local companion binds tags from the five [locked Harvest world datapacks](../pack/world-packs.json) on Minecraft 26.4.1, Horizon Nightly `0342a42`. Build it from your own ZIPs. Keep the generated archive out of shared releases and public repositories.

In the two-player Harvest restart, all **23 missing-tag errors cleared**. The host reported **143 biomes**, and Nullscape Crystal Peaks still resolved in the End. [Combined trial results](harvest-results.md#combined-data-fixes)

## Install on a stopped server and its clients

Keep all five reviewed ZIPs enabled in the server world’s `datapacks` directory, then stop the server and clients. From the repository root, run the installer once to preview its changes.

```powershell
python -B tools/install-world-registrations.py --server PATH_TO_SERVER --client PATH_TO_FIRST_CLIENT --client PATH_TO_SECOND_CLIENT
```

Repeat with `--apply` to build the companion and hardlink it into the three stopped profiles. The installer reads the world name from the server’s `server.toml`, checks its local ZIPs, and appends the enable flag to each `horizon-mods.txt` when needed. An exact companion already present stays in place. The installer refuses different files, conflicting IDs and explicitly disabled flags. All profiles and the companion archive must share a filesystem that supports hardlinks. Use `--archive LOCAL_PATH.hmod` to put the local build on the same volume as the profiles.

## Generate the file without installing

Use the [reviewed registry IDs and checksums](../pack/world-registrations.json) to reproduce the companion without a player log. The reviewed build verifies both hashes of all five source ZIPs, the effective resource member after datapack overlays, each definition’s hash, and the final archive checksum.

```powershell
python -B tools/world-registrations.py --reviewed --datapacks PATH_TO_DATAPACKS --output NEW_LOCAL_PATH.hmod
```

For manual installation, place this same archive in both clients’ and the server’s `horizon-mods` directories and add this flag once per profile.

```text
mod.infinity_local_world_registrations:true
```

For a new diagnosis of the disposable **InfinityHarvest** world, capture a baseline log with `datapack list enabled`. Use `--log PATH_TO_SERVER/logs/latest.log` instead of `--reviewed` and point `--datapacks` at the world’s own datapacks directory. Omit `--output` in either mode for a dry run.

## What the companion changes

It contains four Nullscape biome definitions and 94 jigsaw structure definitions from Structory, Structory Towers and Towns and Towers. It preserves every definition’s original namespace, resource ID and bytes. Explorify’s affected tag depends on a tag from another pack, so the companion copies zero Explorify files.

Horizon registers content-mod definitions first, then overlays the world datapacks by ID. An exact same-ID definition replaces the earlier copy. Placement sets, pools, templates, tags and End terrain still come from the original ZIPs. Keep those ZIPs enabled with the companion. Stop all profiles and remove the companion before changing any of the five source versions. Back up an existing world before changing its worldgen setup. The live result covers tag binding and the recorded End checks on this build. [World generation details](../integrations/worldgen/README.md)
