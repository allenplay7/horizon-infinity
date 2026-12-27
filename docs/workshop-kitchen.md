# Cooking in Workshop

[Install the combined pack](setup.md#install-workshop-with-outlands) · [Mod checklist](workshop-coverage.md) · [Recorded inventories](../tests/workshop-kitchen.json)

## Make cinnamon rice

Set a Farmer's Delight cooking pot on a **lit stove**. Put rice, ground cinnamon and sugar in three separate ingredient slots. Add an empty bowl to serve the rice. In the Windows server test the first portion cooked in 200 game ticks. The same ingredients stayed raw over an unlit stove.

For a double batch, put two of each ingredient in its slot. The pot can hold both cooked portions while you find bowls. Adding one bowl served one portion and left the second in the pot. A second bowl served the rest.

## Make juice

Use the Expanded Delight juicer. Put the fruit first and sugar second. Add glass bottles to collect the juice. We tested apples, glow berries, sweet berries and melon slices. The melon recipe produces Farmer's Delight melon juice. The other three drinks come from Expanded Delight.

The first bottle filled on tick 201. With two fruit, two sugar and one bottle, each machine kept the second serving inside. Adding another bottle moved it to the output.

## Six more cooking pot recipes

Each entry separated by a comma goes in a separate ingredient slot. For example, place the two mushrooms in different slots. The last column goes in the serving slot.

| Dish | Ingredients | Serving item |
| --- | --- | --- |
| Ender congee | Rice, dried endermite meat, ender pearl grain | Bowl |
| Braised sea pickle | Sea pickle, brown mushroom, brown mushroom | Bowl |
| Strider moss stew | Warped fungus, crimson fungus, crimson roots, warped fungus, strider slice | Bowl |
| Guardian soup | Guardian, onion, egg, egg, tomato, tomato | Bowl |
| Magma gelatin | Magma cream, magma cream, magma cream, propelpearl | Lava bucket |
| Chorus fruit wine | Sugar, chorus fruit, chorus fruit | Glass bottle |

## What passed

The Windows dedicated server used build `native-0342a42-27f524e6034b` with 33 native projects, 71 mod archives and 13 world ZIPs. Server commands placed the stations and supplied ingredients in a loaded chunk. We checked the inventory slots and cooking progress directly. This test covers the recipes above. We did not test the menus, eating effects or gathering ingredients in Survival.

- **Mid-batch restart.** The hot pot and four juicers saved at tick 85 and reached 87 after two more ticks. The cold pot kept its ingredients and bowl throughout.
- **Missing containers.** Both portions of rice and one unbottled serving per juicer waited through another restart. All six inventories matched when the server came back.
- **Served food.** A third restart preserved all 12 stations. The pots held eight finished servings, including the six recipes in the table. The juicers held eight bottled drinks.

The [regression tests](../tests/test_workshop_kitchen.py) check the recorded checkpoints. To compare the exact test layout with the stopped server's save, set `INFINITY_KITCHEN_WORLD` to the test world folder before running the command below. This check expects the original coordinates and stock.

```powershell
python -m unittest discover -s tests -p test_workshop_kitchen.py
```
