# Power Refined Storage with coal

A normal Refined Storage Controller can run on a standard Infinity Nexus Miner in a **fresh full Outlands install**. The installer applies a compatibility patch to the existing storage mod. It leaves the energy requirement on. This vertical connection is specific to Horizon Infinity. No extra mod, native build or Creative Controller is needed.

[Install Outlands](setup.md) · [Ingredients and recipes](outlands-power-cost.md) · [Per-mod tests](outlands-checks.md)

## Build the network

1. Place the standard **Miner**. Its fuel slot works without a mining frame. The Miner itself costs two Netherite Pickaxes.
2. Put the regular **Controller directly on top** of the Miner. A sideways connection does nothing.
3. Place the **Grid** against the Controller and the **Disk Drive** against the Grid. Insert a storage disk in the drive.
4. Put coal in the Miner's fuel slot. Give the controller a few seconds to start. Open the Grid and shift-click a stack into storage.

![A Disk Drive on the left and a Grid in the middle, with a Controller directly above a Miner on the right](images/outlands-power.png)

One coal provides **8,000 FE**. The three-block network used 14 FE per second at 20 ticks per second. That gives about **9½ minutes per coal** if the Miner is idle. This runtime is an estimate. Mining and additional storage devices consume more.

The connection moves up to 100 FE per 20 ticks and stops topping up at 200 FE. The Controller can still hold 32,000 FE from other sources. Its energy indicator can look almost empty during normal operation. Check whether the Grid accepts a stack.

## Which installations work?

Use the same build on the host and every client. The full installer uses Refined Storage `2.1.9+infinity.2`. Run `python tools/check-outlands.py PATH_TO_PROFILE --files-only` to see the installed version. Add `--server` when checking a server folder.

The original `.hpack`, bare install, six-ZIP option and older profiles keep the original storage port. Adding `--stock-storage` to both installation commands also selects the original. It can receive power from another source but cannot draw from the Miner by itself. Keep existing saves on their current setup.

## What passed

A non-operator guest used Survival controls on a disposable Windows server with supplied blocks and materials. The ten-ZIP setup had 68 client archives and 53 server archives.

| Check | Result |
| --- | --- |
| Original port | The adjacent Miner kept 16,000 FE. An empty controller blocked deposits. A temporary 140 FE test charge allowed two stacks in, then the Grid stopped accepting items. |
| Patched port | The same empty Controller took power from the Miner. Across 200 measured ticks the Miner went from 14,134 to 13,994 FE. The Controller stayed at 200 FE. |
| Storage | The disk retained the original 128 tuff. After 15 more stacks, a restart and 17 withdrawals, the player had all 1,088 and the disk was empty. [Grid after reconnect](images/outlands-grid-return.png) |
| Fuel and isolation | A guest loaded one coal into an empty Miner and measured 8,000 FE. A sideways Miner, a Miner under a Creative Controller and one under a well-charged Controller kept their energy. |

The 64k disk test went beyond 1,024 items. Filling it to capacity, running the Miner while it supplies power, long sessions and gathering every ingredient in Survival remain open.

[Measurements](../tests/miner-power.json) · [Patch source and credits](../integrations/energy/controller/README.md)
