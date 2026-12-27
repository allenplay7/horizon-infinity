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

## What we tested

This was a Windows solo Survival character with supplied equipment, patterns, power and materials. The chunk stayed loaded. We tested standard handheld terminals, one network, one dimension and two crafting CPUs. The restart test used AE2 `+infinity.2` with the earlier Foundry JEI `.17.1`. We verified recipe transfer and the completed inventory again on JEI `.17.2`. The compact and tall handheld layouts, unloaded chunks and wireless multiplayer still need testing.
