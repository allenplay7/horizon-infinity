# Read a dedicated world's Atlas progress

Stop the Horizon server so its latest advancements are saved, or use a local copy of the world. From the pack folder, pass the directory containing `level.dat` and `players`.

```powershell
python tools/open_atlas.py --world "C:\HorizonServer\MaxClaim"
```

Open **Load progress** in the Atlas and choose a player. Each profile shows that player's completed Atlas milestones. The page includes up to 200 profiles and labels each player with a stable local pseudonym by default.

## Compare saved milestones

In the [Quest Atlas](https://allenplay7.github.io/horizon-infinity/atlas.html), choose **Load progress → Compare progress** once you have two saved profiles. You can also import individual advancement files in the web version. Give each player a distinct journal name. Reuse the name to refresh the snapshot after saving again.

Pick a player for A and B. **One player** shows what a friend could help you catch up on. **Both** lists shared milestones and **Neither** shows what you can try together. The totals count the 36 automatic milestones and their XP rewards. Manual checks and XP from other activities stay out of the comparison. Opening a result uses your active journal, so you can compare players without switching profiles.

Pin unfinished item quests and open **Journal → Packing list**. Each required stack appears once, with a link back to every pinned quest that uses it. For example, the same Echo Shard can count for Dark archive and Engineering stock. Checking it off is a personal reminder. The game awards progress when you meet the actual conditions.

## Try Arcane network together

In private Max 119.8.38, press **J → 6** and open **Arcane network**. Press **↓** once for the Janitor or twice for the Crusher. In the [web guide](https://allenplay7.github.io/horizon-infinity/atlas.html#quest/arcane_network), each player can select their own spirit under **Foliot ritual guide**. Start with **Prepare**, then use **Draw** and **Offer** to check each placement. Open **Playing together** and choose **Builder** or **Summoner**. Your instructions change as you move through the steps. The build checklist belongs to your own journal.

### Summon a Crusher together

1. The **builder** draws the circle and places the candles and five empty bowls. Pass the iron, gold, copper and silver ingots to the summoner.
2. The **summoner** fills all four outer bowls using the map, then uses the bound Foliot book on the golden bowl. Stay nearby for about 40 seconds.
3. If the game says the bowls don't hold what the ritual needs, check who filled each one. The summoner can use an empty hand on a partner's bowl, put the same item back, then try the same book again.
4. Drop a single raw iron by the new Crusher and step back. Collect the two iron dust when they appear.

In our [two-player summoning test](../tests/max-foliot-summon-guests.json), the builder placed all five bowls. The game refused mixed offerings and left the book in the summoner's hand. After the summoner retrieved and replaced the iron, both players saw the spirit appear. The builder collected both dust. We supplied materials, prepared the site and used teleports on a local server.

### Run two stations

1. With both spirits already summoned, station one player at each circle. Our two sites were 42 blocks apart. Keep both areas loaded.
2. Drop one raw iron near the Crusher. Pause before stepping back so the item lands where you aimed. Watch for the spirit to take it.
3. While the Crusher works, have the other player drop a single test item near the Janitor. Check the bound chest for that item.
4. Collect the two pieces of Mekanism iron dust at the Crusher and smelt them. Use the journal to mark the Janitor challenge after checking the delivery. The Crusher is optional.

In our [two-station test](../tests/max-crusher-concurrent.json) the Janitor delivered a prismarine shard between the iron pickup and dust drop. In a [separate test](../tests/max-crusher-guests.json) one player supplied iron and another collected the dust. Both used existing spirits with the summoner offline on a local dedicated server. We supplied the inputs and used teleports.

**Returning after a disconnect** — Go back to both circles and wait until the spirits appear before dropping new items. In our [live reconnect test](../tests/max-crusher-rejoin-live.json), both areas unloaded and one guest left and rejoined. After the players returned, the Janitor delivered a shard in about 8 seconds. The other guest collected both iron dust about 24 seconds into the test. The chest and both inventories matched after shutdown.

Our [first run](../tests/max-crusher-rejoin.json) timed out on a height difference of 0.375 blocks even though the save contained the right items. The repeat checked both proximity and the exact inventory. We supplied the drops after returning. We haven't tested a fresh Janitor summoning with two players or processing items while away.

## Track personal loot

[Open The treasure trail](https://allenplay7.github.io/horizon-infinity/atlas.html#quest/lootr_claim_1). Look for a chest in a village house. When you see **Personal Loot**, you can leave everything inside. Opening the chest counts once per player. A friend can claim the same chest independently.

1. Save the world. Choose **Load progress** in the browser. Give each player and world a distinct journal name.
2. Select a player’s file from `players/advancements`. For the exact Lootr count, choose the file with the same name under `players/stats` in the same save. The local Atlas command reads both automatically.
3. Select a chest or the crown to jump to an award. The bar tracks progress from the last award to the next. At 49 claims, one more new chest unlocks the fourth award.
4. After playing, reload both files under the same journal name. If the numbers disagree, check that both files came from the same save and player. Only earned advancements confirm awards. Loading just advancements clears the old counter.

**Compare progress** shows each player’s total when available. **Share quest** gives you a public link to the selected step without including your files or progress.

The [Max .32 Treasure trail check](../tests/max-treasure-trail.json) used one natural village chest and 99 seeded test chests. All five milestones survived a restart. These milestones award no XP.

## Show names from the server whitelist

Pass `--roster` with the server's `whitelist.json` to display names for matching players. Players absent from the roster or with ambiguous names keep their pseudonyms. Renaming a player in the roster preserves that player's journal identity.

```powershell
python tools/open_atlas.py --world "C:\HorizonServer\MaxClaim" --roster "C:\HorizonServer\whitelist.json"
```

The local HTML contains the world folder name, player labels, completed Atlas milestone IDs and personal Lootr totals when available. With `--roster` it includes matched player names. Keep the file private if those names or progress are private. Account caches, inventories, positions, and raw UUIDs are outside the export.

## Open progress for one player

Find the UUID in that player's filename under `players/advancements` and pass it without `.json`.

```powershell
python tools/open_atlas.py --world "C:\HorizonServer\MaxClaim" --player "12345678-abcd-1234-4321-123456789abc" --no-browser
```

On Windows, the generated page is under `%LOCALAPPDATA%\HorizonInfinity\Max1826\worlds`. Each individual player export has its own default file, separate from the all-player page. Use `--output` for a custom HTML path outside the world and server directories. Rerun after a new save to refresh the page.

For single-player saves, run without `--world` or pass `--home` with the Max instance home containing `saves`.

## Try two co-op challenges

For **Digital storage → Shift change**, open two terminals on one ME network. Start with 11 diamonds. One player withdraws a diamond and leaves it in an empty barrel. The second takes it and deposits it through the other terminal. Both screens should show 11, then 10 during the handoff, then 11. Rejoin and check the count again.

For **The treasure trail → Shared survey**, use the same unopened Lootr chest. Count your own slots and take one stack each. After saving and rejoining, check that your remaining contents match your own list. Open **Compare progress → Both** for the two saved players to see **First claim**. The two challenges stay on your personal checklist.

In the [Max .32 multiplayer test](../tests/max-shift-change.json), two guests repeated the handoff after a clean server restart. The ME Terminal and ME Crafting Terminal agreed at every step. One player took an enchanted book and returned to five stacks. The other took five leather and returned to ten stacks. We placed a seeded dungeon loot chest for this test.

## Repeat the browser checks

With Python and Playwright CLI installed, serve the repository’s `docs` directory locally. In one terminal run `python -m http.server 8765 --bind 127.0.0.1 --directory docs`. From the repository root in a second terminal run the following commands.

```powershell
playwright-cli -s=atlas-check open http://127.0.0.1:8765/atlas.html
playwright-cli -s=atlas-check run-code --filename tests/browser/atlas.js
playwright-cli -s=atlas-check close
```

The test uses a temporary browser context with synthetic advancements and stats. It checks player isolation, refreshing a snapshot, the keyboard controls, comparisons and a packing list at four widths. It also checks private quest links, counters, recipe grids, shapeless labels and links between ingredients and recipes. Stop the local server with Ctrl+C.
