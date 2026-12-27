# ME crafting and recipe transfer

[Workshop installation](setup.md#install-workshop-with-outlands) · [Mod checklist](workshop-coverage.md) · [Wireless crafting](workshop-wireless.md) · [Technical details](../integrations/terminal/README.md)

## Update Workshop

An older build can leave the ME crafting screen blank on first use. The player inventory may still be visible. If that happens, close the game before moving anything. Horizon stopped the AE2 module after a client update exceeded its time limit.

**Update to AE2 `+infinity.3` before opening a busy Crafting CPU.** On `+infinity.2` the CPU window went blank and Horizon stopped AE2 while drawing the item icons. The new build loads icons in small batches. It keeps the earlier fix for world startup.

If you already installed Workshop, **close the game and stop the server**. Back up your saves. In PowerShell, run these commands from the updated project folder.

```powershell
python tools/repair-workshop.py --trust-native-code
python tools/install.py --check-workshop
```

The repair checks the original packages and updates the same profile and local server. It keeps your saves. Native code runs with your Windows account permissions. Update every guest and host together.

If you have JEI `.17.2`, the repair can update the AE2 archives and [cinnamon sapling model](workshop-checks.md#cinnamon-saplings-and-xnet-blocks) without rebuilding the game. If AE2 is already current, only the client resource pack and installation record need to change. Earlier JEI versions may require a native build. The repair also includes earlier DimStorage fixes.

Review the changes and choose **Back Up and Open**. If a recipe does not transfer immediately after opening the first terminal, wait a few seconds and try again. The regular Outlands profile uses a different recipe viewer.

## Send raw iron to a Foundry furnace

1. Open an Iron Furnace. Keep raw iron and a fuel item in your inventory.
2. Search JEI for **iron ingot**. Select the ingot, then choose the **Iron Furnaces Smelting** tab.
3. Find the recipe showing raw iron. Click **+** once to move one item, or hold **Shift** and click **+** to fill the input.
4. Close the recipe panel and add fuel separately. Check the furnace slots. The message *Transfer requested* only confirms that you clicked the button.

The Windows solo test started with five raw iron and one coal. The dust recipe left all five pieces untouched. The raw iron recipe moved one and Shift-click moved the remaining four. One coal smelted the batch into five ingots.

## Automate oak planks and chests

Use one powered ME network. The tested line ran from a Creative Energy Cell through a Drive, Crafting Terminal, 1k Crafting Storage and Pattern Provider to a Molecular Assembler. Put the Pattern Encoding Terminal against another face of the Drive. Install a 1k item cell. Leave the assembler empty.

1. **Try a manual craft.** Put four oak logs in ME storage. In the ME Crafting Terminal, search JEI for oak planks. Click **+** on the recipe with one log, then close the recipe panel. One log moves to the grid. Take the four planks into your inventory. The grid refills from storage. Use the small up arrow beside the grid to put that log back.
2. **Encode the plank recipe.** Load two blank patterns into the Pattern Encoding Terminal. Use the same **+** button, then click the down arrow below the blank patterns. This makes a pattern without spending a log. Move the pattern into the provider.
3. **Request eight planks.** Click the craftable plank entry in the ME Crafting Terminal. Enter **8**, choose **Next**, select the CPU and press **Start**. The cell should end up with one log and eight planks. With three logs, a request for 16 planks showed one missing log and left the cell unchanged.
4. **Add the chest recipe.** Use the other blank pattern to encode a chest made from eight oak planks. Check the wood shown in the pattern, then put it in the same provider. Deposit nine more oak logs so the cell has ten logs and eight planks. Keep the four manually crafted planks in your inventory.
5. **Request six chests.** Check the plan for eight stored planks and 40 more to craft. The order uses 208 bytes on the 1,024-byte CPU.

![Six chests planned from ten logs and eight stored planks](images/workshop-terminal-plan.png)

## Restart check

We saved and closed the game during that order. The CPU held eight logs and 16 planks. The cell was empty. On reopening, the same order resumed, the assembler finished and the cell held **exactly six chests**. Both patterns remained in the provider. The four manually crafted planks stayed in the player's inventory.

## Two players sharing one cell

**Check the grid before assuming items are missing.** After a craft the terminal can pull spare materials from the cell, even if there are too few to make another item. Click the small up arrow beside the grid to return them. Both players should then see the items in storage.

We attached two standard ME Crafting Terminals to one powered Drive on a Windows dedicated server. Two local Survival guests clicked the same JEI transfer button from separate clients at nearly the same time.

| In the shared cell | What happened |
| --- | --- |
| One oak log | Only one grid received the log. The two guests made four planks in total. |
| Two more oak logs | Each grid received one log. The guests made eight more planks and deposited all 12. |
| 12 planks | One grid received eight planks for a chest. The other stayed empty. Taking the chest refilled four slots in the successful grid. |
| Four planks returned using the arrow | One guest took the planks while the other deposited the chest. Both disconnected and rejoined. They saw one shared chest, four planks in one inventory and two empty grids. |

The stopped server save also held one chest in the cell. The guests used local test identities on a loopback server. This checks shared crafting and reconnects. Internet play and account authentication remain untested.

[Two-player counts](../tests/workshop-terminal-pair.json) · [Two-player checks](../tests/test_workshop_terminal_pair.py)

## Two players using one crafting CPU

**A preview does not reserve materials.** Two Survival guests each saw a plan for 24 chests using the same 48 oak logs and one 1k CPU. They pressed **Start** from separate wired terminals at nearly the same time. Both returned to the terminal screen. Only one order ran.

| Checkpoint | CPU inventory | Shared cell |
| --- | --- | --- |
| Order accepted | 48 logs | Empty |
| One guest paused the job | 17 logs and 124 planks | Empty |
| 160 game ticks later | 17 logs and 124 planks | Empty |
| The other guest resumed it | 16 logs and 128 planks | Empty |
| During assembly | 2 chests and 176 planks | Empty |
| Finished | Empty | 24 chests |

**Take turns at the CPU.** With both guests looking at it, one window showed **CPU offline or incomplete** while the other showed progress. Some pause clicks did nothing. Closing one window and using the other worked. Check the status before clicking again.

**Either guest could cancel.** We supplied 32 more logs. The first guest ordered 16 chests. The second paused and cancelled at the CPU. All 30 unused logs and eight crafted planks went back into storage beside the original 24 chests. The planks stayed planks. The stopped server save held the same amounts, both encoded patterns and no active job.

This test used two local guests on one Windows dedicated server, AE2 `+infinity.3`, supplied materials and a powered test network. It did not establish which simultaneous request won. [Inventory records](../tests/workshop-cpu-pair.json) · [Save checks](../tests/test_workshop_cpu_pair.py)

## Scope

The Windows solo test used a Survival character with supplied items, equipment and power. We clicked the actual menus on the wired, standard-size terminals. A separate [wireless test](workshop-wireless.md) used two CPUs and two assemblers. Other terminal sizes and a full Survival build still need testing.

[Recorded inventories](../tests/workshop-terminal.json) · [Save checks](../tests/test_workshop_terminal_save.py) · [Source and build details](../integrations/terminal/README.md)
