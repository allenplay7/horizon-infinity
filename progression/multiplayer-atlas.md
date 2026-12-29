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

## Show names from the server whitelist

Pass `--roster` with the server's `whitelist.json` to display names for matching players. Players absent from the roster or with ambiguous names keep their pseudonyms. Renaming a player in the roster preserves that player's journal identity.

```powershell
python tools/open_atlas.py --world "C:\HorizonServer\MaxClaim" --roster "C:\HorizonServer\whitelist.json"
```

The local HTML contains the world folder name, player labels, and completed Atlas milestone IDs. With `--roster` it includes matched player names. Keep the file private if those names or progress are private. Account caches, inventories, positions, and raw UUIDs are outside the export.

## Open progress for one player

Find the UUID in that player's filename under `players/advancements` and pass it without `.json`.

```powershell
python tools/open_atlas.py --world "C:\HorizonServer\MaxClaim" --player "12345678-abcd-1234-4321-123456789abc" --no-browser
```

On Windows, the generated page is under `%LOCALAPPDATA%\HorizonInfinity\Max1826\worlds`. Each individual player export has its own default file, separate from the all-player page. Use `--output` for a custom HTML path outside the world and server directories. Rerun after a new save to refresh the page.

For single-player saves, run without `--world` or pass `--home` with the Max instance home containing `saves`.

## Repeat the browser checks

With Python and Playwright CLI installed, serve the repository’s `docs` directory locally. In one terminal run `python -m http.server 8765 --bind 127.0.0.1 --directory docs`. From the repository root in a second terminal run the following commands.

```powershell
playwright-cli -s=atlas-check open http://127.0.0.1:8765/atlas.html
playwright-cli -s=atlas-check run-code --filename tests/browser/atlas.js
playwright-cli -s=atlas-check close
```

The test uses a temporary browser context with three synthetic advancement files. It checks player isolation, refreshing a snapshot, the keyboard controls, comparisons and a packing list at four widths. Stop the local server with Ctrl+C.
