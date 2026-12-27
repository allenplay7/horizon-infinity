# Exploring Outlands

[Setup](setup.md) · [Checks by mod](outlands-checks.md) · [Map recovery](map-recovery.md)

An earlier nine-ZIP install generated all 13 locations from the eight-ZIP check at the same X and Z coordinates on seed `4242`. The current default Outlands install includes a tenth ZIP for Compact Blocks exchanges. We visited the sites in the nine-ZIP solo world using spectator travel and commands. Each count describes the area searched. Nearby structures can overlap.

## Reaching the End

Both of these routes opened a full nine-block portal and landed the player at `100.5 49 0.5` on a 5 × 5 obsidian platform. The Ender Dragon was present. Both portals were still active after reopening the world.

| Stronghold | Portal center X Y Z | Eyes added in Creative |
| --- | --- | ---: |
| Minecraft | 1074 10 925 | 11 |
| YUNG’s Better Strongholds | 1450 -20 554 | 12 |

**One stronghold had no visible portal room.** At the first Better Strongholds site near `-864 -1280`, nine overlapping searches found bookshelves, spawners and loot but no frames. The second site near `1456 496` worked. These coordinates apply to this seed and setup. Finding a portal in every layout and acquiring the eyes in Survival remain untested.

![Second Better Strongholds portal after activation](images/outlands-gate.png)

## World packs included by default

| Pack | Observed on this seed |
| --- | --- |
| Explorify | Campfire, workbench and hay near the campsite at 0, 544. |
| Structory | The abandoned chapel area included cobwebs, mossy bricks and Structory library and graveyard loot tables. |
| Structory Towers | Engineer tower area with redstone wire, an observer and two workshop loot tables. |
| Towns and Towers | Buildings and beds at the [forest village](images/outlands-forest.png) near 1280, -656. No villagers were detected within 110 blocks of one viewpoint. A second site near -2160, 2128 returned 17. |
| Nullscape | A crashed ship with purpur and a brewing stand, a [dragon skeleton](images/outlands-dragon.png) with 347 nearby bone blocks and a rift with 18 gateway blocks. Horizon still reports two unread surface builder files. |
| Illager Warship, Nether Trials and Small Structures | [Chest, barrels, trial spawner, vaults and campfires](client-extras.md) persisted or were observed in the multiplayer test. |
| Compatibility ZIP | [Certus Quartz production](outlands-checks.md#miner-production-and-extraction) worked in solo play and on a dedicated server. |

## Files Horizon skips

The generator reports both folder totals and individual subfolders, sometimes more than once per load. The original nine ZIPs stay intact.

| Pack | Unread by the world generator |
| --- | --- |
| Nullscape | Two surface builders, `coral.json` and `blackstone.json`. Check the terrain before relying on either effect. |
| Structory | The `all_structory_structures` tag and the archived file `old_manor.json_old`. The latter has a backup extension. |
| Structory Towers | The `any_tower` structure tag. |
| Towns and Towers | The `dolphin_located`, `pillager_outpost`, `village` and `town` structure tags. |

Seeing buildings in the world confirms placement at those sites. It leaves lookups by the skipped tags unverified. The [Windows startup test](outlands-smoke.md) reports these counts and flags new unread paths or changed counts.

## Loot and inhabitants

All **12 sampled containers** produced items. We opened them in Creative mode. The sealed MVS rare barrel required moving one tuff block, which we restored. The sample covers one seed and leaves loot balance and repeat access open.

| Site | Result |
| --- | --- |
| YUNG’s temples | Desert storage barrel with ten occupied slots near TNT and dispensers. Jungle campsite barrel with nine near sticky pistons and dispensers. |
| YUNG’s fortress and monument | Eleven wither skeletons and 18 occupied slots in a quarters chest. Three elder guardians and 27 occupied slots in an upper chamber chest. |
| YUNG’s witch hut and stronghold | Witch, cat and a 17-stack chest at the hut. Five stacks in a common stronghold chest. |
| Underground Villages and More Villages | 22 and 31 nearby villagers respectively. Each site had an iron golem. The two sampled house chests held 11 and 17 stacks. |
| MVS and Wild Ruins | Mushroom pond and rare barrel loot included mushrooms and a diamond pickaxe. A ruin and a campsite yielded emeralds and torches. |

The [MoStructures balloon](images/outlands-balloon.png), [stone igloo](images/outlands-igloo.png) and AE2 meteorite also generated. The meteorite had Sky Stone, a Mysterious Cube and a Quartz Cluster. [Coordinates, search radii and individual container results](../tests/outlands-visits.json)
