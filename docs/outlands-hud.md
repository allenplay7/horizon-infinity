# Seeing the compass, map and tool wear

[Install](setup.md) · [Controls by mod](outlands-checks.md#controls) · [Test results](../tests/outlands-hud.json)

Hold a targeted **Papillon Compass** to see the destination and distance at the upper left. The minimap stays at the lower right. Press **I** to toggle equipment values and **O** to toggle the compact inventory. Use **Ctrl+O** for JEI. Remapped keys take priority.

![Cold Camp distance, totem count, compact inventory and minimap on a 1280 by 720 solo client](images/outlands-compass-layout.png)

## Existing profiles

The installer sets missing preferences. It leaves existing choices in place. To match the fresh layout, close the game before editing the map file. Use **Options → Mods** for the other controls.

| Setting | Fresh value |
| --- | --- |
| Chunk Map in `config/chunkmap-common.toml` | `minimap_position = "bottom_right"` and `minimap_size = 64` |
| Inventory HUD Next | Mini inventory on, Y offset −84, armor display set to remaining durability, extra potion panel off |
| Totem Counter | X 6, Y 36 |
| FPS Overlay | Bottom left |
| GearBox WAILA | Y offset 36 |

For a quick fix on an older layout, press **Ctrl+M** and then **Esc** to hide the minimap. Repeat to bring it back. Long chat messages can temporarily cover equipment values. A tutorial message may cover effect icons. These checks used automatic GUI scale at 1280 × 720 in solo and 960 × 600 on a dedicated guest.

To compare an existing profile without changing it, run the checker from the project folder. Replace the path with the client game directory. Add `--native-jei` if you selected that viewer. Older layouts and personal changes show as differences. You can keep those choices.

```powershell
python tools/check-outlands.py PATH_TO_PROFILE --hud --files-only
```

## Tool wear and repair

**Inventory HUD Next** shows remaining uses beside the hotbar. Toggle it with **I**. The number is how many uses the tool has left, so a lower number means it is closer to breaking.

**Durability Viewer** adds a separate warning at the upper left in updated full installations. Look for the item icon and an exclamation mark. Yellow means 3–10 uses left. Red means 2 or fewer. Repair the item or switch tools. The warning stays available when you turn the Inventory HUD gear panel off.

Fresh full Outlands and Workshop clients include this change. [Repair an existing Workshop profile](workshop-terminal.md#update-workshop) to update it. The original 1.13.1 viewer read a server inventory that the client cannot access. Players on that build can still use Inventory HUD Next.

### Two players with identical tools

We compared the original and updated viewer side by side with two Survival guests on one local Windows dedicated server. Each had supplied tools. At 11 uses neither saw an alert. After mining one stone, only the updated client showed a yellow **! 10**. We switched to tools with two uses left. The alert turned red, cleared when the player held cobblestone, and returned when the player selected the pickaxe. Both pickaxes broke after the same two further blocks. Both guests picked up one cobblestone per block.

![Six low durability alerts visible with the regular equipment panel hidden](images/tool-wear.png)

The warning checks the main hand, offhand, helmet, chestplate, leggings and boots in that order. We checked the display at 960 × 600 with GUI scale 2. In the repaired solo world we also saw the red warning at two uses, then one. It disappeared when the tool broke. Other GUI scales still need checking.

[Recorded results](../tests/tool-wear.json) · [Checks](../tests/test_tool_wear.py) · [Source and verification](../integrations/wear/README.md)

### Tool repairs

The guest used supplied tools in Survival on a local server. The server and guest agreed on the results.

| Action | Observed result |
| --- | --- |
| Mine one stone with 28 uses left | [27 remaining](images/outlands-27-uses.png) and one cobblestone picked up |
| Combine the worn tool and a five-use diamond pickaxe in the inventory grid | One repaired pickaxe with 110 uses. It still had 110 after the server restarted. |
| Mine one stone with a different one-use pickaxe | Its icon and value disappeared, the hand was empty and the second cobblestone was picked up. The repaired pickaxe stayed in inventory. |

## Hot Camp

On seed `4242`, the guest selected **Structures → Hot Camp** after searching for `small`. At X 83.5, Z 79.5 the compass chose X 528, Z −3024. The server's `/locate` command returned X 80, Z −3072. Both sites had a lit campfire and a chest with the Small Structures camp loot table. The compass tracks the selected origin even when another camp is closer.

![After a server restart the guest sees the compass distance, five types of chest loot and the minimap together](images/outlands-hot-camp.png)

At the compass site, the nine occupied chest slots contained three coal, two cooked chicken, three sticks, one bowl and one bread. After a server restart the same nine slots held the same items. WAILA grouped them into five entries. The compass still showed the same target three blocks away.

The tests used commands for equipment and travel. The nine-ZIP solo client recorded a stock JEI timeout. A separate native install passed the HUD and file checks before and after two launches, each with 117 chunks and a saved world. The native JEI guest rejoined without a recorded hook trap or mod load failure. See [viewer options](outlands-viewer.md).
