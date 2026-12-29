# Horizon Infinity launcher editions

[How to install](README.md#install-with-horizon-launcher) · [Pin changes](editions.json) · [Launcher test record](../tests/launcher-editions.json)

Search **Horizon Infinity: Max** for the public edition. **Max 119** works in the private catalog. Check the version before importing. See the [Max 119 Modpacks trial](max-tab.md) for the private catalog, native approval and JEI and Jade checks.

## Three permanent instance IDs

| Edition | Launcher ID | Packages | Additions |
| --- | --- | ---: | --- |
| Outlands | `horizon_infinity` | 49 | The most tested launcher build. [Base list](README.md#included-mods) |
| Plus | `horizon_infinity_plus` | 52 | Outlands with Crate Delight, Silk Touch Spawners and Nether Star Crafting |
| Max | `horizon_infinity_max` | 56 | Plus with AE2, Chunk Map, Infinity Nexus Core and Regions Unexplored |

Outlands keeps the original ID to protect existing installations. Use one world per edition. Keep backups before upgrading within a track. Never downgrade a Max world to a smaller edition. Use the same edition and version for every player.

## Testing

On Windows, Launcher 0.2.147 found Outlands on the public Horizon source, imported RC4 and reported 49 installed mods. The signed-in launcher's Play command reached new worlds on both 0342a42 and 0ee5716. The three-edition test used a private candidate index, the stock launcher and verified registry files. We checked the three separate instance paths, every enabled mod, all six display settings and the launcher's own list of installed versions and hashes. The registry checker pinned to ee172b7 accepted both new packages.

The launcher's Play command opened each candidate offscreen on 0ee5716. In Survival, we supplied nine apples and a table. Each player crafted one crate, saved, reopened the same world and kept the table and exact inventory. Max also kept a supplied Certus Quartz Crystal and Advanced Component. These are startup and early crafting checks. A late disconnect notice appeared on shutdown. After [registry review](https://github.com/horizon-rust/horizon-mods/pull/4284), a second clean installation using the public Horizon source verified the original Plus and Max archives, every mod hash, enablement and all six display settings. Multiplayer, machines under load and long sessions still need testing.

### Known issues

- Some structure pools are skipped. Both larger editions skip eight optional recipes for pumpkin slices, peanuts, ground cinnamon and salt without the matching Delight mods.
- Max has a missing Blue Crystalite block model and a rejected noise definition in Regions Unexplored. Avoid opening a busy crafting CPU in the stock AE2 build. Chunk Map can stall on large saves. Keep the test world separate.
- The stock launcher may keep Home on the previous instance. Scroll down on Modpacks and press **Play** beside the installed edition.

## Coverage

The public Max entry is the largest of our three catalog editions. The [Max 119 installer](../docs/max.md) creates a separate launcher instance using the Workshop build. The table below compares the catalog edition with the union of all builds. Across those builds, 64 of 120 distinct IDs are outside the public Max entry.

| Number | Why they are outside Max |
| ---: | --- |
| 33 | Workshop native source mods need compatible SDKs, explicit trust and local compilation. The Workshop build includes local repairs. |
| 12 | Pack-specific content and registration modules lack standalone registry listings. The ten world ZIPs also need a supported installation route. |
| 6 | ClickThrough, Clumps, Item Scroller, Nismo’s Better Double Doors, Right-Click Crops and Durability Viewer import retired clipboard functions. |
| 4 | End’s Delight, Nether’s Delight, Ocean’s Delight and Trinket Lantern need native dependencies. |
| 5 | Gearbox WAILA, Infinity Nexus Miner, JEI, Refined Storage and Silent’s Gems need fixes for reconnects, duplicate drops, recipe loading, item transfers or ore generation. |
| 4 | Better End Island needs an arena placement check, Kotost Gems needs a source of drops, Compact Blocks needs recipe priority fixes and Vast Star needs a working Valor Core recipe. |

## Maintaining the three editions

Keep the instance IDs stable. Publish each changed archive under a new version. Review and update the base checksum in [editions.json](editions.json) when changing Outlands. Each larger edition inherits all pins from the preceding tier. Rebuild both after changes to shared mods. Test fresh installation and an upgrade on copies of stopped saves before promoting any build.

```powershell
python tools/build-editions.py
python tools/build-editions.py --check --index path/to/index.json
python -m unittest discover -s tests -p "test_launcher_editions.py"
```

Use the published Horizon index. Add `--require-listed` to compare the complete dependency records, download URLs and archive hashes. Never give players a private index or ask them to replace the default catalog.
