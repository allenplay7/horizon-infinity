# Share a DimStorage chest between two XNet lines

[Check your Workshop build](workshop-dimensional.md) · [Smelter guide](workshop-smelter.md) · [Recorded counts](../tests/workshop-xnet-pair.json)

**Update Workshop first.** Older builds could lose or duplicate items across dimensions. On the repaired build, two XNet controllers and vanilla hoppers drew from the same public frequency in loaded Overworld and Nether chunks. Every input was accounted for. The sides did not split the items evenly.

## Set up each end

Choose a new public frequency. Anyone with access to that frequency can take items. Put a Dimensional Chest at each end and give both chests the same frequency. Keep both chunks loaded and supply each controller with FE.

Build a straight line of blue XNet cable east from each controller. Use standard blue connectors at the first position, directly over the chest and directly over the output barrel. The other positions are network cable. The connector face points **down** toward its container.

| Position east of controller | 0 | 1 | 2 | 3 | 4 | 5 | 6 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Overworld | Controller | Connector | Cable | Chest connector | Cable | Cable | Barrel connector |
| Nether | Controller | Connector | Cable | Cable | Cable | Chest connector | Barrel connector |

Use a fresh controller or a free channel. An in-game operator can set up channel 0 with the example commands below. Substitute your coordinates and frequency. The chest is one block lower than its connector.

**Overworld**

```text
/dimstorage channel 356 211 294 4310
/xnet channel 353 212 294 0 item
/xnet connector 353 212 294 0 356 212 294 down ext
/xnet connector 353 212 294 0 359 212 294 down ins
/xnet filter 353 212 294 0 356 212 294 down minecraft:copper_ingot
/xnet stack 353 212 294 0 356 212 294 down stack
```

**Nether**

```text
/dimstorage channel 86 119 36 4310
/xnet channel 81 120 36 0 item
/xnet connector 81 120 36 0 86 120 36 down ext
/xnet connector 81 120 36 0 87 120 36 down ins
/xnet filter 81 120 36 0 86 120 36 down minecraft:copper_ingot
/xnet stack 81 120 36 0 86 120 36 down stack
```

Start with a few copper ingots. Check both output barrels and **count the shared chest once**. If everything stops, check power, free space and the item filter at each end.

## What passed

The Windows dedicated server used Workshop build `native-0342a42-27f524e6034b` with 33 native projects, 71 archives and 13 world ZIPs. We used server commands to supply the blocks, route data, items and FE. The examples above express that setup using XNet's player commands. This run tested the transfers with the chunks held open.

- **Last item.** We ran four pairs with staggered transfer times, then aligned their connector positions so both ends were due on the same tick. In all eight attempts exactly one ingot reached a barrel.
- **Mixed extraction.** Across the single-item tests and larger batches, XNet collected 130 ingots and hoppers collected 70. Each of the four channels delivered all 50 of its ingots.
- **Capacity.** We locked the hoppers and switched to stack mode. Each channel received 24 fresh ingots. On two channels we left room for a single ingot. On the other two we filled both output barrels. All 94 waiting ingots survived the blocked restarts.

| Channel | Initially delivered | Waiting in shared storage | Where we cleared one slot | Delivered after clearing |
| --- | ---: | ---: | --- | ---: |
| 4310 | 1 | 23 | Nether | 23 |
| 4311 | 0 | 24 | Overworld | 24 |
| 4312 | 1 | 23 | Overworld | 23 |
| 4313 | 0 | 24 | Nether | 24 |

All four shared inventories emptied within 12 ticks of clearing space. A separate test moved 11 copper ingots named **Transit** together. The copper filter kept a diamond pickaxe named **Quarry** in storage. When we changed the filter, the pickaxe moved once with its name and damage value of 81 intact. We checked both named deliveries and the output counts after another restart.

These results cover XNet 0.2.51, DimStorage 0.2.37 with the Workshop repair, ordinary barrels and vanilla hoppers. Other pipes, unloading a chunk during a transfer, parallel region ticking and moving items back into the same frequency remain untested.

## Check the test save

The [read-only checker](../integrations/automation/check_xnet_pair.py) expects the exact four-channel test layout, stock and coordinates. Stop the server first. Use the first command for the full-barrel checkpoint or the second for the final save.

```powershell
python integrations/automation/check_xnet_pair.py PATH_TO_TEST_WORLD --blocked
python integrations/automation/check_xnet_pair.py PATH_TO_TEST_WORLD
```
