# Block compression in Outlands and Workshop

[Fresh install](setup.md) · [Mod list](ports/included.md) · [Workshop recipes](late-crafts.md)

**Start in InfinityOutlandsPlus.** The ten-ZIP setup includes Compact Blocks and its matching stonecutter recipes. Worlds created separately through the menu lack the recipe fixes. Keep existing saves on their original package list.

## How to compress blocks

1. Put nine identical blocks in a crafting table. The result is one VastCompressed block.
2. To change its appearance, put it in a stonecutter and select Compact Blocks. You get one block of the same tier. You can switch back at any time.
3. Craft nine blocks of the same family and tier together to go up one tier. To unpack, put one compressed block in the crafting grid by itself.

The stonecutter exchanges work across the first three tiers. Each holds 9, 81 or 729 ordinary blocks respectively. The crafting grid keeps one choice for the initial recipe so the two mods do not compete for the same ingredients.

| Group | Materials |
| --- | --- |
| Stone and rock | Andesite, basalt, blackstone, calcite, cobbled deepslate, cobblestone, diorite, end stone, granite, netherrack, stone and tuff |
| Soil and sand | Dirt, gravel, red sand, sand and soul sand |

![A stonecutter exchanging third-tier compressed tuff with the stock recipe list open](images/outlands-compression.png)

## Tested versions

The full installer keeps Compact Blocks 0.1.0 and VastCompressed 0.1.1. [Compact Blocks 0.1.1](../database/candidates.json) reproduced both the Outlands and Workshop recipe ZIPs with the same 102 exchanges. A [fresh dedicated test](../tests/compression-update.json) passed all 51 round trips with a Survival guest and supplied materials. One third-tier Compact tuff block stayed in a chest through a server restart and unpacked into 729 ordinary tuff. The server confirmed all 729. A separate [upgrade rehearsal](../tests/compression-migration.json) passed on a disposable copy of a flat 0.1.0 world. The client and server agreed on all 51 placed blocks before the change, after upgrading and after restarting the server. Each tier of tuff kept its slot and count in the chest (11, 12, 13) and guest hotbar (3, 5, 7). The stopped saves matched too.

A [Workshop guest](../tests/compression-workshop.json) completed the same 102 stonecutter exchanges with the separate endgame ZIP and crafted Valor Core. That test used a fresh world. The chest and hotbar rehearsal above used Outlands.

### Match Compact Blocks on every computer

**Use 0.1.0 on the host and every client with the current installers.** If Horizon names Compact Blocks in a join error, compare both version numbers before changing anything. The two archives share block IDs, parsed data and textures, but Horizon refused both mixed pairs in [full Outlands and Workshop](../tests/compression-pair.json).

| Host | Guest on 0.1.0 | Guest on 0.1.1 |
| --- | --- | --- |
| 0.1.0 | Joined | Refused before play |
| 0.1.1 | Refused before play | Joined |
| Back on 0.1.0 | Rejoined | No second attempt |

On disposable Windows loopback servers, we placed one of each of the 51 blocks using commands. We gave the first guest three triple Compact Tuff and the second five double Compact Tuff. Only the stopped host changed versions. Each successful join showed all 51 blocks. Both closed saves retained all 51 and both players’ stacks. The Workshop drive still held 53 chests. This covered these samples only. Keep the original save and matching packages together when testing an upgrade.

### Check an existing installation

The full Outlands file checks recognize [two reviewed archives](../tools/compression-versions.py). Use the [pair checker](outlands-multiplayer.md#check-the-host-and-clients-before-joining) without `--defaults` to compare an existing installation. The stricter `--defaults` option still expects 0.1.0. [Switching JEI](outlands-viewer.md) checks the shared packages and world ZIPs first. [Infinity Core repair](outlands-drops.md#upgrade-an-existing-installation) also checks Compact Blocks when a host is included.

Workshop requires the matching hashes on both sides **and** a matching installation record. Replacing the archives by hand leaves a stale record and blocks [Workshop repair](workshop-terminal.md#update-workshop). Restore the matching files from your backup. The migration check below reads saves and recipes. It does not install a new version or change a receipt.

On stopped test profiles, both matched versions passed a switch to native JEI and back in Outlands. The parked WASM viewer returned byte for byte. With native JEI selected, Core restore and reapply passed both matched versions and refused both mixed pairs. Workshop passed verification on both matched versions and a tool wear repair on 0.1.1. These checks used local caches and a test launcher.

### Rehearse an upgrade on disposable copies

1. In a disposable Outlands or Workshop world running Compact Blocks 0.1.0, place examples of all three tiers in the Overworld. Also store all three tiers in a chest or barrel and carry all three in the test player's inventory. Record the chunk coordinates and player UUID, then shut down cleanly.
2. Preserve that baseline. Run the command below without `--after AFTER_WORLD` to check the fixtures. Substitute the actual chunk coordinates for `0 0` and repeat `--chunk X Z` or `--player UUID` as needed.
3. Open a separate copy with the reviewed 0.1.1 archive on the test host and guest. Load the same chunks and rejoin with the same player. Stop, reopen, then stop again. Leave the samples untouched until the comparison finishes.

```powershell
python tools/check-compression-migration.py CANDIDATE.hmod BEFORE_WORLD --chunk 0 0 --player UUID --after AFTER_WORLD
```

The [read-only checker](../tools/check-compression-migration.py) uses the cached 0.1.0 and VastCompressed archives and the supplied candidate. It checks hashes, compares all 51 IDs and rebuilds the Outlands recipe ZIP by default. For Workshop, append `--workshop` to both checks. That mode rebuilds `zzz_infinity_endgame.zip` with the Valor Core recipe and checks the [Workshop versions and hashes](../tests/compression-workshop.json). It compares saved placements and direct item slots, including counts and components. It cannot confirm which version ran, check other dimensions or inspect nested storage. Confirm versions in the launch logs and test unpacking separately.

By default the checker takes exact versions and hashes from the [0.1.0 to 0.1.1 test record](../tests/compression-update.json). This keeps the rehearsal reproducible when the installer changes. To compare another pair of data-only releases with the same content, add `--comparison-lock PATH`. Use the same JSON fields as the test record. Supply a version and SHA-256 for `compared_with`, `compact_blocks` and `vastcompressed`. Include cache filenames for `compared_with` and `vastcompressed`, plus the expected filename and SHA-256 for `overlay`. The candidate comes from the command line. The checker reads local files and leaves the installed versions alone.

## Setup options

Add `--no-compression` to both the [client and server commands](setup.md) to skip Compact Blocks and its recipe ZIP. VastCompressed stays available. Use the same choice for all players. The [Workshop edition](late-crafts.md) uses a different ZIP that also has a late-game recipe. Do not mix the two ZIPs.

## Recipe viewer

In an earlier [fresh install test](outlands-smoke.md), original registry JEI stopped on reopen after exceeding its 100 ms limit. The same issue occurred before compression was included. The current default uses the batching fix. It passed the ten-ZIP startup and reopen checks, and a dedicated guest transferred and crafted compressed tuff. A [later Survival session](outlands-viewer.md) hit the hook limit even with batching. The optional native viewer passed both launches and requires explicit trust.

## What passed

We used Windows, Minecraft 26.4.1 and Horizon Nightly `0342a42`. Compact Blocks 0.1.0 targets 26.3. We verified this combination on 26.4.1. The full conversion trial used the original registry viewer. The tests supplied the inputs.

- **All 51 pairs** passed. For each material and tier the guest compressed nine blocks of the previous tier, exchanged the result in both directions, then unpacked it. The client and server both reported the expected items and quantities.
- **Server restart.** Nine second-tier Compact tuff blocks stayed in a chest. Withdrawing them emptied the chest. They unpacked into 81 first-tier blocks and then 729 ordinary tuff across 12 inventory slots.
- **Solo reopen.** We compressed 81 gravel into nine blocks, converted them in a stonecutter and crafted one second-tier Compact block. After reopening, it unpacked into stacks of 64 and 17 gravel. All 13 Expedition goals completed for 196 XP in this world.
- **Installer.** The client and server installer output matched the tested archive hashes for all 68 client files, 53 server files and ten world ZIPs. The check simulated launcher selection. The original registry-only download stays unchanged.

Run `python tools/outlands-compression.py` from the project folder to check the pinned recipes on both sides. It reuses the local archive cache and downloads missing inputs. This check covers recipe definitions. It does not launch the game.

[Gameplay record](../tests/outlands-compression.json) · [Reviewed versions and hashes](../pack/compression.json) · [Recipe generator](../integrations/recipes/compact.py)
