# Recipe viewer for Outlands

[Install Outlands](setup.md) · [Per-mod results](outlands-checks.md) · [Known issues](limitations.md)

The stock recipe list can disappear when Horizon stops a slow WASM hook. Try restarting the game. The built-in recipe book stays available. If the problem returns, you can use the native Workshop viewer in the same Outlands profile.

## Fresh install

For a new solo instance, use this in place of the usual Outlands install command. It includes the same ten world ZIPs and three client extras. You can still skip Compact Blocks, Small Structures or the extras. For a local server use the paired switch below.

**Only run this if you trust the [pinned native source](../pack/foundry-jei.json).** It runs with your Windows account permissions. The launcher remembers trust. Prepare the [native build tools](combined.md) first.

```powershell
python tools/install.py --outlands --native-jei --trust-native-code
python tools/outlands-viewer.py --check
```

Start **InfinityOutlandsPlus**. If the build fails and the installer confirms recovery, the new instance has the stock viewer. Use the switch below to retry. If recovery could not be verified, stop and inspect the profile before starting it.

## Switch on Windows

**Stop the game and any local server first.** Use the current [main installer](setup.md) and keep the original instance and world. Back up any save you care about. This switch expects a verified eight-, nine- or ten-ZIP installation on nightly `0342a42`. Match the client and server options for Compact Blocks, Expedition and Small Structures. Run from the repository folder.

**Native code runs with your Windows account permissions.** The launcher remembers trust. Review the [pinned source](../pack/foundry-jei.json) and use this option only if you trust that code and have the [native build tools](combined.md). Switching back leaves launcher trust and the build cache in place.

```powershell
python tools/outlands-viewer.py --check
python tools/outlands-viewer.py --native --trust-native-code
python tools/outlands-viewer.py --check
```

Start the same **Horizon Infinity Experimental 4** instance and **InfinityOutlandsPlus** world. For a renamed profile add `--instance "Your instance name"` to each command. A warning about the outgoing viewer being missing is expected. Other missing mods need investigation.

To restore the stock viewer, stop the game and run the following commands.

```powershell
python tools/outlands-viewer.py --stock
python tools/outlands-viewer.py --check
```

The switch parks the original archive as `.infinity-stock-jei.keep` in the profile and checks its hash before restoration. Keep this file. Only one viewer should be active. The tool checks the native build receipt, package hashes, enabled flags and world ZIPs. A file check cannot detect an in-game timeout.

## Hosting on the same computer

Append `--server "PATH_TO_SERVER"` to **every** command above, including the first switch and the rollback. Both installations must start with the same viewer. Use the server program printed by the tool. In `server.toml`, set `resources` under the existing `[engine]` section to the printed prepared resources path in quotes, using forward slashes. Keep `name = "InfinityOutlandsPlus"` under `[world]`. The native executable needs the stock nightly's prepared game resources. Each guest needs the matching viewer. Remote hosting and mixed viewers remain untested.

## What passed

The [latest comparison](outlands-smoke.md) added two successful native starts on the full nine-ZIP install. Stock JEI stopped on reopen.

The first four starts used eight ZIPs. Two more multiplayer starts used all nine ZIPs, three client extras and the same verified native build. The guest crafted eleven times and [stored and retrieved items across a restart](outlands-checks.md#building-and-storage-test). Neither session recorded a hook trap or mod load failure. File verification passed after rollback. These tests used an adapter for launcher selection in isolated profiles.

The first four Windows starts with `jei_hzn 0.10.12+foundry.17` had no recorded hook traps or mod load failures. Tests used supplied materials in disposable saves.

| Test | Observed result |
| --- | --- |
| Solo | Transferred one log into the grid and crafted four oak planks. Reopening preserved the planks and the Aquite Axe recipe opened. |
| One local guest | Transferred three Aquite ingots and two sticks at a crafting table. Took one Useful Armory Aquite Axe. Both the server and guest retained the axe after restarting both processes. |
| Rollback | Original client and server packages verified. Solo loaded with all four planks. The stock viewer hit the 100 ms timeout again. |

![The table after the guest transferred the Aquite Axe recipe](images/outlands-native-transfer.png)
