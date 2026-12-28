# ME crafting and recipe transfer

[Workshop installation](setup.md#install-workshop-with-outlands) · [Mod checklist](workshop-coverage.md) · [Wireless crafting](workshop-wireless.md) · [Technical details](../integrations/terminal/README.md)

## Update Workshop

**Getting cable anchors instead of a Name Press?** The same repair updates the [quartz knife recipes](workshop-anchors.md), even if you already installed the silver fix.

An older build can leave the ME crafting screen blank on first use. The player inventory may still be visible. If that happens, close the game before moving anything. Horizon stopped the AE2 module after a client update exceeded its time limit.

**Update to AE2 `+infinity.4` on the server and each client.** This fixes the [false offline message and missed pause clicks](#keep-the-cpu-display-in-sync) when two players watch the same crafting job. It includes the earlier fixes for world startup and blank CPU screens.

If you already installed Workshop, **close the game and stop the server**. Back up your saves. In PowerShell, run these commands from the updated project folder.

```powershell
python tools/repair-workshop.py --trust-native-code
python tools/install.py --check-workshop
```

The repair checks the original packages and updates the same profile and local server. It keeps your saves. Native code runs with your Windows account permissions. Update every guest and host together.

If you have JEI `.17.2`, the repair can update the AE2 archives and [cinnamon sapling model](workshop-checks.md#cinnamon-saplings-and-xnet-blocks) without rebuilding the game. It updates [Durability Viewer](outlands-hud.md#tool-wear-and-repair) on the client and [seven silver recipes](workshop-silver.md) in the existing ZIP on both sides. Earlier JEI versions may require a native build. The repair also includes earlier DimStorage fixes.

Review the changes and choose **Back Up and Open**. If a recipe does not transfer immediately after opening the first terminal, wait a few seconds and try again. The regular Outlands profile uses a different recipe viewer.

## Try job-specific controls

On an existing Workshop installation, you can switch both local sides to **AE2 +infinity.7**. This version checks which order a CPU button belongs to and lets a cancelled order return its materials even if a late Pause was saved. The [restart trial](#when-cancelled-items-stay-in-the-cpu) covered an old stuck order and a genuine pause. Delayed clicks against a replacement order have only been tested in Rust.

1. Let current orders finish. Close every guest, stop the host and back up the profile and world.
2. Run both commands from the pack source folder on **every computer**. The repair handles the local client and its paired server together. Confirm each reports `+infinity.7` before anyone joins.

```powershell
python tools/repair-workshop.py --trust-native-code --job-controls
python tools/install.py --check-workshop
```

The switch leaves the native engine alone on an up-to-date profile. It can also be combined with `--safe-quarry` and `--atm-seeds`. Earlier builds get outstanding Workshop repairs too. Later repairs keep the selected controls. To check the installed manifest metadata, use `python tools/workshop-update-lock.py PATH_TO_PROFILE --job-controls` and include the seed and quarry flags if enabled.

To return to **+infinity.4**, finish any jobs, close both sides again and run these commands everywhere. This changes the AE2 archive pair and preserves your seed and quarry choices. It does not roll back your world. Keep your backup.

```powershell
python tools/repair-workshop.py --trust-native-code --restore-controls
python tools/install.py --check-workshop
```

The switch and restore passed on a disposable staging profile with the real archives, both native options and simulated launcher selection. We checked the paired archive hashes, 119 manifests and unchanged world packs and configurations. The staging profile had no initialized world. Keep the same AE2 version on every guest and the host.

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

On `+infinity.3`, one guest sometimes saw **CPU offline or incomplete** while the other saw progress. Pause clicks could also appear to do nothing. If you still have this version, use one window at a time until you update.

**Either guest could cancel.** We supplied 32 more logs. The first guest ordered 16 chests. The second paused and cancelled at the CPU. All 30 unused logs and eight crafted planks went back into storage beside the original 24 chests. The planks stayed planks. The stopped server save held the same amounts, both encoded patterns and no active job.

This test used two local guests on one Windows dedicated server, AE2 `+infinity.3`, supplied materials and a powered test network. It did not establish which simultaneous request won. [Inventory records](../tests/workshop-cpu-pair.json) · [Save checks](../tests/test_workshop_cpu_pair.py)

### Keep the CPU display in sync

With `+infinity.4`, two players can watch the same CPU and press **Pause** together. Pressing the same button twice leaves the job paused. The same applies to **Resume**. If the CPU really loses power, check the energy supply before placing another order.

We started a 32-chest order with 64 oak logs on a Windows dedicated server. We stopped the server with the job paused, updated AE2 and opened the same world. The CPU still held 48 logs and 64 planks. Both guests pressed Resume together, then Pause together, three times. After one last shared Resume, the storage cell held **exactly 32 chests**. The saved CPU had no job left.

| While the job was running | False offline readings for guest 1 | False offline readings for guest 2 |
| --- | ---: | ---: |
| Before the update | 9 of 36 | 8 of 36 |
| After the update | 0 of 36 | 0 of 36 |
| After both reopened the CPU | 0 of 36 | 0 of 36 |

We sampled the two screens in sequence. This covers two local Survival guests using a powered test network with supplied items. We did not record every frame or test internet latency.

[Screen readings and inventories](../tests/workshop-cpu-display.json) · [Save checks](../tests/test_workshop_cpu_display.py) · [Repeat the screen check](../integrations/terminal/README.md#sample-two-cpu-windows)

### When the CPU shape changes

If a running CPU says **CPU offline or incomplete**, check its shape before submitting the order again. A single extra block can interrupt an active job. Restore the CPU to a solid rectangular shape with its crafting storage still in place, then check the terminal.

Two Survival guests tried this on a [repaired Workshop copy](../tests/workshop-core-pair.json) with AE2 `+infinity.4`. A 1k Crafting Storage block formed the base with one Crafting Unit above it.

- **Paused order.** One guest mined the top unit while the other watched the CPU. The base kept the paused job with 15 logs and four planks. Both guests pressed Cancel together. The drive received those materials once and kept its original 45 chests.
- **Running order.** The first guest replaced the top unit and ordered eight chests. Adding another unit beside the top one made an L. The job stopped with 14 logs and eight planks. Both guests rejoined after a host restart. The CPU and assembler still held the same job. Mining the side unit restarted crafting automatically. The final save held 53 chests and two encoded patterns, with no unfinished job.

The same guests broke a loaded Charger simultaneously with stone picks. They recovered exactly one Charger and one Certus crystal. Only one pick wore down. This Windows loopback test used supplied tools and blocks, a Creative Energy Cell and the earlier XNet resources. We raised the tick target to 60 after repairing the CPU and restored 20 before saving. These results cover removing a Crafting Unit while leaving the storage block intact.

### Moving the storage block during an order

**Keep the exact 1k Crafting Storage item you mined.** On Workshop AE2 `+infinity.4`, mining the base cancelled the order and put the unfinished materials inside the dropped block. AutoPickup sent it straight to the miner. A replacement from another stack would leave the materials in the original item.

1. Place the recovered item back on the powered network, under the existing Crafting Unit.
2. Make sure the drive has a writable cell. If you removed the cell, reinsert it.
3. Check the Terminal for the returned materials before requesting the order again. Some ingredients may already have been processed.

In a [two-guest test](../tests/workshop-carry.json), the first player mined a paused order while the second watched the top unit. Its display changed to *CPU offline or incomplete*. The miner kept the loaded block through a host restart, then passed it through a barrel. The other guest placed it with the cell removed. A second restart preserved the same 15 logs and four planks. Inserting the cell returned them automatically.

We ordered eight chests again and mined the base while the assembler was running. A log became four planks during mining. Replacing the block returned 14 logs and eight planks. A fresh order used exactly those materials. The closed save held **61 chests**, up from 53, and no unfinished job. Both patterns remained in the provider.

The host supplied 16 logs, a barrel and player positioning. We reused the powered setup above, raised the tick target to 60 for the last order and restored 20 before saving. Both miners had inventory room. This test covered a single storage block with a single Crafting Unit above it.

### If your inventory is full

**Free a slot before mining the CPU.** With all 36 slots occupied, the loaded block landed on the ground. A second guest could pick it up with the unfinished materials inside. If it goes missing, ask nearby players to check their inventories before ordering again.

- **After a restart**, the miner freed one slot and recovered the dropped block. It held 15 logs and four planks. Placing it without the drive cell kept those materials in the CPU through 200 accelerated ticks. Reinserting the cell returned them once.
- **During a running order**, the other guest collected the block with 14 logs and eight planks. A hopper transferred it intact into a barrel. The miner retrieved it and put it back on the network. A fresh order made exactly eight chests from the returned wood.

For a stopped world, [locate a dropped CPU](outlands-terminal.md#check-a-saved-crafting-job) with `--loose-item`. The drop in the restart test landed one block north of the base. A result of *return waiting* means the block still holds materials.

This [dedicated server run](../tests/workshop-cpu-drop.json) used the same 1k CPU, supplied wood and temporary inventory filler. We changed the tick rate to time the breaks and finish crafting, then restored 20 ticks per second. The [save checks](../tests/test_workshop_cpu_drop.py) accounted for all 69 chests including the original 61. This covers one short restart. Drops can still despawn.

#### Loaded CPU trial

A [separate test build](../integrations/terminal/README.md#loaded-cpu-trial) kept a loaded CPU in place when the miner had no free slot. With one free slot, the right tool and automatic pickup enabled, mining returned the CPU to the guest. With automatic pickup off, a second guest could collect the item and its ingredients.

A [follow-up trial](../tests/workshop-cpu-pickup.json) reserved the loose item for the miner. The other guest stood on it with inventory space while the miner was away, including after a server restart. Only the returning miner collected it. Automatic pickup still worked when we turned it back on. We reinstalled the CPU and used the same 16 logs to make eight chests.

**On current installs and `--job-controls`, keep a free slot and ask teammates to stand clear.** Neither build includes the trial. A loose item can still despawn. The trial does not restrict who can mine a CPU or control a shared order.

**Check below the CPU before mining.** A hopper and a hopper minecart each collected a test copy of the job even with a player pickup target and a 300-tick delay. Lock the hopper and move the cart away first. If a CPU goes missing, check both inventories and any connected storage. We found the job and all 16 logs inside the collected CPU item. In a stopped save, use the [hopper minecart check](outlands-terminal.md#check-a-saved-crafting-job) with the cart’s block coordinates and slot number. A second cart at the same coordinates makes the result ambiguous.

In a [two-player test build](../integrations/terminal/README.md#checking-for-hoppers-before-mining), the server kept a loaded unit in place and warned the miner when an active hopper or hopper minecart was within reach. The check runs only when the block breaks. A cart that rolls in later can still take a loose item. The [mining trial](workshop-mining.md) switches all three local builds together on an existing test profile.

#### Mining several units at once

**Release the Vein Miner key before breaking a CPU.** A plain Crafting Unit can hold a job even when the structure is incomplete. If the display looks idle after you removed a different block, put the missing block back and check the order before mining again.

In the [full-inventory trial](../tests/workshop-cpu-plain.json), Vein Miner targeted three plain units. Two ordinary units dropped. The one with the job stayed in place. Removing the 1k storage disabled the CPU, but its saved job still contained 15 logs and four planks.

The [next build](../tests/workshop-cpu-notice.json) told the miner privately to free a slot. One empty slot worked for a single block. With three blocks and Vein Miner 0.1.3, two ordinary units shared that last slot. The unit holding the order landed on the ground and the other player could collect it. Putting it back returned all 14 logs and eight planks. These tests used supplied materials on a private server.

A [private Vein Miner patch](../integrations/veinminer/README.md) kept the loaded drop at its original location. With automatic pickup enabled, the miner received the loaded unit in the last slot and the two ordinary units fell together. With automatic pickup disabled for the miner, the visitor could stand on the loaded item but could not collect it. The miner recovered the job and crafted all eight chests from the returned materials. [Trial results](../tests/workshop-vein-miner.json)

### When cancelled items stay in the CPU

**Restore a writable cell and check the CPU.** On `+infinity.4`, if you know a teammate already cancelled this order and the CPU says *Crafting job paused*, press **Resume** once. Verify the materials in the terminal before ordering again. Resume on an unfinished order continues crafting.

In a [two-player test](../tests/workshop-return-pause.json) we took the only cell out of the drive while making eight chests. Both guests pressed Cancel together twice. The CPU kept 15 logs and four planks until storage was available. It still accepted a Pause click after cancellation. Reinstalling the cell and restarting did not clear that pause. Resume returned all 19 items once. The original 45 chests were untouched.

We also tested a private Workshop copy with the `+infinity.7` controls build. It recovered the same save automatically. We used the returned materials for a new eight-chest order. The CPU stayed paused with 14 logs and eight planks across restart. After Resume we raised the tick target to 60 until the order finished. The closed save held 53 chests and no leftover ingredients. These were assisted Windows loopback tests using a Creative Energy Cell and the earlier XNet resources. On five of six starts the host fell about two seconds behind before the first guest joined. Fresh Workshop installs use `+infinity.4`. Use the [optional controls repair](#try-job-specific-controls) to switch.

### When both players press Cancel

**Wait for Ready before placing another order.** If two people are watching, agree who will control the job. In AE2 `+infinity.4`, Cancel sends a button number without the job identifier. A delayed click could reach a replacement order on the same CPU. We have not reproduced that delay in play.

Two local guests pressed Cancel together on the same 1k CPU. The drive began with 32 chests and 42 oak logs. The cell had room for everything the CPU returned. Neither player took any items.

| Order | Result in the shared cell |
| --- | --- |
| Pause a 21-chest order, then both cancel | 32 chests, 39 logs and 12 planks. The CPU returned the paused stock once. |
| Request 11 chests, then both cancel during assembly | 34 chests, 20 logs and 72 planks. One chest was ready at the last reading and a second finished before cancellation took effect. |
| Stop the server and reconnect both guests | The same 34 chests, 20 logs and 72 planks. No job remained. |
| Request 11 more chests and let the order finish | 45 chests and 16 logs. Both patterns remained in the provider. The stopped save matched. |

Each row accounts for **424 planks** when a log counts as four and a chest as eight. Finished crafts stayed crafted. Both guest inventories and cursors were empty at the checkpoints.

This test used two offline Survival guests on a Windows loopback server, a copied test network, Creative Energy Cell, forced chunk loading during the trials, supplied logs and server teleports. The two control calls overlapped on each attempt. We did not measure packet arrival order or test a full cell.

[Counts and call timings](../tests/workshop-cpu-cancel.json) · [Saved network checks](../tests/test_workshop_cpu_cancel.py)

## Scope

The Windows solo test used a Survival character with supplied items, equipment and power. We clicked the actual menus on the wired, standard-size terminals. A separate [wireless test](workshop-wireless.md) used two CPUs and two assemblers. Other terminal sizes and a full Survival build still need testing.

[Recorded inventories](../tests/workshop-terminal.json) · [Save checks](../tests/test_workshop_terminal_save.py) · [Source and build details](../integrations/terminal/README.md)
