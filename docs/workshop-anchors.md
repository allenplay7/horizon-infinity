# Making an AE2 Name Press

[Update Workshop](workshop-terminal.md#update-workshop) · [Silver recipes](workshop-silver.md) · [Recipe checks](economy.md#full-workshop)

**Use one iron ingot and either quartz cutting knife.** Put them in any two slots of a crafting table. Take the Name Press, then pick up the knife left in the grid.

If you get four cable anchors instead, [repair Workshop](workshop-terminal.md#update-workshop) on the host and each client. The update works on the original Workshop world packs and on the earlier silver update. Keep the world compatibility ZIP enabled.

| With either a Certus Quartz or Nether Quartz cutting knife | Result |
| --- | --- |
| One iron ingot | 1 Name Press |
| One copper or gold ingot | 4 Cable Anchors |
| One brass or nickel ingot from Vast Ores | 4 Cable Anchors |
| One tin ingot from Vast Ores or Mekanism | 4 Cable Anchors |

## Why iron changed

Both recipes accepted iron. In the old pack we got anchors with both knives, so we couldn't make the press that way. Workshop now lists the six tested non-iron ingots in the anchor recipe. Other AE2 recipes still use their original metal tags. The update keeps the Regions Unexplored and silver fixes in the same ZIP.

## How we tested

We supplied the ingredients in a solo Survival world. We collected the output and checked the knife and inventory after each craft. Both knives produced anchors with iron and copper before the change. On the updated pack all 14 combinations above worked, giving two presses and 48 anchors in total. We did not measure knife durability or test automated crafting.

The dedicated server checked the ingredient list. It did not run the crafting table trials. A trial using a new world item tag also worked at the crafting table but caused a client recipe load error. The published version uses explicit ingots and passed the client log check.

[In-game crafting screen](images/workshop-name-press.png) · [Results for both knives](../tests/workshop-anchors.json) · [Recipe generator](../tools/workshop-silver.py)
