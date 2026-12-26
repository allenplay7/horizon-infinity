# Chunk Map loading and recovery

[Setup](setup.md) · [World checks](world-checks.md) · [Other issues](limitations.md)

**Fresh full installs** include Chunk Map `0.3.0+infinity.1`. This build checks saved map folders over multiple ticks. Keep the client and server on the same edition. Use `--stock-map` on both new installations to keep the registry version. Existing installations and the registry-only pack keep their original files.

**If a map stops loading**, check the log before touching any files. Both editions use the same map format. A folder scan warning means some folders could not be checked. Keep your files, close other game sessions and confirm the profile can read and write its map directory. The recovery steps below address pending journal data only. For a missing recipe list, use the [JEI guide](outlands-viewer.md).

## Check first

1. Close Horizon. Keep the world, registration companion and ZIPs in place.
2. Find the client profile containing `horizon-mod-data`. In the failing log, find `chunkmap: map data folder worlds/` and copy the final folder name. The example below uses `sp_InfinityOutlandsPlus`. Use your exact key.
3. Run these read-only checks from the project folder. Replace both paths and the key.

```powershell
python tools/check-session.py "PATH_TO_LOG" --contains chunkmap
python tools/compact-chunkmap.py "PATH_TO_PROFILE" sp_InfinityOutlandsPlus
```

Look for a Chunk Map timeout, sometimes followed by a failed payload and a disconnect. A client can also reach the world with a disabled map. If the second command reports zero segments, or stops with an error, leave the files alone. This procedure only handles pending map data.

### If there are zero pending segments

Leave the map files in place. Close other Horizon sessions, start this profile by itself and check the new log. In a multiplayer stress run with another world loading, the client stopped while reading map data, then disconnected when a tile arrived. The offline check found zero pending segments. That case does not call for journal compaction. After the other world closed, the same guest rejoined the running server, loaded all 5,588 recipes and kept all 261 XP.

## Finish saving the map

With Horizon **still closed**, use the same profile and key. Leave the tool running until it finishes. It moves the original journals and any map files it replaces into a new backup directory in the profile. It leaves the world save, waypoints and claims alone.

```powershell
python tools/compact-chunkmap.py "PATH_TO_PROFILE" sp_InfinityOutlandsPlus --apply --stopped
```

Keep the printed backup location. Start the same world, press **M** and check the explored area and waypoints. Stop the game normally and repeat the read-only checks. If the operation was interrupted or the problem returns, keep the original files and new map data separate. A process kill or power loss can bypass error rollback. Do not copy an old journal onto newer exploration.

The offline tool follows the mod's CMJ1 journal order and uses the original CMR3 tile bytes. It skips entries already covered by newer containers. It stops if an update would drop explored tiles or if it encounters unsupported data. Only the three built-in dimensions are supported. New exploration can create another large journal. Horizon's hook limit still applies.

## Folder scan results

We rejoined the same Windows loopback server with a 591-chunk map. The registry edition lists every saved map folder in a single tick. Setting aside eight unrelated test maps reduced the longest reported map tick from 73 ms to 10 ms. Restoring those folders brought it back to 60 ms. This points to a cost from other maps even if the current map has an empty journal.

| Client with all nine maps | Slowest reported map tick | Longest scan page |
| --- | ---: | ---: |
| Registry, two runs | 73 and 60 ms | One recursive scan |
| New build, two runs | 11 and 10 ms | 2 and 1 ms |
| New build while a solo world loaded | 9 ms | 3 ms |

The new build scanned 218 entries over 116 pages. A separate migration test packed 64 loose regions into four containers. Each region matched its original SHA-256 after reopening, as did all 149 files in the eight unrelated maps, including the waypoint files. All eight guest launches loaded 5,588 recipes and closed with zero regions pending.

These are the mod's own timings over short sessions. Horizon's hook budget includes work outside those measurements. Listing one huge directory, loading a large journal or saving many changes can still take too long. The patch leaves claim permissions unchanged.

[Measurements](../tests/map-scan.json) / [Source changes and tests](../integrations/map/README.md)

## What happened in testing

After visiting structures in all three dimensions, the client had seven pending segments, about 2.4 MB. One reopen disconnected and a retry lost the map. The recovered data contained **154 pending regions in 59 map containers**. Every pending region matched its original bytes immediately after recovery. Two subsequent launches joined with the map working. A new [End Gate waypoint](images/outlands-waypoint.png) survived a restart. Both exits reported zero regions left in the journal. The engine still logged a dropped leave notification on exit. Stock JEI timed out independently on the second launch.

This is a recovery option for the observed failure. The exact instruction that exceeded the hook budget is unknown. The installer does not run recovery automatically.

<details>
<summary>Diagnostic option for maintainers</summary>

`tools/park-chunkmap.py PROFILE MAP_KEY` inspects the active and parked journals. With `--park --stopped`, it moves only the pending segments aside. Unflushed areas may disappear. Use `--restore --stopped` only to undo parking before playing again. It refuses to mix two journals. This command cannot undo compaction. Compaction retains a separate directory of originals.

</details>
