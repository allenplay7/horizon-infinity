# Workshop capstone

Build a **Frontier Beacon Core** by combining four Workshop technologies with Netherite. The core is a trophy item for a finished build. It has no beacon effect or crafting return, and remains separate from the original Infinity Core recipe. Three milestones award 34 XP in the existing Infinity Expedition tab.

The [Workshop with Outlands installer](../../docs/combined.md#workshop-with-outlands) includes this add-on. For the earlier 104-package group, install [the data-only add-on](build/infinity_workshop_capstone-0.1.0.hmod) on a stopped disposable Workshop profile, alongside Infinity Expedition, Infinity Materials and the Infinity Workshop material integration. Match the add-on on both sides in multiplayer.

## Build the parts

| Milestone | Parts | Survival route and evidence |
| --- | --- | --- |
| Signal Cabinet | ComputerCraft Advanced Computer and Tom's Crafting Terminal | Craft the computer from seven gold ingots, redstone dust and a glass pane. Make Tom's Storage Terminal from planks, a chest, two comparators, glowstone and glass. Add four crafting tables and four diamonds to upgrade it. These recipe outputs were checked in the Workshop source. |
| Deep Access | White Elevator, Refined Glowstone Pickaxe and Netherite Ingot | Craft the elevator from eight white wool and one ender pearl. Find Mekanism osmium in newly generated terrain, smelt the ore and combine three osmium ingots with three glowstone blocks through the Workshop integration. Use the three Refined Glowstone Ingots and two sticks for the pickaxe. The previous Workshop trial crafted the pickaxe using supplied inputs. Smelt ancient debris, then craft four netherite scrap with four gold ingots. |
| Frontier Beacon Core | Collect the trophy | The capstone consumes all five parts. Claim the first two milestones by holding each kit in your inventory before crafting the core. |

Use this layout in a 3×3 crafting grid.

```text
                   Advanced Computer
Crafting Terminal  Netherite Ingot    White Elevator
                   Refined Glowstone Pickaxe
```

Inventory checks award XP for possessing the items. The tiers provide a suggested survival route. They do not verify who crafted the ingredients, whether players operated the machines, or whether the previous milestone was completed.

## Verify or rebuild

```powershell
python progression/endgame/build-capstone.py
python -m unittest discover -s tests -p test_capstone.py
```

To repeat the output check against local inputs, pass `--sources PATH_TO_WORKSHOP_NATIVE_SOURCE --vanilla-recipes PATH_TO_EXPORTED_MINECRAFT_RECIPE_DIR`. The check covers eight result IDs including the intermediate Storage Terminal, osmium smelting and the Workshop ingot. The ore's generation and collection routes were reviewed in local package data. One guest crafted the core using supplied inputs, earned all three milestones and received 34 XP. All three milestones, the XP and the item persisted after restart. The full survival route remains unverified. [Recipe screenshot](../../docs/images/workshop-capstone.png) · [Restart evidence](../../tests/workshop-outlands.json) [Existing Workshop evidence](../../tests/workshop-results.json) · [Ore generation integration](../../integrations/materials/README.md)
