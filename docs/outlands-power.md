# Power Refined Storage with coal

A normal Refined Storage Controller can run on a standard Infinity Nexus Miner in a **fresh full Outlands install**. The installer applies a compatibility patch to the existing storage mod. It leaves the energy requirement on. This vertical connection is specific to Horizon Infinity. No extra mod, native build or Creative Controller is needed.

[Install Outlands](setup.md) · [Ingredients and recipes](outlands-power-cost.md) · [Tier-one Miner and fuel reuse](outlands-field.md#assemble-and-fuel-a-tier-one-miner) · [Per-mod tests](outlands-checks.md)

## Build the network

1. Place the standard **Miner**. Its fuel slot works without a mining frame. The Miner itself costs two Netherite Pickaxes.
2. Put the regular **Controller directly on top** of the Miner. A sideways connection does nothing.
3. Place the **Grid** against the Controller and the **Disk Drive** against the Grid. Insert a storage disk in the drive.
4. Put coal in the Miner's fuel slot. Give the controller a few seconds to start. Open the Grid and shift-click a stack into storage.

![A Disk Drive on the left and a Grid in the middle, with a Controller directly above a Miner on the right](images/outlands-power.png)

One coal provides **8,000 FE**. The three-block network used 14 FE per second at 20 ticks per second. That gives about **9½ minutes per coal** if the Miner is idle. This runtime is an estimate. Mining and additional storage devices consume more.

The connection moves up to 100 FE per 20 ticks and stops topping up at 200 FE. The Controller can still hold 32,000 FE from other sources. Its energy indicator can look almost empty during normal operation. Check whether the Grid accepts a stack.

## Send mined items straight to the disk

Put an **Importer** under the Grid, touching the Miner. If the Grid is east of the Controller, the tested Importer faces east with its back against the Miner. Start with an empty filter and leave excess voiding off.

```text
Controller   Grid       Disk Drive
Miner        Importer
```

The mining frame fits below this layout. With the Importer attached, the network used **15 FE per second**. Six mining operations and 20 seconds of network upkeep used 3,900 FE. The Miner produced three Certus Quartz Crystals in that run. Drops vary.

**Older builds can lose machine output when a disk refuses items.** On older builds, disconnect the Importer and transfer output manually if the drive could fill up or reject items. The full installer now keeps rejected items in the Miner and retries when space opens up. Deliberately enabling excess voiding still discards matching overflow.

## Which installations work?

Use the same build on the host and every client. The full installer uses Refined Storage `2.1.9+infinity.3`. Run `python tools/check-outlands.py PATH_TO_PROFILE --files-only` to see the installed version. Add `--server` when checking a server folder. Use `--defaults` to require the Importer-safe archive on either side.

The original `.hpack`, bare install and six-ZIP option use the original storage port. Earlier full installs may have the original or `2.1.9+infinity.2`. Only the current full build includes both the power connection and the Importer fix. Adding `--stock-storage` to both installation commands also selects the original. It can receive power from another source but cannot draw from the Miner by itself. Keep existing saves on their current setup.

## Why full Outlands keeps its patched build

Keep `2.1.9+infinity.3` on the server and every client. In two fresh, separate worlds, [upstream 2.4.0](https://github.com/redere1234/refined-storage-horizon/releases/tag/v2.4.0) left the network unpowered and put rejected cobblestone in the Miner's first upgrade slot. Items in that slot stopped moving even after a restart.

| Server test | Pack build | Upstream 2.4.0 |
| --- | --- | --- |
| 8,000 FE in the Miner, empty Controller, 80 ticks | 7,755 FE left in the Miner, Controller online at 200 FE | All 8,000 FE left in the Miner, Controller offline |
| Insert 37 cobblestone with no disk, then attach a writable disk | All 37 transferred | All 37 stayed in upgrade slot 9 |
| Insert 37 with one space free | One stored, 36 queued in output slot 0 | One stored, 36 in slot 9 |
| Open 21 spaces, restart and open 15 more | All 36 transferred | All 36 stayed in slot 9 until the test moved them back to slot 0 |
| Break the Miner with a full disk and another 37 blocked | One Miner and 37 blocks dropped | One Miner and 37 blocks dropped |

The [two-server comparison](../tests/storage-comparison.json) used commands to supply power to both Controllers for the inventory tests, seed the inventories, advance ticks and count drops. Both builds preserved the tested item totals. The upstream issue was a stalled queue. No players joined these test servers and no world was migrated between versions.

## What passed

A non-operator guest used Survival controls on a disposable Windows server with supplied blocks and materials. The ten-ZIP setup had 68 client archives and 53 server archives.

| Check | Result |
| --- | --- |
| Original port | The adjacent Miner kept 16,000 FE. An empty controller blocked deposits. A temporary 140 FE test charge allowed two stacks in, then the Grid stopped accepting items. |
| Patched port | The same empty Controller took power from the Miner. Across 200 measured ticks the Miner went from 14,134 to 13,994 FE. The Controller stayed at 200 FE. |
| Storage | The disk retained the original 128 tuff. After 15 more stacks, a restart and 17 withdrawals, the player had all 1,088 and the disk was empty. [Grid after reconnect](images/outlands-grid-return.png) |
| Fuel and isolation | A guest loaded one coal into an empty Miner and measured 8,000 FE. A sideways Miner, a Miner under a Creative Controller and one under a well-charged Controller kept their energy. |

Full Outlands with the updated storage build passed fresh launch and reopen using both the default WASM recipe viewer and the optional native viewer. All four runs joined Chunk Map and saved. The default viewer loaded 5,586 recipes in 23 batches each time.

## Importer checks

The old build lost 37 of 37 cobblestone with no disk and 36 of 37 with one space free. On the updated build, all 13 inventory checks balanced. We seeded disk counts on a disposable server to reach capacity.

| Situation | Result |
| --- | --- |
| No disk or read-only disk | All 37 stayed in the Miner. Making the drive writable moved all 37. |
| One space left | One entered the disk. The remaining 36 waited. |
| Full 1k disk on restart | The disk held 1,024 and the Miner retained 15. Freeing 15 spaces cleared the queue. |
| Full 64k disk | The Miner kept 52 across two slots. A guest withdrew 64 from the Grid. The Miner emptied and the disk held 65,524. |
| Two disks with 25 spaces between them | The disks accepted 10 and 15. All 18 remaining blocks stayed in the Miner. |
| Mining while powering the network | After a restart the guest retrieved three newly mined crystals, bringing the inventory to five. The disk was empty. |

![Three Certus Quartz Crystals on the Grid after restart and two in the player inventory](images/outlands-import.png)

[Importer measurements](../tests/miner-automation.json) and [repeatable test](../integrations/energy/controller/README.md#run-the-full-disk-regression). External storage, concurrent autocrafting, long sessions and gathering every ingredient in Survival remain open.

[Measurements](../tests/miner-power.json) · [Patch source and credits](../integrations/energy/controller/README.md)
