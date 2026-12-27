# Workshop gameplay checks

[119 packages](workshop-coverage.md) · [Installation](workshop-full.md) · [Lootr results](workshop-full.md#personal-loot)

These 16 packages ran together on the Windows Workshop + Outlands build with the [revised Lootr source](../pack/workshop-lootr.json). One non-operator Survival guest joined a loopback dedicated server. An operator supplied materials, placed test blocks and moved the guest between stations. No command awarded quests.

## Wearable lighting

Turn on **Dynamic lights** in **Video Settings → Quality**. Press **G** to open Trinkets, then click the Wearable Lantern in your inventory. Look for it in the leg slot. Both hands were empty during the comparison.

| Worn | Removed |
| --- | --- |
| ![A wearable lantern illuminates the test room](images/workshop-lantern-on.png) | ![The same room went dark after removal](images/workshop-lantern-off.png) |

Radiant Gear and Wearable Lanterns worked together. The guest equipped the lantern in slot 310. Removing it returned the item. Dynamic lighting is a client effect. This check does not establish protection from mob spawning or underwater behavior.

## Crafting Pad

The guest opened the pad's 3×3 grid and took each result. A server inventory query confirmed each item.

| Package | Inputs | Output |
| --- | --- | --- |
| Crate Delight | Nine apples | Apple Crate |
| End's Delight | Nine chorus fruit | Chorus Fruit Crate |
| Nether's Delight | Eight blackstone around an empty center | Blackstone Furnace |
| Nether Star Crafting | Four shards around a ghast tear | Nether Star |
| Ocean's Delight | Stick and tentacles | Tentacle on a Stick |

## Mekanism quest chapter

Each objective stayed locked until its last item arrived. The saved file recorded all six completions. The guest started at zero XP and finished with seven levels and eight points toward the next level, matching the 99 XP reward total.

| Required items | XP |
| --- | ---: |
| Uranium ingot | 12 |
| Heat Generator, Basic Universal Cable and Basic Energy Cube | 15 |
| Enrichment Chamber and Energized Smelter | 15 |
| Metallurgic Infuser and Infused Alloy | 12 |
| Basic Smelting Factory | 25 |
| Electrolytic Separator and Basic Chemical Tank | 20 |

## Storage, machines and world data

| Package | Observation | Still open |
| --- | --- | --- |
| EnderStorage | Eleven emeralds deposited in one default-frequency chest appeared in a second. After restarting, the guest withdrew exactly 11 from the second chest and found the first empty. | Private frequencies and concurrent access |
| Functional Storage | An oak drawer retained seven flint through restart. A sneak-left-click returned all seven and left the drawer in place. | Network controllers and upgrades |
| Integrated Dynamics | One coal powered a generator. It held 30,120 energy at the first check after restart and reached 32,000. | Energy transfer and automation |
| RFTools Builder | The Builder accepted a Shape Card. It retained a 5×5×5 box after restart. | Powered construction and material handling |
| Extreme Reactors | The energizer power port switched from state 1 to 0 and back to 1. State 1 persisted. | Assembling and operating a reactor |
| Mystical Agriculture | A planted Inferium seed survived restart. With accelerated random ticks it reached age 7. Breaking it returned one essence and one seed. The guest replanted the seed. | Normal growth time. Empty-hand right-click did not harvest this crop. |
| YUNG's Better End Island | A manually placed spawn platform retained 77 obsidian, 61 End Stone Bricks, 20 walls and eight stairs. | Natural arena generation and the dragon fight |

The test world used random tick speeds of 200 and 360 during the crop check. We restored the original value of 3 before harvesting. The six quest completions and the guest's XP also survived the dedicated server restart. These tests do not establish simultaneous multiplayer behavior or an end-to-end Survival route.
