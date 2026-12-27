# Wireless ME storage and two crafting CPUs

[Update Workshop](workshop-terminal.md#update-workshop) · [Encode the two patterns](workshop-terminal.md#automate-oak-planks-and-chests) · [Recorded counts](../tests/workshop-wireless.json)

## Connect a handheld terminal

1. Connect a Charger and a Wireless Access Point to a powered ME network. Install a storage cell in the Drive.
2. Hold the Wireless Terminal or Wireless Crafting Terminal and right-click the Charger. Let it charge, then right-click with an empty hand to retrieve it.
3. Open the access point. Place the terminal in the upper-right slot and take it back from the lower-right slot. Pair each handheld separately. The middle slot holds boosters.
4. Select the paired terminal on your hotbar and right-click the air. Try depositing a stack, then withdrawing it. Using a handheld consumes its battery even while you are browsing.

If you see **Device is not linked**, pair the terminal. For **Wireless Out Of Range**, first stand near the access point, check its power and confirm the Drive is on the same network.

| Wireless Boosters | Displayed range | Access point usage | Result about 19.5 blocks away |
| --- | --- | --- | --- |
| None | 16 m | 8 AE/t | Out of range. The cell still held 96 logs. |
| Four | 24 m | 12.36 AE/t | Retrieved 64 logs, leaving 32. Returning the stack restored all 96. |

We used the same spot and access point for both attempts. The ordinary Wireless Terminal handled the stack transfer. The Wireless Crafting Terminal placed the orders below.

## Send a recipe from JEI

Use a **Wireless Crafting Terminal** with Workshop JEI `.17.2`. The ordinary Wireless Terminal has no crafting grid. Select oak planks in JEI, choose the one-log recipe, then click **+**. Close the recipe panel and check the grid. The result slot shows four planks for one craft, even when you load several logs.

| Test with eight logs in storage | In the grid | Left in storage |
| --- | ---: | ---: |
| Recipe requiring an unavailable item | 0 | 8 |
| Click **+** on the one-log recipe | 1 | 7 |
| Return it with the up arrow | 0 | 8 |
| Try the same recipe outside the boosted range | 0 | 8 |
| Move back within range and Shift-click **+** | 8 | 0 |
| Return the stack with the up arrow | 0 | 8 |

**Transfer requested** only means you pressed the button. We saw that message even at 25.5 blocks, where the terminal said **Wireless Out Of Range**. After moving back to about 19.5 blocks, Shift-click worked. The 12 chests and 256 stored planks stayed in the cell throughout.

## Run two orders together

Use two separate 1k Crafting Storage blocks. Keep them connected to the same ME network and leave space between them so they stay separate. Put two empty Molecular Assemblers against different faces of one Pattern Provider. Give the provider patterns for oak planks and an oak chest. Start with 96 oak logs in the cell.

1. Choose the craftable oak planks, enter **256** and choose **Next**. Click **Crafting CPU** to select the first CPU. Check the plan for 64 logs and start the order.
2. While the planks are still in progress, order **12 chests** on the other CPU. Check for 24 logs to craft 96 intermediate planks. Eight logs should remain free in storage.

![Second CPU selected for a 12-chest plan using 24 logs](images/workshop-wireless-plan.png)

Both assemblers worked during the same 16 game ticks. We saved and closed the game before either order finished.

| Where the materials were | Oak logs | Oak planks | Chests |
| --- | ---: | ---: | ---: |
| In storage at shutdown | 8 | 0 | 0 |
| Reserved by the plank CPU | 56 | 32 | 0 |
| Reserved by the chest CPU | 23 | 4 | 0 |
| **In storage after both orders resumed and finished** | **8** | **256** | **12** |

Both CPUs returned to idle. The eight spare logs, 256 planks and 12 chests account for all 96 original logs. The assembler and CPU records are checked in the [save tests](../tests/test_workshop_wireless.py).

## Share a wireless network with a friend

We connected two Survival guests to a local Windows dedicated server. Each had a separate charged Wireless Crafting Terminal paired to the same access point. They clicked the JEI transfer button at nearly the same time.

- **One log available.** Only one player received a log in the grid. They made four planks.
- **Two logs available.** Each player received one and made four more planks. Together with the four planks one guest brought along, they had 16.
- **Two chest recipes.** Each terminal took eight planks. One guest finished a chest. The other left all eight planks in the grid. Both closed their menus, disconnected and rejoined.
- **After reconnect.** The first guest still had a chest and the second still had a full recipe. After the second craft they deposited both chests. We found exactly two chests in the stopped server save.

Give the inventory a moment to load after opening a handheld. During reconnect one terminal first showed the grid before the hotbar appeared. Both menus then matched the server. [Guest menus and server counts](../tests/workshop-wireless-pair.json)

## Travel during a crafting job

[Update Workshop](workshop-terminal.md#update-workshop) before inspecting a busy CPU. In AE2 `+infinity.2`, opening the CPU during a 24-chest order stopped the mod. We repaired the same profile with the order still in the save. In `+infinity.3`, the icons loaded and **Pause** and **Resume** worked. Closing and reopening the paused menu kept the reserved materials intact.

![The paused order with 18 logs and 120 planks reserved for 24 chests](images/workshop-cpu-paused.png)

**What to expect while away**

- About 475 blocks away the handheld said **Wireless Out Of Range**. In the Nether it said **Device is not linked**. Storage was hidden in both places. Returning to the Overworld access point restored access automatically.
- We put the drive and CPU on one side of a chunk boundary and the pattern provider and assembler on the other. With both chunks reported unloaded, the saved order stayed unchanged. When only the CPU chunk was force loaded, work continued even though `execute if loaded` failed on the assembler side. Keep the network together if you need predictable timing.
- After returning on `+infinity.3`, the CPU sometimes said **CPU offline or incomplete** while work continued. The [display fix](workshop-terminal.md#keep-the-cpu-display-in-sync) passed a two-player test on `+infinity.4`. Travel still needs a repeat test. Wait a few seconds and reopen the menu before placing another order. Check the stored count first.

**Check the result with a lamp**

The same order finished with **24 chests and 16 spare logs** from 64 logs. To signal when the order finishes, connect an ME Level Emitter to the network. Put a chest in its filter, use the **≥** setting and set the count to **24**. Place a redstone lamp next to the emitter. If you place it while the emitter is already on, raise the count to 25 and lower it again to refresh the signal.

The lamp switched off at 25 and on at 24. After restarting, the filter, lit lamp and inventory persisted. Withdrawing all 24 chests from the handheld switched the lamp off. Returning them switched it on. [Saved inventory and job records](../tests/workshop-wireless-travel.json)

## What we tested

The Windows solo tests used a Survival character with supplied equipment, patterns, power and materials. The two-CPU test stayed in one loaded chunk. That restart test used AE2 `+infinity.2` with the earlier Foundry JEI `.17.1`. We verified recipe transfer and the completed inventory again on JEI `.17.2`. The two-guest trial also used `.17.2`, supplied items and local test identities. The separate travel test used command teleports, temporary chunk tickets and JEI `.17.2` through the AE2 update. We repeated the trip after updating and checked the finished save on another restart. Compact and tall handheld layouts, portal travel with orders in progress and Internet multiplayer still need testing.
