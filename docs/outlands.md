# Experimental 4 · Outlands

[Install on Windows](setup.md) · [All 62 packages](ports/included.md) · [Windows test data](../tests/windows-outlands.json) · [Limitations](limitations.md)

Outlands keeps the 43 Frontier packages and adds 19 more. Use a new world with Minecraft 26.4.1 on Horizon Nightly `0342a42`.

| What changed | New packages |
| --- | --- |
| Exploration and materials | Wild Ruins, Villages, Karak House, Vast Depths, Kotost Gems, Kotost Mage Items and Useful Armory |
| Crafting and drops | Flesh to Leather, Salvage and Silk Spawners |
| Building and interaction | Block Meter, Better Double Doors, Clickthrough and Item Scroller |
| Trading and experience | Librarian Filter and Clumps |
| Client tools and time | Zoom, Durability Viewer and Day Counter |

Paired doors are off by default. An operator can use `/doubledoors on` in player chat to enable them for a world. The [Workshop group](combined.md#workshop-with-outlands) verified both settings.

The [pins](../pack/outlands.json) cover 11 data archives and eight WASM mods. No native compilation is required. The pack includes 34 of the 41 data-only projects that passed the catalog’s first checks. The other seven have specific tradeoffs.

- Crate Delight, End’s Delight, Nether’s Delight and Ocean’s Delight rely on food companions for complete recipes. Trinket Lantern needs its equipment dependencies. Use the [combined trial](combined.md) for those integrations.
- Better End Island’s data did not produce a verified replacement on this build. Nether Star Recipe provides a route around the Wither fight, so it stays in the optional group.

## Windows results

The engine opened and reopened a new save with seed `4242`. **JEI stopped on the first launch** after hitting Horizon’s 100 ms limit while a server was starting. The engine still reported success. The reopen had no recorded timeout. A second fresh solo run and a dedicated guest both showed three pages for `@useful` and opened the Aquite axe recipe. If the recipe list disappears, close and restart the game. The underlying timeout remains possible.

The dedicated test used 50 server packages and one guest over loopback. The server found a Wild Ruins campsite and a Colombages village, accepted four recipe unlocks and reported 24,000 ticks per day for Day Counter. The server saved all three dimensions on shutdown. These checks used commands. Survival crafting, long sessions and larger servers need further testing.

[View the Aquite axe recipe on the connected guest](images/outlands-aquite-axe.png)

## Local ATM10 structures

[Current installer instructions](setup.md#add-the-two-atm10-structures) · [Test record](../tests/structures.json) · [Screenshots](structures.md)

The regular Horizon engine ran Illager Warship and Nether Trials on Windows with the 62 client packages, 50 server packages, one registration companion on each side and eight matching world ZIPs. This option uses the installer in the current source tree. The original Experimental 4 release archive predates it. Both installer commands produced the same eight ZIP hashes as the runtime tests. The isolated launcher shared all 62 registry archives through hard links and restored its previous selection.

On seed `4242`, solo play and a guest on the dedicated server confirmed a ship with 16 nearby pillagers, a chest and a barrel. In the Nether, both saw a spawner and two vault variants. Both key types dropped in solo loot-table probes. The tests used commands. The [larger Workshop test](nether-trials.md) also checked key use and the spawner lifecycle.

## Optional world packs

Use [the world pack installer](setup.md#add-world-packs) before starting a world. This option adds five publisher downloads, a locally built registration companion and a generated compatibility ZIP. Keep them enabled for the life of the save. Removing Nullscape can break the world.

![A windmill, farms and houses in the Towns and Towers village after reopening the test world](images/outlands-sunflower-village.png)

In the optional solo world, all six ZIPs stayed enabled after reopening. The table records command lookups. Spectator visits confirmed buildings at the sunflower plains village and a tent at the Wild Ruins campsite.

| Data pack | Located feature | X, Z |
| --- | --- | --- |
| Explorify | Campsite | 0, 544 |
| Nullscape | Crystal Peaks in the End | −736, −768 |
| Structory | Abandoned chapel | −1200, 1024 |
| Structory Towers | Farmer outpost | −1184, 768 |
| Towns and Towers | Sunflower plains village | 6944, −1488 |

The local overlay removed ten invalid mineshaft pool warnings and the eleven unavailable placed-feature references. Horizon still reports 28 unread Silent’s Gems inputs and unsupported world pack files. Direct feature commands for ruby and garnet failed to resolve. Natural ore placement, individual loot tables and optional multiplayer remain unverified.
