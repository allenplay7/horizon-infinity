# Automate iron smelting

[Open the layout planner](https://allenplay7.github.io/horizon-infinity/smelter.html) · [Install Workshop](workshop-full.md) · [Test results](../tests/workshop-smelter.json)

Use XNet to send raw iron and coal to an Iron Furnace. Pick up the ingots from either linked Dimensional Chest. A separate energy channel transfers power between two Powah cells.

![The running furnace between the barrels and Dimensional Chest, seen from the north](images/workshop-smelter.png)

## Build the line

Open **`docs/smelter.html`** in your extracted download for the offline planner. Enter your controller coordinates and an unused public DimStorage frequency. Select a block to see its position. The diagram faces north, so east is on the right. The photo above shows the other side.

| Part | What to bring |
| --- | --- |
| XNet | One Controller, nine standard blue Connectors, seven blue Network Cables |
| Processing | Two barrels, one Iron Furnaces Foundry Edition Iron Furnace, two DimStorage Dimensional Chests |
| Power | A Basic Solar Panel, Basic Furnator, Basic Energy Cell and Starter Energy Cell from Powah |

Build with an empty controller and empty input barrels. Put the solar panel above the controller with a clear view of the sky. The first block east of the controller must be a connector. Use ordinary connectors for the furnace.

**[Check your DimStorage build](workshop-dimensional.md) before moving the second chest to another dimension.** Older builds can lose or duplicate items.

**The two chests share one inventory.** Anyone using the same public frequency can reach those items. The second chest in the plan is four blocks south of the line. Keep the relevant chunks loaded for automation.

## Set the routes

The planner prints commands for your coordinates. Run them in order from an in-game operator account. The dedicated server console returned `XNet: no level to act in.` even with `execute as` or `execute in`. Once set up, right-click a channel icon in the top row of the controller to pause or resume it. We toggled the third icon and confirmed the enabled channel count changed from four to three and back.

| Channel | Extract | Insert |
| --- | --- | --- |
| 0 | Raw iron from the ore barrel | Top of furnace |
| 1 | Coal from the fuel barrel | West side of furnace |
| 2 | Iron ingots from below the furnace | First Dimensional Chest |
| 3 | Basic Energy Cell | Starter Energy Cell at 32 FE per tick |

The furnace burns **coal**. The solar panel powers the controller. The Furnator underneath the Basic cell tests the separate energy route. Supply it with a second piece of coal in the **fuel slot**. A piece placed in the charge slot won't burn.

## Try it

Put eight raw iron in the first barrel and one coal in the second. In our test, XNet ignored nine cobblestone and three charcoal mixed into the barrels. The eight ingots appeared in both chest views. We drained the remote chest through a hopper into a third barrel and recovered exactly eight ingots. Both chest views emptied.

**If output stops**, check the controller's power, the third channel and the free space in the chest. We locked the hopper with redstone, filled all 54 slots with dirt, and started a second batch. After restarting, the furnace resumed with five raw iron and three finished ingots. All eight ingots waited in its output until we freed one slot at the remote chest. XNet moved all eight there. The original eight stayed in the separate barrel.

The Starter cell stored **48,000 FE** from one coal. We confirmed the two cells' final balances and both batches in the closed world. [The save checker](../integrations/automation/check_smelter.py) expects our exact fixture positions, test items and frequency.

This was one Windows solo test on the combined 119-package client. We supplied blocks and materials, held daylight at noon and used commands for setup. Player clicks handled the remote inventory and controller toggle. The test covers nearby loaded chests in the Overworld. See the [dedicated test with XNet in both dimensions](workshop-xnet.md) for cross-dimension transfers. Concurrent operators and an unassisted Survival build remain untested.
