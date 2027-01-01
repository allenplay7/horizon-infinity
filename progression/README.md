# Infinity Expedition

The [expedition log](../docs/quests.html) covers 15 chapters and 39 milestones. Twenty-two milestones award player XP through Horizon advancements when the required items are in the same inventory. Five optional Frontier advancements track Lootr claims. The log also tracks field tests, including throughput measurements, machine routing and tests after a save and restart. Chapter order provides a survival route.

## Install the quest add-ons

Fresh full Outlands installs already include base Expedition. Skip the manual copy for that add-on.

Use a Horizon 26.4.1 Infinity profile and a disposable world while testing the preview. Copy the add-ons that match your profile from [build](build/) into its `horizon-mods` folder, then restart Horizon. On a server, install matching add-ons before players join.

| Add-on | Required content |
| --- | --- |
| `infinity_expedition-0.1.0.hmod` | Horizon Infinity experimental profile with AE2 Horizon `0.8.7-preview.12.1` |
| `infinity_expedition_mechanical-0.1.0.hmod` | Base expedition and the separate Mekanism preview `0.4.0+hz.0342a42` |
| `infinity_expedition_frontier-0.1.1.hmod` | Base expedition with Iron Furnaces Foundry `0.3.5-dev.17` and Lootr `0.4.7+hz.0342a42` |
| `infinity_expedition_core-0.1.0.hmod` | Base expedition and the separate Infinity Core prototype `0.1.0` |

Open the Infinity Expedition tab in Horizon's Advancements screen. Aim for Camp Kit first by putting a crafting table, a stone pickaxe and a torch in your inventory. Enable Foundry and Lootr in the browser log to follow the furnace upgrade and log a two-player personal-loot trial. Vanilla enchanting remains available through Enchanter's Bench. The fission objective shows its missing dependencies in the log.

Frontier 0.1.1 adds five automatic in-game goals for reaching 1, 10, 25, 50 and 100 personal Lootr claims. They read your saved Lootr statistic and award zero XP. Shared Survey remains a separate manual browser check for the two-player trial. To upgrade, stop the server and clients, move Frontier 0.1.0 out of each `horizon-mods` folder, and put Frontier 0.1.1 in its place. Keep the world and its player data to preserve your existing Foundry advancement and Lootr claims.

For the **Occultism native trial**, enable Occultism in the browser log and expand the Arcane Network ritual steps under Magic. Craft the ritual kit, summon a Foliot Janitor and confirm it deposits an item. This milestone is checked manually in the browser. In Max .37, the [Arcane network guide](https://allenplay7.github.io/horizon-infinity/atlas.html#quest/arcane_network) uses the item names and Book of Calling controls from Occultism 0.14.1-alpha.1. See the [saved results](../tests/max-foliot.json) for the two deliveries. Max .38 adds a second diagram and field guide for the optional [Foliot Crusher](../tests/max-foliot-crusher.json). Use a separate work area so the Janitor leaves the raw metal and dust alone. The Crusher has no Calling Book. Its Summon page includes a calculator for 1–64 raw iron, copper or gold pieces processed individually. These are totals across repeat drops. Switching rituals and opening a nested book recipe preserve the estimate while the guide is open. Its optional task leaves the Janitor delivery goal unchanged.

## Import a saved expedition

Save and exit the world. In the expedition log, select the player UUID JSON from the world's `players/advancements` folder and enable the optional content you installed. The log reads the file locally and replaces its previous import. Your manual checks are retained, including checks from the original seven-milestone log on the same browser origin.

## Build

From the pack repository, run `python tools/quests.py` to regenerate the four add-ons and the expedition log from `chapters.json`. The add-ons contain a manifest and original advancement JSON. Run `python tools/quests.py --check` to check the published log against the catalog and `python -m unittest discover -s tests -p test_quests.py` to verify packaging, dependencies, rewards and the legacy checklist mapping.

## Check a saved player

After saving and closing the game, choose the player's JSON file in the world's `players/advancements` folder. Run this command from the extracted project folder, replacing the sample path with that file.

```powershell
python tools/check-expedition.py "WORLD/players/advancements/PLAYER.json"
```

To check Workshop power, close the world or stop the server. Give the Overworld coordinates of a standard AE2 Energy Cell. Replace the example coordinates with your own.

```powershell
python tools/check-expedition.py "WORLD/players/advancements/PLAYER.json" --checklist --energy-cell 163 29 173
```

The optional check reads the cell in the same world and reports stored AE even before the first visible bar. A charged cell passes this check. Zero charge returns exit code 1. Missing data, the wrong block or an unreadable chunk returns 2. This shared block check is independent of the player's advancement, which requires holding the Chamber and Cell together. The tool does not change the save.

For the next step after Workshop power, see the [Storage kit materials and crafting order](../docs/outlands.md#storage-kit-shopping-list).

For full Outlands, add `--checklist` to see the 13 base and two Infinity Core goals, their XP rewards and the item IDs for each unfinished goal. Progress comes from saved advancements. The list shows all the items the goal requires, including any you already own. A partial playthrough passes this check. Add `--outlands-complete` to require all 15 goals.

Add `--base-complete` to list missing base goals. Add `--lootr` on Workshop Frontier 0.1.1 to compare the five milestones against the same player's saved Lootr statistic in `players/stats`. Join and save once after upgrading before checking older claims. This tool reads locally and leaves the files untouched. It reports completed goals without showing the player's ID.

## Harvest Quartermaster

The [optional Harvest chapter](build/infinity_expedition_harvest-0.1.0.hmod) adds six inventory milestones and 33 total XP in the existing Infinity Expedition tab. Install it alongside the base expedition in a stopped, disposable Harvest profile. Use the same add-on on the server and joining clients. Its manifest pins Crafting Pad, Storage Delight, Farmer's Delight, Functional Storage, DimStorage and EnderStorage to their reviewed Harvest versions. The browser checklist remains for the original 15 chapters.

- Start with a Crafting Pad and an oak Storage Delight drawer. Keep the kit in your inventory to collect XP before placing the drawer.
- Craft a Cutting Board and Cooking Pot. Heat the pot, cook Cabbage Rolls with cabbage and an accepted filling, and pack a serving. Use the existing recipe viewer to check fillings.
- Set up a Simple Compacting Drawer and a Storage Controller as your next storage build. Keep both in your inventory to register the kit before placing them.
- Craft an Ender Chest and Pouch. Crouch-use the pouch on the chest, deposit a low-value item, then open the pouch away from camp and retrieve it.
- Craft a Dimensional Chest and Tablet. Crouch-use the tablet on a chest you can access, deposit a second item, then reopen that frequency through the tablet. Try again after a save and restart.

The advancement checks record inventory ownership. Binding, retrieval and persistence are manual play checks with no XP claim. To regenerate this separate archive, run `python progression/build-harvest-quests.py`. Run `python -m unittest discover -s tests -p test_harvest_quests.py` to check the packaged artifacts. In a [two-player trial](../tests/workshop-results.json), all six inventory checks passed with supplied items, awarded 33 XP and remained complete after restart. Survival acquisition and manual cache retrieval still need testing.
