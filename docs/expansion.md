# Experimental 2 expansion

Experimental 2 adds these five registry packages to the original 15-mod profile on **Horizon Nightly 2026-12-25 `0342a42`**, Minecraft **26.4.1**. The [expansion lock](../pack/expansion.lock.json) records the exact versions, sources and hashes.

| Package | What it adds | Sides |
| --- | --- | --- |
| AutoPickup 1.4.21 | Sends player-attributed drops to the player's inventory. | Server or integrated host. Optional for guests. |
| YUNG's Better Strongholds 0.2.6 | Adds its own stronghold structures alongside vanilla generation. | Client and server. |
| Papillon Compass 1.0.0 | A craftable compass that can search for biomes and structures. | Client and server. |
| Papillon Combat Animations 1.0.0 | Charged melee can hit multiple nearby targets. | Client and server. |
| Refined Storage Horizon 2.1.9 | Adds a second storage system alongside AE2. | Client and server. |

Install the registry-only pack with `python tools/install.py --expanded`, or stage its 12 server packages with `python tools/stage-server.py NEW_DIRECTORY --expanded`. [Windows setup](setup.md)

## Stage on a native preview

The expanded native trial used **21 server packages** including three native mods, and **28 packages per guest**. AutoPickup ran on the server. To reproduce the overlay, pass your already staged base client and server directories.

```powershell
python tools/expand.py NEW_DIRECTORY --client CLIENT_STAGE --server SERVER_STAGE --extras-only --share
```

`--extras-only` keeps the overlay small by staging only the five additions. Pass `--archives DOWNLOAD_DIRECTORY` to reuse verified local archives. Copy the matching additions into your disposable native test profiles. Guests joining the dedicated server can leave AutoPickup out. Omitting `--extras-only` creates combined archive sets. Keep the original native runtime and trust configuration with the base profile. [Native staging guide](native-setup.md)

## What we tested

- The 20-mod registry profile opened a fresh solo world and reopened the same save. Each run loaded 81 chunks. [Solo record](../tests/windows-expanded.json)
- Both local guests joined the expanded native server, then rejoined after it saved and restarted. The Refined Storage controller reopened. Two oak logs collected with AutoPickup remained in the player's inventory. [Dedicated record](../tests/expanded-network.json)
- The Papillon Compass menu opened, a Better Strongholds structure was located and one charged sword swing damaged two mobs. A vanilla sweep can give a similar result. Papillon combo and animation behavior, Refined Storage disks and grids, and ordinary stronghold exploration still need targeted tests. [Dedicated record](../tests/expanded-network.json)

The archive checks found one shared additive pickaxe-mining tag and no conflicting recipe signatures. Refined Storage's author targeted nightly `c666da0` for this release. The controller test establishes the observed behavior on `0342a42`. [Expansion limitations](limitations.md)

The optional `--share` flag stores identical client and server archives once inside the new trial stage. Both sides refer to the same bytes. Replace a package as a whole when updating. Never edit a linked archive in place. The source profiles stay independent.
