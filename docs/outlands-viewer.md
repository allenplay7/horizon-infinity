# Recipe viewer for Outlands

[Install Outlands](setup.md) · [Per-mod results](outlands-checks.md) · [Known issues](limitations.md)

**New full Outlands installs use JEI `0.5.0+infinity.5`.** It waits 20 client ticks after joining or receiving the last recipe update, then reads the crafting list and decodes it in small batches. A search may take a moment to open. Disconnecting clears queued requests, actions and replies. Horizon still sends the whole list in one host call, so the hook can still time out on slower systems or larger packs. The client and server reconstruct the same [reviewed archive](../pack/jei-batches.json) from the pinned registry download. [Test results](outlands-smoke.md) · [Patch source and rebuild](../integrations/jei/README.md)

The [Windows .5 test](outlands-smoke.md#current-full-outlands-viewer) completed 15 indexes in 15 host reads across seven solo launches, six dedicated connections and two reloads. Each host read took 36–50 ms.

On the previous viewer `.3`, the [seed 1 Survival run](outlands.md#what-worked-in-survival) loaded 5,588 recipes on each of its first four launches. On launch five the client tick hook exceeded its 100 ms budget before the first crafting read was logged. This leaves the exact cost of the failed call unknown. The client still entered the world. Launches six and seven loaded the full list again, though both logged two separate reads of the 8.7 MB reply.

In a [Windows trial of .4](../tests/jei-settle.json), JEI waited 20 client ticks after the last recipe notification and read the crafting list on a separate tick. All 15 loads across seven launches, one dedicated join, five rejoins and two reloads read the list once. The host took 37–49 ms for 5,588 recipes. A lookup during decoding and one before a reload read opened when the list was ready. A click during terrain loading had to be repeated. The local guest compressed nine cobblestone, unpacked them after a reload and retained all nine across five rejoins.

If the list is missing, save and restart the client. Use the built-in recipe book or craft manually until JEI returns. Check the stopped profile with `python tools/check-outlands.py PROFILE --defaults --last-session` before taking a clean startup as evidence that JEI loaded. If this keeps happening, keep a copy of the failed session log. The optional native viewer below requires separate trust.

**Existing worlds** keep their current viewer. The file checker and native switch still recognize the original and `.3` archives. Keep copies of the same installation on both sides when hosting an older world. The registry `.hpack`, `--bare` and six-ZIP install use original JEI 0.5.0. To reproduce that viewer on a new full install, add `--stock-jei` to both install and server commands. The original viewer sometimes disappears on startup. If this happens, restart the game or use the built-in recipe book. Keep the client and host on the same version.

**Native JEI** is optional for Outlands. These steps install the Foundry companion `.17`. [Workshop](workshop-terminal.md) includes `.17.2` with ME terminal transfer support.

## Fresh install

For a new solo instance, use this in place of the usual Outlands install command. It includes the same ten world ZIPs and three client extras. You can still skip Compact Blocks, Small Structures or the extras. For a local server use the paired switch below.

**Only run this if you trust the [pinned native source](../pack/foundry-jei.json).** It runs with your Windows account permissions. The launcher remembers trust. Prepare the [native build tools](combined.md) first.

```powershell
python tools/install.py --outlands --native-jei --trust-native-code
python tools/outlands-viewer.py --check
```

Start **InfinityOutlandsPlus**. If the build fails and the installer confirms recovery, the new instance has the selected WASM viewer. Use the switch below to retry. If recovery could not be verified, stop and inspect the profile before starting it.

## Switch on Windows

**Stop the game and any local server first.** Use the current [main installer](setup.md) and keep the original instance and world. Back up any save you care about. This switch expects a verified eight-, nine- or ten-ZIP installation on nightly `0342a42`. Match all shared mod versions and hashes, including AE2 and [Compact Blocks](compression.md#match-compact-blocks-on-every-computer). The switch checks all world ZIPs and the active or parked WASM JEI edition too. Run from the repository folder.

**Native code runs with your Windows account permissions.** The launcher remembers trust. Review the [pinned source](../pack/foundry-jei.json) and use this option only if you trust that code and have the [native build tools](combined.md). Switching back leaves launcher trust and the build cache in place.

```powershell
python tools/outlands-viewer.py --check
python tools/outlands-viewer.py --native --trust-native-code
python tools/outlands-viewer.py --check
```

Start the same **Horizon Infinity Experimental 4** instance and **InfinityOutlandsPlus** world. For a renamed profile add `--instance "Your instance name"` to each command. A warning about the outgoing viewer being missing is expected. Other missing mods need investigation.

To restore the WASM viewer that was active before the switch, stop the game and run the following commands.

```powershell
python tools/outlands-viewer.py --stock
python tools/outlands-viewer.py --check
```

The switch parks the original archive as `.infinity-stock-jei.keep` in the profile and checks its hash before restoration. Keep this file. The `--stock` command restores those exact bytes, including the batching fix if installed. Only one viewer should be active. The tool checks the native build receipt, package hashes, enabled flags and world ZIPs. A file check cannot detect an in-game timeout.

## Hosting on the same computer

Append `--server "PATH_TO_SERVER"` to **every** command above, including the first switch and the rollback. Both installations must start with the same viewer. Use the server program printed by the tool. In `server.toml`, set `resources` under the existing `[engine]` section to the printed prepared resources path in quotes, using forward slashes. Keep `name = "InfinityOutlandsPlus"` under `[world]`. The native executable needs the stock nightly's prepared game resources. Each guest needs the matching viewer. Remote hosting and mixed viewers remain untested.

## What passed

The [ten-ZIP tests](outlands-smoke.md) cover the default, original and native viewers. Earlier results follow.

The first four starts used eight ZIPs. Two more multiplayer starts used all nine ZIPs, three client extras and the same verified native build. The guest crafted eleven times and [stored and retrieved items across a restart](outlands-checks.md#building-and-storage-test). Neither session recorded a hook trap or mod load failure. File verification passed after rollback. These tests used an adapter for launcher selection in isolated profiles.

The first four Windows starts with `jei_hzn 0.10.12+foundry.17` had no recorded hook traps or mod load failures. Tests used supplied materials in disposable saves.

| Test | Observed result |
| --- | --- |
| Solo | Transferred one log into the grid and crafted four oak planks. Reopening preserved the planks and the Aquite Axe recipe opened. |
| One local guest | Transferred three Aquite ingots and two sticks at a crafting table. Took one Useful Armory Aquite Axe. Both the server and guest retained the axe after restarting both processes. |
| Rollback | Original client and server packages verified. Solo loaded with all four planks. The stock viewer hit the 100 ms timeout again. |

![The table after the guest transferred the Aquite Axe recipe](images/outlands-native-transfer.png)
