# Outlands field tests

[Build the starter network](outlands-power-cost.md) · [Measurements](../tests/outlands-field.json)

After crafting the starter network, the same non-operator Survival guest tested these routes on a Windows dedicated server with ten world ZIPs, Nightly `0342a42` and pack commit `d7b9527`. The run used supplied materials and an administrator-placed ore fixture.

## Turn rotten flesh into leather

Point a hopper above a standard furnace into its top and a second hopper into its side. The guest put 20 supplied rotten flesh in the top hopper and three coal recovered from the starter disk in the side hopper. The first smelt yielded one leather. After all 20 smelts, both hoppers were empty and shift-clicking the output recovered exactly **20 leather**. The guest's total XP rose from **18 to 25**. The server used `tick sprint` for the long waits.

## Check partial pickup and merged XP

- **AutoPickup.** With default block pickup enabled and all 36 slots occupied, the guest broke an amethyst cluster from about 3.5 blocks away with a plain iron pickaxe. It took eight ticks and used one durability. The inventory stack rose from 63 to 64 shards while exactly three shards remained in one ground stack. After freeing a slot and walking over the drop, the guest held **67 shards** and none remained on the ground.
- **Clumps.** The server summoned two stationary, no-gravity orbs worth 32,767 and 1 XP while the guest waited more than eight blocks away. They merged into one orb with value **16,384** and count **2**. The server moved the guest to the orb. Total XP rose from **25 to 32,793**, with no orb left.

## Assemble and fuel a tier-one Miner

1. Craft a Heavy Weighted Pressure Plate from two iron ingots. Then make a **Redstone Component** with `ABA / CDC / ABA` using iron ingots for **A**, copper ingots for **B**, redstone dust for **C**, and the pressure plate for **D**. The plate and component together use six iron ingots, two copper ingots, and two redstone dust.
2. Craft **32 Wood Structure blocks** using the [starter pattern](outlands-power-cost.md#crafting-and-smelting). This takes 128 oak planks, 128 polished deepslate, and 32 amethyst shards. Clear the frame space under the regular Miner. Put the component in slot **13** and the Wood Structure blocks in slot **17**, then click **A** to assemble. All 32 blocks formed the frame.
3. The administrator placed 27 coal ores in three 3×3 layers two to four blocks below the Miner. Starting with the starter coal charge, the Miner produced 16 coal by cycle 16. The guest collected it and put ten back into the fuel slot. By cycle 178, the output held another **162 coal** and **two Amber Crystals**. The Redstone Component had taken 178 damage and all 27 ore blocks remained.

## Prepare the tier-two upgrade

Use **Ctrl+O** to show the JEI item list if it is hidden. Craft a **Basic Component** with the used Redstone Component in the center, four iron ingots in the corners, and four copper ingots on the edges.

The two mined Amber Crystals yielded one Stone Structure each through the following recipes. A dot marks an empty slot.

| Route | Pattern | Ingredients |
| --- | --- | --- |
| Build from stone | `BAB / ACA / BAB` | **A** polished deepslate, **B** smooth stone, **C** Amber Crystal |
| Reuse Wood Structure | `.A. / ACA / .B.` | **A** smooth stone, **B** Wood Structure, **C** Amber Crystal |

Tier two takes **32 Stone Structure blocks**. The guest crafted two during this run. To reuse a wooden frame, first check that your fresh install includes the [block drop fix](outlands-drops.md), then use an **iron axe** and collect all the Wood Structure blocks before upgrading them.

[Two Amber Crystals in the Miner output](images/craft-amber.png)
